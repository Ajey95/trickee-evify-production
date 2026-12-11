"""Exact accepted v2 fault identity, shared by integrated and CBC ingestion."""
from hashlib import sha256
import json

from app.services.evify_adapter import parse_time


def frame_timestamp(payload):
    return payload.get("eventTime") or payload.get("event_time") or payload.get("DateTimeOfLog") or payload.get("time")


def fault_observation(payload, signals):
    fault_active, hot_temperature = signals
    identity = {"version": 2, "fault_active": fault_active, "hot_temperature_c": hot_temperature}
    observed_at = None
    for source_time in (payload.get("bms_observed_at"), frame_timestamp(payload)):
        try:
            observed_at = parse_time(source_time)
        except (TypeError, ValueError):
            continue
        identity["observed_at"] = observed_at.isoformat(timespec="microseconds")
        break
    if observed_at is None:
        identity["untimed_frame"] = payload
    serialized = json.dumps(identity, sort_keys=True, separators=(",", ":"), default=str)
    return sha256(serialized.encode()).hexdigest(), observed_at
