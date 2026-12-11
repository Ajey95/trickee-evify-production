from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Driver, DriverCoachingEvent, DriverProfileSnapshot, FleetSummaryLog, Telemetry, Trip, User, Vehicle
from app.services.ai import AIToolRegistry, ToolResult, llm_client
from app.services.ai.llm_client import LLMResult
from app.services.ai.safety import sanitize_text
from app.services.live_intelligence import fleet_live_overview
from app.services.guarded_decisions import guarded_charging_decision
from app.services.prediction_supervisor import supervise_vehicle, timestamp, utcnow


def tool_data(results: list[ToolResult], name: str) -> dict[str, Any]:
    for result in results:
        if result.name == name and result.success:
            return result.data
    return {}


def latest_vehicle_telemetry(db: Session, vehicle_id: str) -> Telemetry | None:
    return (
        db.query(Telemetry)
        .filter(Telemetry.vehicle_id == vehicle_id)
        .order_by(desc(Telemetry.recorded_at))
        .first()
    )


def deterministic_driver_profile(db: Session, driver: Driver, user: User | None = None) -> dict[str, Any]:
    rows = (
        db.query(Telemetry)
        .filter(Telemetry.driver_id == driver.id)
        .order_by(desc(Telemetry.recorded_at))
        .limit(500)
        .all()
    )
    sample_count = len(rows)
    if rows:
        avg_current = sum(abs(float(row.current or 0.0)) for row in rows) / sample_count
        avg_speed = sum(float(row.speed or 0.0) for row in rows) / sample_count
        regen_ratio = sum(1 for row in rows if row.regen_status) / sample_count
        throttle_ratio = sum(1 for row in rows if row.throttle_status) / sample_count
        charge_rows = [row.soc for row in rows if row.charge_plug]
        typical_charge = round(sum(charge_rows) / len(charge_rows), 1) if charge_rows else 28.0
    else:
        avg_current = abs(float(driver.avg_current_30m or 0.0))
        avg_speed = float(driver.avg_speed_30m or 0.0)
        regen_ratio = float(driver.avg_regen_ratio or 0.0)
        throttle_ratio = float(driver.avg_throttle_variance or 0.0)
        typical_charge = 28.0

    if sample_count < 50:
        style = "data_poor"
    elif avg_current >= 12 or throttle_ratio >= 0.45:
        style = "aggressive"
    elif regen_ratio >= 0.28 and avg_current < 8:
        style = "range_saver"
    else:
        style = "moderate"

    confidence = min(0.92, 0.25 + sample_count / 450)
    profile = {
        "driver_id": driver.id,
        "style": style,
        "aggression_factor": round(max(0.75, min(1.45, 1 + (avg_current - 6) / 40 + throttle_ratio / 5)), 3),
        "avg_speed_kmh": round(avg_speed, 1),
        "regen_usage": "high" if regen_ratio >= 0.3 else "medium" if regen_ratio >= 0.15 else "low",
        "preferred_routes": [],
        "typical_soc_at_charge": typical_charge,
        "prefers_fast_chargers": typical_charge <= 32 or style in {"aggressive", "late_charger"},
        "usual_departure_time": "08:20",
        "battery_anxiety_threshold": 35 if typical_charge > 35 else 25,
        "coaching_response": "medium",
        "confidence": round(confidence, 2),
        "sample_count": sample_count,
    }
    db.add(
        DriverProfileSnapshot(
            driver_id=driver.id,
            profile=profile,
            confidence=profile["confidence"],
            created_by_user_id=user.id if user else None,
        )
    )
    return profile


def battery_insight(db: Session, user: User, driver: Driver, vehicle: Vehicle, current_soc: float, trip_context: dict[str, Any], environment_context: dict[str, Any]) -> dict[str, Any]:
    state = supervise_vehicle(db, vehicle)
    available = state["mode"] in {"verified", "estimated"}
    return {"range_translation": f"Planning range estimate: {state['range_lower_km']:.0f} km after reserve." if available else "Current range is unavailable.",
            "drain_comparison": "Needs verified comparison data.", "risk_flag": "unknown" if state["mode"] != "fault" else "critical",
            "cause_explanation": "Check the vehicle display when battery confidence is unavailable.",
            "confidence": 0.5 if state["can_authorize"] else 0.0, "fallback_used": state["mode"] != "verified", "supervision": state}


def recommend_charger(db: Session, user: User, driver: Driver, vehicle: Vehicle, lat: float, lng: float, soc: float, destination_km: float, available_time_min: float) -> dict[str, Any]:
    # SOC and distance supplied by the caller do not establish current battery evidence.
    return guarded_charging_decision(db, vehicle, origin={"lat": lat, "lng": lng})


