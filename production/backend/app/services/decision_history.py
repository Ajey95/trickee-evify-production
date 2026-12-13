"""Read-only evidence history; work assumptions are never application outcomes."""
from datetime import datetime, time, timedelta, timezone
from hashlib import sha256
from math import isfinite
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import or_
from app.models import Vehicle, Driver, Trip, NudgeEvent, OrderAssignmentDecision, ChargingDecisionRecord, WaitEvent
from app.services.charging_activity import charging_projection
from app.services.vehicle_activity import instant

TZ=ZoneInfo('Asia/Kolkata')
GROUPS={
 'stationary':('waits','Stationary activity','inferred'),
 'turnarounds':('waits','Estimated turnaround','estimated'),
 'gaps':('waits','Recording gaps','unknown'),
 'wait_actions':('waits','Saved stationary classifications','inferred'),
 'allocations':('orders','Estimated work allocation','estimated'),
 'movements':('orders','Vehicle movements · not confirmed customer orders','inferred'),
 'order_actions':('orders','Application assignment evaluations','application_action'),
 'charging_recorded':('charging','OEM-observed charging periods','provider_recorded'),
 'charging_estimated':('charging','Estimated charging sessions','estimated'),
 'charging_sessions':('charging','Application charging sessions','recorded'),
 'waiting_recorded':('waits','Recorded waiting intervals','recorded'),
 'charging_actions':('charging','Application charging evaluations','application_action'),
 'examples':('nudges','Example recommendation','estimated'),
 'nudge_actions':('nudges','Application message events','application_action'),
}


def utc(value):
    # Existing application event columns are naive UTC, unlike provider clocks.
    return value.replace(tzinfo=timezone.utc).isoformat() if isinstance(value,datetime) and value.tzinfo is None else value.isoformat() if isinstance(value,datetime) else None


def planned(day,value):
    at=instant(f'{day}T{value}+05:30') if isinstance(value,str) and '+' not in value else None
    return at.isoformat() if at and at.astimezone(TZ).date().isoformat()==day else None


def finite(value):
    try:return float(value) if not isinstance(value,bool) and isfinite(float(value)) else None
    except (ValueError,TypeError):return None


def row(vehicle,identity,label,evidence,field,at,**extra):
    return dict(id=identity,vehicle_id=vehicle['vehicle_id'],vehicle=vehicle['source_vehicle'],oem=vehicle['oem'],
                label=label,evidence_type=evidence,source_field=field,timestamp=at,
                activity_revision=vehicle.get('activity_revision') or (vehicle.get('stationary_source') or {}).get('revision'),source_period=vehicle.get('provider_period') or (vehicle.get('stationary_source') or {}).get('source_period'),**extra)


def message_states(event):
    payload=event.payload if isinstance(event.payload,dict) else {}
    states={name:None for name in ('generated','sent','delivered','acknowledged','acted_on')}
    if payload.get('demo_only') is True or payload.get('provenance') in ('declared_scenario','demo_scenario'):return states
    if event.status=='created':states['generated']=dict(at=utc(event.created_at),event_id=event.id,source='nudge_events.created_at + status=created')
    sent=finite(payload.get('sent'))
    if event.status=='sent' and event.channel=='fcm' and sent is not None and sent>0:
        states['sent']=dict(at=utc(event.created_at),event_id=event.id,source='Persisted FCM send result; not device delivery')
    if event.acknowledged_at:
        states['acknowledged']=dict(at=utc(event.acknowledged_at),event_id=event.id,source='nudge_events.acknowledged_at')
    # No delivery receipt or acted-on event is currently persisted by these writers.
    return states


