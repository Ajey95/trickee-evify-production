from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, desc, func
from sqlalchemy.orm import Session

from app.services.guarded_decisions import recheck_decision_subject, current_vehicle_for_driver, guarded_route_scores, guarded_charging_decision, evidence, withdraw_route
from app.services.decision_latency import decision_latency

from app.models import Driver, NudgeEvent, Telemetry, User, Vehicle, WaitEvent
from app.services.alert_service import CHARGERS
from app.services.access import assert_driver_access
from app.services.charge_plan import build_destination_charge_plan
from app.services.external_context import external_context
from app.services.geo import haversine_km
from app.services.live_driver_profile import LOW_SOC_THRESHOLD, live_driver_profile
from app.services.live_state import load_live_points_for_drivers
from app.services.physics import compute_range_factors
from app.services.wait_classifier import classify_wait


def _valid_gps(row: Telemetry | None) -> bool:
    return bool(row and row.lat is not None and row.lng is not None and row.lat != 0 and row.lng != 0)


def _latest_driver_row(db: Session, driver: Driver) -> Telemetry | None:
    return db.query(Telemetry).filter(Telemetry.driver_id == driver.id).order_by(desc(Telemetry.recorded_at)).first()


def _latest_vehicle_row(db: Session, vehicle_id: str) -> Telemetry | None:
    return db.query(Telemetry).filter(Telemetry.vehicle_id == vehicle_id).order_by(desc(Telemetry.recorded_at)).first()


def _battery_risk_level(row: Telemetry) -> str:
    risk = 0
    if row.soc < 15:
        risk += 45
    elif row.soc < LOW_SOC_THRESHOLD:
        risk += 30
    elif row.soc < 30:
        risk += 15
    if row.current >= 18:
        risk += 25
    elif row.current >= 12:
        risk += 12
    if row.temp_max >= 58:
        risk += 25
    elif row.temp_max >= 52:
        risk += 12
    if row.soh and row.soh < 80:
        risk += 15
    return "high" if risk >= 55 else "medium" if risk >= 25 else "low"


def _battery_risk_level_from_point(point: dict[str, Any]) -> str:
    try:
        soc = float(point.get("soc") or 0.0)
    except (TypeError, ValueError):
        return "low"
    if soc < 15:
        return "high"
    if soc < LOW_SOC_THRESHOLD:
        return "medium"
    return "low"


def _cluster_map_zones(rows: list[Any], max_zones: int = 20) -> list[dict[str, Any]]:
    buckets: dict[tuple[float, float], dict[str, Any]] = {}
    for row in rows:
        if not _valid_gps(row):
            continue
        key = (round(float(row.lat), 3), round(float(row.lng), 3))
        bucket = buckets.setdefault(
            key,
            {
                "center": {"lat": key[0], "lng": key[1]},
                "sample_count": 0,
                "latest_seen_at": row.recorded_at,
            },
        )
        bucket["sample_count"] += 1
        if row.recorded_at > bucket["latest_seen_at"]:
            bucket["latest_seen_at"] = row.recorded_at
    zones = sorted(buckets.values(), key=lambda item: item["sample_count"], reverse=True)[:max_zones]
    for zone in zones:
        zone["latest_seen_at"] = zone["latest_seen_at"].isoformat()
    return zones


def _fleet_drivers_for_map(db: Session, user: User, driver_id: str | None) -> list[Driver]:
    if driver_id:
        return [assert_driver_access(db, user, driver_id)]
    query = db.query(Driver).filter(Driver.deleted_at.is_(None))
    if user.role == "driver":
        query = query.filter(Driver.id == user.driver_id)
    elif user.role == "fleet_operator":
        query = query.filter(Driver.fleet_id == user.fleet_id)
    elif user.role != "trickee_admin":
        return []
    return query.order_by(Driver.driver_code).limit(100).all()


