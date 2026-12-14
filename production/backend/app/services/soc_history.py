"""Read-only SOC curves and evidence-qualified charging inferences."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.services.activity_metrics import finite
from app.services.soc_quality import is_plausible_soc_transition
from app.services.vehicle_activity import instant

TZ=ZoneInfo('Asia/Kolkata')
VERSION='soc-history-v1'


def reading_reason(at,value,evidence):
    reason=evidence.get('reason')
    if instant(evidence.get('at')) not in (None,at):reason='conflicting_measurement_clock'
    packet=instant(evidence.get('packet_at'))
    if packet and at and (packet-at).total_seconds()>300:reason='stale_measurement_clock'
    if packet and at and (packet-at).total_seconds() < -5:reason='future_measurement_clock'
    if at is None or value is None or not 0<=value<=100:return reason or 'invalid_soc'
    return reason


def history_for_day(report_date,context):
    start=datetime.combine(report_date,datetime.min.time(),TZ);end=start+timedelta(days=1)
    source=context.get('source') or {};cutoff=instant(source.get('evidence_cutoff'))
    maximum=max(60,min(600,finite(source.get('continuity_seconds')) or 600))
    groups=defaultdict(list);excluded=Counter()
    for row in context.get('history_points',context.get('points',[])):
        at=instant(row.get('time'));evidence=row.get('evidence') or {}
        value=finite(row.get('value'))
        if not at or not start<=at<end or cutoff and at>cutoff:
            excluded['invalid_or_outside_time']+=1;continue
        reason=reading_reason(at,value,evidence)
        if reason:
            excluded[reason]+=1;value=None
        groups[at].append((value,evidence))
    points=[];barriers=[]
    for at,rows in sorted(groups.items()):
        values={r[0] for r in rows}
        if len(values)!=1 or None in values:
            barriers.append(at);excluded['conflicting_or_invalid_instant']+=1;continue
        evidence=rows[0][1]
        points.append(dict(time=int(at.timestamp()*1000),observed_at=at.isoformat(),soc=rows[0][0],
            source_field=evidence.get('source_field'),source_clock=evidence.get('source_clock'),source_row=evidence.get('source_row'),evidence_status='provider_recorded'))
        excluded['duplicate_samples']+=len(rows)-1
    charging=context.get('charging') or {};periods=[]
    for period in charging.get('periods',[]):
        a,b=instant(period.get('first_observation')),instant(period.get('last_observation'))
        if a and b and a<end and b>=start:
            periods.append({**period,'evidence_status':'provider_recorded','label':'Recorded charging'})
    def observed(a,b):
        return any(instant(p['first_observation'])<=b and instant(p['last_observation'])>=a for p in periods)
    curve=[];connections=[];links=[]
    for index,p in enumerate(points):
        if index:
            previous=points[index-1];a,b=instant(previous['observed_at']),instant(p['observed_at'])
            seconds=(b-a).total_seconds()
            plausible=is_plausible_soc_transition(previous['soc'],p['soc'],a,b)
            connected=seconds<=maximum and plausible and not any(a<t<b for t in barriers)
            links.append(connected)
            # These midpoints control line continuity; they are never observation
            # rows, charging evidence or training labels.
            middle=(previous['time']+p['time'])/2;level=(previous['soc']+p['soc'])/2
            curve.append(dict(time=middle,soc=level,recorded_line=level if connected else None,connection_line=None if connected else level,evidence_status='interpolated'))
            if not connected:
                connections.append(dict(start=previous['observed_at'],end=p['observed_at'],duration_minutes=round(seconds/60,2),
                    reason='Missing or rejected readings' if plausible else 'SOC transition needs verification',evidence_status='interpolated'))
        curve.append(dict(time=p['time'],soc=p['soc'],recorded_line=p['soc'],connection_line=p['soc'],evidence_status='provider_recorded'))
    inferred=[];run=[]
    def finish_run():
        if len(run)<3 or run[-1]['soc']-run[0]['soc']<2 or sum(b['soc']-a['soc']>.2 for a,b in zip(run,run[1:]))<2:return
        a,b=instant(run[0]['observed_at']),instant(run[-1]['observed_at'])
        if observed(a,b):return
        inferred.append(dict(id=f"soc-rise:{run[0]['time']}:{run[-1]['time']}",first_observation=a.isoformat(),last_observation=b.isoformat(),
            label='Inferred charging',evidence_status='inferred',soc_gain_pp=round(run[-1]['soc']-run[0]['soc'],3),sample_count=len(run),
            boundary_status='incomplete',reason='Sustained SOC rise across at least three nearby readings; charging is a possible cause, not a confirmed physical session.'))
    for index,p in enumerate(points):
        if not run:run=[p];continue
        previous=points[index-1]
        if links[index-1] and p['soc']>=previous['soc']-.2 and p['time']-run[0]['time']<=1800000:
            run.append(p)
        else:finish_run();run=[p]
    finish_run()
    for p in points:
        at=instant(p['observed_at'])
        p['charging']='recorded' if observed(at,at) else 'inferred' if any(instant(r['first_observation'])<=at<=instant(r['last_observation']) for r in inferred) else None
    return dict(version=VERSION,date=str(report_date),timezone='Asia/Kolkata',status='recorded' if points else 'no_readings',
        start_time=int(start.timestamp()*1000),end_time=int(end.timestamp()*1000),points=points,curve=curve,connections=connections,
        recorded_charging=periods,inferred_charging=inferred,source=source,excluded=dict(excluded),charging_supported=charging.get('supported',False),
        rules=dict(max_inference_gap_seconds=maximum,minimum_rise_pp=2,minimum_readings=3,minimum_positive_changes=2,maximum_rise_window_minutes=30,noise_tolerance_pp=.2),
        method='Original SOC values and times are retained. Solid lines join nearby plausible readings. Dashed lines connect longer intervals between retained readings; intervening activity is not established. Charging inference requires at least three nearby readings with two positive changes and a total rise of 2 SOC points within 30 minutes; gaps and implausible jumps never establish charging. OEM charging periods use the existing validated status grouping. SOC loss alone does not establish driving; charging status does not establish delivered energy, a purchase or payment.')
