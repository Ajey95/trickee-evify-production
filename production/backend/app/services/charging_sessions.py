"""Operational charging state shared by driver actions, recovery and finance."""

from sqlalchemy import update

from app.models import Driver, MobileChargingSession


def charging_status(row):
    if (row.context or {}).get("cancelled_at"):
        return "cancelled"
    return "completed" if row.ended_at else "active"


def not_cancelled():
    return MobileChargingSession.context["cancelled_at"].as_string().is_(None)


def open_charging():
    return MobileChargingSession.ended_at.is_(None) & not_cancelled()


def lock_charging_driver(db, driver_id):
    # Serialize start, end and cancellation on an existing row. SQLite ignores
    # FOR UPDATE, so acquire its writer lock before checking session state.
    if db.get_bind().dialect.name == "sqlite":
        db.execute(
            update(Driver)
            .where(Driver.id == driver_id)
            .values(updated_at=Driver.updated_at)
        )
    else:
        db.query(Driver.id).filter_by(id=driver_id).with_for_update().one()