def _latest_rows_for_drivers(db: Session, driver_ids: list[str]) -> dict[str, Telemetry]:
    if not driver_ids:
        return {}
    latest_subquery = (
        db.query(
            Telemetry.driver_id.label("driver_id"),
            func.max(Telemetry.recorded_at).label("recorded_at"),
        )
        .filter(Telemetry.driver_id.in_(driver_ids))
        .group_by(Telemetry.driver_id)
        .subquery()
    )
    rows = (
        db.query(Telemetry)
        .join(
            latest_subquery,
            and_(
                Telemetry.driver_id == latest_subquery.c.driver_id,
                Telemetry.recorded_at == latest_subquery.c.recorded_at,
            ),
        )
        .all()
    )
    return {str(row.driver_id): row for row in rows if row.driver_id}


def _charger_points_for_map(vehicle_points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    points: list[dict[str, Any]] = []
    for charger in CHARGERS:
        lat = float(charger["lat"])
        lng = float(charger["lng"])
        distances = [
            int(haversine_km(float(point["lat"]), float(point["lng"]), lat, lng) * 1000)
            for point in vehicle_points
            if point.get("lat") is not None and point.get("lng") is not None
        ]
        points.append(
            {
                **charger,
                "lat": lat,
                "lng": lng,
                "distance_m": min(distances) if distances else None,
                "source": "fleet_static",
            }
        )
    return sorted(points, key=lambda item: item.get("distance_m") if item.get("distance_m") is not None else 999999)[:20]


def _route_recommendation(
    latest: Telemetry | None,
    destination: dict[str, float] | None,
    profile: dict[str, Any],
    personal_factor: float,
) -> dict[str, Any]:
    if not latest or not _valid_gps(latest):
        return {
            "status": "waiting_for_location",
            "message": "Need live driver location before scoring a route.",
        }
    if not destination:
        return {
            "status": "waiting_for_destination",
            "message": "No destination attached yet; keep monitoring live SOC and stop windows.",
        }

    origin = {"lat": float(latest.lat), "lng": float(latest.lng)}
    context = external_context.route_context(origin, destination)
    traffic = context.get("traffic", {})
    distance_km = float(traffic.get("distance_km") or 0.0)
    traffic_duration_min = float(traffic.get("duration_traffic_min") or traffic.get("duration_min") or 0.0)
    personalized_eta_min = round(traffic_duration_min * max(personal_factor, 0.5), 1)
    risk_score = float(profile.get("battery", {}).get("battery_risk_score") or 0.0)
    archetype_policy = profile.get("archetype", {}).get("policy", {})
    archetype_buffer = float(archetype_policy.get("route_buffer_multiplier") or 1.0)
    risk_buffer_km = (1.35 if risk_score >= 65 else 1.25 if risk_score >= 40 else 1.15) * archetype_buffer
    required_range_km = round(distance_km * risk_buffer_km, 2)
    current_range_km = float(profile.get("personalized_range", {}).get("estimated_range_km") or 0.0)
    current_soc = float(latest.soc or 0.0)
    km_per_soc_pct = current_range_km / current_soc if current_soc > 0 and current_range_km > 0 else 0.0
    soc_required_pct = required_range_km / km_per_soc_pct if km_per_soc_pct > 0 else 100.0
    nearest_charger = profile.get("charging", {}).get("nearest_charger")
    charge_plan = build_destination_charge_plan(
        current_soc_pct=current_soc,
        soc_required_pct=soc_required_pct,
        charger=nearest_charger,
    )
    route_state = "safe" if current_range_km >= required_range_km else "charge_first"
    return {
        "status": route_state,
        "origin": origin,
        "destination": destination,
        "distance_km": distance_km,
        "traffic_duration_min": traffic_duration_min,
        "personalized_eta_min": personalized_eta_min,
        "personal_factor": personal_factor,
        "archetype": profile.get("archetype"),
        "traffic_index": traffic.get("traffic_index"),
        "required_range_km": required_range_km,
        "soc_required_pct": round(soc_required_pct, 1),
        "destination_charge_plan": charge_plan,
        "message": (
            "Route is acceptable for this driver profile."
            if route_state == "safe"
            else charge_plan["message"]
        ),
        "external_context": context,
    }


def _charging_recommendation(
    latest: Telemetry | None,
    profile: dict[str, Any],
    wait: dict[str, Any] | None,
    order_context: dict[str, Any] | None,
) -> dict[str, Any]:
    if not latest:
        return {"action": "await_telemetry", "message": "Awaiting live telemetry before charging advice."}

    nearest_charger = profile.get("charging", {}).get("nearest_charger")
    risk_level = profile.get("battery", {}).get("risk_level", "low")
    archetype = profile.get("archetype") or {}
    archetype_label = archetype.get("label")
    warning_adjust = float(archetype.get("policy", {}).get("soc_warning_adjust_pct") or 0.0)
    warning_threshold = float(profile.get("battery", {}).get("warning_soc_threshold") or 25) + warning_adjust
    wait_type = wait.get("wait_type") if wait else None
    is_chargeable_wait = wait_type in {"restaurant_wait", "idle_wait", "charging_wait"}
    restaurant_wait_min = float((order_context or {}).get("restaurant_wait_min") or 0.0)

    if latest.soc <= 15:
        return {
            "action": "charge_now",
            "urgency": "critical",
            "nearest_charger": nearest_charger,
            "message": "Charge now. SOC is below the critical live threshold.",
        }
    if latest.soc <= LOW_SOC_THRESHOLD and not nearest_charger:
        return {
            "action": "charge_now",
            "urgency": "high",
            "nearest_charger": None,
            "archetype": archetype,
            "message": "Charge before accepting a long delivery. SOC is below the live low-SOC threshold.",
        }
    if latest.soc <= warning_threshold and is_chargeable_wait and nearest_charger:
        return {
            "action": "charge_during_wait",
            "urgency": "high" if risk_level == "high" else "medium",
            "nearest_charger": nearest_charger,
            "archetype": archetype,
            "message": f"Use this {wait_type.replace('_', ' ')} to top up near {nearest_charger['name']}.",
        }
    if archetype_label == "stop_wait_optimizer" and is_chargeable_wait and nearest_charger and latest.soc < 45:
        return {
            "action": "opportunistic_top_up",
            "urgency": "medium",
            "nearest_charger": nearest_charger,
            "archetype": archetype,
            "message": f"Stop-window pattern detected. Top up near {nearest_charger['name']} while waiting.",
        }
    if latest.soc <= warning_threshold and nearest_charger:
        return {
            "action": "detour_to_charger",
            "urgency": "high" if risk_level == "high" else "medium",
            "nearest_charger": nearest_charger,
            "archetype": archetype,
            "message": f"Detour to {nearest_charger['name']} before a long delivery.",
        }
    if restaurant_wait_min >= 12 and nearest_charger and latest.soc < 45:
        return {
            "action": "opportunistic_top_up",
            "urgency": "low",
            "nearest_charger": nearest_charger,
            "archetype": archetype,
            "message": f"Optional top-up is useful if the pickup wait stays above {restaurant_wait_min:.0f} min.",
        }
    return {
        "action": "continue_delivery",
        "urgency": "low",
        "nearest_charger": nearest_charger,
        "archetype": archetype,
        "message": "Continue delivery. SOC and driver risk are inside live operating limits.",
    }


def _personalized_range(db: Session, latest: Telemetry | None, driver: Driver, profile: dict[str, Any]) -> dict[str, Any]:
    if not latest:
        return {"estimated_range_km": 0.0, "confidence": profile.get("range_confidence")}
    vehicle = db.get(Vehicle, latest.vehicle_id)
    max_range_km = vehicle.max_range_km if vehicle else 85.0
    factors = compute_range_factors(
        soc=latest.soc,
        soh=latest.soh,
        temp_max=latest.temp_max,
        power_density=latest.power_density,
        max_range_km=max_range_km,
    )
    driver_factor = max(float(driver.personal_factor or 1.0), 0.5)
    estimated_range = max(0.0, factors["dynamic_range_km"] / driver_factor)
    return {
        "estimated_range_km": round(estimated_range, 2),
        "base_dynamic_range_km": factors["dynamic_range_km"],
        "driver_personal_factor": driver_factor,
        "confidence": profile.get("range_confidence"),
    }


def live_driver_decision(
    db: Session,
    driver: Driver,
    *,
    destination: dict[str, float] | None = None,
    order_context: dict[str, Any] | None = None,
    persist_nudge: bool = False,
    request=None,
) -> dict[str, Any]:
    from time import perf_counter
    started = perf_counter()
    latest = _latest_driver_row(db, driver)
    current_vehicle_id = current_vehicle_for_driver(db, driver.id, vehicle_id=latest.vehicle_id) if latest else None
    vehicle = db.get(Vehicle, current_vehicle_id) if current_vehicle_id else None
    if vehicle and vehicle.fleet_id != driver.fleet_id:
        vehicle = None
    state = evidence(db, vehicle, _defer_recheck=True)
    origin = {"lat": latest.lat, "lng": latest.lng} if latest and _valid_gps(latest) else None
    route = guarded_route_scores(db, vehicle, origin=origin, destination=destination, supervision=state, _finalize=False)
    charging = guarded_charging_decision(db, vehicle, origin=origin, destination=destination, supervision=state, _finalize=False)
    state = recheck_decision_subject(db, charging["supervision"], driver.id)
    if not state["can_authorize"]:
        route = withdraw_route(route, state)
        charging.update(decision_authorized=False, chosen_option="UNAVAILABLE", action="review_required", supervision=state,
                        message="Current driving guidance is unavailable. Check the vehicle display.")
        charging["route_recommendation"] = withdraw_route(charging["route_recommendation"], state)
    message = route["nudge"]["message"] if route["decision_authorized"] else charging["message"]
    if persist_nudge:
        from app.services.decision_latency import (
            decision_payload_authorizes,
            register_decision_delivery,
            withhold_evidence_authorization,
        )

        driver_id = driver.id
        vehicle_id = vehicle.id if vehicle else None
        nudge_payload = {"supervision": state, "route": route, "charging": charging}

        def record_nudge(session, payload):
            session.add(NudgeEvent(
                driver_id=driver_id, vehicle_id=vehicle_id, nudge_type="live_personalization",
                channel="dashboard", message=message, payload=payload, status="created",
            ))

        if decision_payload_authorizes(nudge_payload):
            if request is not None:
                def finalize(audit, issued_at, expires_at):
                    record_nudge(audit, {
                        **nudge_payload, "issued_at": issued_at.isoformat() + "Z",
                        "approval_expires_at": expires_at.isoformat() + "Z",
                    })

                register_decision_delivery(
                    request, db, finalize,
                    verify=lambda audit: recheck_decision_subject(audit, state, driver_id),
                )
        else:
            record_nudge(db, withhold_evidence_authorization(nudge_payload))
            db.commit()
    result = {"driver_id": driver.id, "driver_code": driver.driver_code, "generated_at": datetime.utcnow().isoformat(),
              "profile": {"profile_status": "supervised", "supervision": state},
              "personalized_range": {"estimated_range_km": state["range_lower_km"], "source": state["source"]},
              "wait_classification": None, "charging_recommendation": charging, "route_recommendation": route,
              "driver_nudge": {"channel": "dashboard", "message": message, "severity": "high" if state["mode"] == "fault" else "low"},
              "supervision": state}
    decision_latency.observe("live", (perf_counter()-started)*1000)
    return result


def fleet_live_overview(db: Session, user: User, window_minutes: int = 7 * 24 * 60) -> dict[str, Any]:
    query = db.query(Driver)
    if user.role == "fleet_operator":
        query = query.filter(Driver.fleet_id == user.fleet_id)
    drivers = query.order_by(Driver.driver_code).limit(100).all()

    rows = []
    for driver in drivers:
        driver = assert_driver_access(db, user, driver.id)
        profile = live_driver_profile(db, driver, window_minutes=window_minutes)
        latest_data = profile.get("latest") or {}
        rows.append(
            {
                "driver_id": driver.id,
                "driver_code": driver.driver_code,
                "driver_name": driver.full_name,
                "vehicle_id": latest_data.get("vehicle_id"),
                "latest_soc": latest_data.get("soc"),
                "latest_speed": latest_data.get("speed"),
                "latest_seen_at": latest_data.get("recorded_at"),
                "risk_level": profile.get("battery", {}).get("risk_level"),
                "battery_risk_score": profile.get("battery", {}).get("battery_risk_score"),
                "archetype": profile.get("archetype"),
                "stop_wait_pct": profile.get("behavior", {}).get("stop_wait_pct"),
                "regen_ratio_pct": profile.get("behavior", {}).get("regen_ratio_pct"),
                "profile_status": profile.get("profile_status"),
                "next_best_action": profile.get("next_best_action"),
                "active_wait": profile.get("waits", {}).get("active_wait"),
                "location": latest_data,
            }
        )

    active_drivers = [row for row in rows if row["latest_seen_at"]]
    battery_risk_drivers = [row for row in rows if (row.get("battery_risk_score") or 0) >= 40]
    stuck_drivers = [row for row in rows if row.get("active_wait") in {"traffic_wait", "idle_wait", "restaurant_wait"}]
    inefficient_drivers = [
        row
        for row in rows
        if (row.get("regen_ratio_pct") is not None and row["regen_ratio_pct"] < 20)
        or (row.get("stop_wait_pct") is not None and row["stop_wait_pct"] > 45)
    ]
    charging_opportunities = [
        row
        for row in rows
        if row.get("latest_soc") is not None
        and row["latest_soc"] < 35
        and row.get("active_wait") in {"restaurant_wait", "idle_wait", "charging_wait"}
    ]

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "window_minutes": window_minutes,
        "summary": {
            "total_drivers": len(rows),
            "active_drivers": len(active_drivers),
            "battery_risk_drivers": len(battery_risk_drivers),
            "inefficient_drivers": len(inefficient_drivers),
            "stuck_or_waiting_drivers": len(stuck_drivers),
            "charging_opportunities": len(charging_opportunities),
        },
        "drivers": rows,
        "risk_lists": {
            "battery_risk": sorted(battery_risk_drivers, key=lambda row: row.get("battery_risk_score") or 0, reverse=True),
            "inefficient": inefficient_drivers,
            "stuck_or_waiting": stuck_drivers,
            "charging_opportunities": charging_opportunities,
        },
    }


