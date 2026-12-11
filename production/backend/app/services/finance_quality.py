"""Versioned, source-independent analytical eligibility; never changes safety holds."""

import math
from app.services.geo import haversine_km

VERSION = "quality-v2"


def odometer_issues(rows, *, max_gap=600):
    issues, run, moving, low, high, issue = [], [], set(), None, None, None
    for row in rows:
        value = row.values.get("odometer_km")
        interrupted = (value is None or not math.isfinite(value) or (run and
            (not 0 < (row.event_at-run[-1].event_at).total_seconds() <= max_gap
             or max(high, value)-min(low, value) > .01)))
        if interrupted:
            run, moving, low, high, issue = [], set(), None, None, None
        if value is None or not math.isfinite(value):
            continue
        low = value if low is None else min(low, value)
        high = value if high is None else max(high, value)
        run.append(row)
        speed = row.values.get("speed")
        if speed is not None and math.isfinite(speed) and 5 <= speed <= 250:
            moving.add(row.values.get("speed_observed_at",row.event_at))
        if len(run) >= 3 and len(moving) >= 3 and (row.event_at-run[0].event_at).total_seconds() >= 600:
            if issue is None:
                issue = dict(rule="odometer_stuck_during_movement", version=VERSION,
                             start=run[0].event_at, end=row.event_at, detected_at=row.event_at,
                             affected_metrics=["distance", "work_rate", "maintenance_km", "carbon"],
                             basis="At least 3 measured speeds >=5 km/h; unchanged odometer over >=10 minutes",
                             severity="review", status="detected")
                issues.append(issue)
            issue["end"] = row.event_at
    return issues


def distance_interval(previous, current, *, suspect=False, max_gap=600,
                      max_speed=120, trusted_gps=False):
    seconds = (current.event_at-previous.event_at).total_seconds()
    if not 0 < seconds <= max_gap:
        return None, "gap"
    a, b = previous.values, current.values
    if not suspect and all(v.get("odometer_km") is not None for v in (a, b)):
        delta = b["odometer_km"]-a["odometer_km"]
        if math.isfinite(delta) and 0 <= delta <= max_speed*seconds/3600:
            return delta, "odometer"
        return None, "odometer_reset_or_jump"
    if trusted_gps and all(v.get(k) is not None and math.isfinite(v[k]) for v in (a, b) for k in ("lat", "lng")):
        if all(-90 <= v["lat"] <= 90 and -180 <= v["lng"] <= 180 and v["lat"] != 0 and v["lng"] != 0 for v in (a, b)):
            km = haversine_km(a["lat"], a["lng"], b["lat"], b["lng"])
            if km <= max_speed*seconds/3600:
                return km, "gps_estimate"
    return None, "odometer_suspect" if suspect else "distance_unavailable"
