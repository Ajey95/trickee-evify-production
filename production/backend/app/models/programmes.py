"""Programme enrollment policy, dirty trip generations and append-only histories."""

from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.finance import Identity


class ProgrammePolicy(Identity, Base):
    __tablename__ = "programme_policies"
    __table_args__ = (UniqueConstraint("partner_id", "asset_id", "effective_at"),)
    partner_id: Mapped[str] = mapped_column(ForeignKey("finance_partners.id"))
    asset_id: Mapped[str] = mapped_column(ForeignKey("finance_assets.id"))
    effective_at: Mapped[datetime] = mapped_column(DateTime)
    settings: Mapped[dict] = mapped_column(JSON)

    @classmethod
    def demo(cls, partner_id, asset_id, at, **settings):
        return cls(
            partner_id=partner_id,
            asset_id=asset_id,
            effective_at=at,
            settings=dict(
                vehicle_class="scooter",
                fuel="petrol",
                km_per_litre="45",
                efficiency="0.9",
                award_points=10,
                badge_cost=10,
                service_days=90,
                service_km=3000,
                provenance="synthetic_demo_assumptions",
            )
            | settings,
        )


class ProgrammeTrip(Base):
    __tablename__ = "programme_trips"
    __table_args__ = (
        Index("ix_programme_pending", "partner_id", "pending", "job_id"),
        Index(
            "ix_programme_owner",
            "partner_id",
            "asset_id",
            "beneficiary_id",
            "driver_id",
        ),
        Index("ix_programme_asset_time", "partner_id", "asset_id", "started_at"),
        Index("ix_programme_trip_source", "trip_id"),
    )
    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    trip_id: Mapped[str] = mapped_column(String(36))
    partner_id: Mapped[str] = mapped_column(String(36))
    asset_id: Mapped[str] = mapped_column(String(36))
    beneficiary_id: Mapped[str] = mapped_column(String(36))
    driver_id: Mapped[str] = mapped_column(String(36))
    vehicle_id: Mapped[str] = mapped_column(String(36))
    started_at: Mapped[datetime] = mapped_column(DateTime)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    generation: Mapped[int] = mapped_column(Integer)
    processed: Mapped[int] = mapped_column(Integer)
    pending: Mapped[bool]
    enrollment_verified: Mapped[bool]
    policy_id: Mapped[str | None] = mapped_column(ForeignKey("programme_policies.id"))
    digest: Mapped[str | None] = mapped_column(String(64))
    source_through: Mapped[datetime | None] = mapped_column(DateTime)
    snapshot: Mapped[dict | None] = mapped_column(JSON)


class ProgrammeAttribution(Base):
    """Creation-time envelope, written solely by the completion trigger."""

    __tablename__ = "programme_attributions"
    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    trip_id: Mapped[str] = mapped_column(String(36))
    partner_id: Mapped[str] = mapped_column(String(36))
    asset_id: Mapped[str] = mapped_column(String(36))
    beneficiary_id: Mapped[str] = mapped_column(String(36))
    driver_id: Mapped[str] = mapped_column(String(36))
    vehicle_id: Mapped[str] = mapped_column(String(36))
    enrolled_from: Mapped[datetime | None] = mapped_column(DateTime)
    original_start: Mapped[datetime] = mapped_column(DateTime)
    original_end: Mapped[datetime | None] = mapped_column(DateTime)
    asset_epoch: Mapped[int] = mapped_column(Integer)


class ProgrammeIntervalRevision(Base):
    """One source-authored decision for each changed interval of an immutable job."""

    __tablename__ = "programme_interval_revisions"
    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    enrolled_from: Mapped[datetime | None] = mapped_column(DateTime)
    asset_epoch: Mapped[int]
    verified: Mapped[bool]


class ProgrammeTrackingStart(Base):
    __tablename__ = "programme_tracking_start"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime)


class ProgrammeLegacyPosting(Base):
    """Logical cutoff for reversals already stored before the shared posting clock."""

    __tablename__ = "programme_legacy_postings"
    entry_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    posted_at: Mapped[datetime] = mapped_column(DateTime)


class ProgrammePendingWindow(Base):
    """Half-open known-time interval for one queued trip/reporting instant."""

    __tablename__ = "programme_pending_windows"
    __table_args__ = (
        Index("ix_programme_pending_window", "job_id", "accounting_at", "known_from"),
    )
    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    accounting_at: Mapped[datetime] = mapped_column(DateTime, primary_key=True)
    generation: Mapped[int] = mapped_column(Integer, primary_key=True)
    known_from: Mapped[datetime] = mapped_column(DateTime)
    cleared_at: Mapped[datetime | None] = mapped_column(DateTime)


class ProgrammeWallet(Base):
    __tablename__ = "programme_wallets"
    partner_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    beneficiary_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    balance: Mapped[int] = mapped_column(Integer, default=0)


