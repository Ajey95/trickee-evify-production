"""Explicit off-path preparation and GPS-specific moving evidence capture."""

from datetime import datetime
from fastapi import APIRouter, Depends, Response, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.services.auth import get_current_user
from app.services import road_authority as road
from app.schemas.api import ok
from sqlalchemy.exc import SQLAlchemyError
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute


class RoadPrivacyRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handle(request):
            try:
                return await original(request)
            except RequestValidationError:
                raise HTTPException(
                    422, "road_request_invalid", headers={"Cache-Control": "no-store"}
                ) from None
            except HTTPException as error:
                error.headers = {**(error.headers or {}), "Cache-Control": "no-store"}
                raise

        return handle


def invoke(db, operation, *args, **kwargs):
    try:
        return operation(db, *args, **kwargs)
    except (SQLAlchemyError, ValueError, KeyError):
        db.rollback()
        raise HTTPException(503, "road_state_unavailable") from None


router = APIRouter(
    prefix="/routes", tags=["road-evidence"], route_class=RoadPrivacyRoute
)


class Location(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    lat: float = Field(ge=-90, le=90, strict=True)
    lng: float = Field(ge=-180, le=180, strict=True)


class JourneyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vehicle_id: str = Field(min_length=1, max_length=36)
    driver_id: str = Field(min_length=1, max_length=36)
    waypoints: list[Location] = Field(min_length=1, max_length=2)
    preview: bool = False
    trip_id: str | None = Field(default=None, max_length=36)


class PositionRequest(Location):
    vehicle_id: str = Field(min_length=1, max_length=36)
    driver_id: str = Field(min_length=1, max_length=36)
    fix_identity: str = Field(min_length=1, max_length=128)
    fix_sequence: int = Field(ge=0, lt=2**63, strict=True)
    captured_at: datetime
    accuracy_m: float | None = Field(default=None, strict=True)


@router.post("/position")
def position(
    payload: PositionRequest,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return ok(
        invoke(
            db,
            road.accept_fix,
            user,
            payload.vehicle_id,
            payload.driver_id,
            road.Fix(
                payload.fix_identity,
                payload.fix_sequence,
                payload.captured_at,
                road.Point(payload.lng, payload.lat),
                payload.accuracy_m,
            ),
        )
    )


@router.post("/journeys", status_code=202)
def prepare(
    payload: JourneyRequest,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    j = invoke(
        db,
        road.request_journey,
        user,
        payload.vehicle_id,
        payload.driver_id,
        [p.model_dump() for p in payload.waypoints],
        preview=payload.preview,
        trip_id=payload.trip_id,
    )
    return ok(invoke(db, road.journey_status, user, j.id))


@router.get("/journeys/{generation}")
def status(
    generation: str,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return ok(invoke(db, road.journey_status, user, generation))


@router.delete("/journeys/{generation}")
def cancel(
    generation: str,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return ok(invoke(db, road.cancel, user, generation))
