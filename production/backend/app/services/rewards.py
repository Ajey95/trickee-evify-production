"""A permanent beneficiary wallet orders corrections and noncash benefit commands."""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.models.programmes import (
    ProgrammeWallet as Wallet,
    ProgrammeEntry as Entry,
    ProgrammePolicy,
)
from app.services.finance_ingest import digest


def lock_wallet(db, partner_id, beneficiary_id):
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    db.execute(
        insert(Wallet)
        .values(partner_id=partner_id, beneficiary_id=beneficiary_id, balance=0)
        .on_conflict_do_nothing()
    )
    return db.scalar(
        select(Wallet)
        .filter_by(partner_id=partner_id, beneficiary_id=beneficiary_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def append(db, scope, **fields):
    row = Entry(
        **{
            k: getattr(scope, k)
            for k in (
                "partner_id",
                "asset_id",
                "beneficiary_id",
                "driver_id",
                "vehicle_id",
            )
        },
        **fields,
    )
    db.add(row)
    db.flush()
    return row


def current_policy(db, scope, at):
    return db.scalar(
        select(ProgrammePolicy)
        .filter_by(partner_id=scope.partner_id, asset_id=scope.asset_id)
        .where(ProgrammePolicy.effective_at <= at)
        .order_by(ProgrammePolicy.effective_at.desc())
        .limit(1)
    )


def action(db, scope, cmd, operation, reservation, today, now):
    wallet = lock_wallet(db, scope.partner_id, scope.beneficiary_id)
    fingerprint = digest([operation, reservation, cmd.model_dump(mode="json")])
    key = "command/" + cmd.action_id
    old = db.scalar(
        select(Entry).filter_by(
            partner_id=scope.partner_id,
            beneficiary_id=scope.beneficiary_id,
            action_id=key,
        )
    )
    if old:
        if old.command_hash != fingerprint:
            raise HTTPException(409, "Action identifier reused")
        return dict(id=old.id, **old.payload)
    if operation == "reserve":
        policy = current_policy(db, scope, now)
        if not policy or cmd.benefit != "pilot_badge":
            raise HTTPException(422, "Benefit unavailable")
        points = -policy.settings["badge_cost"]
        if wallet.balance < -points:
            raise HTTPException(409, "Insufficient points")
        pid = policy.id
    else:
        original = db.scalar(
            select(Entry).filter_by(
                id=reservation,
                kind="reserve",
                partner_id=scope.partner_id,
                beneficiary_id=scope.beneficiary_id,
            )
        )
        if not original:
            raise HTTPException(404, "Reservation unavailable")
        if db.scalar(
            select(Entry.id)
            .filter_by(
                partner_id=scope.partner_id,
                beneficiary_id=scope.beneficiary_id,
                subject=reservation,
            )
            .where(Entry.kind.in_(["release", "consume"]))
        ):
            raise HTTPException(409, "Reservation already settled")
        pid = original.payload["policy_id"]
        points = -original.points if operation == "release" else 0
    wallet.balance += points
    payload = dict(
        operation=operation,
        policy_id=pid,
        benefit="pilot_badge",
        points=points,
        balance_after=wallet.balance,
        provenance="noncash_demo",
        fulfilment="local_only",
    )
    row = append(
        db,
        scope,
        kind=operation,
        subject=reservation or cmd.benefit,
        action_id=key,
        command_hash=fingerprint,
        day=today,
        points=points,
        payload=payload,
    )
    return dict(id=row.id, **payload)
