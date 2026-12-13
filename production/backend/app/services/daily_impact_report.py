"""Daily application evidence; saved recommendations do not establish outcomes."""
from datetime import datetime, timezone
from sqlalchemy import func
from app.models import Driver, Vehicle, Trip, Telemetry, NudgeEvent
from app.services.activity_metrics import (TZ, bounds, application_intervals, duration_metrics,
    legacy_values, COMPATIBILITY, finite)


def _period_bounds(report_date=None):
    selected=report_date or datetime.now(TZ).date()
    a,b=bounds(selected,selected)
    return a.astimezone(timezone.utc).replace(tzinfo=None),b.astimezone(timezone.utc).replace(tzinfo=None)


def _driver_scope(db,user):
    query=db.query(Driver)
    if user.role=='fleet_operator':
        if not user.fleet_id:return []
        query=query.filter(Driver.fleet_id==user.fleet_id)
    elif user.role=='driver':
        if not user.driver_id:return []
        query=query.filter(Driver.id==user.driver_id)
    return query.order_by(Driver.driver_code).limit(250).all()


def build_daily_impact_report(db,user,report_date=None):
    selected=report_date or datetime.now(TZ).date();a,b=_period_bounds(selected)
    drivers=_driver_scope(db,user);ids=[d.id for d in drivers]
    fleets={d.fleet_id for d in drivers}
    vehicles=db.query(Vehicle).filter(Vehicle.fleet_id.in_(fleets)).all() if fleets else []
    trips=db.query(Trip).filter(Trip.driver_id.in_(ids),Trip.started_at>=a,Trip.started_at<b).all() if ids else []
    counts=dict(db.query(Telemetry.driver_id,func.count(Telemetry.id)).filter(Telemetry.driver_id.in_(ids),Telemetry.recorded_at>=a,Telemetry.recorded_at<b).group_by(Telemetry.driver_id).all()) if ids else {}
    nudges=db.query(NudgeEvent).filter(NudgeEvent.driver_id.in_(ids),NudgeEvent.acknowledged_at>=a,NudgeEvent.acknowledged_at<b).all() if ids else []
    from app.services.decision_history import message_states
    nudges=[row for row in nudges if message_states(row)['acknowledged']]
    app=application_intervals(db,[v.id for v in vehicles],selected,selected)
    # A driver cannot inherit other drivers' sessions on a vehicle shared by the fleet.
    app={k:[r for r in rows if r.get('driver_id') in ids] for k,rows in app.items()}
    evidence=duration_metrics(selected,selected,charging=app['charging'],waiting=app['waiting'],selected=len(vehicles))
    from app.services.recommendation_evidence import recommendation_counts,empty
    recommendations=recommendation_counts(db,[v.id for v in vehicles],selected,selected,ids)
    summary=legacy_values(evidence)
    summary.update(delivered_orders=None,completed_trips=sum(bool(t.ended_at) for t in trips),distance_km=round(sum(finite(t.distance_km) or 0 for t in trips if t.ended_at),2),
        kwh_used=round(sum(finite(t.kwh_used) or 0 for t in trips if t.ended_at),3),acknowledged_nudges=len(nudges),telemetry_rows=sum(counts.values()),confidence='low')
    reports=[]
    for driver in drivers:
        own={k:[r for r in rows if r.get('driver_id')==driver.id] for k,rows in app.items()}
        owntrips=[t for t in trips if t.driver_id==driver.id and t.ended_at]
        ownvehicles={r['vehicle_id'] for rows in own.values() for r in rows}|{t.vehicle_id for t in owntrips}
        metrics=duration_metrics(selected,selected,charging=own['charging'],waiting=own['waiting'],selected=len(ownvehicles))
        values=legacy_values(metrics);values.update(delivered_orders=None,completed_trips=len(owntrips),distance_km=round(sum(finite(t.distance_km) or 0 for t in owntrips),2),telemetry_rows=counts.get(driver.id,0),acknowledged_nudges=sum(n.driver_id==driver.id for n in nudges))
        reports.append(dict(driver_id=driver.id,driver_code=driver.driver_code,driver_name=driver.full_name,headline=f'{len(owntrips)} saved completed trips; customer orders not established',confidence='low',metrics=values,metric_evidence=metrics,recommendation_evidence={**{k:v for k,v in recommendations.items() if k not in ('vehicles','drivers')},'summary':recommendations['drivers'].get(driver.id,empty())}))
    return dict(generated_at=datetime.now(timezone.utc).isoformat(),period=dict(date=str(selected),start=str(selected),end=str(selected),timezone='Asia/Kolkata'),
        headline='Daily application activity evidence',summary=summary,metric_evidence=evidence,recommendation_evidence={k:v for k,v in recommendations.items() if k not in ('vehicles','drivers')},driver_reports=reports,compatibility=COMPATIBILITY,
        comparison_basis='Charging and waiting are driver-reported application intervals, not independently verified. Saved decisions, resolved alerts and stationary classifiers do not prove benefits.',
        tool_evidence=[dict(tool=key,records=len(rows),source='mobile_charging_sessions' if key=='charging' else 'mobile_wait_events') for key,rows in app.items()])
