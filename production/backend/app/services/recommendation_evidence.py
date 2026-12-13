"""Persisted message lifecycle counts, separate from physical charging and scenarios."""
from datetime import datetime,timezone
from sqlalchemy import or_
from fastapi import HTTPException
from app.models import NudgeEvent,Vehicle,Driver
from app.services.activity_metrics import bounds
from app.services.decision_history import message_states

KEYS=('generated','sent','acknowledged','example_records')


def empty(available=True):
    return {**{key:0 if available else None for key in KEYS},'delivered':None,'acted_on':None}


def recommendation_counts(db,vehicle_ids,start,end,driver_ids=None):
    result=dict(summary=empty(db is not None),vehicles={},drivers={},classification='application_action',
        period=dict(start=str(start),end=str(end),timezone='Asia/Kolkata'),
        source='Persisted nudge_events lifecycle fields; scenario-tagged examples excluded from action counts',
        method='Count distinct event IDs once per supported state, on that state’s IST date. Creation requires current status=created; send requires current status=sent, channel=fcm and a positive persisted send result; acknowledgement requires its own timestamp. Mutable status rows do not preserve a complete historical funnel. A send result is not delivery or a charging session.',
        limitation='Missing delivery and acted-on records remain unavailable. No acknowledgement record does not establish that a driver ignored a message.')
    if db is None:return result
    for identity in vehicle_ids:result['vehicles'][identity]=empty()
    if not vehicle_ids:return result
    a,b=bounds(start,end);a=a.astimezone(timezone.utc).replace(tzinfo=None);b=b.astimezone(timezone.utc).replace(tzinfo=None)
    query=db.query(NudgeEvent).join(Vehicle,Vehicle.id==NudgeEvent.vehicle_id).outerjoin(Driver,Driver.id==NudgeEvent.driver_id).filter(
        Vehicle.deleted_at.is_(None),NudgeEvent.vehicle_id.in_(vehicle_ids),
        or_(NudgeEvent.driver_id.is_(None),(Driver.fleet_id==Vehicle.fleet_id)&(Driver.deleted_at.is_(None))),
        or_((NudgeEvent.created_at>=a)&(NudgeEvent.created_at<b),(NudgeEvent.acknowledged_at>=a)&(NudgeEvent.acknowledged_at<b)))
    if driver_ids is not None:query=query.filter(NudgeEvent.driver_id.in_(driver_ids))
    seen=set()
    for index,event in enumerate(query.order_by(NudgeEvent.id).limit(5001).yield_per(256)):
        if index>=5000:raise HTTPException(422,'Narrow the recommendation reporting scope')
        if event.id in seen:continue
        seen.add(event.id)
        payload=event.payload if isinstance(event.payload,dict) else {}
        scenario=payload.get('demo_only') is True or payload.get('provenance') in ('declared_scenario','demo_scenario')
        own=result['vehicles'][event.vehicle_id]
        driver=result['drivers'].setdefault(event.driver_id,empty()) if event.driver_id else None
        states=message_states(event)
        for key in KEYS:
            value=states.get(key)
            if key=='example_records':include=scenario and event.created_at is not None and a<=event.created_at<b
            else:
                at=value.get('at') if value else None
                stamp=datetime.fromisoformat(at).astimezone(timezone.utc).replace(tzinfo=None) if at else None
                include=not scenario and stamp is not None and a<=stamp<b
            if include:
                result['summary'][key]+=1;own[key]+=1
                if driver is not None:driver[key]+=1
    return result
