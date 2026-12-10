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


def test_live_snapshot_does_not_materialize_every_historical_telemetry_object(db_session,live_connections,monkeypatch):
    from sqlalchemy import event
    from datetime import timedelta
    from app.models import Telemetry
    from app.services.live_intelligence import live_map_context
    _,_,_,point,user,driver=live_connections
    now=datetime.utcnow()
    db_session.bulk_insert_mappings(Telemetry,[dict(vehicle_id=point['vehicle_id'],driver_id=driver.id,recorded_at=now-timedelta(seconds=i),soc=10,current=1,battery_voltage=50,speed=0,temp_max=30,soh=90,lat=21.1,lng=72.8) for i in range(101)])
    db_session.commit();loaded=[]
    monkeypatch.setattr('app.services.live_intelligence.load_live_points_for_drivers',lambda ids:{})
    def observe(session,instance):
        if isinstance(instance,Telemetry):loaded.append(instance.id)
    event.listen(db_session,'loaded_as_persistent',observe)
    try:result=live_map_context(db_session,user,driver.id)
    finally:event.remove(db_session,'loaded_as_persistent',observe)
    assert len(result['vehicle_points'])==1 and result['low_soc_zones'][0]['sample_count']==101
    assert result['frequent_stop_zones'][0]['sample_count']==101
    assert len(loaded)<=1
