from datetime import datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy import select, text
from test_finance_economics import env as env, statement
from app.models.programmes import ProgrammePolicy, ProgrammeTrip
from app.services.programme_worker import reconcile
from test_programmes import PREFIX


def prepared(e):
    e.current[0] = e.user
    e.db.add(ProgrammePolicy.demo(e.partner.id, e.asset.id, datetime(2025, 1, 1)))
    e.db.commit()
    answer = statement(
        e,
        dict(
            asset_id=e.asset.id,
            action_id="start",
            expected_revision=0,
            mode="manual",
            amount="50.00",
            distance_km="10",
            energy_kwh="0.2",
        ),
    )
    assert answer.status_code == 200, answer.text
    assert reconcile(e.db, e.partner.id, 10) == 1
    return dict(asset_id=e.asset.id, month="2026-12-01")


def test_meter_reverse_month_cutoff_credit_reopen_and_exports(env):
    e = env
    q = prepared(e)
    claim = dict(
        asset_id=e.asset.id,
        case_id="case",
        month=q["month"],
        evidence_reference="recorded fixture",
    )

    def transition(t, rev, admin=False):
        obj = claim | dict(transition=t, expected_revision=rev, action_id=t + str(rev))
        path = PREFIX + "/credit-cases"
        if admin:
            path = f"/api/v1/admin/finance/programmes/{handle}/credit-cases"
        e.current[0] = e.admin if admin else e.user
        return e.client.post(path, json=obj, params=dict(partner_id=e.partner.id))

    assert transition("draft", 0).status_code == 200
    assert transition("submit", 1).status_code == 200
    assert transition("review", 2).status_code == 403
    cmd = dict(
        asset_id=e.asset.id, expected_revision=0, action_id="sharing-1", granted=True
    )
    handle = e.client.put(PREFIX + "/sharing", json=cmd).json()["data"]["share_id"]
    assert transition("review", 2, True).status_code == 200
    assert transition("issue", 3, True).status_code == 403
    assert transition("sell", 3).status_code == 403
    initial = e.client.get(PREFIX + "/carbon", params=q).json()["data"]
    meter = dict(
        asset_id=e.asset.id,
        trip_id=e.trip.id,
        expected_revision=0,
        action_id="wall",
        receipt_reference="dedicated receipt",
        wall_kwh="2",
        allocation="entire_meter_reading_exclusively_for_this_trip",
    )
    response = e.client.post(PREFIX + "/carbon/meter", json=meter)
    assert response.status_code == 200, response.text
    assert e.client.post(PREFIX + "/carbon/meter", json=meter).json() == response.json()
    assert reconcile(e.db, e.partner.id, 10) == 1
    signed = e.client.get(PREFIX + "/carbon", params=q).json()["data"]
    assert (
        Decimal(signed["grid_kg_co2"]) == Decimal("1.42")
        and Decimal(signed["avoided_kg_co2"]) < 0
    )
    assert (
        e.client.get(
            PREFIX + "/carbon", params=q | dict(as_of=initial["as_of"])
        ).json()["data"]
        == initial
    )
    assert (
        e.client.get(PREFIX + "/credit-cases/case", params=q).json()["data"][
            "current_state"
        ]
        == "evidence_changed"
    )
    assert transition("draft", 3).status_code == 200
    e.trip.started_at -= timedelta(days=7)
    e.trip.ended_at -= timedelta(days=7)
    e.db.commit()
    assert reconcile(e.db, e.partner.id, 10) == 1
    assert (
        e.client.get(PREFIX + "/carbon", params=q).json()["data"]["eligible_trips"] == 0
    )
    assert (
        e.client.get(PREFIX + "/carbon", params=q | dict(month="2026-11-01")).json()[
            "data"
        ]["eligible_trips"]
        == 1
    )
    e.current[0] = e.admin
    url = f"/api/v1/finance/programmes/{handle}/carbon/export"
    p = dict(partner_id=e.partner.id, month="2026-11-01")
    assert e.client.get(url, params=p).status_code == 200
    e.current[0] = e.user
    assert (
        e.client.put(
            PREFIX + "/sharing",
            json=cmd | dict(granted=False, expected_revision=1, action_id="unshare"),
        ).status_code
        == 200
    )
    e.current[0] = e.admin
    assert e.client.get(url, params=p).status_code == 404


