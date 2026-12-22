"""Immutable movement-trip projection from source-bound observations, with no ledger writes."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
from uuid import uuid5, NAMESPACE_URL

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from app.models import ToolCallLog, Vehicle
from app.services import fleet_week_data
from app.services.activity_metrics import recorded_stationary, application_intervals, finite
from app.services.hourly_battery import vehicle_provider_context
from app.services.trip_activity_history import timeline
from app.services.vehicle_activity import instant, TZ
from app.services.geo import haversine_km
from app.services.fleet_charging_stations import station_catalog
from app.services.vehicle_archetypes import DATASET_STYLES

VERSION='dataset-movement-trips-v2'
FEATURE='fleet_dataset_movement_trips'
METHOD=('Adjacent accepted source movement intervals form candidate trips; source journeys split at stops over five minutes and unresolved intervals. '
        'Endpoints use only this vehicle’s qualified observations inside each window. Connected samples illustrate continuity, including recording gaps, '
        'and are not a measured road path. Trip boundaries are inferred, not customer pickups/drop-offs. Coordinate masking/shift is unconfirmed; '
        'no real place name or charging-station visit is inferred from proximity. No financial purchases, payments or existing history are changed.')


def qualified_points(rows, cutoff):
    grouped=defaultdict(list);excluded=Counter()
    for r in rows:
        at,location,packet=instant(r.get('at')),instant(r.get('location_at')),instant(r.get('packet_at'))
        lat,lng=finite(r.get('latitude')),finite(r.get('longitude'))
        if (not at or not location or not packet or location>cutoff or at>cutoff or
            r.get('coordinates_valid') is not True or r.get('invalid_location') is True or
            r.get('location_reason') or r.get('reason') or lat is None or lng is None or
            not -90<=lat<=90 or not -180<=lng<=180 or (lat==0 and lng==0) or
            not -5<=(packet-location).total_seconds()<=300):
            excluded['unqualified_locations']+=1;continue
        grouped[location].append(dict(lat=lat,lng=lng,observed_at=location.isoformat(),recorded_at=at.isoformat(),
            source_reference=f"{r.get('source_sha256')}:{r.get('source_row')}",observation_id=r.get('id'),speed=finite(r.get('speed'))))
    points=[]
    for at,values in sorted(grouped.items()):
        if len({(v['lat'],v['lng']) for v in values})!=1:excluded['conflicting_locations']+=len(values);continue
        excluded['duplicate_locations']+=len(values)-1
        point=values[0]
        if points:
            before=points[-1];seconds=(at-instant(before['observed_at'])).total_seconds()
            if 0<seconds<=600 and haversine_km(before['lat'],before['lng'],point['lat'],point['lng'])>max(.3,150*seconds/3600):
                excluded['implausible_locations']+=1;continue
        points.append(point)
    return points,dict(excluded)


def build(vehicle, report_date, evidence, history, *, catalog=None):
    catalog=catalog if catalog is not None else station_catalog()
    source=evidence.get('route_source') or {};cutoff=instant(source.get('evidence_cutoff'))
    if not cutoff:raise HTTPException(422,evidence.get('reason') or 'Source-bound route evidence needs verification')
    points,excluded=qualified_points(evidence.get('route_observations') or [],cutoff)
    begin=datetime.combine(report_date,datetime.min.time(),TZ);finish=begin+timedelta(days=1)
    points=[p for p in points if begin<=instant(p['observed_at'])<finish]
    revision=str(uuid5(NAMESPACE_URL,sha256(json.dumps([VERSION,vehicle['id'],source,str(report_date),history,catalog],sort_keys=True).encode()).hexdigest()))
    trips=[];traces={};seen=set();unmapped=0
    for journey in sorted(evidence.get('route_journeys') or [],key=lambda r:r.get('start') or ''):
        a,b=instant(journey.get('start')),instant(journey.get('end'));km=finite(journey.get('distance_km'))
        if not a or not b or not begin<=a<b<=finish or b>cutoff or km is None or km<=0 or journey.get('id') in seen:continue
        seen.add(journey.get('id'))
        path=[dict(p) for p in points if a<=instant(p['observed_at'])<=b]
        def soc(at):
            # No before/after extrapolation: only a nearby original reading.
            readings=[p for p in history['points'] if abs(p['time']/1000-at.timestamp())<=source['continuity_seconds']]
            return min(readings,key=lambda p:abs(p['time']/1000-at.timestamp()))['soc'] if readings else None
        for point in path:point['soc']=soc(instant(point['observed_at']))
        origin=path[0] if path else None;dest=path[-1] if path else None
        if len(path)<2:unmapped+=1
        identifier=f"{revision}:{journey['id']}"
        label=lambda p: f"{p['lat']:.5f}, {p['lng']:.5f}" if p else 'No source location'
        trip=dict(id=identifier,vehicle_id=vehicle['id'],driver_id=vehicle['id'],date=str(report_date),started_at=a.isoformat(),ended_at=b.isoformat(),
            origin_label=label(origin),dest_label=label(dest),origin=origin,destination=dest,distance_km=km,moving_minutes=(b-a).total_seconds()/60,
            soc_start=soc(a),soc_end=soc(b),kwh_used=None,energy_cost=None,payout=None,route_taken='Dataset movement',recommended_route=None,followed_nudge=None,
            dataset_movement=True,evidence_status='inferred',boundaries_confirmed=False,distance_basis=journey.get('source'),source_journey_id=journey['id'])
        trips.append(trip)
        gaps=[dict(start=l['observed_at'],end=r['observed_at'],seconds=(instant(r['observed_at'])-instant(l['observed_at'])).total_seconds()) for l,r in zip(path,path[1:]) if (instant(r['observed_at'])-instant(l['observed_at'])).total_seconds()>source['continuity_seconds']]
        traces[identifier]=dict(trip=trip,path=path,source='dataset_movement',dataset_movement=True,sample_count=len(path),gaps=gaps,distance_km=km,method=METHOD)
    if len(trips)>1000:raise HTTPException(422,'This day exceeds the bounded trip reader')
    charges=[]
    trip_windows=[(t["id"], instant(t["started_at"]), instant(t["ended_at"])) for t in trips]
    soc_points=history["points"]
    for index,event in enumerate(history.get('intervals') or []):
        if event['kind']!='charging':continue
        a,b=instant(event['start']),instant(event['end'])
        near=[p for p in points if a<=instant(p['observed_at'])<=b]
        # A single contemporaneous location supports a pin, never a station-visit claim.
        anchor=near[len(near)//2] if near else None
        spread=max((haversine_km(anchor['lat'],anchor['lng'],p['lat'],p['lng']) for p in near),default=0) if anchor else None
        if spread is not None and spread>.2:anchor=None
        start_ms,end_ms=a.timestamp()*1000,b.timestamp()*1000
        readings=[p for p in soc_points if start_ms<=p['time']<=end_ms]
        soc_start, soc_end=(readings[0]['soc'], readings[-1]['soc']) if len(readings)>1 else (None,None)
        # A period belongs to a trip only if one window contains the complete observed span.
        matches=[identifier for identifier,left,right in trip_windows if left<=a and b<=right]
        previous=max((right for _,_,right in trip_windows if right<=a),default=None)
        following=min((left for _,left,_ in trip_windows if left>=b),default=None)
        trip_id=matches[0] if len(matches)==1 else None
        scope='trip' if trip_id else 'between_trips' if previous and following else 'day'
        charges.append(dict(trip_id=trip_id,scope=scope,soc_start=soc_start,soc_end=soc_end,id=f'{revision}:charging:{index}',start=event['start'],end=event['end'],duration_minutes=event['duration_minutes'],
            evidence_status=event['evidence_status'],label=event['label'],location=anchor,location_sample_count=len(near),station=None,boundaries_confirmed=False,
            note='Charging evidence at a contemporaneous dataset location; the charger, electricity purchase and full physical session are unconfirmed.'))
    # Nearby public listings remain separate and explicitly unvisited. Geography is unconfirmed.
    stations=[]
    if points:
        anchors=[p for p in (c['location'] for c in charges) if p] or [points[0]]
        for s in catalog['stations']:
            distance=min(haversine_km(p['lat'],p['lng'],s['lat'],s['lng']) for p in anchors)
            if distance<=3:stations.append({**{k:s.get(k) for k in ('id','name','lat','lng','source','source_url','source_updated_at')},'distance_km':distance,'visit_confirmed':False})
        stations=sorted(stations,key=lambda s:(s['distance_km'],s['id']))[:20]
    for identifier,trace in traces.items():
        trace.update(charging_stops=[c for c in charges if c['trip_id']==identifier],
            nearby_stations=[s for s in stations if any(
                haversine_km(p['lat'],p['lng'],s['lat'],s['lng'])<=3
                for p in (trace['trip']['origin'],trace['trip']['destination']) if p)])
    return dict(version=VERSION,revision=revision,date=str(report_date),vehicle=vehicle,trips=trips,traces=traces,charging_stops=charges,station_candidates=stations,
        history=history,source=source,excluded=excluded,qualified_points=len(points),unmapped_trips=unmapped,
        total_distance_km=sum(t['distance_km'] for t in trips),daily_distance=next(iter(evidence.get('work_history') or []),None),method=METHOD)


def preview(db,user,vehicle_id,report_date):
    pairs=fleet_week_data.linked(db,user,vehicle_id)
    asset,vehicle=pairs[0]
    if asset.external_asset_id not in DATASET_STYLES:raise HTTPException(404,'Dataset trip history is limited to linked dataset vehicles')
    evidence=recorded_stationary(asset,report_date,report_date,include_routes=True,include_distance=True) or {}
    provider=vehicle_provider_context(db,user,vehicle_id,report_date,include_activity=True)
    history=timeline(report_date,provider,scope='day',application=application_intervals(db,[vehicle_id],report_date,report_date))
    result=build(fleet_week_data.vehicle_info(asset,vehicle),report_date,evidence,history)
    row=db.get(ToolCallLog,result['revision'])
    if row and row.feature==FEATURE and row.vehicle_id==vehicle_id and row.fleet_id==vehicle.fleet_id:return {**row.output_summary,'persisted':True}
    return {**result,'persisted':False}


def ingest(db,user,vehicle_id,report_date):
    if getattr(user,'access_mode','full')=='read_only':raise HTTPException(403,'This account has view-only access')
    result=preview(db,user,vehicle_id,report_date);row=db.get(ToolCallLog,result['revision'])
    if row is None:
        row=ToolCallLog(id=result['revision'],user_id=user.id,vehicle_id=vehicle_id,fleet_id=db.get(Vehicle,vehicle_id).fleet_id,
            feature=FEATURE,tool_name=VERSION,input_summary=dict(report_date=str(report_date),vehicle_id=vehicle_id,version=VERSION),output_summary=result,success=True,fallback_used=False)
        db.add(row)
        try:db.commit()
        except IntegrityError:
            db.rollback();row=db.get(ToolCallLog,result['revision'])
            if row is None:raise
    if row.feature!=FEATURE or row.vehicle_id!=vehicle_id:raise HTTPException(409,'Trip revision identity needs verification')
    return {**row.output_summary,'persisted':True}