def fleet_summary(db: Session, user: User, fleet_id: str | None, summary_type: str) -> dict[str, Any]:
    facts = fleet_live_overview(db, user)
    rows = facts.get("drivers") or []
    risks: list[dict[str, Any]] = []
    actions: list[dict[str, Any]] = []
    flagged: list[str] = []
    for row in rows:
        vehicle_code = row.get("vehicle_code") or row.get("driver_code")
        if row.get("risk_level") in {"high", "critical"} or float(row.get("soc") or 100) < 25:
            flagged.append(str(vehicle_code))
            risks.append({"vehicle": vehicle_code, "risk": row.get("risk_level") or "low_soc", "soc": row.get("soc")})
            actions.append({"vehicle": vehicle_code, "action": "Review route and charging plan."})
    fallback = f"{facts.get('summary', {}).get('active_drivers', 0)} drivers are active. {len(risks)} vehicles need attention."
    llm = llm_client.compose(
        feature="fleet_summary",
        system="You summarize fleet operations using only backend-computed fleet facts.",
        facts={"summary_type": summary_type, "facts": facts, "risks": risks, "actions": actions},
        fallback=fallback,
        max_sentences=3,
    )
    llm_client.record(db, user=user, feature="fleet_summary", result=llm, fleet_id=fleet_id or user.fleet_id, tool_calls=["fleet_live_overview"])
    record = FleetSummaryLog(
        fleet_id=fleet_id or user.fleet_id,
        user_id=user.id,
        summary_type=summary_type,
        summary=llm.text,
        risks=risks,
        suggested_actions=actions,
        vehicles_flagged=flagged,
        fallback_used=llm.fallback_used,
    )
    db.add(record)
    return {"summary": llm.text, "risks": risks, "suggested_actions": actions, "vehicles_flagged": flagged, "generated_at": datetime.utcnow().isoformat()}


def driver_coaching(db: Session, user: User, driver: Driver, vehicle: Vehicle | None, trip: Trip | None, mode: str) -> dict[str, Any]:
    since = datetime.utcnow() - timedelta(hours=10 if mode == "shift" else 3)
    query = db.query(Telemetry).filter(Telemetry.driver_id == driver.id, Telemetry.recorded_at >= since)
    if vehicle:
        query = query.filter(Telemetry.vehicle_id == vehicle.id)
    rows = query.order_by(Telemetry.recorded_at.asc()).limit(1000).all()
    baseline = AIToolRegistry(db, user, feature="driver_coaching").call("get_driver_baseline", {"driver_id": driver.id}).data
    if rows:
        drain = max(row.soc for row in rows) - min(row.soc for row in rows)
        regen_ratio = sum(1 for row in rows if row.regen_status) / len(rows) * 100
        throttle_events = sum(1 for row in rows if row.throttle_status)
        idle_pct = sum(1 for row in rows if row.speed < 3) / len(rows) * 100
    else:
        drain = 0.0
        regen_ratio = 0.0
        throttle_events = 0
        idle_pct = 0.0
    tip = "Smooth acceleration during the first few kilometres can preserve battery margin."
    positive = "Regen usage was steady." if regen_ratio >= 20 else "You kept the vehicle moving without many idle periods." if idle_pct < 25 else "Trip data was captured for review."
    tone = "encouraging" if regen_ratio >= 20 else "neutral" if throttle_events < 10 else "corrective"
    metrics = {
        "sample_count": len(rows),
        "battery_drain_pct": round(drain, 1),
        "regen_ratio_pct": round(regen_ratio, 1),
        "throttle_events": throttle_events,
        "idle_pct": round(idle_pct, 1),
        "baseline": baseline,
    }
    fallback = f"Your {mode} summary: battery drain was {drain:.1f}%. {positive} Tip: {tip}"
    llm = llm_client.compose(
        feature="driver_coaching",
        system="You write encouraging EV driver coaching using only the provided metrics. Do not shame the driver.",
        facts={"metrics": metrics, "positive": positive, "tip": tip, "mode": mode},
        fallback=fallback,
        max_sentences=4,
    )
    confidence = min(0.9, 0.3 + len(rows) / 300)
    db.add(
        DriverCoachingEvent(
            driver_id=driver.id,
            vehicle_id=vehicle.id if vehicle else None,
            trip_id=trip.id if trip else None,
            mode=mode,
            message=llm.text,
            metrics=metrics,
            tips=[tip],
            tone=tone,
            confidence=confidence,
        )
    )
    llm_client.record(db, user=user, feature="driver_coaching", result=llm, driver_id=driver.id, vehicle_id=vehicle.id if vehicle else None, tool_calls=["get_driver_baseline"])
    return {"message": llm.text, "metrics": metrics, "tips": [tip], "tone": tone, "confidence": round(confidence, 2)}