def live_map_context(db: Session, user: User, driver_id: str | None = None) -> dict[str, Any]:
    drivers = _fleet_drivers_for_map(db, user, driver_id)
    driver_ids = [driver.id for driver in drivers]
    live_points_by_driver = load_live_points_for_drivers(driver_ids)
    live_points_by_driver = {
        driver.id: point for driver in drivers
        if (point := live_points_by_driver.get(driver.id)) and point.get("fleet_id") == driver.fleet_id
        and point.get("lat") is not None and point.get("lng") is not None
    }
    missing_driver_ids = [driver_id for driver_id in driver_ids if driver_id not in live_points_by_driver]
    latest_by_driver = _latest_rows_for_drivers(db, missing_driver_ids)
    vehicle_points = []
    for driver in drivers:
        live_point = live_points_by_driver.get(driver.id)
        if live_point:
            vehicle_points.append(
                {
                    "driver_id": driver.id,
                    "driver_code": live_point.get("driver_code") or driver.driver_code,
                    "vehicle_id": live_point.get("vehicle_id"),
                    "lat": live_point.get("lat"),
                    "lng": live_point.get("lng"),
                    "soc": live_point.get("soc"),
                    "speed": live_point.get("speed"),
                    "risk_level": _battery_risk_level_from_point(live_point),
                    "recorded_at": live_point.get("recorded_at"),
                    "source": "redis_live_state",
                }
            )
            continue
        latest = latest_by_driver.get(driver.id)
        if _valid_gps(latest):
            vehicle_points.append(
                {
                    "driver_id": driver.id,
                    "driver_code": driver.driver_code,
                    "vehicle_id": latest.vehicle_id,
                    "lat": latest.lat,
                    "lng": latest.lng,
                    "soc": latest.soc,
                    "speed": latest.speed,
                    "risk_level": _battery_risk_level(latest),
                    "recorded_at": latest.recorded_at.isoformat(),
                    "source": "postgres_latest",
                }
            )

    recent_rows: list[Any] = []
    if driver_ids:
        since = datetime.utcnow() - timedelta(hours=24)
        recent_rows = (
            # Periodic map zones need five values, not 1,000 full ORM telemetry objects per subscriber.
            db.query(Telemetry.lat,Telemetry.lng,Telemetry.soc,Telemetry.speed,Telemetry.recorded_at)
            .filter(
                Telemetry.driver_id.in_(driver_ids),
                Telemetry.recorded_at >= since,
                Telemetry.lat.isnot(None),
                Telemetry.lng.isnot(None),
                Telemetry.lat != 0,
                Telemetry.lng != 0,
            )
            .order_by(desc(Telemetry.recorded_at))
            .limit(1000)
            .all()
        )
    low_soc_rows = [row for row in recent_rows if row.soc < LOW_SOC_THRESHOLD]
    stop_rows = [row for row in recent_rows if row.speed <= 3.0]

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "vehicle_points": vehicle_points,
        "low_soc_zones": _cluster_map_zones(low_soc_rows),
        "frequent_stop_zones": _cluster_map_zones(stop_rows),
        "charger_points": _charger_points_for_map(vehicle_points),
    }


