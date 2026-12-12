"""Duration/frequency of inferred waiting, separate from paid-work turnarounds."""
from decimal import Decimal, InvalidOperation
from app.services.vehicle_activity import instant

BANDS=((5,'<5 min'),(15,'5–<15 min'),(30,'15–<30 min'),(60,'30–<60 min'),(None,'60+ min'))


def amount(value):return str(value.quantize(Decimal('.01')))


def waiting_day(activity):
    blocks=activity.get('_waiting_intervals',activity.get('states'))
    available=isinstance(blocks,list)
    bins=[dict(band=label,count=0,minutes=Decimal(0)) for _,label in BANDS]
    unknown=0
    for block in blocks if available else []:
        if not isinstance(block,dict) or block.get('state')!='waiting':continue
        start,end=instant(block.get('start')),instant(block.get('end'))
        if not start or not end or end<start or (end-start).total_seconds()>86400:
            unknown+=1;continue
        duration=(Decimal(str((end-start).total_seconds()))/60).quantize(Decimal('.01'))
        index=next(i for i,(upper,_) in enumerate(BANDS) if upper is None or duration<upper)
        bins[index]['count']+=1;bins[index]['minutes']+=duration
    known=sum(b['count'] for b in bins);total=sum((b['minutes'] for b in bins),Decimal(0))
    return dict(available=available,bins=[{**b,'minutes':amount(b['minutes'])} for b in bins],
                count=known+unknown if available else None,known_count=known,unknown_duration_count=unknown,
                total_minutes=amount(total) if available and (known or not unknown) else None)


def waiting_summary(days):
    rows=[(day,day.get('waiting_time') or waiting_day(day.get('activity') or {})) for day in days]
    available=[r for _,r in rows if r['available']];bins=[]
    for i,(_,label) in enumerate(BANDS):
        bins.append(dict(band=label,count=sum(r['bins'][i]['count'] for r in available),minutes=amount(sum((Decimal(r['bins'][i]['minutes']) for r in available),Decimal(0)))))
    known=sum(r['known_count'] for r in available);unknown=sum(r['unknown_duration_count'] for r in available)
    total=sum((Decimal(b['minutes']) for b in bins),Decimal(0))
    gaps=[]
    for day,_ in rows:
        try:
            value=Decimal(str(((day.get('activity') or {}).get('minutes') or {}).get('unobserved')))
            if not value.is_finite() or value<0:raise InvalidOperation
            gaps.append(value)
        except (InvalidOperation,ValueError,TypeError):pass
    return dict(bins=bins,count=sum(r['count'] for r in available) if available else None,known_count=known,
                unknown_duration_count=unknown,source_days=len(available),missing_source_days=len(rows)-len(available),
                total_minutes=amount(total) if available and (known or not unknown) else None,
                average_minutes=amount(total/known) if known else None,
                unobserved_minutes=amount(sum(gaps,Decimal(0))) if gaps else None,
                assumed_turnaround_count=sum(len(day.get('trips') or []) for day in days),
                evidence_status='inferred',
                method='Ignition-on stationary intervals inferred from eligible stationary observations with ignition on. Purpose is unknown; order waiting and charging use are not established. Parked, stationary-with-unknown-ignition and unobserved time are excluded. Intervals split at day boundaries count separately; each duration is rounded to 0.01 min before aggregation. Assumed paid-trip turnaround is separate.')
