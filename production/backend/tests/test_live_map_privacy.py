import asyncio
from datetime import datetime

import pytest
from sqlalchemy.orm import sessionmaker

from app.models import Driver, Fleet, User, Vehicle
from app.services.ws_manager import ConnectionManager, ConnectionScope


class Socket:
    def __init__(self):
        self.messages = []

    async def accept(self):
        pass

    async def send_json(self, payload):
        self.messages.append(payload)


@pytest.fixture
def live_connections(db_session, monkeypatch):
    fleet = Fleet(name="Live map fixture", city="Surat")
    driver = Driver(fleet=fleet, driver_code="MAP", full_name="Driver")
    vehicle = Vehicle(fleet=fleet, vehicle_code="MAP")
    user = User(email="live@example.test", full_name="Operator", role="fleet_operator", fleet=fleet)
    db_session.add_all([driver, vehicle, user])
    db_session.commit()
    monkeypatch.setattr("app.services.ws_manager.SessionLocal", sessionmaker(bind=db_session.get_bind()), raising=False)
    scope = ConnectionScope(user.id, user.role, fleet.id, None, driver.id)
    point = {
        "vehicle_id": vehicle.id, "driver_id": driver.id, "fleet_id": fleet.id,
        "lat": 21.1, "lng": 72.8, "recorded_at": datetime.utcnow().isoformat(),
        "household_budget": {"monthly_amount": 999}, "payment": {"amount": 123},
    }
    return ConnectionManager(), Socket(), scope, point, user, driver


def test_vehicle_point_omits_finance_fields(live_connections):
    manager, socket, scope, point, _, _ = live_connections

    async def publish():
        await manager.connect(socket, scope)
        await manager.broadcast_vehicle_point(point)

    asyncio.run(publish())
    assert len(socket.messages) == 1
    assert set(socket.messages[0]["data"]) == {"vehicle_id", "driver_id", "lat", "lng", "recorded_at"}


@pytest.mark.parametrize("change", ["deleted_user", "finance_role", "driver_transfer"])
def test_connected_client_loses_live_points_after_scope_change(db_session, live_connections, change):
    manager, socket, scope, point, user, driver = live_connections

    async def publish():
        await manager.connect(socket, scope)
        await manager.broadcast_vehicle_point(point)
        if change == "deleted_user":
            user.deleted_at = datetime.utcnow()
        elif change == "finance_role":
            user.role = "finance_partner"
        else:
            driver.fleet = Fleet(name="Other fixture", city="Surat")
        db_session.commit()
        await manager.broadcast_vehicle_point(point)

    asyncio.run(publish())
    assert len(socket.messages) == 1


def test_snapshot_rechecks_role_and_selected_driver_scope(db_session, live_connections, monkeypatch):
    from fastapi import HTTPException
    from app.routers import ws

    _, _, scope, _, user, driver = live_connections
    monkeypatch.setattr(ws, "SessionLocal", sessionmaker(bind=db_session.get_bind()))
    assert ws._live_snapshot(scope)["vehicle_points"] == []
    driver.fleet = Fleet(name="New owner fixture", city="Surat")
    db_session.commit()
    with pytest.raises(HTTPException) as exc:
        ws._live_snapshot(scope)
    assert exc.value.status_code == 403
    user.role = "finance_partner"
    db_session.commit()
    assert ws._live_snapshot(scope) is None