def test_physical_service_and_historical_privacy_on_driver_remap(env):
    from app.models import Driver, Vehicle

    e = env
    prepared(e)
    today = datetime.now(timezone.utc).date()
    cmd = dict(
        asset_id=e.asset.id,
        record_key="service",
        action_id="service1",
        expected_revision=0,
        serviced_on=str(today - timedelta(days=90)),
        odometer_km="300",
        service_type="routine",
        source="signed service receipt",
    )
    assert e.client.post(PREFIX + "/services", json=cmd).status_code == 200
    reading = cmd | dict(
        record_key="reading",
        action_id="reading1",
        service_type="odometer_observation",
        serviced_on=str(today),
        odometer_km="3301",
    )
    assert e.client.post(PREFIX + "/services", json=reading).status_code == 200
    assert (
        e.client.post(
            PREFIX + "/services",
            json=reading | dict(action_id="bad", expected_revision=1, odometer_km="10"),
        ).status_code
        == 422
    )
    q = dict(asset_id=e.asset.id, month="2026-12-01")
    assert (
        e.client.get(PREFIX + "/summary", params=q).json()["data"]["maintenance"][
            "state"
        ]
        == "overdue"
    )
    v = e.db.get(Vehicle, e.trip.vehicle_id)
    v.safety_hold_reason = "reported_battery_fault"
    replacement = Driver(
        full_name="Next", driver_code="NEXT-PROGRAMME", fleet_id=e.driver.fleet_id
    )
    e.db.add(replacement)
    e.db.flush()
    e.asset.operational_driver_id = e.outsider.driver_id = replacement.id
    e.db.commit()
    old = e.client.get(PREFIX + "/summary", params=q).json()["data"]
    assert (
        old["carbon"]["eligible_trips"] == 1
        and old["maintenance"]["state"] == "unknown"
    )
    e.current[0] = e.outsider
    current = e.client.get(PREFIX + "/summary", params=q).json()["data"]
    assert (
        current["maintenance"]["state"] == "fault"
        and current["carbon"]["eligible_trips"] == 0
    )
    assert (
        e.client.post(
            PREFIX + "/services",
            json=reading | dict(action_id="void", expected_revision=1, is_void=True),
        ).status_code
        == 200
    )
    assert (
        e.client.get(PREFIX + "/summary", params=q).json()["data"]["maintenance"][
            "state"
        ]
        == "fault"
    )


def test_indexed_finance_revision_invalidates_both_intervals(env):
    from app.models import MobileTripSession
    from app.services.finance_completion import enqueue_completion
    from app.services.finance_ingest import import_records
    from app.services.finance_access import FinanceScope

    e = env
    prepared(e)
    next_trip = MobileTripSession(
        vehicle_id=e.trip.vehicle_id,
        user_id=e.user.id,
        driver_id=e.driver.id,
        started_at=e.trip.started_at + timedelta(days=1),
        ended_at=e.trip.ended_at + timedelta(days=1),
        status="completed",
    )
    e.db.add(next_trip)
    e.db.flush()
    enqueue_completion(
        e.db,
        vehicle_id=next_trip.vehicle_id,
        driver_id=e.driver.id,
        origin="mobile_session",
        origin_id=next_trip.id,
        completed_at=next_trip.ended_at,
    )
    e.db.commit()
    reconcile(e.db, e.partner.id, 10)

    def event(stamp):
        data = dict(
            asset_id=e.asset.external_asset_id,
            event_id="same-event",
            event_at=stamp.isoformat() + "Z",
            speed=15,
        )
        import_records(
            e.db,
            FinanceScope(e.admin.id, e.partner.id, is_admin=True),
            e.asset.source,
            [data],
            {},
            preview=False,
        )
        e.db.commit()

    event(e.trip.started_at + timedelta(seconds=8))
    assert reconcile(e.db, e.partner.id, 10) == 1
    event(next_trip.started_at + timedelta(seconds=8))
    assert set(e.db.scalars(select(ProgrammeTrip.trip_id).filter_by(pending=True))) == {
        e.trip.id,
        next_trip.id,
    }
    assert reconcile(e.db, e.partner.id, 10) == 2
    plan = e.db.execute(
        text(
            "EXPLAIN QUERY PLAN SELECT job_id FROM programme_trips WHERE partner_id='p' AND asset_id='a' AND started_at BETWEEN 'a' AND 'b'"
        )
    ).all()
    assert "ix_programme_asset_time" in str(plan)
