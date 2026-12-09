from __future__ import annotations

import json
import logging
from typing import Any

from app.config import get_settings
from app.services.redis_clients import async_client, sync_client, shared_key

logger = logging.getLogger(__name__)




def operational_vehicle_point(point: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "driver_id",
        "driver_code",
        "vehicle_id",
        "fleet_id",
        "lat",
        "lng",
        "soc",
        "speed",
        "source",
        "tracking_state",
        "accuracy_m",
        "recorded_at",
    }
    return {key: point.get(key) for key in allowed if point.get(key) is not None}


async def store_live_vehicle_point(point: dict[str, Any], redis_url: str | None = None) -> None:
    settings = get_settings()
    if not settings.live_state_redis_enabled:
        return
    redis_url = redis_url or settings.redis_url
    if not redis_url:
        return

    payload = operational_vehicle_point(point)
    if not payload.get("vehicle_id") or not payload.get("driver_id"):
        return

    ttl_seconds = max(60, settings.live_state_ttl_seconds)
    try:
        client = async_client(redis_url)
        encoded = json.dumps(payload, default=str)
        async with client.pipeline(transaction=False) as pipe:
            pipe.setex(shared_key(f"live-state:vehicle:{payload['vehicle_id']}"), ttl_seconds, encoded)
            pipe.setex(shared_key(f"live-state:driver:{payload['driver_id']}"), ttl_seconds, encoded)
            await pipe.execute()
    except Exception:
        logger.warning("Redis live-state write unavailable")


def load_live_points_for_drivers(driver_ids: list[str], redis_url: str | None = None) -> dict[str, dict[str, Any]]:
    settings = get_settings()
    if not settings.live_state_redis_enabled:
        return {}
    redis_url = redis_url or settings.redis_url
    if not redis_url or not driver_ids:
        return {}

    keys = [shared_key(f"live-state:driver:{driver_id}") for driver_id in driver_ids]
    try:
        values = sync_client(redis_url).mget(keys)
    except Exception:
        logger.warning("Redis live-state read unavailable")
        return {}

    points: dict[str, dict[str, Any]] = {}
    for driver_id, value in zip(driver_ids, values):
        if not value:
            continue
        try:
            point = json.loads(value)
        except json.JSONDecodeError:
            continue
        if point.get("driver_id") == driver_id:
            points[driver_id] = point
    return points
