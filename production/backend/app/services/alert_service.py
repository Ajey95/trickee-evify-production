from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models import Alert, DevicePushToken, NudgeEvent, Telemetry, User, Vehicle
from app.services.firebase_service import send_fcm_notification

CHARGERS = [
    {"name": "Surat Smart Charge Hub", "lat": 21.1702, "lng": 72.8311, "type": "Fast (7.4kW)"},
    {"name": "Althan CPO Station", "lat": 21.1895, "lng": 72.8604, "type": "Fast (7.4kW)"},
    {"name": "Varachha Evify Depot", "lat": 21.2104, "lng": 72.8789, "type": "Slow (3.3kW)"},
    {"name": "Adajan Mall Charging", "lat": 21.1543, "lng": 72.8001, "type": "Fast (7.4kW)"},
]


def nearest_charger(lat: float | None, lng: float | None) -> tuple[str | None, int | None]:
    if lat is None or lng is None:
        return None, None
    best = min(CHARGERS, key=lambda c: (float(c["lat"]) - lat) ** 2 + (float(c["lng"]) - lng) ** 2)
    # Rough Surat-scale conversion, good enough for synthetic alert ranking.
    distance_m = int((((float(best["lat"]) - lat) ** 2 + (float(best["lng"]) - lng) ** 2) ** 0.5) * 111_000)
    return str(best["name"]), distance_m


def maybe_create_charging_alert(db: Session, row: Telemetry) -> Alert | None:
    # No current provider proves connector compatibility and availability.
    # Legacy parked/low-SOC arithmetic cannot authorize a charging instruction.
    return None


def maybe_create_driver_risk_alert(db: Session, row: Telemetry) -> Alert | None:
    risk_reasons: list[str] = []
    if row.soc < 15:
        risk_reasons.append(f"critical SOC {row.soc:.0f}%")
    elif row.soc < 20:
        risk_reasons.append(f"low SOC {row.soc:.0f}%")
    if row.current >= 18:
        risk_reasons.append(f"high current draw {row.current:.1f}A")
    if row.temp_max >= 58:
        risk_reasons.append(f"high battery temperature {row.temp_max:.0f}C")

    if not risk_reasons:
        return None

    existing = (
        db.query(Alert)
        .filter(Alert.vehicle_id == row.vehicle_id, Alert.alert_type == "driver_risk", Alert.is_resolved.is_(False))
        .order_by(desc(Alert.created_at))
        .first()
    )
    if existing:
        return existing

    message = f"Driver risk detected: {', '.join(risk_reasons)}. Fleet operator should review route/charging plan."
    alert = Alert(
        vehicle_id=row.vehicle_id,
        driver_id=row.driver_id,
        alert_type="driver_risk",
        message=message,
        soc_at_alert=row.soc,
    )
    db.add(alert)
    db.flush()
    db.add(
        NudgeEvent(
            driver_id=row.driver_id,
            vehicle_id=row.vehicle_id,
            alert_id=alert.id,
            nudge_type="driver_risk",
            channel="dashboard",
            message=message,
            payload={
                "soc": row.soc,
                "current": row.current,
                "temp_max": row.temp_max,
                "lat": row.lat,
                "lng": row.lng,
                "risk_reasons": risk_reasons,
            },
            status="created",
        )
    )
    _send_alert_push(db, alert, message)
    return alert


def _alert_personalization_type(alert: Alert) -> str:
    if alert.alert_type == "charging_opportunity":
        return "charging_opportunity"
    if alert.soc_at_alert is not None and alert.soc_at_alert < 25:
        return "low_soc"
    if alert.alert_type == "driver_risk":
        return "driving_coaching"
    return "route_change"


def _alert_severity(alert: Alert) -> str:
    if alert.soc_at_alert is not None and alert.soc_at_alert < 12:
        return "critical"
    if alert.soc_at_alert is not None and alert.soc_at_alert < 20:
        return "high"
    if alert.alert_type == "driver_risk":
        return "high"
    return "medium"


def _personalized_alert_message(db: Session, alert: Alert, fallback_message: str, user: User) -> tuple[str, str, bool]:
    # Preserve server-authored vehicle warnings; generative copy is outside
    # the safety path and cannot change the action or measured facts.
    tone = {"low": "calm", "medium": "helpful", "high": "urgent", "critical": "critical"}[_alert_severity(alert)]
    return fallback_message, tone, True


def _send_alert_push(db: Session, alert: Alert, message: str) -> None:
    vehicle = db.get(Vehicle, alert.vehicle_id)
    users_query = db.query(User).filter(User.is_active.is_(True))
    if alert.driver_id and vehicle:
        users_query = users_query.filter(
            (User.driver_id == alert.driver_id) | ((User.role == "fleet_operator") & (User.fleet_id == vehicle.fleet_id))
        )
    elif alert.driver_id:
        users_query = users_query.filter(User.driver_id == alert.driver_id)
    elif vehicle:
        users_query = users_query.filter(User.role == "fleet_operator", User.fleet_id == vehicle.fleet_id)

    users = users_query.all()
    user_ids = [user.id for user in users]
    if not user_ids:
        return

    tokens = [
        row.token
        for row in db.query(DevicePushToken)
        .filter(DevicePushToken.user_id.in_(user_ids), DevicePushToken.is_active.is_(True))
        .all()
    ]
    if not tokens:
        return

    push_message = message
    tone = "helpful"
    fallback_used = True
    try:
        push_message, tone, fallback_used = _personalized_alert_message(db, alert, message, users[0])
    except Exception:
        push_message = message

    result = send_fcm_notification(
        tokens=tokens,
        title="Trickee charging alert",
        body=push_message,
        data={"alert_id": alert.id, "alert_type": alert.alert_type, "vehicle_id": alert.vehicle_id},
    )
    db.add(
        NudgeEvent(
            driver_id=alert.driver_id,
            vehicle_id=alert.vehicle_id,
            alert_id=alert.id,
            nudge_type=alert.alert_type,
            channel="fcm",
            message=push_message,
            payload={**result, "tone": tone, "fallback_used": fallback_used},
            status="sent" if result.get("sent", 0) > 0 else "failed",
        )
    )