def application_rows(db,vehicles,start,end):
    owned={v['vehicle_id']:v for v in vehicles};result={key:[] for key in ('wait_actions','order_actions','charging_actions','nudge_actions')}
    if not owned:return result
    begin=datetime.combine(start,time.min,TZ).astimezone(timezone.utc).replace(tzinfo=None)
    finish=datetime.combine(end+timedelta(days=1),time.min,TZ).astimezone(timezone.utc).replace(tzinfo=None)
    for model,key in ((NudgeEvent,'nudge_actions'),(ChargingDecisionRecord,'charging_actions'),(WaitEvent,'wait_actions')):
        query=db.query(model).filter(model.vehicle_id.in_(owned))
        clock=model.started_at if model is WaitEvent else model.created_at
        window=(clock>=begin)&(clock<finish)
        if model is NudgeEvent:
            window=or_(window,(NudgeEvent.acknowledged_at>=begin)&(NudgeEvent.acknowledged_at<finish))
        for index,event in enumerate(query.filter(window).order_by(clock.desc(),model.id).limit(5001).yield_per(256)):
            if index>=5000:raise HTTPException(422,'Narrow the history period; more than 5000 application events match')
            v=owned[event.vehicle_id]
            if model is NudgeEvent:
                states=message_states(event)
                for name,value in states.items():
                    at=instant(value['at']) if value else None
                    if at is None or not begin.replace(tzinfo=timezone.utc)<=at<finish.replace(tzinfo=timezone.utc):states[name]=None
                created_in_range=begin<=event.created_at<finish
                at=event.created_at if created_in_range else event.acknowledged_at
                payload=event.payload if isinstance(event.payload,dict) else {}
                scenario=payload.get('demo_only') is True or payload.get('provenance') in ('declared_scenario','demo_scenario')
                result[key].append(row(v,'nudge:'+event.id,'Stored example recommendation' if scenario else 'Application message event' if created_in_range else 'Application acknowledgement event','estimated' if scenario else 'application_action','nudge_events',utc(at),
                    message=event.message,trigger=event.nudge_type,nudge_type=event.nudge_type,channel=event.channel,
                    lifecycle=states,source_reference=event.id,source_status=event.status,message_created_at=utc(event.created_at),
                    event_label='Scenario record; application lifecycle unavailable' if scenario else {'created':'Recommendation created','sent':'Send result recorded','failed':'Send attempt failed','acknowledged':'Acknowledgement recorded'}.get(event.status,'Saved application event'),
                    note='Only lifecycle events within the selected dates are shown. A saved message does not establish receipt or response. Absent events are unknown, never ignored.'))
            elif model is ChargingDecisionRecord:
                result[key].append(row(v,'charge-action:'+event.id,'Application charging evaluation','application_action','charging_decision_records',utc(event.created_at),
                    message=event.message,source_reference=event.id,source_value=event.chosen_option,
                    note='Saved recommendation evaluation; no charging purchase, payment, physical session or compliance established.'))
            else:
                result[key].append(row(v,'wait-action:'+event.id,'Saved stationary classification','inferred','wait_events',utc(event.started_at),
                    end=utc(event.ended_at),last_observation=utc(event.last_seen_at),source_reference=event.id,
                    source_value=event.wait_type,session_boundaries_confirmed=False,
                    note='Historical classifier record. Its reason, continuous coverage and exact boundaries are not confirmed; no traffic, restaurant or charging reason is asserted.'))
    fleets={v.fleet_id for v in db.query(Vehicle).filter(Vehicle.id.in_(owned))}
    query=db.query(OrderAssignmentDecision).filter(OrderAssignmentDecision.created_at>=begin,OrderAssignmentDecision.created_at<finish,
        OrderAssignmentDecision.fleet_id.in_(fleets))
    for index,event in enumerate(query.order_by(OrderAssignmentDecision.created_at.desc(),OrderAssignmentDecision.id).limit(5001).yield_per(256)):
        if index>=5000:raise HTTPException(422,'Narrow the history period; more than 5000 assignment evaluations match')
        request=event.request_payload if isinstance(event.request_payload,dict) else {}
        payload=event.result_payload if isinstance(event.result_payload,dict) else {}
        assigned=payload.get('assigned_driver') or {}
        vehicle_id=assigned.get('vehicle_id') if isinstance(assigned,dict) else None
        if not vehicle_id:
            available=request.get('available_drivers')
            candidates={d.get('vehicle_id') for d in available if isinstance(d,dict) and str(d.get('id') or d.get('driver_id'))==event.assigned_driver_id and d.get('vehicle_id')} if isinstance(available,list) else set()
            vehicle_id=next(iter(candidates)) if len(candidates)==1 else None
        # Current driver assignment cannot establish the historical vehicle.
        if vehicle_id not in owned:continue
        result['order_actions'].append(row(owned[vehicle_id],'order-action:'+event.id,'Application assignment evaluation','application_action','order_assignment_decisions',utc(event.created_at),
            source_reference=event.id,order_reference=event.order_id,
            note='Saved assignment calculation for entered order details; not a dispatch, acceptance, delivery, customer journey or payout record.'))
    return result


