from collections import defaultdict
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo
from app.models.finance import FinanceTelemetryEvent, FinancePartner
from app.services.finance_access import assert_finance_asset
from app.services.finance_ingest import digest
from app.services.geo import haversine_km
from app.services.finance_quality import odometer_issues
from app.services.profile_calculations import battery_operating_risk
from app.services.live_driver_profile import (
    classify_driver_archetype,
    detect_soc_rise_charging,
    LOW_SOC_THRESHOLD,
    STOP_SPEED_KMPH,
    _classify_thermal,
)

VERSION = "finance-v1"
SLOTS = {
    "daily_km": ("Daily kilometres", "km"),
    "weekly_km": ("Last 7 days", "km"),
    "monthly_km": ("Month to date", "km"),
    "odometer": ("Latest odometer", "km"),
    "active_days": ("Active days", "days"),
    "trip_count": ("Inferred trips", "trips"),
    "moving_minutes": ("Observed moving time", "min"),
    "stop_wait_share": ("Stop/wait sample share", "%"),
    "average_speed": ("Average observed speed", "km/h"),
    "last_location": ("Last reported location", ""),
    "soc": ("Latest SOC", "%"),
    "low_soc_share": ("Low SOC sample share", "%"),
    "charging_count": ("Inferred charging", "events"),
    "average_current": ("Average pack current", "A"),
    "regen_share": ("Regeneration sample share", "%"),
    "average_temperature": ("Average pack temperature", "°C"),
    "maximum_temperature": ("Maximum pack temperature", "°C"),
    "battery_risk": ("Battery operating risk", "/100"),
    "archetype": ("Archetype", ""),
    "archetype_confidence": ("Archetype confidence", "%"),
}


def accepted_events(db, scope, asset_id, *, trip_id=None):
    if db.get_bind().dialect.name == "postgresql" and db.info.get("serving_scope") and trip_id is not None and not scope.is_admin:
        from sqlalchemy import text
        from fastapi import HTTPException
        projected = db.execute(text("SELECT * FROM serving_trip_events(:partner,:asset,:trip)"), {"partner": scope.partner_id, "asset": asset_id, "trip": trip_id}).mappings().all()
        if len(projected) > 30000 or any(row["id"] is None for row in projected):
            raise HTTPException(503, "Finance source window exceeds the safe processing bound")
        rows = [SimpleNamespace(**dict(row)) for row in projected]
    else:
        rows = (
            db.query(FinanceTelemetryEvent)
            .filter_by(partner_id=scope.partner_id, asset_id=asset_id, data_tag="finance")
            .all()
        )
    latest = {}
    for row in rows:
        if row.event_key not in latest or row.revision > latest[row.event_key].revision:
            latest[row.event_key] = row
    # Different source event IDs at the same instant must not count twice.
    instants = {}
    for row in latest.values():
        old = instants.get(row.event_at)
        if not old or (row.received_at, row.id) > (old.received_at, old.id):
            instants[row.event_at] = row
    return sorted(instants.values(), key=lambda r: r.event_at)