class ProgrammeEntry(Identity, Base):
    __tablename__ = "programme_entries"
    __table_args__ = (
        UniqueConstraint("partner_id", "beneficiary_id", "action_id"),
        UniqueConstraint("reversal_of"),
        Index(
            "ix_programme_ledger",
            "partner_id",
            "asset_id",
            "beneficiary_id",
            "day",
            "created_at",
        ),
        Index("ix_programme_group", "partner_id", "subject", "kind", "created_at"),
    )
    partner_id: Mapped[str] = mapped_column(String(36))
    asset_id: Mapped[str] = mapped_column(String(36))
    beneficiary_id: Mapped[str] = mapped_column(String(36))
    driver_id: Mapped[str] = mapped_column(String(36))
    vehicle_id: Mapped[str] = mapped_column(String(36))
    subject: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(32))
    action_id: Mapped[str] = mapped_column(String(150))
    command_hash: Mapped[str] = mapped_column(String(64))
    day: Mapped[date] = mapped_column(Date)
    points: Mapped[int] = mapped_column(Integer, default=0)
    avoided: Mapped[Decimal] = mapped_column(Numeric(20, 6), default=0)
    reversal_of: Mapped[str | None] = mapped_column(ForeignKey("programme_entries.id"))
    payload: Mapped[dict] = mapped_column(JSON)


class ServiceRecord(Identity, Base):
    __tablename__ = "programme_services"
    __table_args__ = (
        UniqueConstraint("vehicle_id", "record_key", "revision"),
        UniqueConstraint("actor", "action_id"),
        Index("ix_programme_vehicle_service", "vehicle_id", "serviced_on", "revision"),
    )
    vehicle_id: Mapped[str] = mapped_column(String(36))
    partner_id: Mapped[str] = mapped_column(String(36))
    actor: Mapped[str] = mapped_column(String(36))
    record_key: Mapped[str] = mapped_column(String(80))
    revision: Mapped[int]
    action_id: Mapped[str] = mapped_column(String(80))
    command_hash: Mapped[str] = mapped_column(String(64))
    previous_id: Mapped[str | None] = mapped_column(ForeignKey("programme_services.id"))
    serviced_on: Mapped[date] = mapped_column(Date)
    odometer_km: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    service_type: Mapped[str] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(120))
    is_void: Mapped[bool]


class TripMeter(Identity, Base):
    """A dedicated wall meter receipt can be attributed to exactly one trip."""

    __tablename__ = "programme_meters"
    __table_args__ = (
        UniqueConstraint("partner_id", "receipt_reference"),
        UniqueConstraint("job_id"),
    )
    partner_id: Mapped[str] = mapped_column(String(36))
    asset_id: Mapped[str] = mapped_column(String(36))
    beneficiary_id: Mapped[str] = mapped_column(String(36))
    driver_id: Mapped[str] = mapped_column(String(36))
    job_id: Mapped[str] = mapped_column(ForeignKey("programme_trips.job_id"))
    receipt_reference: Mapped[str] = mapped_column(String(120))


class TripMeterRevision(Identity, Base):
    __tablename__ = "programme_meter_revisions"
    __table_args__ = (
        UniqueConstraint("meter_id", "revision"),
        UniqueConstraint("beneficiary_id", "action_id"),
    )
    partner_id: Mapped[str] = mapped_column(String(36))
    asset_id: Mapped[str] = mapped_column(String(36))
    beneficiary_id: Mapped[str] = mapped_column(String(36))
    driver_id: Mapped[str] = mapped_column(String(36))
    meter_id: Mapped[str] = mapped_column(ForeignKey("programme_meters.id"))
    revision: Mapped[int]
    action_id: Mapped[str] = mapped_column(String(80))
    command_hash: Mapped[str] = mapped_column(String(64))
    wall_kwh: Mapped[Decimal] = mapped_column(Numeric(14, 6))
    is_void: Mapped[bool]


TABLES = [
    ProgrammePolicy.__table__,
    ProgrammeTrip.__table__,
    ProgrammeWallet.__table__,
    ProgrammeEntry.__table__,
    ServiceRecord.__table__,
    TripMeter.__table__,
    TripMeterRevision.__table__,
]


from sqlalchemy import event
from app.services.programme_invalidation import install


@event.listens_for(Base.metadata, "after_create")
def sqlite_programme_sources(metadata, conn, **kwargs):
    if conn.dialect.name != "sqlite":
        return
    required = {
        "programme_trips",
        "programme_meter_revisions",
        "finance_earnings_outbox",
        "finance_trip_statements",
        "finance_telemetry_events",
        "finance_ride_earnings",
        "mobile_trip_sessions",
        "mobile_location_points",
    }
    existing = set(
        conn.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).scalars()
    )
    if (
        required <= existing
        and not conn.exec_driver_sql(
            "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='prog_finance_earnings_outbox_insert'"
        ).scalar()
    ):
        install(conn)
    if (
        required <= existing
        and "programme_pending_windows" in existing
        and not conn.exec_driver_sql(
            "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='programme_capture_attribution'"
        ).scalar()
    ):
        from app.services.programme_history import install_history

        install_history(conn)
    if (
        required <= existing
        and "programme_interval_revisions" in existing
        and not conn.exec_driver_sql(
            "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='programme_capture_interval'"
        ).scalar()
    ):
        from app.services.programme_interval_history import install_intervals

        install_intervals(conn)
    if (
        required <= existing
        and "programme_interval_revisions" in existing
        and not conn.exec_driver_sql(
            "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='programme_guard_original_clock'"
        ).scalar()
    ):
        from app.services.programme_interval_clock import install_clock_guard

        install_clock_guard(conn)
