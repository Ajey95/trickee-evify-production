from datetime import datetime, timedelta
import pytest
from app.models import User, Fleet, Vehicle, Driver, MobileTripSession
from app.models.finance import (
    FinancePartner,
    FinanceAsset,
    FinanceEarningsOutbox,
    FinanceRideEarnings,
)


@pytest.fixture
def enrolled(db_session):
    f = Fleet(name="Test", city="Test")
    p = FinancePartner(name="Finance")
    db_session.add_all([f, p])
    db_session.flush()
    d = Driver(fleet_id=f.id, driver_code="D", full_name="Driver")
    v = Vehicle(fleet_id=f.id, vehicle_code="EV1")
    u = User(email="driver@test.com", full_name="Driver", role="driver")
    db_session.add_all([d, v, u])
    db_session.flush()
    u.driver_id = d.id
    a = FinanceAsset(
        partner_id=p.id,
        source="undecided",
        external_asset_id="EV1",
        operational_vehicle_id=v.id,
        operational_driver_id=d.id,
        enrollment_active=True,
        enrolled_at=datetime(2026, 1, 1),
    )
    db_session.add(a)
    db_session.commit()
    return db_session, p, a, u, d, v


def test_completion_is_durable_idempotent_and_source_is_blocked(enrolled):
    from app.services.finance_completion import enqueue_completion, collect_job

    db, p, a, u, d, v = enrolled
    at = datetime(2026, 11, 26, 12)
    jobs = enqueue_completion(
        db,
        vehicle_id=v.id,
        driver_id=d.id,
        origin="mobile_session",
        origin_id="trip1",
        completed_at=at,
        ride_id="ride1",
    )
    db.commit()
    again = enqueue_completion(
        db,
        vehicle_id=v.id,
        driver_id=d.id,
        origin="mobile_session",
        origin_id="trip1",
        completed_at=at,
        ride_id="ride1",
    )
    assert len(jobs) == 1 and again[0].id == jobs[0].id
    collect_job(db, jobs[0].id, now=at)
    assert (
        jobs[0].status == "manual_required"
        and jobs[0].last_error == "provider_not_selected"
    )
    assert db.query(FinanceRideEarnings).count() == 0


def test_completion_rollback_has_no_event(enrolled):
    from app.services.finance_completion import enqueue_completion

    db, p, a, u, d, v = enrolled
    enqueue_completion(
        db,
        vehicle_id=v.id,
        driver_id=d.id,
        origin="mobile_session",
        origin_id="rolledback",
        completed_at=datetime(2026, 11, 26),
    )
    db.rollback()
    assert db.query(FinanceEarningsOutbox).count() == 0


def test_unenrolled_trip_does_not_enter_finance(enrolled):
    from app.services.finance_completion import enqueue_completion

    db, p, a, u, d, v = enrolled
    a.enrollment_active = False
    db.commit()
    assert (
        enqueue_completion(
            db,
            vehicle_id=v.id,
            driver_id=d.id,
            origin="mobile_session",
            origin_id="t2",
            completed_at=datetime(2026, 11, 26),
        )
        == []
    )


def test_worker_accepts_one_effective_bill_on_retry(enrolled):
    from app.services.finance_completion import enqueue_completion, collect_job

    db, p, a, u, d, v = enrolled
    at = datetime(2026, 11, 26)
    job = enqueue_completion(
        db,
        vehicle_id=v.id,
        driver_id=d.id,
        origin="mobile_session",
        origin_id="t3",
        completed_at=at,
        ride_id="ride3",
    )[0]
    db.commit()

    def connector(ride):
        return {
            "ride_id": ride,
            "completed_at": "2026-11-26T00:00:00Z",
            "payout": "100",
            "source_reference": "test:bill",
        }

    collect_job(db, job.id, now=at, connector=connector)
    collect_job(db, job.id, now=at, connector=connector)
    assert db.query(FinanceRideEarnings).count() == 1
    assert job.status == "collected"


def test_worker_pending_retries_and_paused_partner(enrolled):
    from app.services.finance_completion import (
        enqueue_completion,
        collect_job,
        BillPending,
    )

    db, p, a, u, d, v = enrolled
    now = datetime(2026, 11, 26)
    job = enqueue_completion(
        db,
        vehicle_id=v.id,
        driver_id=d.id,
        origin="mobile_session",
        origin_id="t4",
        completed_at=now,
        ride_id="ride4",
    )[0]
    db.commit()

    def pending(_):
        raise BillPending()

    collect_job(db, job.id, now=now, connector=pending)
    assert job.status == "awaiting_bill" and job.next_attempt_at == now + timedelta(
        minutes=1
    )
    p.is_active = False
    db.commit()
    collect_job(
        db,
        job.id,
        now=now + timedelta(minutes=2),
        connector=lambda _: pytest.fail("disabled partner fetched"),
    )
    assert db.query(FinanceRideEarnings).count() == 0
