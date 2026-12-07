"""Finance-only rate provenance and immutable trip/expense/day declarations."""

from datetime import date
from decimal import Decimal
from sqlalchemy import (
    String,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    JSON,
    Boolean,
    Numeric,
    UniqueConstraint,
    Index,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.finance import Identity, Tagged, AssetRow, asset_constraints


class FinanceRateCard(Identity, Tagged, Base):
    __tablename__ = "finance_rate_cards"
    __table_args__ = (
        UniqueConstraint("partner_id", "id"),
        CheckConstraint("data_tag = 'finance'"),
    )
    name: Mapped[str] = mapped_column(String(120))
    region: Mapped[str] = mapped_column(String(120), index=True)
    work_type: Mapped[str] = mapped_column(String(20))
    vehicle_type: Mapped[str] = mapped_column(String(40))
    currency: Mapped[str] = mapped_column(String(3))
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date] = mapped_column(Date)
    source_url: Mapped[str] = mapped_column(String(1000))
    source_checked_on: Mapped[date] = mapped_column(Date)
    rates: Mapped[dict] = mapped_column(JSON)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))


class FinanceTripStatement(AssetRow, Base):
    __tablename__ = "finance_trip_statements"
    __table_args__ = asset_constraints(
        ForeignKeyConstraint(
            ["partner_id", "asset_id", "job_id"],
            [
                "finance_earnings_outbox.partner_id",
                "finance_earnings_outbox.asset_id",
                "finance_earnings_outbox.id",
            ],
        ),
        UniqueConstraint("job_id", "revision"),
        UniqueConstraint("created_by", "action_id"),
        Index("ix_finance_statement_job", "partner_id", "asset_id", "job_id"),
    )
    job_id: Mapped[str] = mapped_column(String(36))
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"))
    revision: Mapped[int] = mapped_column(Integer)
    action_id: Mapped[str] = mapped_column(String(80))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    command_hash: Mapped[str] = mapped_column(String(64))
    command: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)


class FinanceExpense(AssetRow, Base):
    __tablename__ = "finance_expenses"
    __table_args__ = asset_constraints(
        UniqueConstraint("asset_id", "owner_key", "entry_id", "revision"),
        UniqueConstraint("created_by", "action_id"),
        Index("ix_finance_expense_day", "partner_id", "asset_id", "local_date"),
    )
    owner_key: Mapped[str] = mapped_column(String(40), default="asset")
    charging_session_id: Mapped[str | None] = mapped_column(ForeignKey("mobile_charging_sessions.id"))
    entry_id: Mapped[str] = mapped_column(String(80))
    revision: Mapped[int] = mapped_column(Integer)
    local_date: Mapped[date] = mapped_column(Date)
    currency: Mapped[str] = mapped_column(String(3))
    category: Mapped[str] = mapped_column(String(30))
    amount: Mapped[Decimal] = mapped_column(Numeric(16, 2))
    note: Mapped[str] = mapped_column(String(255), default="")
    is_void: Mapped[bool] = mapped_column(Boolean, default=False)
    action_id: Mapped[str] = mapped_column(String(80))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    command_hash: Mapped[str] = mapped_column(String(64))


class FinanceDayCoverage(AssetRow, Base):
    __tablename__ = "finance_day_coverage"
    __table_args__ = asset_constraints(
        UniqueConstraint("asset_id", "owner_key", "local_date", "currency", "revision"),
        UniqueConstraint("created_by", "action_id"),
        Index("ix_finance_coverage_day", "partner_id", "asset_id", "local_date"),
    )
    owner_key: Mapped[str] = mapped_column(String(40), default="asset")
    local_date: Mapped[date] = mapped_column(Date)
    currency: Mapped[str] = mapped_column(String(3))
    revision: Mapped[int] = mapped_column(Integer)
    payload: Mapped[dict] = mapped_column(JSON)
    action_id: Mapped[str] = mapped_column(String(80))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    command_hash: Mapped[str] = mapped_column(String(64))