def assistant_intent(message: str) -> tuple[str, float, bool]:
    text = sanitize_text(message, max_chars=1200).lower()
    if any(word in text for word in ("fire", "smoke", "brake fail", "burning", "accident")):
        return "SAFETY_CRITICAL", 0.95, True
    if any(phrase in text for phrase in ("my driving", "driving today", "driver score", "driving score", "my performance", "my efficiency", "driving style")):
        return "DRIVER_PERFORMANCE", 0.86, False
    if any(phrase in text for phrase in ("current speed", "speed am i", "how fast", "temperature", "voltage", "battery health", "battery healthy", "vehicle health")):
        return "LIVE_VEHICLE_STATUS", 0.86, False
    if any(phrase in text for phrase in ("can i reach", "will i reach", "reach my destination")):
        return "CAN_REACH_DESTINATION", 0.85, False
    if any(phrase in text for phrase in ("why", "drain", "dropping", "range dropping")):
        return "WHY_BATTERY_DRAINING", 0.8, False
    if any(phrase in text for phrase in ("best route", "saves battery", "which route")):
        return "BEST_ROUTE_FOR_BATTERY", 0.8, False
    if any(phrase in text for phrase in ("charge", "charger", "charging station")):
        return "CHARGER_RECOMMENDATION", 0.8, False
    if any(phrase in text for phrase in ("battery", "soc", "status", "range")):
        return "CURRENT_BATTERY_STATUS", 0.72, False
    return "UNKNOWN", 0.35, False


def assistant_specialist_agent(intent: str) -> str:
    if intent == "BEST_ROUTE_FOR_BATTERY":
        return "route_optimization_agent"
    if intent == "CHARGER_RECOMMENDATION":
        return "charging_decision_agent"
    if intent in {"CURRENT_BATTERY_STATUS", "CAN_REACH_DESTINATION", "WHY_BATTERY_DRAINING"}:
        return "battery_guard_agent"
    if intent == "LIVE_VEHICLE_STATUS":
        return "vehicle_telemetry_agent"
    return "driver_coaching_agent"


def grounded_evidence(calls: list[ToolResult]) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    for call in calls:
        if not call.success:
            continue
        keys = list(call.data.keys())[:6] if isinstance(call.data, dict) else []
        evidence.append(
            {
                "tool": call.name,
                "grounded": True,
                "fallback_used": call.fallback_used,
                "data_keys": keys,
            }
        )
    return evidence


def _number(value: Any, default: float | None = None) -> float | None:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _fmt(value: Any, digits: int = 0, suffix: str = "") -> str | None:
    number = _number(value)
    if number is None:
        return None
    return f"{number:.{digits}f}{suffix}"


