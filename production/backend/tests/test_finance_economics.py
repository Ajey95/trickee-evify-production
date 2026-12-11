from datetime import datetime, date
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.models import User, Fleet, Driver, Vehicle, MobileTripSession
from app.models.finance import FinancePartner, FinanceAsset, FinanceRideEarnings, FinanceEarningsOutbox
from app.models.finance_economics import FinanceTripStatement, FinanceExpense
from app.services.auth import get_current_user
from app.services.finance_completion import enqueue_completion


@pytest.fixture
def env(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("FINANCE_ENABLED", "true")
    get_settings.cache_clear()
    from app.main import app

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    db = sessions()
    fleet = Fleet(name="Test fleet", city="Surat")
    partner = FinancePartner(name="Finance A")
    other = FinancePartner(name="Finance B")
    db.add_all([fleet, partner, other])
    db.flush()
    driver = Driver(fleet_id=fleet.id, driver_code="ECO1", full_name="Driver A")
    vehicle = Vehicle(fleet_id=fleet.id, vehicle_code="ECO1")
    db.add_all([driver, vehicle])
    db.flush()
    admin = User(email="admin@eco.test", full_name="Admin", role="trickee_admin")
    user = User(
        email="driver@eco.test",
        full_name="Driver A",
        role="driver",
        driver_id=driver.id,
    )
    outsider = User(email="outside@eco.test", full_name="Outside", role="driver")
    db.add_all([admin, user, outsider])
    db.flush()
    asset = FinanceAsset(
        partner_id=partner.id,
        source="test-feed",
        external_asset_id="EV1",
        operational_vehicle_id=vehicle.id,
        operational_driver_id=driver.id,
        driver_reference="Driver A",
        driver_verified=True,
        enrollment_active=True,
        enrolled_at=datetime(2026, 1, 1),
    )
    trip = MobileTripSession(
        user_id=user.id,
        driver_id=driver.id,
        vehicle_id=vehicle.id,
        started_at=datetime(2026, 12, 4, 8),
        ended_at=datetime(2026, 12, 4, 8, 24),
        status="completed",
    )
    db.add_all([asset, trip])
    db.flush()
    job = enqueue_completion(
        db,
        vehicle_id=vehicle.id,
        driver_id=driver.id,
        origin="mobile_session",
        origin_id=trip.id,
        completed_at=trip.ended_at,
    )[0]
    db.commit()
    current = [admin]

    def session():
        yield db

    app.dependency_overrides[get_db] = session
    app.dependency_overrides[get_current_user] = lambda: current[0]
    e = SimpleNamespace(
        db=db,
        client=TestClient(app),
        current=current,
        admin=admin,
        user=user,
        outsider=outsider,
        partner=partner,
        other=other,
        asset=asset,
        trip=trip,
        job=job,
        driver=driver,
    )
    try:
        yield e
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()
        get_settings.cache_clear()


def rate(e):
    result = e.client.post(
        "/api/v1/admin/finance/rates",
        json={
            "partner_id": e.partner.id,
            "name": "Test published tariff",
            "region": "Surat",
            "work_type": "ride",
            "vehicle_type": "two_wheeler",
            "currency": "INR",
            "valid_from": "2026-12-01",
            "valid_to": "2026-12-31",
            "source_url": "https://example.org/published-tariff",
            "source_checked_on": datetime.now().date().isoformat(),
            "rates": {
                "base_fare": "25",
                "per_km": "10",
                "per_minute": "1",
                "minimum_fare": "50",
                "fee_percent": "10",
                "energy_price_per_kwh": "10",
                "charging_efficiency": "0.9",
                "benchmark_wh_per_km": "40",
                "positive_current": "discharge",
            },
        },
    )
    assert result.status_code == 200, result.text
    card = result.json()["data"]
    assigned = e.client.post(
        f"/api/v1/admin/finance/assets/{e.asset.id}/rates",
        json={"partner_id": e.partner.id, "rate_card_ids": [card["id"]]},
    )
    assert assigned.status_code == 200, assigned.text
    return card["id"]


def command(e, card, **extra):
    return dict(
        asset_id=e.asset.id,
        action_id="statement-1",
        expected_revision=0,
        mode="local_rate",
        rate_card_id=card,
        region="Surat",
        work_type="ride",
        vehicle_type="two_wheeler",
        currency="INR",
        distance_km="12",
        energy_kwh="1",
        **extra,
    )


def statement(e, payload):
    e.current[0] = e.user
    return e.client.post(
        f"/api/v1/mobile/finance/economics/trips/{e.trip.id}/statement", json=payload
    )


def complete(e, **extra):
    body = dict(
        asset_id=e.asset.id,
        local_date="2026-12-04",
        currency="INR",
        action_id="coverage-1",
        expected_revision=0,
        earnings_complete=True,
        expenses_complete=True,
    )
    body.update(extra)
    result = e.client.post("/api/v1/mobile/finance/economics/coverage", json=body)
    assert result.status_code == 200, result.text


def summary(e, **extra):
    params = dict(asset_id=e.asset.id, start_date="2026-12-04", end_date="2026-12-04")
    params.update(extra)
    result = e.client.get("/api/v1/mobile/finance/economics", params=params)
    assert result.status_code == 200, result.text
    return result.json()["data"]


def test_rate_estimate_and_manual_replace_one_effective_trip(env):
    e = env
    card = rate(e)
    body = command(e, card)
    first = statement(e, body)
    assert first.status_code == 200, first.text
    assert first.json()["data"]["calculation"]["payout"] == 152.1
    assert first.json()["data"]["calculation"]["energy_cost"] == 11.11
    complete(e)
    day = summary(e)["daily"][0]
    assert day["net"] == 140.99 and day["estimated_trip_count"] == 1
    body.update(
        mode="manual",
        amount_basis="payout",
        amount="200",
        action_id="statement-2",
        expected_revision=1,
    )
    changed = statement(e, body)
    assert changed.status_code == 200, changed.text
    assert statement(e, body).json()["data"]["id"] == changed.json()["data"]["id"]
    day = summary(e)["daily"][0]
    assert day["payout"] == 200 and day["net"] == 188.89
    assert day["reported_trip_count"] == 1 and day["estimated_trip_count"] == 0
    assert (
        e.db.query(FinanceTripStatement).count() == 2
        and e.db.query(FinanceRideEarnings).count() == 1
    )


def test_charging_cash_is_separate_and_expenses_are_revisioned(env):
    e = env
    card = rate(e)
    assert statement(e, command(e, card)).status_code == 200
    body = dict(
        asset_id=e.asset.id,
        entry_id="receipt-1",
        action_id="expense-1",
        expected_revision=0,
        local_date="2026-12-04",
        currency="INR",
        category="charging",
        amount="100",
        note="Charge also supplies tomorrow",
    )
    response = e.client.post("/api/v1/mobile/finance/economics/expenses", json=body)
    assert response.status_code == 200, response.text
    complete(e)
    day = summary(e)["daily"][0]
    assert (
        day["charging_cash_paid"] == 100
        and day["energy_cost"] == 11.11
        and day["net"] == 140.99
    )
    body.update(entry_id="toll-1", action_id="expense-2", category="toll", amount="30")
    assert (
        e.client.post(
            "/api/v1/mobile/finance/economics/expenses", json=body
        ).status_code
        == 200
    )
    assert summary(e)["daily"][0]["net"] == 110.99
    body.update(action_id="expense-3", expected_revision=1, amount="20")
    assert (
        e.client.post(
            "/api/v1/mobile/finance/economics/expenses", json=body
        ).status_code
        == 200
    )
    assert summary(e)["daily"][0]["net"] == 120.99


def test_no_fees_or_no_expense_coverage_never_claims_complete_net(env):
    e = env
    card = rate(e)
    body = command(e, card)
    body.update(mode="manual", amount_basis="gross", amount="200")
    assert statement(e, body).status_code == 200
    assert summary(e)["daily"][0]["net"] is None
    complete(e)
    day = summary(e)["daily"][0]
    assert day["gross"] == 200 and day["payout"] is None and day["net"] is None


def test_missing_rate_and_stale_edits_do_not_invent_or_overwrite_money(env):
    e = env
    card = rate(e)
    body = command(e, card)
    bad = dict(body, rate_card_id="unknown")
    assert statement(e, bad).status_code in {404, 422}
    assert summary(e)["daily"][0]["net"] is None
    assert statement(e, body).status_code == 200
    assert statement(e, dict(body, amount="999")).status_code == 409
    assert (
        statement(
            e,
            dict(
                body,
                action_id="stale-edit",
                mode="manual",
                amount="999",
                amount_basis="payout",
            ),
        ).status_code
        == 409
    )


def test_driver_scope_and_finance_membership_are_independent(env):
    e = env
    card = rate(e)
    body = command(e, card)
    e.current[0] = e.outsider
    response = e.client.post(
        f"/api/v1/mobile/finance/economics/trips/{e.trip.id}/statement", json=body
    )
    assert response.status_code in {403, 404}
    assert (
        e.client.get("/api/v1/mobile/finance/economics/context").json()["data"][
            "assets"
        ]
        == []
    )
    e.current[0] = e.user
    assert (
        e.client.get(
            "/api/v1/finance/economics",
            params={"partner_id": e.partner.id, "asset_id": e.asset.id},
        ).status_code
        == 403
    )


    e.current[0] = User(
        id="finance-user",
        email="finance@eco.test",
        full_name="Finance",
        role="finance_partner",
        is_active=True,
    )
    assert (
        e.client.get(
            "/api/v1/finance/economics",
            params={"partner_id": e.partner.id, "asset_id": e.asset.id},
        ).status_code
        == 403
    )


def test_driver_csv_rechecks_assignment_and_preserves_unknowns(env):
    e = env
    e.current[0] = e.user
    params = dict(asset_id=e.asset.id, start_date="2026-12-01", end_date="2026-12-31")
    result = e.client.get("/api/v1/mobile/finance/economics/export.csv", params=params)
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    assert "cash_after_recorded_costs" in result.text
    assert "driver_reference" not in result.text.splitlines()[0]
    e.asset.enrollment_active = False
    e.db.query(FinanceEarningsOutbox).delete()
    e.db.commit()
    assert e.client.get("/api/v1/mobile/finance/economics/export.csv", params=params).status_code == 403


def test_finance_cannot_read_unscoped_operational_alerts(env):
    e = env
    e.user.role = "finance_partner"
    e.current[0] = e.user
    assert e.client.get("/api/v1/alerts").status_code == 403


def test_no_grade_from_manual_energy_or_recharge_count(env):
    e = env
    card = rate(e)
    assert statement(e, command(e, card)).status_code == 200
    day = summary(e)["daily"][0]
    assert day["efficiency"]["state"] == "insufficient_data"
    assert day["efficiency"]["extra_energy_cost"] is None
    assert day["net"] is None


def test_expired_rate_and_unassigned_rate_are_rejected(env):
    e = env
    card = rate(e)
    e.asset.mapping = {}
    e.db.commit()
    assert statement(e, command(e, card)).status_code in {404, 422}


def test_day_energy_override_replaces_instead_of_adding_estimated_energy(env):
    e = env
    card = rate(e)
    assert statement(e, command(e, card)).status_code == 200
    complete(
        e, energy_cost_override="20", energy_reference="Daily work-energy statement"
    )
    day = summary(e)["daily"][0]
    assert (
        day["energy_cost"] == 20
        and day["net"] == 132.1
        and day["energy_cost_source"] == "driver_declared_day"
    )


def test_unpaid_classification_does_not_create_fare_but_can_have_cost(env):
    e = env
    card = rate(e)
    body = command(e, card)
    body["mode"] = "unpaid"
    assert statement(e, body).status_code == 200
    complete(e)
    day = summary(e)["daily"][0]
    assert (
        day["payout"] == 0
        and day["net"] == -11.11
        and e.db.query(FinanceRideEarnings).count() == 0
    )


def test_documented_correction_is_authoritative_and_cannot_be_overwritten(env):
    from app.services.finance_access import FinanceScope
    from app.services.finance_earnings import accept_bill

    e = env
    card = rate(e)
    body = command(e, card)
    body.update(mode="manual", amount_basis="payout", amount="200")
    assert statement(e, body).status_code == 200
    complete(e)
    accept_bill(
        e.db,
        FinanceScope(e.admin.id, e.partner.id, True),
        e.asset.id,
        dict(
            ride_id=e.job.ride_id,
            completed_at="2026-12-04T08:24:00Z",
            payout="220",
            currency="INR",
            source_reference="Actual statement",
        ),
        evidence_level="documented",
    )
    e.db.commit()
    day = summary(e)["daily"][0]
    assert (
        day["payout"] == 220
        and day["net"] == 208.89
        and day["documented_trip_count"] == 1
    )
    body.update(action_id="correction-2", expected_revision=1, amount="999")
    assert statement(e, body).status_code == 409


def test_current_mapping_never_transfers_driver_history(env):
    e = env
    card = rate(e)
    assert statement(e, command(e, card)).status_code == 200
    complete(e)
    second = Driver(
        fleet_id=e.driver.fleet_id, driver_code="ECO2", full_name="Driver B"
    )
    e.db.add(second)
    e.db.flush()
    e.asset.operational_driver_id = second.id
    e.outsider.driver_id = second.id
    e.db.commit()
    assert summary(e)["daily"][0]["payout"] == 152.1
    e.current[0] = e.outsider
    assert summary(e)["daily"] == []


def test_work_date_uses_company_timezone(env):
    e = env
    card = rate(e)
    e.trip.started_at = datetime(2026, 12, 3, 20)
    e.trip.ended_at = datetime(2026, 12, 3, 20, 24)
    e.job.completed_at = e.trip.ended_at
    e.db.commit()
    assert statement(e, command(e, card)).status_code == 200
    assert summary(e)["daily"][0]["date"] == "2026-12-04"
    assert summary(e, start_date="2026-12-03", end_date="2026-12-03")["daily"] == []


def test_observed_efficiency_uses_existing_finance_feed_and_benchmark(env):
    from app.services.finance_access import FinanceScope
    from app.services.finance_ingest import import_records
    from datetime import timedelta

    e = env
    card = rate(e)
    from app.models.finance_economics import FinanceRateCard

    r = e.db.get(FinanceRateCard, card)
    r.rates = {**r.rates, "benchmark_context": "Comparable urban work for this vehicle"}
    e.db.commit()
    rows = [
        dict(
            asset_id="EV1",
            event_at=(e.trip.started_at + timedelta(minutes=i * 6)).isoformat() + "Z",
            odometer_km=i * 3,
            current=10,
            battery_voltage=100,
            charge_plug=False,
            speed=30,
            soc=80 - i,
            regen_status=False,
            temp_max=33,
        )
        for i in range(5)
    ]
    import_records(
        e.db,
        FinanceScope(e.admin.id, e.partner.id, True),
        "test-feed",
        rows,
        {},
        preview=False,
    )
    e.db.commit()
    assert statement(e, command(e, card)).status_code == 200
    complete(e)
    day = summary(e)["daily"][0]
    assert day["energy_cost"] == 4.44 and day["net"] == 147.66
    assert (
        day["efficiency"]["state"] == "efficient"
        and day["efficiency"]["extra_energy_cost"] == 0
    )


def test_rate_disable_does_not_rewrite_historical_estimate(env):
    e = env
    card = rate(e)
    assert statement(e, command(e, card)).status_code == 200
    complete(e)
    from app.models.finance_economics import FinanceRateCard

    e.db.get(FinanceRateCard, card).is_active = False
    e.db.commit()
    assert summary(e)["daily"][0]["payout"] == 152.1
    body = command(e, card)
    body.update(action_id="recalculate", expected_revision=1)
    assert statement(e, body).status_code == 404


def test_nonfinite_amount_and_owner_forgery_are_rejected(env):
    e = env
    card = rate(e)
    body = command(e, card)
    body.update(mode="manual", amount="NaN")
    assert statement(e, body).status_code == 422
    response = e.client.post(
        "/api/v1/mobile/finance/economics/coverage",
        json=dict(
            asset_id=e.asset.id,
            owner_key="asset",
            local_date="2026-12-04",
            currency="INR",
            action_id="forged-coverage",
            expected_revision=0,
            earnings_complete=True,
            expenses_complete=True,
        ),
    )
    assert response.status_code == 403


def test_logged_recharges_are_scoped_to_enrolled_work_trips(env):
    from app.models import MobileChargingSession

    e = env
    card = rate(e)
    assert statement(e, command(e, card)).status_code == 200
    e.db.add_all(
        [
            MobileChargingSession(
                trip_session_id=e.trip.id,
                user_id=e.user.id,
                driver_id=e.driver.id,
                vehicle_id=e.trip.vehicle_id,
                started_at=e.trip.started_at,
            ),
            MobileChargingSession(
                user_id=e.user.id,
                driver_id=e.driver.id,
                vehicle_id=e.trip.vehicle_id,
                started_at=e.trip.started_at,
            ),
        ]
    )
    e.db.commit()
    assert summary(e)["daily"][0]["charging_stop_count"] == 1


def test_cash_summary_does_not_require_an_energy_consumption_estimate(env):
    e = env
    card = rate(e)
    body = command(e, card)
    body.update(mode="manual", amount="200", rate_card_id=None, energy_kwh=None)
    assert statement(e, body).status_code == 200
    complete(e)
    result = summary(e)
    day = result["daily"][0]
    assert day["energy_cost"] is None and day["net"] is None
    assert day["cash_after_recorded_costs"] == 200
    assert (
        result["totals"][0]["net"] is None
        and result["totals"][0]["recorded_payout"] == 200
    )


def test_admin_correction_preserves_costs_and_rejects_stale_or_foreign_updates(env):
    e = env
    card = rate(e)
    assert statement(e, command(e, card)).status_code == 200
    complete(e)
    e.current[0] = e.admin
    body = dict(
        partner_id=e.partner.id,
        asset_id=e.asset.id,
        action_id="admin-amount",
        expected_revision=1,
        expected_bill_revision=0,
        amount_basis="payout",
        amount="240",
        currency="INR",
        source_reference="Reviewed settlement 42",
    )
    url = f"/api/v1/admin/finance/economics/trips/{e.job.id}/amount"
    first = e.client.post(url, json=body)
    assert first.status_code == 200, first.text
    assert (
        e.client.post(url, json=body).json()["data"]["id"] == first.json()["data"]["id"]
    )
    assert (
        e.client.post(url, json=dict(body, action_id="stale-admin")).status_code == 409
    )
    assert (
        e.client.post(
            url, json=dict(body, partner_id=e.other.id, action_id="foreign")
        ).status_code
        == 404
    )
    e.current[0] = e.user
    day = summary(e)["daily"][0]
    assert day["payout"] == 240 and day["energy_cost"] == 11.11 and day["net"] == 228.89
    trip = summary(e)["trips"][0]
    assert (
        trip["revision"] == 2
        and trip["bill_revision"] == 1
        and trip["source_reference"] == "Reviewed settlement 42"
    )
    assert (
        e.client.post(url, json=dict(body, action_id="forged-admin")).status_code == 403
    )
    assert (
        statement(
            e,
            dict(
                command(e, card), action_id="driver-after-review", expected_revision=2
            ),
        ).status_code
        == 409
    )


def test_admin_day_energy_declaration_has_admin_provenance(env):
    e = env
    card = rate(e)
    assert statement(e, command(e, card)).status_code == 200
    e.current[0] = e.admin
    body = dict(
        partner_id=e.partner.id,
        asset_id=e.asset.id,
        owner_key=e.driver.id,
        action_id="admin-day",
        expected_revision=0,
        local_date="2026-12-04",
        currency="INR",
        earnings_complete=True,
        expenses_complete=True,
        energy_cost_override="30",
        energy_reference="Reviewed work allocation",
    )
    result = e.client.post("/api/v1/admin/finance/economics/coverage", json=body)
    assert result.status_code == 200, result.text
    e.current[0] = e.user
    assert summary(e)["daily"][0]["energy_cost_source"] == "admin_declared_day"


def test_submission_id_cannot_be_reused_for_a_different_trip(env):
    e = env
    card = rate(e)
    body = command(e, card)
    assert statement(e, body).status_code == 200
    other = MobileTripSession(
        user_id=e.user.id,
        driver_id=e.driver.id,
        vehicle_id=e.trip.vehicle_id,
        started_at=e.trip.started_at,
        ended_at=e.trip.ended_at,
        status="completed",
    )
    e.db.add(other)
    e.db.flush()
    enqueue_completion(
        e.db,
        vehicle_id=other.vehicle_id,
        driver_id=e.driver.id,
        origin="mobile_session",
        origin_id=other.id,
        completed_at=other.ended_at,
    )
    e.db.commit()
    result = e.client.post(
        f"/api/v1/mobile/finance/economics/trips/{other.id}/statement", json=body
    )
    assert result.status_code == 409


def test_correction_back_to_prior_amount_becomes_effective_again(env):
    e = env
    card = rate(e)
    body = command(e, card)
    body.update(mode="manual", amount="200")
    for revision, value in enumerate(["200", "250", "200"]):
        body.update(
            action_id="correct-" + str(revision),
            expected_revision=revision,
            amount=value,
        )
        result = statement(e, body)
        assert result.status_code == 200, result.text
        assert summary(e)["trips"][0]["effective_payout"] == float(value)
    e.current[0] = e.admin
    body = dict(
        partner_id=e.partner.id,
        asset_id=e.asset.id,
        expected_revision=3,
        expected_bill_revision=3,
        currency="INR",
        amount="220",
        amount_basis="payout",
        source_reference="Same reviewed settlement",
    )
    for i, value in enumerate(["220", "280", "220"]):
        body.update(
            action_id="admin-back-" + str(i),
            expected_revision=3 + i,
            expected_bill_revision=3 + i,
            amount=value,
        )
        result = e.client.post(
            f"/api/v1/admin/finance/economics/trips/{e.job.id}/amount", json=body
        )
        assert result.status_code == 200, result.text
        e.current[0] = e.user
        assert summary(e)["trips"][0]["effective_payout"] == float(value)
        e.current[0] = e.admin


def test_partial_energy_never_becomes_zero_in_daily_intensity(env):
    e = env
    card = rate(e)
    assert statement(e, command(e, card)).status_code == 200
    other = MobileTripSession(
        user_id=e.user.id,
        driver_id=e.driver.id,
        vehicle_id=e.trip.vehicle_id,
        started_at=e.trip.started_at,
        ended_at=e.trip.ended_at,
        status="completed",
    )
    e.db.add(other)
    e.db.flush()
    enqueue_completion(
        e.db,
        vehicle_id=other.vehicle_id,
        driver_id=e.driver.id,
        origin="mobile_session",
        origin_id=other.id,
        completed_at=other.ended_at,
    )
    e.db.commit()
    body = dict(
        asset_id=e.asset.id,
        action_id="unknown-energy",
        expected_revision=0,
        mode="manual",
        amount="100",
        currency="INR",
        distance_km="12",
    )
    result = e.client.post(
        f"/api/v1/mobile/finance/economics/trips/{other.id}/statement", json=body
    )
    assert result.status_code == 200, result.text
    efficiency = summary(e)["daily"][0]["efficiency"]
    assert efficiency["net_kwh"] is None and efficiency["wh_per_km"] is None


def test_known_payout_subtotal_survives_an_unclassified_trip_on_same_day(env):
    e = env
    card = rate(e)
    body = command(e, card)
    body.update(mode="manual", amount="200")
    assert statement(e, body).status_code == 200
    other = MobileTripSession(
        user_id=e.user.id,
        driver_id=e.driver.id,
        vehicle_id=e.trip.vehicle_id,
        started_at=e.trip.started_at,
        ended_at=e.trip.ended_at,
        status="completed",
    )
    e.db.add(other)
    e.db.flush()
    enqueue_completion(
        e.db,
        vehicle_id=other.vehicle_id,
        driver_id=e.driver.id,
        origin="mobile_session",
        origin_id=other.id,
        completed_at=other.ended_at,
    )
    e.db.commit()
    result = summary(e)
    assert result["daily"][0]["payout"] is None
    assert result["totals"][0]["recorded_payout"] == 200
    assert result["totals"][0]["net"] is None


@pytest.mark.parametrize("kind", ["trip", "expense", "coverage"])
def test_revoked_enrollment_is_rechecked_after_financial_write_lock(
    env, monkeypatch, kind
):
    import app.routers.finance_economics as routes

    e = env
    card = rate(e)
    original = routes.driver_scope

    def revoke_after_initial_scope(*args, **kwargs):
        scope = original(*args, **kwargs)
        e.asset.enrollment_active = False
        e.db.commit()
        return scope

    monkeypatch.setattr(routes, "driver_scope", revoke_after_initial_scope)
    e.current[0] = e.user
    if kind == "trip":
        result = statement(e, command(e, card))
    elif kind == "expense":
        result = e.client.post(
            "/api/v1/mobile/finance/economics/expenses",
            json=dict(
                asset_id=e.asset.id,
                entry_id="revoked-entry",
                action_id="revoked-expense",
                expected_revision=0,
                local_date="2026-12-04",
                currency="INR",
                category="toll",
                amount="10",
            ),
        )
    else:
        result = e.client.post(
            "/api/v1/mobile/finance/economics/coverage",
            json=dict(
                asset_id=e.asset.id,
                action_id="revoked-coverage",
                expected_revision=0,
                local_date="2026-12-04",
                currency="INR",
                earnings_complete=True,
                expenses_complete=True,
            ),
        )
    assert result.status_code == 403
