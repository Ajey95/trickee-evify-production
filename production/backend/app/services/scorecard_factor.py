"""Informational travel-time comparisons; never update the driver's calibrated factor."""
from datetime import timedelta
from app.services.activity_metrics import recorded_stationary,finite

def factor(asset,days,start,end):
    begin=max(start,end-timedelta(days=6));distance=minutes=0.;count=0;classification='estimated';reason=None;evidence={}
    if (asset.mapping or {}).get('recorded_activity'):
        evidence=recorded_stationary(asset,begin,end,include_pace=True)
        for item in evidence.get('pace_summary',[]):
            distance+=item['km'];minutes+=item['moving_seconds']/60;count+=item['intervals']
        source='Source-bound accepted movement intervals; gaps and uncertain interval timing excluded'
        reason=evidence.get('reason')
    else:
        for day in days:
            if not str(begin)<=day['date']<=str(end):continue
            for trip in day.get('trips',[]):
                km=finite(trip.get('km'));duration=finite(trip.get('moving_minutes'))
                if km is not None and km>0 and duration is not None and duration>0:distance+=km;minutes+=duration;count+=1
        source='Estimated work-ledger movement time and distance'
    reference=distance/22*60
    raw=minutes/reference if distance>0 and minutes>=5 else None
    value=round(max(.6,min(1.8,raw)),4) if raw is not None else None
    return dict(version='vehicle-pace-v1',value=value,unbounded_value=round(raw,4) if raw is not None else None,clamped=raw is not None and not .6<=raw<=1.8,
        source_period=evidence.get('source_period'),source_revision=evidence.get('revision'),classification=classification if value is not None else 'unavailable',start=str(begin),end=str(end),
        reference_speed_kmh=22,moving_minutes=round(minutes,4),distance_km=round(distance,6),contributing_records=count,
        source=source,reason=reason or ('Comparable movement exposure is missing' if value is None else None),
        formula='Moving minutes ÷ reference minutes at an assumed 22 km/h, bounded 0.6–1.8. Uses matching short intervals only.',
        meaning='1.20× means movement takes 20% longer than the reference. Updates with period/source data, not time alone.',
        limitation='Estimated vehicle pace comparison; reference speed and distance interpretation are assumptions. Not a learned or verified human-driver calibration.')
