"""Compose the private monthly forecast; never called on operational telemetry paths."""

from calendar import monthrange
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo
from fastapi import HTTPException

from app.models import Vehicle
from app.schemas.planning import GoalCommand
from app.services.finance_ingest import digest
from app.services.planning_budget import budget
from app.services.planning_commands import lookup_goal, SHARED_FIELDS
from app.services.planning_sources import read_days
from app.services.guarded_decisions import (
    current_vehicle_for_driver,
    evidence,
    recheck_decision_subject,
)
from sqlalchemy.exc import SQLAlchemyError
from time import perf_counter
from app.services.prediction_supervisor import guard_decision

POLICY = "driver-budget-v1.0"
ZERO = Decimal(0)


def instant(as_of):
    now = datetime.now(timezone.utc)
    if as_of is None:
        return now.replace(tzinfo=None)
    if as_of.tzinfo is None or as_of > now:
        raise HTTPException(422, "Use an observed timestamp with a timezone")
    return as_of.astimezone(timezone.utc).replace(tzinfo=None)


def supervision(app_db, scope, historical):
    result = dict(
        mode="unavailable",
        source=None,
        expires_at=None,
        operational_availability="unavailable",
        journey_authorized=False,
        reason_codes=[
            "historical_budget" if historical else "vehicle_context_required"
        ],
    )
    if historical or not scope.vehicle_id or not scope.active_assignment:
        return result
    started = perf_counter()
    try:
        if not current_vehicle_for_driver(
            app_db, scope.driver_id, vehicle_id=scope.vehicle_id
        ):
            return result
        state = evidence(app_db, app_db.get(Vehicle, scope.vehicle_id))
        state = recheck_decision_subject(app_db, state, scope.driver_id)
        state = guard_decision(state, elapsed_ms=(perf_counter() - started) * 1000)
    except (SQLAlchemyError, TimeoutError):
        return {**result, "reason_codes": ["supervision_unavailable"]}
    return dict(
        result,
        mode=state["mode"],
        source=state.get("source"),
        expires_at=state.get("expires_at"),
        operational_availability="available"
        if state["can_authorize"]
        else "unavailable",
        reason_codes=state["reason_codes"],
    )


def forecast(db, scope, month, currency, at):
    row = lookup_goal(db, scope, month, currency, at)
    goal = GoalCommand.model_validate(row.payload)
    today = at.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(scope.timezone)).date()
    last = month.replace(day=monthrange(month.year, month.month)[1])
    end = min(last, today - timedelta(days=1))
    start = end - timedelta(days=27)
    window_start = min(start, goal.snapshot.close + timedelta(days=1))
    days, refs = read_days(
        db,
        scope,
        window_start,
        end,
        currency,
        at,
        obligation_payments={o.id: o.paid for o in goal.obligations},
    )
    calibration = [d for k, d in days.items() if k >= start]
    problems = {p for d in calibration for p in d.reasons}
    km = sum((d.km for d in calibration), ZERO)
    payout = sum((d.payout for d in calibration), ZERO)
    energy = sum((d.energy for d in calibration), ZERO)
    other = sum((d.other for d in calibration), ZERO)
    if not km:
        problems.add("no_work_distance")
    rates = (
        [None] * 3
        if problems
        else [(payout - energy - other) / km, payout / km, other / km]
    )
    after = [d for k, d in days.items() if k > goal.snapshot.close]
    achieved = (
        None
        if any(d.reasons for d in after)
        else sum((d.payout - d.energy - d.other for d in after), ZERO)
    )
    cash_change = (
        None
        if any(d.cash is None for d in after)
        else sum((d.cash for d in after), ZERO)
    )
    result = budget(
        goal,
        today,
        *rates,
        achieved=achieved,
        cash_change=cash_change,
        refresh_required=row.cash_review_after is not None,
    )
    finance_times = [
        r["recorded_at"] for r in refs if r["kind"] not in {"goal", "workday"}
    ]
    refs.append(
        dict(
            kind="goal",
            id=row.id,
            revision=row.revision,
            recorded_at=row.created_at.replace(tzinfo=timezone.utc),
        )
    )
    refs.sort(key=lambda x: (x["kind"], x["id"]))
    return dict(
        **{**result, "reasons": sorted(set(result["reasons"]) | problems)},
        as_of=at.replace(tzinfo=timezone.utc),
        month=month,
        currency=currency,
        goal_revision=row.revision,
        provenance=goal.provenance,
        policy_version=POLICY,
        data_through=max(r["recorded_at"] for r in refs),
        sources=refs,
        assumptions=goal.assumptions,
        input_hash=digest(
            [
                POLICY,
                scope.beneficiary_id,
                month,
                currency,
                today,
                start,
                end,
                row.command_hash,
                refs,
            ]
        ),
        snapshot=goal.snapshot,
        settlements=goal.settlements,
        finance_data_through=max(finance_times, default=None),
        achieved_since_close=achieved,
        calibration=dict(
            issues_by_date={
                k.isoformat(): sorted(d.reasons)
                for k, d in days.items()
                if k >= start and d.reasons
            },
            workday_provenance=sorted(
                {d.work.provenance for d in calibration if d.work}
            ),
            start=start,
            end=end,
            covered_days=sum(not d.reasons for d in calibration),
            worked_days=sum(
                bool(d.work and d.work.classification == "worked") for d in calibration
            ),
            all_work_km=km,
            payout=payout,
            energy_consumed_cost=energy,
            other_variable_cost=other,
            contribution_per_km=rates[0],
            payout_per_km=rates[1],
            payout_sources=sorted(
                set().union(*(d.payout_sources for d in calibration))
            ),
            energy_sources=sorted(
                set().union(*(d.energy_sources for d in calibration))
            ),
            reasons=sorted(problems),
        ),
    )


def shared_view(result):
    return {
        k: result[k]
        for k in (
            "month",
            "currency",
            "policy_version",
            "as_of",
            "state",
            "capacity",
            "required_km",
        )
    } | {
        "emi_colours": [
            o["colour"] for o in result["obligations"] if o["kind"] == "emi"
        ],
        "shared_fields": SHARED_FIELDS,
    }
