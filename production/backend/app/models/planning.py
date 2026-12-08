"""Immutable commands for monthly budgets, daily evidence and purpose-bound consent."""

from datetime import date, datetime
from sqlalchemy import (
    Date,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
    CheckConstraint,
    event,
    DDL,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.finance import AssetRow, FinanceAsset, asset_constraints
from app.models.entities import User


class PlanningRevision(AssetRow, Base):
    __tablename__ = "finance_planning_revisions"
    __table_args__ = asset_constraints(
        UniqueConstraint("beneficiary_id", "action_id"),
        UniqueConstraint(
            "asset_id", "beneficiary_id", "driver_id", "kind", "record_key", "revision"
        ),
        CheckConstraint("revision > 0"),
        Index(
            "ix_planning_window",
            "partner_id",
            "asset_id",
            "beneficiary_id",
            "kind",
            "effective_from",
        ),
        Index("ix_planning_handle", "partner_id", "handle", unique=True),
    )
    beneficiary_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"))
    kind: Mapped[str] = mapped_column(String(16))
    record_key: Mapped[str] = mapped_column(String(96))
    effective_from: Mapped[date] = mapped_column(Date)
    asset_epoch: Mapped[int] = mapped_column(Integer)
    user_epoch: Mapped[int] = mapped_column(Integer)
    revision: Mapped[int] = mapped_column(Integer)
    action_id: Mapped[str] = mapped_column(String(80))
    command_hash: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSON)
    cash_review_after: Mapped[date | None] = mapped_column(Date)
    handle: Mapped[str | None] = mapped_column(String(64))


class PlanningRideLink(Base):
    __tablename__ = "finance_planner_ride_links"
    __table_args__ = (
        Index("ix_planner_ride_history", "job_id", "known_at", "id"),
        Index("ix_planner_ride_candidates", "ride_id", "job_id"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("finance_earnings_outbox.id"))
    ride_id: Mapped[str | None] = mapped_column(String(128))
    known_at: Mapped[datetime]


for operation in ("INSERT", "UPDATE OF ride_id"):
    when = (
        " WHEN OLD.ride_id IS NOT NEW.ride_id" if operation.startswith("UPDATE") else ""
    )
    suffix = operation.split()[0].lower()
    event.listen(
        PlanningRideLink.__table__,
        "after_create",
        DDL(
            f"CREATE TRIGGER planning_ride_{suffix} AFTER {operation} ON finance_earnings_outbox{when} BEGIN "
            "INSERT INTO finance_planner_ride_links(job_id,ride_id,known_at) VALUES "
            "(NEW.id, NEW.ride_id, strftime('%%Y-%%m-%%d %%H:%%M:%%f','now')); END"
        ).execute_if(dialect="sqlite"),
    )


# SQLite create_all fixtures and Alembic installations use the same database-side
# invalidation. Bulk/admin updates and remap-away/back therefore advance the epoch.
EPOCH_FIELDS = {
    "users": ("driver_id", "role", "is_active", "deleted_at"),
    "finance_assets": (
        "operational_driver_id",
        "operational_vehicle_id",
        "enrollment_active",
        "driver_reference",
        "driver_verified",
        "partner_id",
    ),
}


class AssignmentEpoch(Base):
    __tablename__ = "finance_planner_assignment_epochs"
    subject_kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    subject_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    epoch: Mapped[int] = mapped_column(Integer)


def sqlite_epoch_trigger(table):
    fields = EPOCH_FIELDS[table]
    changed = " OR ".join(f"NEW.{c} IS NOT OLD.{c}" for c in fields)
    return (
        f"CREATE TRIGGER planning_epoch_{table} AFTER UPDATE OF {', '.join(fields)} ON {table} "
        f"WHEN {changed} BEGIN INSERT INTO finance_planner_assignment_epochs(subject_kind,subject_id,epoch) "
        f"VALUES ('{table}',NEW.id,1) ON CONFLICT(subject_kind,subject_id) DO UPDATE SET epoch=epoch+1; END"
    )


for table in (User.__table__, FinanceAsset.__table__):
    AssignmentEpoch.__table__.add_is_dependent_on(table)
    event.listen(
        AssignmentEpoch.__table__,
        "after_create",
        DDL(sqlite_epoch_trigger(table.name)).execute_if(dialect="sqlite"),
    )
