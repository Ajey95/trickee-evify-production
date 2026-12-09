"""Append changed day projections at each knowledge frame, retaining prior states.

Calendar allocation and event/packet cutoff are independent. A later odometer
endpoint can revise yesterday's interval without rewriting yesterday's replay.
"""
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from app.services.finance_ingest import digest
from app.services.oem_analytics import project_history,at,FIELDS


def resolved(versions):
    fields=defaultdict(list)
    for choices in versions.values():
        measured=[s for s in choices if s.get("reason")!="empty"]
        if len(measured)>1:
            signal={**measured[0],"value":None,"reason":"conflicting_same_signal_time","conflict_count":len(measured)}
        else:signal=(measured or choices)[0]
        fields[signal["field"]].append(signal)
    return {field:sorted(values,key=lambda s:s["at"]) for field,values in fields.items()}


def snapshots(versions,first,last,tz_name,dataset,*,available_fields=None,withheld_fields=None):
    if (last-first).days>365:raise ValueError("The pilot projection window is bounded to 366 calendar days")
    at.cache_clear()
    tz=ZoneInfo(tz_name);pending=iter(versions);next_signal=next(pending,None)
    known=defaultdict(list);previous={};detected={};day=first;count=0
    while day<=last:
        cutoff=datetime.combine(day+timedelta(days=1),datetime.min.time(),tz).astimezone(timezone.utc)
        while next_signal and at(next_signal["available_at"])<=cutoff:
            if next_signal["field"] in FIELDS:known[next_signal["observation_key"]].append(next_signal)
            count+=1
            if count>1_000_000:raise ValueError("Asset signal-version count exceeds the bounded pilot materializer")
            next_signal=next(pending,None)
        fields=resolved(known)
        for field,reason in (withheld_fields or {}).items():
            fields[field]=[{**value,"value":None,"reason":reason} for value in fields.get(field,[])]
        projected=project_history(fields,tz_name,cutoff.isoformat(),dataset,available_fields=available_fields)
        for local_day,payload in sorted(projected.items()):
            local=date_from(local_day)
            if not first<=local<=day:continue
            for issue in payload["issues"]:
                key=(issue["rule"],issue.get("field"),issue["start"])
                # Detection is quantised to the first sufficient day-close frame.
                issue["evidence_sufficient_event_at"]=issue["detected_at"]
                issue["detected_at"]=detected.setdefault(key,cutoff.isoformat())
            identity=digest({k:v for k,v in payload.items() if k!="as_of"})
            if previous.get(local_day)!=identity:
                previous[local_day]=identity
                yield local,cutoff,identity,payload
        day+=timedelta(days=1)


def date_from(value):
    return datetime.fromisoformat(value).date()
