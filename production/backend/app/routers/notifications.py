from __future__ import annotations

from datetime import timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import NotificationDispatchWindow, NotificationPersonalizationLog, User
from app.schemas.api import ok
from app.services.auth import get_current_user
from app.services.rate_limit import check_rate_limit
from app.services.decision_latency import register_decision_delivery
from app.services.decision_worker import run_decision
from app.services.guarded_decisions import evidence, recheck_decision_subject, resolve_vehicle
from app.services.prediction_supervisor import utcnow

router = APIRouter(prefix="/notifications", tags=["notifications"])


class NotificationPersonalizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alert_type: Literal["low_soc", "charging_opportunity", "driving_coaching", "route_change"]
    severity: Literal["low", "medium", "high", "critical"]
    action: str = Field(min_length=1, max_length=240)
    vehicle_id: str = Field(min_length=1, max_length=64)
    driver_id: str = Field(min_length=1, max_length=64)
    raw_data: dict[str, Any] = Field(default_factory=dict)


def _tone(severity: str) -> str:
    return {"low": "calm", "medium": "helpful", "high": "urgent", "critical": "critical"}[severity]


def _claim_notification(db, payload, now):
    cooldown = timedelta(minutes=8)
    # Honor already dispatched notifications written before rolling claim rows existed.
    recent = db.scalar(select(NotificationPersonalizationLog.id).where(
        NotificationPersonalizationLog.driver_id == payload.driver_id,
        NotificationPersonalizationLog.vehicle_id == payload.vehicle_id,
        NotificationPersonalizationLog.alert_type == payload.alert_type,
        NotificationPersonalizationLog.created_at > now - cooldown,
        NotificationPersonalizationLog.send.is_(True),
    ).limit(1))
    if recent is not None:
        return False
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    claim = insert(NotificationDispatchWindow).values(
        driver_id=payload.driver_id, vehicle_id=payload.vehicle_id,
        alert_type=payload.alert_type, suppress_until=now + cooldown,
    )
    claimed = db.execute(claim.on_conflict_do_update(
        index_elements=["driver_id", "vehicle_id", "alert_type"],
        set_={"suppress_until": claim.excluded.suppress_until},
        where=NotificationDispatchWindow.suppress_until <= now,
    ).returning(NotificationDispatchWindow.driver_id)).scalar()
    return claimed is not None


@router.post("/personalize")
async def personalize_notification(
    payload: NotificationPersonalizeRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    await check_rate_limit(
        request=request,
        namespace="notification-personalize",
        limit=settings.notification_personalization_rate_limit_per_hour,
        window_seconds=3600,
        subject=f"driver:{payload.driver_id}",
    )
    def compute():
        vehicle = resolve_vehicle(db, current_user, vehicle_id=payload.vehicle_id, driver_id=payload.driver_id)
        state = evidence(db, vehicle)
        send = False
        message = "Current driving guidance is unavailable. Check the vehicle display."
        if state["can_authorize"]:
            if payload.alert_type == "low_soc" and state["estimated_soc_pct"] <= 25:
                message = "A low battery reading was reported. Check the vehicle display and fleet guidance."
                send = True
            elif payload.alert_type == "driving_coaching":
                message, send = "Review your driving feedback when parked.", True
            else:
                message = "A verified route or charging decision is required before sending this guidance."
        now = utcnow()
        duplicate = send and not _claim_notification(db, payload, now)
        if duplicate:
            message, send = "Recent notification suppressed.", False
        tone = _tone(payload.severity)
        log = NotificationPersonalizationLog(
            user_id=current_user.id, driver_id=payload.driver_id, vehicle_id=payload.vehicle_id,
            alert_type=payload.alert_type, severity=payload.severity, action=message,
            message=message, tone=tone, send=False, fallback_used=True, created_at=now,
            raw_data_summary={
                "supervision": state,
                "send_status": "pending_delivery" if send else "duplicate" if duplicate else "withheld",
            },
        )
        db.add(log)
        if send:
            db.flush()
            log_id = log.id

            def finalize(audit, issued_at, expires_at):
                delivered = audit.get(NotificationPersonalizationLog, log_id)
                if delivered is None or delivered.send:
                    return
                delivered.send = True
                delivered.raw_data_summary = {
                    "supervision": state, "send_status": "issued",
                    "issued_at": issued_at.isoformat() + "Z",
                    "approval_expires_at": expires_at.isoformat() + "Z",
                }

            register_decision_delivery(
                request, db, finalize,
                verify=lambda audit: recheck_decision_subject(audit, state, payload.driver_id),
            )
        db.commit()
        return ok({"message": message, "tone": tone, "send": send, "fallback_used": True, "supervision": state})
    return await run_decision(compute)
