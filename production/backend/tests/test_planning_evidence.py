from datetime import date, datetime, timedelta, timezone
from sqlalchemy import event
from test_finance_economics import env as env, statement
from app.models.finance_economics import FinanceExpense


def test_energy_priced_from_scoped_receipt_is_not_a_cash_payment(env, monkeypatch):
    from test_finance_charging import tariff, finish, data
    from app import database
    from sqlalchemy.orm import sessionmaker
    from app.services.planning_access import authorize
    from app.services.planning_commands import save
    from app.services.planning_sources import read_days
    from app.schemas.planning import WorkdayCommand

    e = env
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=e.db.get_bind()))
    data(tariff(e))
    data(
        statement(
            e,
            dict(
                asset_id=e.asset.id,
                action_id="fare-with-metered-kwh",
                expected_revision=0,
                mode="manual",
                amount="100",
                energy_kwh="0.8",
                distance_km="10",
            ),
        )
    )
    finish(e)
    scope = authorize(e.db, e.user.id, asset=e.asset.id)
    day = date(2026, 12, 4)
    save(
        e.db,
        scope,
        WorkdayCommand(
            asset_id=e.asset.id,
            action_id="whole-trip-distance",
            expected_revision=0,
            day=day,
            currency="INR",
            all_work_km=10,
            all_distance_complete=True,
            classification="worked",
            earnings_complete=True,
            expenses_complete=True,
            evidence_reference="Driver trip log",
        ),
        "workday",
    )
    result = read_days(
        e.db, scope, day, day, "INR", datetime.now(timezone.utc).replace(tzinfo=None)
    )[0][day]
    assert (result.energy, result.purchases, result.reasons) == (12, 0, set())
    from app.models import FinanceChargingCost

    first = (
        e.db.query(FinanceChargingCost)
        .order_by(FinanceChargingCost.revision.desc())
        .first()
    )
    # Legacy manual receipts can contain a non-finite JSON amount.
    e.db.add(
        FinanceChargingCost(
            partner_id=first.partner_id,
            asset_id=first.asset_id,
            session_id=first.session_id,
            driver_id=first.driver_id,
            user_id=first.user_id,
            local_date=day,
            status="manual",
            revision=first.revision + 1,
            basis=first.basis,
            inputs=first.inputs,
            payment={"amount": "NaN", "currency": "INR"},
        )
    )
    e.db.flush()
    result = read_days(
        e.db, scope, day, day, "INR", datetime.now(timezone.utc).replace(tzinfo=None)
    )[0][day]
    assert result.trips[0][3] is None
    assert "full_work_energy_missing" in result.reasons
    assert "charging_receipt_estimate" not in result.energy_sources

    # A later transfer cannot leave an apparently complete day or disclose the foreign amount.
    e.db.add(
        FinanceChargingCost(
            partner_id=first.partner_id,
            asset_id=first.asset_id,
            session_id=first.session_id,
            driver_id=first.driver_id,
            user_id=e.outsider.id,
            local_date=day,
            status="manual",
            revision=first.revision + 2,
            basis=first.basis,
            inputs=first.inputs,
            payment={"amount": "999", "currency": "INR"},
        )
    )
    e.db.flush()
    result = read_days(
        e.db, scope, day, day, "INR", datetime.now(timezone.utc).replace(tzinfo=None)
    )[0][day]
    assert "receipt_ownership_ambiguous" in result.reasons
    assert result.purchases == 0 and result.cash is None