def _iso_timestamp(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat().replace("+00:00", "Z")
    return str(value)


def _assistant_data_freshness(
    successful: list[ToolResult],
    live_context: dict[str, Any] | None,
) -> dict[str, str | None]:
    vehicle_state = tool_data(successful, "get_vehicle_state")
    if not vehicle_state:
        vehicle_state = tool_data(successful, "risk_analyzer").get("vehicle_state") or {}
    latest = vehicle_state.get("latest") or {}
    return {
        "live_context_recorded_at": _iso_timestamp((live_context or {}).get("recorded_at")),
        "telemetry_recorded_at": _iso_timestamp(latest.get("recorded_at")),
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }


def _assistant_driving_summary(driver: Driver, successful: list[ToolResult]) -> str:
    baseline = tool_data(successful, "get_driver_baseline")
    style = tool_data(successful, "get_driver_profile").get("style") or driver.style_label or "not classified"
    samples = int(_number(baseline.get("sample_count"), 0) or 0)
    trips = int(_number(tool_data(successful, "get_trip_history").get("sample_count"), 0) or 0)
    avg_speed = _fmt(baseline.get("avg_speed_kmh"), 1, " km/h")
    return (
        f"Your current driving profile is {style}. "
        f"I have {samples} telemetry samples and {trips} recent trips"
        f"{f', with average speed {avg_speed}' if avg_speed else ''}."
    )


def _fresh_assistant_observation(observed_at: Any) -> bool:
    if observed_at is None:
        return False
    settings = get_settings()
    try:
        age = (utcnow() - timestamp(observed_at)).total_seconds()
    except (AttributeError, TypeError, ValueError):
        return False
    return -settings.supervisor_clock_skew_seconds <= age <= settings.supervisor_max_age_seconds


def _assistant_vehicle_observation(successful: list[ToolResult], live_context: dict[str, Any] | None) -> str:
    latest = tool_data(successful, "get_vehicle_state").get("latest") or {}
    mobile = live_context or {}
    if _fresh_assistant_observation(latest.get("recorded_at")):
        source = "Recent vehicle telemetry"
        speed = _fmt(latest.get("speed"), 0, " km/h")
        temp = _fmt(latest.get("temp_max"), 0, " C")
        health = _fmt(latest.get("soh"), 0, "%")
    elif _fresh_assistant_observation(mobile.get("recorded_at")):
        source = "The app reports"
        speed = _fmt(mobile.get("speed_kmh"), 0, " km/h")
        temp = _fmt(mobile.get("temp_c"), 0, " C")
        health = _fmt(mobile.get("soh"), 0, "%")
    else:
        return "Current vehicle measurements are unavailable. Check the vehicle display."
    values = [part for part in (speed, f"battery temperature {temp}" if temp else None,
                                f"battery health {health}" if health else None) if part]
    return f"{source}: {', '.join(values)}." if values else "Current vehicle measurements are unavailable."


def assistant_answer(
    db: Session,
    user: User,
    driver: Driver,
    vehicle: Vehicle,
    channel: str,
    message: str,
    location: dict[str, float] | None,
    *,
    live_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    intent, confidence, escalated = assistant_intent(message)
    specialist_agent = assistant_specialist_agent(intent)
    if escalated:
        return {
            "intent": intent,
            "answer": "This may be a safety issue. Stop in a safe place and contact fleet support immediately.",
            "tools_called": [],
            "orchestrator_agent": "driver_copilot_orchestrator",
            "specialist_agent": specialist_agent,
            "grounded_evidence": [],
            "confidence": confidence,
            "escalated": True,
            "fallback_used": False,
            "model_name": None,
            "data_freshness": _assistant_data_freshness([], live_context),
        }
    state = supervise_vehicle(db, vehicle)
    calls: list[ToolResult] = []
    answer = "Current battery or route confidence is unavailable. Check the vehicle display."
    if state["mode"] == "fault":
        answer = "A battery fault requires inspection. Stop in a safe place and contact fleet support."
    elif intent == "CURRENT_BATTERY_STATUS" and state["mode"] in {"verified", "estimated"}:
        answer = f"Planning range estimate: {state['range_lower_km']:.0f} km after reserve."
    elif intent in {"LIVE_VEHICLE_STATUS", "DRIVER_PERFORMANCE"}:
        # These intents report observations and historical metrics and cannot authorize a route.
        registry = AIToolRegistry(db, user, feature="assistant")
        if intent == "DRIVER_PERFORMANCE":
            for tool in ("get_driver_profile", "get_driver_baseline", "get_trip_history"):
                params = {"driver_id": driver.id}
                if tool == "get_trip_history":
                    params["days"] = 1
                calls.append(registry.call(tool, params))
        calls.append(registry.call("get_vehicle_state", {"vehicle_id": vehicle.id}))
        facts = [call for call in calls if call.success]
        answer = (
            _assistant_driving_summary(driver, facts) if intent == "DRIVER_PERFORMANCE"
            else _assistant_vehicle_observation(facts, live_context)
        )

    successful = [call for call in calls if call.success]
    tools_called = ["prediction_supervisor", *(call.name for call in calls)]
    llm_client.record(
        db, user=user, feature="assistant", result=LLMResult(text=answer, fallback_used=True),
        driver_id=driver.id, vehicle_id=vehicle.id, tool_calls=tools_called,
    )
    return {
        "intent": intent,
        "answer": answer,
        "tools_called": tools_called,
        "orchestrator_agent": "driver_copilot_orchestrator",
        "specialist_agent": specialist_agent,
        "grounded_evidence": grounded_evidence(successful),
        "grounded": bool(successful or state["mode"] in {"verified", "estimated", "fault"}),
        "confidence": 0.5 if state["can_authorize"] else 0,
        "escalated": False,
        "fallback_used": True,
        "model_name": None,
        "data_freshness": _assistant_data_freshness(successful, live_context),
        "supervision": state,
    }
