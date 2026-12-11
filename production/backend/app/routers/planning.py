from datetime import date, datetime
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.routers.finance import finance_gate
from app.routers.finance_economics import mobile_gate
from app.schemas.api import ApiResponse, ok
from app.schemas.planning import (
    Currency,
    GoalCommand,
    GoalView,
    WorkdayCommand,
    WorkdayView,
    SharingCommand,
    SharingView,
    Forecast,
    SharedForecast,
)
from app.services.auth import get_current_user
from app.services.financial_planner import forecast, instant, shared_view, supervision
from app.services.planning_access import authorize, planner_session
from app.services.planning_commands import goal_key, scope_rows, lookup_goal, save, view
from app.models import PlanningRevision as R

driver = APIRouter(
    prefix="/mobile/finance/planning",
    tags=["private driver planning"],
    dependencies=[Depends(mobile_gate)],
)
partner = APIRouter(
    prefix="/finance/planning",
    tags=["shared driver planning"],
    dependencies=[Depends(finance_gate)],
)
DB = Annotated[Session, Depends(get_db)]
Actor = Annotated[User, Depends(get_current_user)]


def period(month: date):
    if month.day != 1:
        raise HTTPException(422, "Use the first local date of the requested month")
    return month


def write(app_db, user, command, kind, intent="write"):
    with planner_session(app_db, write=True) as db:
        scope = authorize(db, user.id, asset=command.asset_id, intent=intent)
        return ok(save(db, scope, command, kind))


@driver.put("/goal", response_model=ApiResponse[GoalView])
def put_goal(command: GoalCommand, db: DB, user: Actor):
    return write(db, user, command, "goal")


@driver.put("/workday", response_model=ApiResponse[WorkdayView])
def put_workday(command: WorkdayCommand, db: DB, user: Actor):
    return write(db, user, command, "workday")


@driver.put("/sharing", response_model=ApiResponse[SharingView])
def put_sharing(command: SharingCommand, db: DB, user: Actor):
    return write(db, user, command, "sharing", "write" if command.granted else "revoke")


def read_revision(db, user, asset_id, kind, key):
    with planner_session(db) as private:
        scope = authorize(private, user.id, asset=asset_id)
        row = private.scalar(
            scope_rows(scope, kind)
            .where(R.record_key == key)
            .order_by(R.revision.desc())
            .limit(1)
        )
        if row is None:
            raise HTTPException(404, "No declaration has been recorded")
        return ok(view(row, scope))


@driver.get("/workday", response_model=ApiResponse[WorkdayView])
def get_workday(
    asset_id: str, day: date, db: DB, user: Actor, currency: Currency = "INR"
):
    return read_revision(db, user, asset_id, "workday", goal_key(day, currency))


@driver.get("/sharing", response_model=ApiResponse[SharingView])
def get_sharing(asset_id: str, db: DB, user: Actor):
    return read_revision(db, user, asset_id, "sharing", "budget_summary")


@driver.get("/goal", response_model=ApiResponse[GoalView])
def get_goal(
    asset_id: str,
    month: date,
    db: DB,
    user: Actor,
    currency: Currency = "INR",
    as_of: datetime | None = None,
    latest_recorded: bool = False,
):
    with planner_session(db) as private:
        scope = authorize(private, user.id, asset=asset_id)
        return ok(
            view(
                lookup_goal(
                    private,
                    scope,
                    period(month),
                    currency,
                    instant(as_of),
                    latest_recorded=latest_recorded,
                )
            )
        )


@driver.get("/forecast", response_model=ApiResponse[Forecast])
def get_forecast(
    asset_id: str,
    month: date,
    db: DB,
    user: Actor,
    currency: Currency = "INR",
    as_of: datetime | None = None,
):
    at = instant(as_of)
    with planner_session(db) as private:
        scope = authorize(private, user.id, asset=asset_id)
        result = forecast(private, scope, period(month), currency, at)
    from zoneinfo import ZoneInfo

    local_month = datetime.now(ZoneInfo(scope.timezone)).date().replace(day=1)
    result["supervision"] = supervision(
        db, scope, as_of is not None or month != local_month
    )
    return ok(result)


@partner.get("/{share_id}/forecast", response_model=ApiResponse[SharedForecast])
def shared_forecast(
    share_id: str,
    partner_id: str,
    month: date,
    db: DB,
    user: Actor,
    currency: Currency = "INR",
    as_of: datetime | None = None,
):
    with planner_session(db) as private:
        scope = authorize(private, user.id, partner=partner_id, handle=share_id)
        result = shared_view(
            forecast(private, scope, period(month), currency, instant(as_of))
        )
    # A revocation that commits while the evidence snapshot is being calculated wins.
    with planner_session(db) as private:
        authorize(private, user.id, partner=partner_id, handle=share_id)
    return ok(result)
