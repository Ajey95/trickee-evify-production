"""Private first-party journey state; independent of the distributable OSM graph."""

from datetime import datetime
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class RoadPosition(Base):
    __tablename__ = "road_positions"
    vehicle_id: Mapped[str] = mapped_column(ForeignKey("vehicles.id"), primary_key=True)
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"))
    fleet_id: Mapped[str] = mapped_column(ForeignKey("fleets.id"))
    identity: Mapped[str | None] = mapped_column(String(128))
    sequence: Mapped[int | None] = mapped_column(BigInteger)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime)
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    accuracy_m: Mapped[float | None] = mapped_column(Float)
    watermark_sequence: Mapped[int] = mapped_column(BigInteger, default=-1)
    watermark_captured_at: Mapped[datetime | None] = mapped_column(DateTime)
    usable: Mapped[bool] = mapped_column(Boolean, default=False)
    revision: Mapped[int] = mapped_column(Integer, default=0)


class RoadFixClaim(Base):
    __tablename__ = "road_fix_claims"
    vehicle_id: Mapped[str] = mapped_column(ForeignKey("vehicles.id"), primary_key=True)
    identity: Mapped[str] = mapped_column(String(128), primary_key=True)
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"))
    fleet_id: Mapped[str] = mapped_column(ForeignKey("fleets.id"))


class RoadActive(Base):
    __tablename__ = "road_active"
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    vehicle_id: Mapped[str] = mapped_column(ForeignKey("vehicles.id"), primary_key=True)
    context: Mapped[str] = mapped_column(String(64), primary_key=True)
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"))
    fleet_id: Mapped[str] = mapped_column(ForeignKey("fleets.id"))
    generation: Mapped[str] = mapped_column(String(36))


class RoadJourney(Base):
    __tablename__ = "road_journeys"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    vehicle_id: Mapped[str] = mapped_column(ForeignKey("vehicles.id"), index=True)
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"))
    fleet_id: Mapped[str] = mapped_column(ForeignKey("fleets.id"), index=True)
    binding: Mapped[dict] = mapped_column(JSON)
    binding_hash: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(20), index=True)
    reason: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    lease_token: Mapped[str | None] = mapped_column(String(36))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    prepared_at: Mapped[datetime | None] = mapped_column(DateTime)
    routes: Mapped[list] = mapped_column(JSON, default=list, deferred=True)
    leg_lengths: Mapped[list] = mapped_column(JSON, default=list)
    match_state: Mapped[dict] = mapped_column(JSON, default=dict)
    distance: Mapped[dict | None] = mapped_column(JSON)
    leg: Mapped[int] = mapped_column(Integer, default=0)
    revision: Mapped[int] = mapped_column(Integer, default=0)


class RoadWorkerSlot(Base):
    __tablename__ = "road_worker_slots"
    slot: Mapped[int] = mapped_column(Integer, primary_key=True)
    token: Mapped[str | None] = mapped_column(String(36))
    until: Mapped[datetime | None] = mapped_column(DateTime)
    journey_id: Mapped[str | None] = mapped_column(String(36))


class RoadTenant(Base):
    __tablename__ = "road_tenants"
    fleet_id: Mapped[str] = mapped_column(ForeignKey("fleets.id"), primary_key=True)
    served_at: Mapped[datetime] = mapped_column(DateTime)


class RoadEpoch(Base):
    __tablename__ = "road_epochs"
    kind: Mapped[str] = mapped_column(String(30), primary_key=True)
    subject: Mapped[str] = mapped_column(String(36), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


# SQLite is a development/test lane. PostgreSQL uses database triggers so SQL,
# CBC and other replicas all advance the same durable epochs.
from sqlalchemy import event, inspect
from sqlalchemy.orm import Session


@event.listens_for(Session, "before_flush")
def _sqlite_epochs(db, *args):
    if db.get_bind().dialect.name != "sqlite":
        return
    fields = {
        "users": (
            "role",
            "fleet_id",
            "driver_id",
            "is_active",
            "deleted_at",
            "access_mode",
        ),
        "vehicles": ("fleet_id", "routing_profile", "is_active", "deleted_at"),
        "drivers": ("fleet_id", "deleted_at"),
        "trips": ("driver_id", "vehicle_id", "dest_lat", "dest_lng", "ended_at"),
    }
    for obj in list(db.dirty):
        name = getattr(obj, "__tablename__", "")
        if name in fields and any(
            inspect(obj).attrs[k].history.has_changes() for k in fields[name]
        ):
            from sqlalchemy.dialects.sqlite import insert

            db.execute(
                insert(RoadEpoch)
                .values(kind=name, subject=obj.id, revision=1)
                .on_conflict_do_update(
                    index_elements=["kind", "subject"],
                    set_={"revision": RoadEpoch.revision + 1},
                )
            )