def weekly_live_metrics(db: Session, user: User, days: int = 7) -> dict[str, Any]:
    days = min(max(days, 1), 31)
    since = datetime.utcnow() - timedelta(days=days)
    driver_query = db.query(Driver)
    if user.role == "fleet_operator":
        driver_query = driver_query.filter(Driver.fleet_id == user.fleet_id)
    elif user.role == "driver":
        driver_query = driver_query.filter(Driver.id == user.driver_id)
    drivers = driver_query.order_by(Driver.driver_code).limit(100).all()
    driver_ids = [driver.id for driver in drivers]

    telemetry_count = (
        db.query(Telemetry)
        .filter(Telemetry.driver_id.in_(driver_ids), Telemetry.recorded_at >= since)
        .count()
        if driver_ids
        else 0
    )
    waits = (
        db.query(WaitEvent)
        .filter(WaitEvent.driver_id.in_(driver_ids), WaitEvent.started_at >= since)
        .all()
        if driver_ids
        else []
    )
    nudges = (
        db.query(NudgeEvent)
        .filter(NudgeEvent.driver_id.in_(driver_ids), NudgeEvent.created_at >= since)
        .all()
        if driver_ids
        else []
    )
    fleet = fleet_live_overview(db, user, window_minutes=days * 24 * 60)
    wait_counts: dict[str, int] = {}
    for wait in waits:
        wait_counts[wait.wait_type] = wait_counts.get(wait.wait_type, 0) + 1

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "period": {"days": days, "since": since.isoformat()},
        "fleet_summary": fleet["summary"],
        "telemetry_rows": telemetry_count,
        "wait_event_count": len(waits),
        "wait_type_counts": wait_counts,
        "nudge_count": len(nudges),
        "top_battery_risk": fleet["risk_lists"]["battery_risk"][:5],
        "charging_opportunities": fleet["risk_lists"]["charging_opportunities"][:5],
        "driver_count": len(drivers),
    }