def asset_metrics(db, scope, asset_id, start, end):
    asset = assert_finance_asset(db, scope, asset_id)
    tz = ZoneInfo(db.get(FinancePartner, scope.partner_id).timezone)

    def local(at):
        return at.replace(tzinfo=timezone.utc).astimezone(tz)

    all_rows = accepted_events(db, scope, asset_id)
    rows = [r for r in all_rows if start <= r.event_at < end]
    latest = rows[-1] if rows else None
    vals = [r.values for r in rows]
    sample = lambda key: [v[key] for v in vals if v.get(key) is not None]
    average = lambda key: (
        round(sum(sample(key)) / len(sample(key)), 2) if sample(key) else None
    )
    metrics = {
        k: {
            "label": label,
            "unit": unit,
            "value": None,
            "availability": "unavailable",
            "source": "observed",
            "reason": "Required observations unavailable",
            "sample_count": 0,
            "calculator_version": VERSION,
        }
        for k, (label, unit) in SLOTS.items()
    }

    distance_support = {}
    distance_evidence = defaultdict(set)
    support_fields = {
        "odometer": ("odometer_km",),
        "soc": ("soc",),
        "low_soc_share": ("soc",),
        "average_speed": ("speed",),
        "average_current": ("current",),
        "average_temperature": ("temp_max",),
        "maximum_temperature": ("temp_max",),
        "regen_share": ("regen_status",),
        "stop_wait_share": ("speed",),
        "last_location": ("lat", "lng"),
        "moving_minutes": ("speed",),
        "trip_count": ("speed", "ignition_on", "lat", "lng"),
        "charging_count": ("soc",),
        "battery_risk": ("soc", "regen_status", "temp_max", "current"),
    }

    def put(key, value, source="observed", count=None):
        supporting = distance_support.get(
            key,
            [
                r
                for r in rows
                if all(r.values.get(k) is not None for k in support_fields.get(key, ()))
            ],
        )
        if value is not None:
            metrics[key].update(
                value=round(value, 3) if isinstance(value, float) else value,
                availability="available",
                source=source,
                reason=None,
                sample_count=len(supporting) if count is None else count,
                observed_days=len({local(r.event_at).date() for r in supporting}),
            )

    reference = local(end - timedelta(microseconds=1)).date()
    midnight = datetime.combine(reference, datetime.min.time(), tzinfo=tz)
    month_start = midnight.replace(day=1).astimezone(timezone.utc).replace(tzinfo=None)
    week_start = (
        (midnight - timedelta(days=6)).astimezone(timezone.utc).replace(tzinfo=None)
    )
    calculation_start = min(start, month_start, week_start)
    daily, visible_daily, methods, moving, trips = (
        defaultdict(float),
        defaultdict(float),
        set(),
        0.0,
        0,
    )
    max_gap = asset.mapping.get("max_gap_seconds", 600)
    max_speed = asset.mapping.get("max_speed_kmph", 120)
    skipped = 0
    distance_issues = odometer_issues([r for r in all_rows if r.event_at < end], max_gap=max_gap)
    for prev, cur in zip(all_rows, all_rows[1:]):
        if cur.event_at <= calculation_start or prev.event_at >= end:
            continue
        seconds = (cur.event_at - prev.event_at).total_seconds()
        if not 0 < seconds <= max_gap:
            skipped += 1
            continue
        a, b = prev.values, cur.values
        distance, method = None, None
        if a.get("odometer_km") is not None and b.get("odometer_km") is not None:
            if any(issue["start"] <= prev.event_at and cur.event_at <= issue["end"] for issue in distance_issues):
                skipped += 1
                continue
            delta = b["odometer_km"] - a["odometer_km"]
            if 0 <= delta <= max_speed * seconds / 3600:
                distance, method = delta, "odometer"
            else:
                skipped += 1
                continue
        elif all(v.get(k) is not None for v in (a, b) for k in ("lat", "lng")):
            delta = haversine_km(a["lat"], a["lng"], b["lat"], b["lng"])
            if delta <= max_speed * seconds / 3600:
                distance, method = delta, "gps_estimate"
        if distance is not None:
            # Split at local midnight and the requested window; don't bridge missing intervals.
            point, finish = (
                max(prev.event_at, calculation_start),
                min(cur.event_at, end),
            )
            while point < finish:
                l = local(point)
                midnight = (
                    (
                        l.replace(hour=0, minute=0, second=0, microsecond=0)
                        + timedelta(days=1)
                    )
                    .astimezone(timezone.utc)
                    .replace(tzinfo=None)
                )
                stop = min(midnight, finish)
                daily[l.date().isoformat()] += (
                    distance * (stop - point).total_seconds() / seconds
                )
                distance_evidence[l.date().isoformat()].update((prev.id, cur.id))
                overlap = max(0.0, (min(stop, end) - max(point, start)).total_seconds())
                if overlap > 0:
                    visible_daily[l.date().isoformat()] += distance * overlap / seconds
                if local(prev.event_at).date() != local(cur.event_at).date():
                    methods.add("estimated_midnight_allocation")
                point = stop
            methods.add(method)
        if a.get("speed") is not None and a["speed"] >= 3:
            moving += (
                max(
                    0.0,
                    (
                        min(cur.event_at, end) - max(prev.event_at, start)
                    ).total_seconds(),
                )
                / 60
            )
    reference = local(end - timedelta(microseconds=1)).date()
    for metric, dates in {
        "daily_km": [reference.isoformat()],
        "weekly_km": [(reference - timedelta(days=i)).isoformat() for i in range(7)],
        "monthly_km": [day for day in daily if day[:7] == reference.isoformat()[:7]],
        "active_days": list(visible_daily),
    }.items():
        ids = set().union(*(distance_evidence.get(day, set()) for day in dates))
        distance_support[metric] = [r for r in all_rows if r.id in ids]
    if daily:
        src = "+".join(sorted(methods))
        put("daily_km", daily.get(reference.isoformat()), src)
        put(
            "weekly_km",
            sum(
                d
                for day, d in daily.items()
                if reference - timedelta(days=6)
                <= datetime.fromisoformat(day).date()
                <= reference
            )
            if any(
                reference - timedelta(days=6)
                <= datetime.fromisoformat(day).date()
                <= reference
                for day in daily
            )
            else None,
            src,
        )
        put(
            "monthly_km",
            sum(d for day, d in daily.items() if day[:7] == reference.isoformat()[:7])
            if any(day[:7] == reference.isoformat()[:7] for day in daily)
            else None,
            src,
        )
        put("active_days", sum(d > 0 for d in visible_daily.values()), "derived")
        for key in ("daily_km", "weekly_km", "monthly_km", "active_days"):
            if metrics[key]["value"] is None:
                continue
            metrics[key]["availability"] = "partial"
            metrics[key]["reason"] = (
                "Observed intervals only; feed coverage is not confirmed complete"
            )
    for key, field in [("odometer", "odometer_km"), ("soc", "soc")]:
        observed = [r for r in rows if field in r.values]
        if observed:
            put(key, observed[-1].values[field], count=len(observed))
    gps = [r for r in rows if all(r.values.get(k) is not None for k in ("lat", "lng"))]
    if gps:
        put(
            "last_location",
            {
                **{k: gps[-1].values[k] for k in ("lat", "lng")},
                "event_at": gps[-1].event_at.isoformat() + "Z",
            },
            count=len(gps),
        )
    put("average_speed", average("speed"))
    put("average_current", average("current"))
    put("average_temperature", average("temp_max"))
    put("maximum_temperature", max(sample("temp_max")) if sample("temp_max") else None)
    socs, regens = sample("soc"), sample("regen_status")
    low = 100 * sum(x < LOW_SOC_THRESHOLD for x in socs) / len(socs) if socs else None
    regen = 100 * sum(regens) / len(regens) if regens else None
    put("low_soc_share", low)
    put("regen_share", regen)
    stopped = [v for v in vals if v.get("speed") is not None]
    wait = (
        100 * sum(v["speed"] <= STOP_SPEED_KMPH for v in stopped) / len(stopped)
        if stopped
        else None
    )
    put("stop_wait_share", wait)
    if sample("speed"):
        put("moving_minutes", moving, "observed_intervals")
    complete_trips = (
        all(
            all(v.get(k) is not None for k in ("speed", "ignition_on", "lat", "lng"))
            for v in vals
        )
        and len(rows) > 1
    )
    if complete_trips:
        active = False
        for row in rows:
            v = row.values
            now_moving = v["ignition_on"] and v["speed"] >= 3
            if active and not now_moving:
                trips += 1
            active = now_moving
        put("trip_count", trips, "inferred")
    charges = 0
    for p, c in zip(rows, rows[1:]):
        if (
            p.values.get("soc") is not None
            and c.values.get("soc") is not None
            and (c.event_at - p.event_at).total_seconds() <= max_gap
        ):
            charges += bool(
                detect_soc_rise_charging(
                    SimpleNamespace(soc=p.values["soc"], recorded_at=p.event_at),
                    SimpleNamespace(soc=c.values["soc"], recorded_at=c.event_at),
                )
            )
    if len(socs) > 1:
        put("charging_count", charges, "soc_rise_inferred")
    risk = None
    required = ("soc", "regen_status", "temp_max", "current", "speed", "charge_plug")
    complete = [v for v in vals if all(v.get(k) is not None for k in required)]
    archetype = {
        "label": "data_poor",
        "display_name": "Data Poor / Unknown",
        "confidence": 0.2,
        "source": "insufficient_observed_inputs",
        "reasons": ["Rich behaviour inputs are incomplete"],
    }
    if len(complete) >= 5 and len(complete) == len(vals):
        temp = average("temp_max")
        current = average("current")
        risk = battery_operating_risk(low, regen, temp, current)
        archetype = classify_driver_archetype(
            driver=SimpleNamespace(driver_code="FINANCE_NO_SEED"),
            sample_count=len(rows),
            avg_current_a=current,
            regen_ratio_pct=regen,
            low_soc_pct=low,
            stop_wait_pct=wait,
            thermal_load=_classify_thermal(temp, max(sample("temp_max"))),
            avg_temp_c=temp,
            battery_risk_score=risk,
            soc_rise_event_count=charges,
            gps_coverage_pct=len(gps) / len(rows) * 100,
        )
    put("battery_risk", risk, "existing_live_profile_formula")
    put("archetype", archetype["display_name"], "existing_classifier")
    put(
        "archetype_confidence",
        archetype["confidence"] * 100,
        "heuristic_not_calibrated",
    )
    last_at = latest.event_at if latest else None
    return {
        "asset_id": asset.id,
        "data_tag": "finance",
        "start": start.isoformat() + "Z",
        "end": end.isoformat() + "Z",
        "metrics": metrics,
        "archetype": archetype,
        "quality": {
            "observed_days": len({local(r.event_at).date() for r in rows}),
            "sample_count": len(rows),
            "gps_coverage_pct": round(len(gps) / len(rows) * 100, 1) if rows else 0,
            "last_reading": last_at.isoformat() + "Z" if last_at else None,
            "stale": not last_at or (datetime.utcnow() - last_at).total_seconds() > 900,
            "skipped_intervals": skipped,
            "issues": [{**issue, **{key: issue[key].isoformat()+"Z" for key in ("start", "end", "detected_at")}} for issue in distance_issues if issue["end"] >= start],
            "driver_verified": asset.driver_verified,
            "attribution": "driver" if asset.driver_verified else "asset_profile",
        },
        "daily": [
            {"date": day, "km": round(value, 3)}
            for day, value in sorted(visible_daily.items())
        ],
        "series": [
            {
                "time": r.event_at.isoformat() + "Z",
                **{
                    k: r.values.get(k)
                    for k in ("soc", "speed", "current", "temp_max", "regen_status")
                },
            }
            for r in rows[:: max(1, (len(rows) + 599) // 600)]
        ],
        "input_hash": digest([(r.id, r.payload_hash) for r in rows]),
        "event_ids": [r.id for r in rows],
    }
