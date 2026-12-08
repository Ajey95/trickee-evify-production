from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class VehicleSafetyFaultEvent(Base):
    __tablename__ = "vehicle_safety_fault_events"

    vehicle_id: Mapped[str] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), primary_key=True)
    observation_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime)
    latched_at: Mapped[datetime] = mapped_column(DateTime)
    reason: Mapped[str] = mapped_column(String(80))


class NotificationDispatchWindow(Base):
    __tablename__ = "notification_dispatch_windows"

    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id", ondelete="CASCADE"), primary_key=True)
    vehicle_id: Mapped[str] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), primary_key=True)
    alert_type: Mapped[str] = mapped_column(String(50), primary_key=True)
    suppress_until: Mapped[datetime] = mapped_column(DateTime)
