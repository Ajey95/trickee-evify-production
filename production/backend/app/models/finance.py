"""Finance-only persistence. None of these records enter operational telemetry."""

from datetime import datetime
from decimal import Decimal
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.entities import uuid_str


class Identity:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FinancePartner(Identity, Base):
    __tablename__ = "finance_partners"
    name: Mapped[str] = mapped_column(String(255))
    timezone: Mapped[str] = mapped_column(String(80), default="Asia/Kolkata")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class FinanceMembership(Identity, Base):
    __tablename__ = "finance_partner_memberships"
    __table_args__ = (UniqueConstraint("partner_id", "user_id"),)
    partner_id: Mapped[str] = mapped_column(
        ForeignKey("finance_partners.id"), index=True
    )
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    granted_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))


class FinanceReportSubscription(Base):
    __tablename__ = "finance_report_subscriptions"
    __table_args__ = (CheckConstraint("cadence IN ('daily','weekly')"),)
    partner_id: Mapped[str] = mapped_column(ForeignKey("finance_partners.id"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    cadence: Mapped[str] = mapped_column(String(10), default="weekly")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FinanceReportDelivery(Base):
    __tablename__ = "finance_report_deliveries"
    __table_args__ = (ForeignKeyConstraint(["partner_id", "user_id"], ["finance_report_subscriptions.partner_id", "finance_report_subscriptions.user_id"]), CheckConstraint("attempts >= 0"), CheckConstraint("status IN ('pending','sent','retry','review_required')"))
    partner_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    period_key: Mapped[str] = mapped_column(String(40), primary_key=True)
    provider_key: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    first_attempt_at: Mapped[datetime] = mapped_column(DateTime)
    retry_after: Mapped[datetime] = mapped_column(DateTime)


class Tagged:
    partner_id: Mapped[str] = mapped_column(
        ForeignKey("finance_partners.id"), index=True
    )
    data_tag: Mapped[str] = mapped_column(
        String(20), default="finance", server_default="finance"
    )


class FinanceAsset(Identity, Tagged, Base):
    __tablename__ = "finance_assets"
    __table_args__ = (
        UniqueConstraint("partner_id", "source", "external_asset_id"),
        UniqueConstraint("partner_id", "id"),
        CheckConstraint("data_tag = 'finance'"),
    )
    source: Mapped[str] = mapped_column(String(80))
    external_asset_id: Mapped[str] = mapped_column(String(128))
    label: Mapped[str | None] = mapped_column(String(255))
    driver_reference: Mapped[str | None] = mapped_column(String(128))
    driver_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    operational_vehicle_id: Mapped[str | None] = mapped_column(
        ForeignKey("vehicles.id")
    )
    operational_driver_id: Mapped[str | None] = mapped_column(ForeignKey("drivers.id"))
    enrollment_active: Mapped[bool] = mapped_column(Boolean, default=False)
    enrolled_at: Mapped[datetime | None] = mapped_column(DateTime)
    mapping: Mapped[dict] = mapped_column(JSON, default=dict)


class FinanceIngestBatch(Identity, Tagged, Base):
    __tablename__ = "finance_ingest_batches"
    __table_args__ = (
        UniqueConstraint("partner_id", "id"),
        CheckConstraint("data_tag = 'finance'"),
    )
    source: Mapped[str] = mapped_column(String(80))
    mapping_version: Mapped[str] = mapped_column(String(80), default="v1")
    payload_hash: Mapped[str] = mapped_column(String(64))
    imported_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    summary: Mapped[dict] = mapped_column(JSON, default=dict)


class AssetRow(Identity, Tagged):
    asset_id: Mapped[str] = mapped_column(String(36), index=True)


def asset_constraints(*extra):
    return (
        ForeignKeyConstraint(
            ["partner_id", "asset_id"],
            ["finance_assets.partner_id", "finance_assets.id"],
        ),
        CheckConstraint("data_tag = 'finance'"),
        *extra,
    )


class FinanceTelemetryEvent(AssetRow, Base):
    __tablename__ = "finance_telemetry_events"
    __table_args__ = asset_constraints(
        UniqueConstraint("partner_id", "asset_id", "event_key", "payload_hash"),
        Index("ix_finance_events_window", "partner_id", "asset_id", "event_at"),
    )
    batch_id: Mapped[str] = mapped_column(ForeignKey("finance_ingest_batches.id"))
    event_key: Mapped[str] = mapped_column(String(160))
    payload_hash: Mapped[str] = mapped_column(String(64))
    raw_hash: Mapped[str] = mapped_column(String(64), index=True)
    mapping_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    event_at: Mapped[datetime] = mapped_column(DateTime)
    received_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    values: Mapped[dict] = mapped_column(JSON)
    issues: Mapped[list] = mapped_column(JSON, default=list)
    raw_payload: Mapped[dict] = mapped_column(JSON)


class FinanceDailyMetric(AssetRow, Base):
    __tablename__ = "finance_daily_metrics"
    __table_args__ = asset_constraints(
        UniqueConstraint("partner_id", "asset_id", "local_date", "version")
    )
    local_date: Mapped[datetime] = mapped_column(Date)
    version: Mapped[str] = mapped_column(String(40), default="finance-v1")
    input_hash: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSON)


class FinanceAssessment(AssetRow, Base):
    __tablename__ = "finance_assessments"
    __table_args__ = asset_constraints(
        UniqueConstraint("partner_id", "asset_id", "input_hash", "rule_version")
    )
    start_at: Mapped[datetime] = mapped_column(DateTime)
    end_at: Mapped[datetime] = mapped_column(DateTime)
    input_hash: Mapped[str] = mapped_column(String(64))
    rule_version: Mapped[str] = mapped_column(String(80), default="unconfigured")
    payload: Mapped[dict] = mapped_column(JSON)
    superseded: Mapped[bool] = mapped_column(Boolean, default=False)


class FinanceInsurancePlan(AssetRow, Base):
    __tablename__ = "finance_insurance_plans"
    __table_args__ = asset_constraints(UniqueConstraint("partner_id", "id"))
    policy_reference: Mapped[str] = mapped_column(String(128))
    insurer: Mapped[str] = mapped_column(String(255))
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    frequency: Mapped[str] = mapped_column(String(20), default="monthly")
    loan_monthly: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    premium: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    effective_at: Mapped[datetime] = mapped_column(DateTime)
    source_reference: Mapped[str] = mapped_column(String(255))
    rules: Mapped[dict | None] = mapped_column(JSON)


class FinanceInsuranceDecision(AssetRow, Base):
    __tablename__ = "finance_insurance_decisions"
    __table_args__ = asset_constraints(
        ForeignKeyConstraint(
            ["partner_id", "plan_id"],
            ["finance_insurance_plans.partner_id", "finance_insurance_plans.id"],
        )
    )
    plan_id: Mapped[str] = mapped_column(String(36))
    assessment_id: Mapped[str | None] = mapped_column(
        ForeignKey("finance_assessments.id")
    )
    approved_premium: Mapped[Decimal] = mapped_column(Numeric(16, 2))
    effective_at: Mapped[datetime] = mapped_column(DateTime)
    evidence_reference: Mapped[str] = mapped_column(String(255))
    recorded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))