def test_commercial_reference_assigned_later_does_not_rewrite_prior_payout(env):
    from app.services.planning_sources import read_days
    from app.services.planning_access import authorize
    from app.models.finance import FinanceRideEarnings

    e = env
    day = e.job.completed_at.date()
    e.db.add(
        FinanceRideEarnings(
            partner_id=e.partner.id,
            asset_id=e.asset.id,
            source=e.job.source,
            ride_id="ride-known-later",
            completed_at=e.job.completed_at,
            payout=600,
            source_reference="Documented earnings",
            currency="INR",
            payload_hash="b" * 64,
        )
    )
    e.db.commit()
    as_of = datetime.now(timezone.utc).replace(tzinfo=None)
    from app.models.planning import PlanningRideLink

    e.job.ride_id = "ride-known-later"
    e.db.commit()
    scope = authorize(e.db, e.user.id, asset=e.asset.id)

    def payout(at):
        return read_days(e.db, scope, day, day, "INR", at)[0][day]

    assert payout(as_of).payout == 0
    assert "payout_or_currency_unknown" in payout(as_of).reasons
    linked_at = (
        e.db.query(PlanningRideLink.known_at)
        .filter_by(ride_id="ride-known-later")
        .scalar()
    )
    assert payout(linked_at + timedelta(milliseconds=1)).payout == 600


def test_expense_void_replay_and_currency_corrections_read_latest_before_filters(env):
    from app.services.planning_access import authorize
    from app.services.planning_sources import read_days

    e = env
    e.current[0] = e.user
    day = date(2026, 12, 4)
    sc = authorize(e.db, e.user.id, asset=e.asset.id)
    body = dict(
        asset_id=e.asset.id,
        entry_id="parking-south",
        action_id="parking-paid-revision-one",
        expected_revision=0,
        local_date=str(day),
        currency="INR",
        category="parking",
        amount="40.00",
    )
    uri = "/api/v1/mobile/finance/economics/expenses"

    def post(values):
        response = e.client.post(uri, json=values)
        assert response.status_code == 200, response.text
        return response.json()["data"]["revision"]

    def other(currency, at):
        return read_days(e.db, sc, day, day, currency, at)[0][day].other

    def now():
        return datetime.now(timezone.utc).replace(tzinfo=None)

    assert post(body) == 1
    original = now()
    assert other("INR", original) == 40
    moved = {
        **body,
        "currency": "USD",
        "action_id": "parking-currency-correction",
        "expected_revision": 1,
    }
    assert post(moved) == 2
    second = now()
    assert other("INR", second) == 0 and other("USD", second) == 40
    void = {
        **moved,
        "is_void": True,
        "action_id": "parking-expense-void",
        "expected_revision": 2,
    }
    assert post(void) == post(void) == 3
    assert other("USD", now()) == 0
    assert other("USD", second) == 40 and other("INR", original) == 40


