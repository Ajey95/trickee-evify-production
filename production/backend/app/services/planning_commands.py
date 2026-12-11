from datetime import datetime, time, timedelta, timezone
from secrets import token_urlsafe
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import PlanningRevision as R
from app.models.finance import FinanceInsurancePlan
from app.services.finance_economics import check_revision
from app.services.finance_ingest import digest
from app.schemas.planning import GoalCommand, WorkdayCommand, SharedForecast


SHARED_FIELDS = list(SharedForecast.model_fields)


def scope_rows(scope, kind):
    return select(R).where(
        R.partner_id == scope.partner_id,
        R.asset_id == scope.asset_id,
        R.beneficiary_id == scope.beneficiary_id,
        R.driver_id == scope.driver_id,
        R.data_tag == "finance",
        R.kind == kind,
    )


def goal_key(month, currency):
    return month.isoformat() + "/" + currency


def lookup_goal(db, scope, month, currency, as_of, *, latest_recorded=False):
    day = as_of.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(scope.timezone)).date()
    query = scope_rows(scope, "goal").where(
        R.record_key == goal_key(month, currency), R.created_at <= as_of
    )
    if not latest_recorded:
        query = query.where(R.effective_from <= day)
    row = db.scalar(query.order_by(R.revision.desc()).limit(1))
    if not row:
        raise HTTPException(404, "No effective budget for this month and currency")
    return row


def view(row, scope=None, *, is_latest=True, shared_fields=None):
    info = dict(
        revision=row.revision,
        recorded_at=row.created_at.replace(tzinfo=timezone.utc),
        command_hash=row.command_hash,
    )
    if row.kind == "sharing":
        active = bool(
            is_latest
            and row.handle
            and scope
            and scope.active_assignment
            and row.asset_epoch == scope.asset_epoch
            and row.user_epoch == scope.user_epoch
        )
        return dict(
            **info,
            granted=bool(row.handle),
            active=active,
            share_id=row.handle if active else None,
            scope=row.record_key,
            shared_fields=SHARED_FIELDS if shared_fields is None else shared_fields,
        )
    return {**info, row.kind: row.payload}


def save(db, scope, command, kind, *, purpose="budget_summary", shared_fields=None):
    today = datetime.now(ZoneInfo(scope.timezone)).date()
    if isinstance(command, GoalCommand):
        key, effective = (
            goal_key(command.month, command.currency),
            command.effective_from,
        )
    elif isinstance(command, WorkdayCommand):
        key, effective = goal_key(command.day, command.currency), command.day
    else:
        key, effective = purpose, today
    payload = command.model_dump(mode="json")
    fingerprint = digest([kind, key, payload])
    old = db.scalar(
        select(R).where(
            R.beneficiary_id == scope.beneficiary_id, R.action_id == command.action_id
        )
    )
    if old:
        if old.command_hash != fingerprint or old.driver_id != scope.driver_id:
            raise HTTPException(409, "Submission identifier already used")
        head = db.scalar(
            scope_rows(scope, kind)
            .where(R.record_key == key)
            .order_by(R.revision.desc())
            .limit(1)
        )
        return view(
            old, scope, is_latest=head.id == old.id, shared_fields=shared_fields
        )
    previous = db.scalar(
        scope_rows(scope, kind)
        .where(R.record_key == key)
        .order_by(R.revision.desc())
        .limit(1)
    )
    revision = check_revision(previous, command.expected_revision)
    review_after = previous.cash_review_after if previous else None
    if kind == "goal":
        if review_after and review_after <= command.snapshot.close:
            review_after = None
        if (
            command.snapshot.close > today
            or (command.settlements and command.settlements.through > today)
            or any(o.observed_on and o.observed_on > today for o in command.obligations)
        ):
            raise HTTPException(
                422, "Cash and payments must already have been observed"
            )
        old_goal = GoalCommand.model_validate(previous.payload) if previous else None
        if old_goal:
            if old_goal.snapshot.close > command.snapshot.close:
                raise HTTPException(422, "Cash snapshot cannot move backwards")
            old_ids = {o.id: o.kind for o in old_goal.obligations}
            if any(
                o.id in old_ids and old_ids[o.id] != o.kind for o in command.obligations
            ):
                raise HTTPException(422, "An obligation ID cannot change kind")
            # Refresh the cash anchor if a previously tracked payment is corrected down,
            # or if replacing an obligation would otherwise erase its cash movement.
            new_items = {o.id: o for o in command.obligations}
            for old_item in old_goal.obligations:
                new = new_items.get(old_item.id)
                if (
                    old_item.paid
                    and old_item.observed_on > command.snapshot.close
                    and (new is None or new.paid is None or new.paid < old_item.paid)
                ):
                    review_after = max(
                        review_after or old_item.observed_on,
                        old_item.observed_on,
                        new.observed_on
                        if new and new.observed_on
                        else old_item.observed_on,
                    )
        for item in command.obligations:
            baseline = command.snapshot.paid_at_close[item.id]
            if (
                item.observed_on
                and item.observed_on > command.snapshot.close
                and item.paid != baseline
                and (
                    baseline is None
                    or item.paid < baseline
                    or item.payment_funding != "tracked_cash"
                )
            ):
                # Preserve uncertainty at first observation. Relabelling the same
                # movement cannot establish what the closing cash actually covered.
                review_after = max(review_after or item.observed_on, item.observed_on)
            if not item.scheduled_plan_id:
                continue
            due_end = datetime.combine(
                item.due + timedelta(days=1), time.min, ZoneInfo(scope.timezone)
            )
            if not db.scalar(
                select(FinanceInsurancePlan.id).where(
                    FinanceInsurancePlan.id == item.scheduled_plan_id,
                    FinanceInsurancePlan.partner_id == scope.partner_id,
                    FinanceInsurancePlan.asset_id == scope.asset_id,
                    FinanceInsurancePlan.currency == command.currency,
                    FinanceInsurancePlan.loan_monthly == item.amount,
                    FinanceInsurancePlan.effective_at
                    < due_end.astimezone(timezone.utc).replace(tzinfo=None),
                )
            ):
                raise HTTPException(
                    422, "Scheduled loan amount does not match a scoped finance plan"
                )
    if kind == "workday" and effective >= today:
        raise HTTPException(422, "Declare a completed local workday")
    if kind == "sharing" and not command.granted and previous is None:
        raise HTTPException(404, "No sharing record")
    row = R(
        partner_id=scope.partner_id,
        asset_id=scope.asset_id,
        beneficiary_id=scope.beneficiary_id,
        driver_id=scope.driver_id,
        asset_epoch=scope.asset_epoch,
        user_epoch=scope.user_epoch,
        kind=kind,
        record_key=key,
        effective_from=effective,
        revision=revision,
        action_id=command.action_id,
        command_hash=fingerprint,
        payload=payload,
        cash_review_after=review_after,
        handle=token_urlsafe(32) if kind == "sharing" and command.granted else None,
    )
    db.add(row)
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(
            409, "Concurrent revision or reused submission identifier"
        ) from exc
    return view(row, scope, shared_fields=shared_fields)
