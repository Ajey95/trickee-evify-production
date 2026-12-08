"""Narrow worker projections. PostgreSQL executes each through tenant-bound definer routines."""

import json
from datetime import datetime
from types import SimpleNamespace
from sqlalchemy import text


def queries(pg):
    shift = lambda field, seconds: (
        f"({field}+interval '{seconds} seconds')"
        if pg
        else f"strftime('%Y-%m-%d %H:%M:%f',{field},'{seconds} seconds')"
    )
    common = " FROM programme_trips p "
    where = " WHERE p.job_id=:job AND p.partner_id=:tenant "
    return {
        "identity": """SELECT t.user_id,t.driver_id,t.vehicle_id,t.started_at,t.ended_at,t.status,f.timezone,
            (SELECT count(*) FROM finance_earnings_outbox j WHERE j.origin='mobile_session' AND j.origin_id=t.id) enrollments,
            EXISTS(SELECT 1 FROM mobile_trip_sessions o WHERE o.id<>t.id AND o.vehicle_id=t.vehicle_id
              AND o.started_at<t.ended_at AND (o.ended_at IS NULL OR o.ended_at>t.started_at)
              AND o.status IN ('active','completed')) overlapping"""
        + common
        + "JOIN mobile_trip_sessions t ON t.id=p.trip_id JOIN finance_partners f ON f.id=p.partner_id"
        + where,
        "points": "SELECT l.captured_at,l.received_at,l.speed_mps,l.accuracy_m,l.source"
        + common
        + """JOIN mobile_location_points l
            ON l.vehicle_id=p.vehicle_id AND l.user_id=p.beneficiary_id AND l.driver_id=p.driver_id
            AND l.captured_at>=p.started_at AND l.captured_at<p.ended_at"""
        + where
        + " ORDER BY l.captured_at LIMIT 30001",
        "statement": """SELECT s.id,s.revision,s.result,s.command"""
        + common
        + """JOIN finance_trip_statements s ON s.job_id=p.job_id
            AND s.partner_id=p.partner_id AND s.asset_id=p.asset_id AND s.driver_id=p.driver_id"""
        + where
        + " ORDER BY s.revision DESC LIMIT 1",
        "events": 'SELECT e.id,e.event_at,e."values",e.received_at'
        + common
        + """JOIN finance_telemetry_events e ON
            e.partner_id=p.partner_id AND e.asset_id=p.asset_id"""
        + where
        + f" AND e.event_at BETWEEN {shift('p.started_at', -600)} AND {shift('p.ended_at', 600)}"
        + """ AND NOT EXISTS(SELECT 1 FROM finance_telemetry_events n WHERE n.partner_id=e.partner_id AND
            n.asset_id=e.asset_id AND n.event_key=e.event_key AND n.revision>e.revision)
            ORDER BY e.event_at,e.received_at,e.id LIMIT 30001""",
        "meter": """SELECT m.receipt_reference,r.revision,r.id,CAST(r.wall_kwh AS text) wall_kwh,r.is_void"""
        + common
        + """JOIN programme_meters m ON m.job_id=p.job_id JOIN programme_meter_revisions r ON r.meter_id=m.id"""
        + where
        + " ORDER BY r.revision DESC LIMIT 1",
        "bill": "SELECT b.status"
        + common
        + """JOIN finance_earnings_outbox j ON j.id=p.job_id
            JOIN finance_ride_earnings b ON b.partner_id=p.partner_id AND b.asset_id=p.asset_id
            AND b.source=j.source AND b.ride_id=j.ride_id"""
        + where
        + " ORDER BY b.revision DESC,b.created_at DESC LIMIT 1",
    }


def source(db, item, name):
    pg = db.get_bind().dialect.name == "postgresql"
    if pg:
        rows = db.scalars(
            text(f"SELECT * FROM programme_source_{name}(:job)"), {"job": item.job_id}
        )
    else:
        rows = db.execute(
            text(queries(False)[name]), {"job": item.job_id, "tenant": item.partner_id}
        ).mappings()
    result = []
    for row in rows:
        data = dict(row)
        for key, value in data.items():
            if value is not None and key.endswith("_at") and isinstance(value, str):
                data[key] = datetime.fromisoformat(value)
            if key in {"values", "result", "command"} and isinstance(value, str):
                data[key] = json.loads(value)
        result.append(SimpleNamespace(**data))
    return result