def test_paid_unpaid_deadhead_and_moved_expense_as_known(env):
    from app.services.planning_access import authorize
    from app.services.planning_commands import save
    from app.schemas.planning import WorkdayCommand
    from app.services.planning_sources import read_days
    from app.models import MobileTripSession
    from app.services.finance_completion import enqueue_completion

    e = env
    start = date(2026, 12, 4)
    body = dict(
        asset_id=e.asset.id,
        action_id="paid-fare-december-001",
        expected_revision=0,
        mode="manual",
        amount=600,
        currency="INR",
        distance_km=50,
        energy_cost=30,
    )
    assert statement(e, body).status_code == 200
    second = MobileTripSession(
        user_id=e.user.id,
        driver_id=e.driver.id,
        vehicle_id=e.trip.vehicle_id,
        started_at=datetime(2026, 12, 4, 10),
        ended_at=datetime(2026, 12, 4, 11),
        status="completed",
    )
    e.db.add(second)
    e.db.flush()
    enqueue_completion(
        e.db,
        vehicle_id=second.vehicle_id,
        driver_id=second.driver_id,
        origin="mobile_session",
        origin_id=second.id,
        completed_at=second.ended_at,
    )
    e.db.commit()
    assert (
        e.client.post(
            f"/api/v1/mobile/finance/economics/trips/{second.id}/statement",
            json={
                **body,
                "action_id": "unpaid-run-december-001",
                "mode": "unpaid",
                "amount": None,
                "distance_km": 10,
                "energy_cost": 10,
            },
        ).status_code
        == 200
    )
    scope = authorize(e.db, e.user.id, asset=e.asset.id)
    work = dict(
        asset_id=e.asset.id,
        action_id="workday-december-001",
        expected_revision=0,
        day=start,
        currency="INR",
        classification="worked",
        all_work_km=80,
        all_distance_complete=True,
        deadhead_km=20,
        full_energy_cost=60,
        energy_reference="Meter and charging log",
        earnings_complete=True,
        expenses_complete=True,
        evidence_reference="Driver daily work log",
    )
    save(e.db, scope, WorkdayCommand.model_validate(work), "workday")
    expense = dict(
        partner_id=e.partner.id,
        asset_id=e.asset.id,
        owner_key=e.driver.id,
        entry_id="parking",
        currency="INR",
        category="parking",
        amount=60,
        created_by=e.user.id,
        command_hash="a" * 64,
    )
    for rev, day in [(1, start), (2, start + timedelta(days=4))]:
        e.db.add(
            FinanceExpense(
                **expense,
                revision=rev,
                local_date=day,
                action_id=f"parking-december-{rev}",
                created_at=datetime.now(timezone.utc).replace(tzinfo=None)
                + timedelta(seconds=rev),
            )
        )
    e.db.commit()

    def read(at):
        return read_days(e.db, scope, start, start, "INR", at)[0][start]

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    old = read(now + timedelta(seconds=1.5))
    current = read(now + timedelta(seconds=3))
    assert (old.km, old.payout, old.energy, old.other, old.reasons) == (
        80,
        600,
        60,
        60,
        set(),
    )
    assert (current.other, current.km) == (0, 80)
    save(
        e.db,
        scope,
        WorkdayCommand.model_validate(
            {
                **work,
                "full_energy_cost": None,
                "expected_revision": 1,
                "action_id": "workday-december-002",
            }
        ),
        "workday",
    )
    e.db.commit()
    e.current[0] = e.user
    readback = e.client.get(
        "/api/v1/mobile/finance/planning/workday",
        params={"asset_id": e.asset.id, "day": str(start)},
    )
    assert readback.status_code == 200
    assert readback.json()["data"]["revision"] == 2
    assert "full_work_energy_missing" in read(now + timedelta(seconds=4)).reasons
    # A mixed-author chain cannot make a real in-window cost vanish by moving
    # its latest revision elsewhere. Its amount stays private and yield is unknown.
    e.db.add(
        FinanceExpense(
            **{**expense, "created_by": e.admin.id},
            revision=3,
            local_date=start + timedelta(days=4),
            action_id="admin-parking-move-003",
            created_at=now + timedelta(seconds=5),
        )
    )
    e.db.commit()
    assert "legacy_owner_ambiguous" in read(now + timedelta(seconds=6)).reasons
    from app.models.finance_economics import FinanceDayCoverage

    e.db.add(
        FinanceDayCoverage(
            partner_id=e.partner.id,
            asset_id=e.asset.id,
            owner_key=e.driver.id,
            local_date=start,
            currency="INR",
            revision=1,
            created_by=e.user.id,
            action_id="withdraw-earnings-coverage",
            command_hash="c" * 64,
            payload={"earnings_complete": False, "expenses_complete": True},
            created_at=now + timedelta(seconds=7),
        )
    )
    e.db.flush()
    assert "earnings_coverage_incomplete" in read(now + timedelta(seconds=8)).reasons
    count = []

    def collect(*args):
        count.append(1)

    event.listen(e.db.get_bind(), "before_cursor_execute", collect)
    try:
        read_days(e.db, scope, start - timedelta(days=27), start, "INR", now)
        wide = len(count)
        count.clear()
        read(now)
        assert len(count) == wide <= 9
    finally:
        event.remove(e.db.get_bind(), "before_cursor_execute", collect)
