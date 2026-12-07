"""Partner-scoped reviewed rates and immutable charging receipt revisions."""

from datetime import date
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.finance import AssetRow, Identity, Tagged, asset_constraints


class FinanceChargingTariff(Identity, Tagged, Base):
    __tablename__ = "finance_charging_tariffs"
    __table_args__ = (
        UniqueConstraint("created_by", "action_id"),
        UniqueConstraint("retired_by", "retire_action_id"),
        CheckConstraint("data_tag = 'finance'"),
    )
    action_id: Mapped[str] = mapped_column(String(80))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    command_hash: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSON)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    retired_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    retire_action_id: Mapped[str | None] = mapped_column(String(80))
    retirement: Mapped[dict | None] = mapped_column(JSON)


class FinanceChargingCost(AssetRow, Base):
    __tablename__ = "finance_charging_costs"
    __table_args__ = asset_constraints(
        UniqueConstraint("asset_id", "session_id", "revision"),
        UniqueConstraint("created_by", "action_id"),
        CheckConstraint("revision > 0"),
        CheckConstraint(
            "status IN ('pending','unavailable','estimated','manual','excluded')"
        ),
        Index("ix_finance_charge_day", "partner_id", "asset_id", "local_date"),
    )
    session_id: Mapped[str] = mapped_column(ForeignKey("mobile_charging_sessions.id"))
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    local_date: Mapped[date] = mapped_column(Date)
    revision: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16))
    action_id: Mapped[str | None] = mapped_column(String(80))
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    command_hash: Mapped[str | None] = mapped_column(String(64))
    # Automatic evidence survives manual payments, exclusions and expense voids.
    basis: Mapped[dict] = mapped_column(JSON)
    inputs: Mapped[dict] = mapped_column(JSON)
    payment: Mapped[dict | None] = mapped_column(JSON)
    correction_note: Mapped[str | None] = mapped_column(String(255))