class FinanceRideEarnings(AssetRow, Base):
    __tablename__ = "finance_ride_earnings"
    __table_args__ = asset_constraints(
        UniqueConstraint("partner_id", "source", "ride_id", "payload_hash"),
        Index("ix_finance_earnings_window", "partner_id", "asset_id", "completed_at"),
    )
    source: Mapped[str] = mapped_column(String(80))
    ride_id: Mapped[str] = mapped_column(String(128))
    driver_reference: Mapped[str | None] = mapped_column(String(128), index=True)
    driver_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    payload_hash: Mapped[str] = mapped_column(String(64))
    completed_at: Mapped[datetime] = mapped_column(DateTime)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    gross: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    payout: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    fees: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    evidence_level: Mapped[str] = mapped_column(String(30), default="driver_reported")
    status: Mapped[str] = mapped_column(String(30), default="completed")
    source_reference: Mapped[str] = mapped_column(String(255))
    raw_payload: Mapped[dict] = mapped_column(JSON, default=dict)


class FinanceEarningsOutbox(AssetRow, Base):
    __tablename__ = "finance_earnings_outbox"
    __table_args__ = asset_constraints(
        Index('ix_finance_outbox_owner', 'partner_id', 'asset_id', 'id', unique=True),
        UniqueConstraint("partner_id", "asset_id", "origin", "origin_id"),
        Index("ix_finance_collection_due", "status", "next_attempt_at"),
    )
    source: Mapped[str] = mapped_column(String(80))
    driver_reference: Mapped[str | None] = mapped_column(String(128))
    driver_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    origin: Mapped[str] = mapped_column(String(40))
    origin_id: Mapped[str] = mapped_column(String(128))
    ride_id: Mapped[str | None] = mapped_column(String(128))
    completed_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(30), default="queued")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime)
    lease_owner: Mapped[str | None] = mapped_column(String(36))
    last_error: Mapped[str | None] = mapped_column(String(100))
    resolved_earnings_id: Mapped[str | None] = mapped_column(
        ForeignKey("finance_ride_earnings.id")
    )
