"""Trip-only mobile m/s exposure. Thresholds are versioned pilot assumptions."""

from collections import Counter
from itertools import groupby
from math import isfinite
from datetime import datetime, timezone

VERSION = "mobile-speed-v1"


def assess_speed(points, start, end):
    rejected = Counter()
    moving = covered = 0.0
    pairs = braking = acceleration = 0
    previous = None
    episode = 0
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    seconds = (end - start).total_seconds()
    sources = {
        getattr(p, "source", "mobile") for p in points if start <= p.captured_at < end
    }
    if len(sources) > 1:
        rejected["mixed_mobile_sources"] = len(points)
        points = []
    for stamp, group in groupby(
        sorted(points, key=lambda p: p.captured_at), key=lambda p: p.captured_at
    ):
        if not start <= stamp < end:
            continue
        rows = list(group)
        speed = rows[0].speed_mps
        if len({r.speed_mps for r in rows}) != 1:
            invalid = "conflict"
        elif any(
            r.received_at < stamp or r.received_at > now or stamp > now for r in rows
        ):
            invalid = "clock"
        elif any(
            r.accuracy_m is None
            or not isfinite(r.accuracy_m)
            or not 0 <= r.accuracy_m <= 25
            for r in rows
        ):
            invalid = "accuracy"
        elif speed is None or not isfinite(speed) or not 0 <= speed <= 45:
            invalid = "speed"
        else:
            invalid = None
        if previous:
            last, last_speed, old_invalid = previous
            dt = (stamp - last).total_seconds()
            reason = invalid or old_invalid
            if not reason and dt > 10:
                reason = "gap"
            if not reason:
                delta = (speed - last_speed) / dt
                if abs(delta) > 8:
                    reason = "implausible_delta"
            if reason:
                rejected[reason] += 1
                episode = 0
            else:
                covered += dt
                pairs += 1
                if max(speed, last_speed) >= 1:
                    moving += dt
                    if delta <= -3 and episode != -1:
                        braking += 1
                        episode = -1
                    elif delta >= 3 and episode != 1:
                        acceleration += 1
                        episode = 1
                    elif abs(delta) <= 1:
                        episode = 0
                else:
                    episode = 0
        previous = stamp, speed, invalid
    eligible = seconds > 0 and covered >= 0.8 * seconds and moving >= 60 and pairs >= 6
    return dict(
        policy=VERSION,
        source="mobile_speed_mps",
        state="available" if eligible else "insufficient_data",
        total_seconds=seconds,
        eligible_seconds=covered,
        moving_seconds=moving,
        pairs=pairs,
        rejected=dict(rejected),
        braking_events=braking,
        acceleration_events=acceleration,
        events_per_hour=round((acceleration + braking) * 3600 / moving, 4)
        if eligible
        else None,
        overspeed="unavailable",
        speed_limit_source=None,
    )
