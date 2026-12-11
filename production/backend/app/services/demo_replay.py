"""Day-close event-time playback. No source mutation or operational authority."""
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
from uuid import uuid4,uuid5,NAMESPACE_URL
from fastapi import HTTPException
from sqlalchemy import text
from app.config import get_settings
from app.models.finance import FinanceAsset,FinancePartner,FinanceIngestBatch
from app.services.finance_access import require_finance_scope
from app.services.finance_ingest import digest
from app.services.audit import record_security_event

SOURCE="oem-history-replay"


def enabled():
    settings=get_settings()
    return settings.oem_showcase_enabled and settings.environment.lower() in {"development","test","demo"}


def bounds(db,partner_id):
    histories=[a.mapping.get("oem_history",{}) for a in db.query(FinanceAsset).filter_by(partner_id=partner_id,data_tag="finance").all()]
    starts=[h["start_date"] for h in histories if h.get("start_date")]
    ends=[h["end_date"] for h in histories if h.get("end_date")]
    return (min(starts),max(ends)) if starts and ends else None


def latest(db,partner_id):
    return db.query(FinanceIngestBatch).filter_by(partner_id=partner_id,source=SOURCE).order_by(FinanceIngestBatch.summary["sequence"].as_integer().desc()).first()


def current(summary,now):
    day=date.fromisoformat(summary["anchor_date"])
    if summary["state"]=="playing":
        elapsed=max(0,(now-datetime.fromisoformat(summary["wall_started_at"])).total_seconds())
        day+=timedelta(days=int(elapsed*summary["speed"]))
    day=min(day,date.fromisoformat(summary["last_date"]))
    return dict(generation=summary["generation"],state="complete" if day.isoformat()==summary["last_date"] and summary["state"]=="playing" else summary["state"],
                as_of=None if summary["state"]=="stopped" else day.isoformat(),speed=summary["speed"],first_date=summary["first_date"],last_date=summary["last_date"],
                time_grain="reporting-day close",basis="Event-time historical playback; exact knowledge timing unverified")


def cutoff_view(db,partner_id,state):
    if state and state.get("as_of"):
        partner=db.get(FinancePartner,partner_id)
        state["cutoff"]=(datetime.combine(date.fromisoformat(state["as_of"])+timedelta(days=1),datetime.min.time(),ZoneInfo(partner.timezone))-timedelta(microseconds=1)).isoformat()
    return state


def replay_view(db,partner_id,*,now=None):
    if not enabled():return None
    if db.get_bind().dialect.name=="postgresql" and db.info.get("serving_scope"):
        summary=db.scalar(text("SELECT serving_replay_state(:partner)"),{"partner":partner_id})
    else:
        row=latest(db,partner_id)
        summary=row.summary if row else None
    if summary:return cutoff_view(db,partner_id,current(summary,now or datetime.utcnow()))
    period=bounds(db,partner_id)
    return dict(state="not_started",first_date=period[0],last_date=period[1],as_of=None,speed=.1,time_grain="reporting-day close",generation=None) if period else None


def command(db,user,partner_id,action_id,action,*,days=1,speed=.1,now=None):
    if not enabled():raise HTTPException(404,"Isolated historical replay is not enabled")
    scope=require_finance_scope(db,user,partner_id)
    if not scope.is_admin or user.access_mode=="read_only":raise HTTPException(403,"A full administrator controls historical replay")
    if action not in {"start","pause","step","speed","reset","exit"} or not 1<=days<=31 or not 1/60<=speed<=1:
        raise HTTPException(422,"Invalid bounded replay command")
    now=now or datetime.utcnow()
    period=bounds(db,partner_id)
    if not period:raise HTTPException(422,"Select an imported historical dataset")
    key=str(uuid5(NAMESPACE_URL,f"{partner_id}:{user.id}:{action_id}"))
    payload=dict(partner_id=partner_id,action=action,days=days,speed=speed)
    payload_hash=digest(payload)
    # Only the dedicated admin route can take this tenant command lock.
    db.query(FinancePartner).filter_by(id=partner_id).with_for_update().one()
    prior=db.get(FinanceIngestBatch,key)
    if prior:
        if prior.payload_hash!=payload_hash:raise HTTPException(409,"Replay command identity was used for different inputs")
        return cutoff_view(db,partner_id,current(prior.summary,now))
    head=latest(db,partner_id)
    old=head.summary if head else dict(sequence=0,generation=str(uuid4()),state="paused",anchor_date=period[0],speed=.1,wall_started_at=now.isoformat(),first_date=period[0],last_date=period[1])
    state=current(old,now)
    summary={**old,"sequence":old["sequence"]+1,"anchor_date":state["as_of"] or period[0],"wall_started_at":now.isoformat()}
    if action=="exit":summary["state"]="stopped"
    elif action=="reset":summary.update(generation=str(uuid4()),anchor_date=period[0],state="paused")
    elif action=="start":summary["state"]="playing"
    elif action=="pause":summary["state"]="paused"
    elif action=="step":summary.update(state="paused",anchor_date=min(date.fromisoformat(summary["anchor_date"])+timedelta(days=days),date.fromisoformat(period[1])).isoformat())
    elif action=="speed":summary["speed"]=speed
    db.add(FinanceIngestBatch(id=key,partner_id=partner_id,source=SOURCE,mapping_version="day-close-replay-v1",payload_hash=payload_hash,imported_by=user.id,created_at=now,summary=summary))
    record_security_event(db,event_type="oem_demo_replay",user=user,metadata={"partner_id":partner_id,"action":action,"generation":summary["generation"]})
    db.commit()
    return cutoff_view(db,partner_id,current(summary,now))
