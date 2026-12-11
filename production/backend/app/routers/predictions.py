from starlette.concurrency import run_in_threadpool
from app.services.prediction_supervisor import supervise_vehicle
from app.services.decision_latency import decision_latency
from app.services.decision_worker import run_decision

from typing import Literal
from pydantic import BaseModel, Field
from app.models import SecurityEvent, Telemetry, Vehicle
from app.services.prediction_supervisor import bms_observation_time, utcnow, validate_window

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import desc, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Prediction, User
from app.schemas.api import ok
from app.services.access import assert_vehicle_access
from app.services.ai_engine import ai_engine
from app.services.auth import get_current_user, require_roles
from app.services.rate_limit import check_rate_limit
from app.services.serializers import prediction_dict

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.post("/infer/{vehicle_id}")
async def infer_vehicle(
    vehicle_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("trickee_admin", "fleet_operator")),
):
    await check_rate_limit(
        request=request,
        namespace="prediction-infer",
        limit=get_settings().ai_rate_limit_per_minute,
        subject=f"user:{current_user.id}",
    )
    def infer():
        # SQL before and after the model also blocks. Keep the complete Session
        # operation off the ASGI loop so ingestion and live pushes can progress.
        vehicle = assert_vehicle_access(db, current_user, vehicle_id)
        prediction = None
        inference_status = "complete"
        try:
            result = ai_engine.infer_vehicle(db, vehicle)
            prediction = prediction_dict(result.prediction)
        except ValueError:
            inference_status = "input_or_output_ineligible"
        except RuntimeError:
            inference_status = "model_unavailable"
        supervision = supervise_vehicle(db, vehicle)
        if not supervision["can_authorize"]:
            prediction = None
        return ok({"prediction": prediction, "supervision": supervision, "inference_status": inference_status})
    return await run_in_threadpool(infer)


@router.get("/supervisor/metrics")
def supervisor_metrics(current_user: User = Depends(require_roles("trickee_admin", "fleet_operator"))):
    return ok(decision_latency.snapshot())


@router.get("/{vehicle_id}/status")
async def prediction_status(vehicle_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await run_decision(lambda: ok(supervise_vehicle(db, assert_vehicle_access(db, current_user, vehicle_id))))



@router.get("/{vehicle_id}/history")
def prediction_history(
    vehicle_id: str,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = assert_vehicle_access(db, current_user, vehicle_id)
    rows = (
        db.query(Prediction)
        .filter(Prediction.vehicle_id == vehicle.id)
        .order_by(desc(Prediction.predicted_at))
        .limit(min(limit, 200))
        .all()
    )
    return ok([prediction_dict(row) for row in rows])


class SafetyHoldReviewRequest(BaseModel):
    inspection_confirmed: Literal[True]
    review_note: str = Field(min_length=15, max_length=500)


@router.post("/{vehicle_id}/safety-hold/clear")
def clear_safety_hold(vehicle_id: str, payload: SafetyHoldReviewRequest,
                      db: Session = Depends(get_db),
                      current_user: User = Depends(require_roles("trickee_admin"))):
    # Check role here too: internal callers must not bypass the dependency.
    if current_user.role != "trickee_admin":
        raise HTTPException(403, "Safety review requires an administrator")
    vehicle = assert_vehicle_access(db, current_user, vehicle_id)
    observed = db.execute(select(Vehicle.safety_hold_reason, Vehicle.safety_hold_at, Vehicle.safety_reviewed_at, Vehicle.safety_revision)
                          .where(Vehicle.id == vehicle.id)).one()
    if not observed.safety_hold_reason:
        raise HTTPException(409, "No active safety hold")
    rows = list(reversed(db.query(Telemetry).filter(Telemetry.vehicle_id == vehicle.id)
                         .order_by(Telemetry.recorded_at.desc()).limit(20).all()))
    reasons = validate_window(rows)
    if reasons:
        raise HTTPException(409, "A complete fresh healthy window is required before clearance")
    if observed.safety_hold_at is None or bms_observation_time(rows[0]) <= observed.safety_hold_at:
        raise HTTPException(409, "All healthy BMS observations must postdate the latest safety hold")
    if len(payload.review_note.strip()) < 15:
        raise HTTPException(422, "A meaningful review note is required")
    previous = observed.safety_hold_reason
    changed = db.execute(update(Vehicle).where(
        Vehicle.id == vehicle.id, Vehicle.safety_revision == observed.safety_revision,
        Vehicle.safety_hold_reason == observed.safety_hold_reason,
        Vehicle.safety_hold_at == observed.safety_hold_at,
        Vehicle.safety_reviewed_at == observed.safety_reviewed_at).values(
            safety_hold_reason=None, safety_reviewed_at=utcnow(), safety_revision=Vehicle.safety_revision+1),
            execution_options={"synchronize_session": False})
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Safety state changed during review; new inspection required")
    db.add(SecurityEvent(user_id=current_user.id, event_type="vehicle_safety_hold_cleared",
                         event_metadata={"vehicle_id": vehicle.id, "previous_reason": previous,
                                         "inspection_confirmed": True, "review_note": payload.review_note}))
    db.commit()
    from app.services.operational_invalidation import publish_after_commit
    publish_after_commit(db,codes=[vehicle.vehicle_code])
    return ok({"vehicle_id": vehicle.id, "safety_hold_active": False, "prediction_status": "fresh_prediction_required"})