def decision_history(db,vehicles,start,end,*,group=None,offset=0,limit=10):
    if group is not None and group not in GROUPS:raise HTTPException(422,'Unknown history evidence group')
    rows={key:[] for key in GROUPS};missing_intervals=0;stationary_days=0
    from app.services.activity_metrics import application_intervals,qualify
    application=application_intervals(db,[v['vehicle_id'] for v in vehicles],start,end)
    owned={v['vehicle_id']:v for v in vehicles}
    charging=charging_projection(vehicles,start,end)
    from app.services.waiting_categories import categorized_waiting
    activity=categorized_waiting(vehicles,start,end,db,application=application,charging=charging)
    for event in activity['records']:
        vehicle=owned[event['vehicle_id']]
        rows[event['history_group']].append({**event,'activity_revision':vehicle.get('activity_revision'),'source_period':vehicle.get('provider_period') or (vehicle.get('stationary_source') or {}).get('source_period')})
    for kind,key,label in [('charging','charging_sessions','Application charging session')]:
        accepted,_=qualify(application[kind],start,end)
        for event in accepted:
            rows[key].append(row(owned[event['vehicle_id']],key+':'+event['id'],label,'recorded',event['source'],event['start'],end=event['end'],source_reference=event['id'],source_status='driver_reported',note='Driver-reported application interval, not independently verified. Charging does not establish electricity purchased, payment or compliance. Waiting purpose is not independently established.'))
    for v in vehicles:
        for movement in v.get('movement_evidence') or []:
            a,b=instant(movement.get('start')),instant(movement.get('end'));begin,finish=instant(f'{start}T00:00:00+05:30'),instant(f'{end}T00:00:00+05:30')+timedelta(days=1)
            if not a or not b or b<=a or b<=begin or a>=finish:continue
            if (distance:=finite(movement.get('distance_km'))) is None or distance<=0:continue
            # Do not invent partial distance by allocating it in proportion to time.
            left,right=max(a,begin),min(b,finish)
            rows['movements'].append(row(v,'movement:'+str(movement['id']),'Vehicle movement segment','inferred',movement.get('source') or 'qualified movement index',left.isoformat(),
                end=right.isoformat(),duration_minutes=round((right-left).total_seconds()/60,2),distance_km=distance if left==a and right==b else None,
                original_start=a.isoformat(),original_end=b.isoformat(),source_reference=movement['id'],session_boundaries_confirmed=False,
                note=(movement.get('method') or 'Movement inferred from qualified observations; not a confirmed customer order.')+(' Original full-segment distance is outside this clipped date window.' if left!=a or right!=b else '')))
        for day in v['days']+[dict(date=key,trips=[]) for key in (v.get('stationary_evidence') or {}) if key not in {d['date'] for d in v['days']}]:
            for index,trip in enumerate(day['trips']):
                at=trip.get('started_at') or planned(day['date'],trip.get('time'))
                reference=trip.get('reference') or f"{day['date']}:{index}"
                rows['allocations'].append(row(v,'allocation:'+v['vehicle_id']+':'+reference,'Estimated work allocation','estimated','work_ledger.trips',at,
                    end=trip.get('ended_at'),distance_km=trip.get('km'),estimated_payout=trip.get('payout'),source_reference=reference,
                    note='Paid-work assumptions allocate daily distance. Movement does not confirm an order, acceptance, delivery or payment.'))
                rows['turnarounds'].append(row(v,'turnaround:'+v['vehicle_id']+':'+reference,'Estimated turnaround','estimated','work_ledger.trips.turnaround_minutes',at,
                    duration_minutes=trip.get('turnaround_minutes'),source_reference=reference,
                    note='Work-plan turnaround allowance associated with this estimated trip time; not an observed stop or a confirmed wait reason.'))
            intervals=day.get('history_intervals')
            if not isinstance(intervals,list):missing_intervals+=1
            if v.get('stationary_evidence') is not None:intervals=v['stationary_evidence'].get(day['date'])
            if not isinstance(intervals,list):continue
            stationary_days+=1
            for index,block in enumerate(intervals):
                state=block.get('state')
                if state not in {'waiting','parked','stationary','unobserved'}:continue
                a,b=instant(block.get('start')),instant(block.get('end'))
                if not a or not b or b<a:continue
                gap=state=='unobserved';key='gaps' if gap else 'stationary'
                if not gap:continue
                identity=block.get('id') or sha256(f"{v['vehicle_id']}:{day['date']}:{index}:{a}:{b}".encode()).hexdigest()[:24]
                rows[key].append(row(v,identity,'Recording gap' if gap else 'Stationary activity','unknown' if gap else 'inferred','qualified_stationary_index' if v.get('stationary_source') else 'activity.states',a.isoformat(),
                    end=b.isoformat(),duration_minutes=round((b-a).total_seconds()/60,2),source_value=state,source_reference=f"{day['date']}:{index}",session_boundaries_confirmed=False,
                    note='No activity is assigned through this recording gap.' if gap else 'Inferred from qualified speed below 3 km/h or unchanged odometer; ignition distinguishes parked/on/unknown. Source cadence/gap rules are retained (maximum 60–600 s by revision); excessive gaps remain unobserved. Reason and physical boundaries are not confirmed.'))
        latest=v['days'][-1] if v['days'] else None
        if latest:
            soc=(v.get('presentation') or {}).get('estimated_soc');issues=v.get('issues') or []
            trigger='low_soc_parked' if soc is not None and soc<25 else 'driver_risk' if issues else 'charging_opportunity'
            message=f"{v['source_vehicle']}: "+('source-data review: '+', '.join(issue.replace('_',' ') for issue in issues) if issues else f"battery planning inventory {soc:.2f}%; review the next charging allowance" if soc is not None else 'battery evidence needs verification before planning work')
            rows['examples'].append(row(v,'example:'+v['vehicle_id'],'Example recommendation','estimated','workspace.example_recommendation',None,
                message=message,trigger=trigger,nudge_type=trigger,timestamp_evidence='unavailable',planning_date=latest['date'],
                lifecycle={name:None for name in ('generated','sent','delivered','acknowledged','acted_on')},
                note='Planning example based on dated battery inventory/source flags. No generated/sent time or driver response is recorded.'))
    begin=datetime.combine(start,time.min,TZ).astimezone(timezone.utc).replace(tzinfo=None);finish=datetime.combine(end+timedelta(days=1),time.min,TZ).astimezone(timezone.utc).replace(tzinfo=None)
    trip_query=db.query(Trip).join(Vehicle,Vehicle.id==Trip.vehicle_id).join(Driver,Driver.id==Trip.driver_id).filter(Trip.vehicle_id.in_(owned),Driver.fleet_id==Vehicle.fleet_id,Trip.started_at<finish,or_(Trip.ended_at>=begin,Trip.ended_at.is_(None)))
    for index,trip in enumerate(trip_query.order_by(Trip.started_at.desc()).limit(5001)):
        if index>=5000:raise HTTPException(422,'Narrow the saved-trip history period')
        left=max(trip.started_at,begin);right=min(trip.ended_at,finish) if trip.ended_at else None
        complete=left==trip.started_at and right==trip.ended_at
        rows['movements'].append(row(owned[trip.vehicle_id],'trip:'+trip.id,'Saved application trip','recorded','trips',utc(left),end=utc(right),source_reference=trip.id,original_start=utc(trip.started_at),original_end=utc(trip.ended_at),
            distance_km=trip.distance_km if complete else None,duration_minutes=round((right-left).total_seconds()/60,2) if right and right>=left else None,
            note='Application trip record; not proof of a customer order, fare or independently measured road trace.'))
    for period in charging['recorded_periods']:
        rows['charging_recorded'].append({**period,'label':'OEM-observed charging period','timestamp':period['first_observation'],
            'note':'Observed provider statuses, not a complete physical session, purchase, payment or followed recommendation.'})
    for session in charging['estimated_sessions']:
        rows['charging_estimated'].append({**session,'label':'Estimated charging session','timestamp':session['estimated_start'],
            'note':'Modelled battery/work-ledger session; no physical charging or recommendation outcome is established.'})
    for key,value in application_rows(db,vehicles,start,end).items():rows[key].extend(value)
    ledger_days=sum(len(v['days']) for v in vehicles)
    groups=[]
    for key,(table,label,evidence) in GROUPS.items():
        records=sorted(rows[key],key=lambda r:(instant(r.get('timestamp')) or datetime.min.replace(tzinfo=timezone.utc),r['id']),reverse=True)
        available=(bool(records) or any(v.get('movement_evidence') is not None for v in vehicles)) if key=='movements' else ledger_days>0 if key in ('allocations','turnarounds','examples','charging_estimated') else activity['source_days']>0 if key=='stationary' else ledger_days>missing_intervals if key=='gaps' else charging['totals']['recorded_periods'] is not None if key=='charging_recorded' else True
        skip=offset if key==group else 0
        groups.append(dict(id=key,table=table,label=label,evidence_type=evidence,available=available,total=len(records) if available else None,
            offset=skip,rows=records[skip:skip+limit],has_more=skip+limit<len(records)))
    return dict(version='decision-history-evidence-v2',timezone='Asia/Kolkata',period=dict(start=str(start),end=str(end)),waiting_activity={k:v for k,v in activity.items() if k!='records'},
        vehicle_ids=[v['vehicle_id'] for v in vehicles],groups=groups,missing_interval_days=missing_intervals,
        charging_coverage=charging['vehicles'],charging_counts=charging['totals'],charging_count_convention=charging['count_convention'],
        limits='Rows are newest first; each evidence group is paged independently. Unattributed application records are excluded; current driver assignments are not historical vehicle evidence.',
        outcome_limit='No dispatch, customer acceptance/delivery, device-delivery receipt or acted-on event is established by this dataset.')
