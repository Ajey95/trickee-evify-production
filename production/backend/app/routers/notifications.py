from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import NotificationPersonalizationLog, User
from app.schemas.api import ok
from app.services.access import assert_driver_access, assert_vehicle_access
from app.services.ai import AIToolRegistry, llm_client
from app.services.ai.safety import sanitize_payload, sanitize_text
from app.services.auth import get_current_user
from app.services.rate_limit import check_rate_limit
from app.services.decision_worker import run_decision
from app.services.guarded_decisions import resolve_vehicle, evidence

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


def _fallback(payload: NotificationPersonalizeRequest, facts: dict[str, Any]) -> str:
    vehicle = facts.get("vehicle_state", {}).get("latest", {})
    charger = (facts.get("nearest_charger", {}).get("chargers") or [{}])[0]
    if payload.alert_type == "charging_opportunity" and charger.get("name"):
        return f"{payload.action}. Nearest charger: {charger['name']}. Availability is not confirmed."
    if payload.alert_type == "low_soc" and vehicle.get("soc") is not None:
        return f"{payload.action}. Current SOC is {float(vehicle['soc']):.0f}%."
    return sanitize_text(payload.action, max_chars=220)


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
        # Caller-authored text is never authority for a vehicle instruction.
        log = NotificationPersonalizationLog(user_id=current_user.id, driver_id=payload.driver_id,
            vehicle_id=payload.vehicle_id, alert_type=payload.alert_type, severity=payload.severity,
            action=message, message=message, tone=_tone(payload.severity), send=send, fallback_used=True,
            raw_data_summary={"supervision": state})
        db.add(log); db.commit()
        return ok({"message": message, "tone": log.tone, "send": send, "fallback_used": True, "supervision": state})
    return await run_decision(compute)
