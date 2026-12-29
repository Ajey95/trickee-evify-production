from datetime import date, datetime, timedelta
import pytest
from sqlalchemy.orm import sessionmaker
from app import database
from app.models import MobileChargingSession, MobileLocationPoint, Vehicle
from test_finance_economics import env as env  # shared pytest fixture
from test_finance_economics import statement, complete, summary

TARIFFS = "/api/v1/admin/finance/economics/charging-tariffs"
MOBILE = "/api/v1/mobile/finance/economics"
WHEN = datetime(2026, 12, 4, 7)


@pytest.fixture
def e(env, monkeypatch):
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=env.db.get_bind()))
    return env


def data(response):
    assert response.status_code == 200, response.text
    return response.json()["data"]


def tariff(e, **changes):
    e.current[0] = e.admin
    payload = dict(
        partner_id=e.partner.id,
        action_id="rate",
        name="Depot A",
        region="Surat",
        latitude=21,
        longitude=72,
        radius_m=150,
        currency="INR",
        unit_price_per_kwh=10,
        session_fee=4,
        charging_efficiency=0.8,
        valid_from="2026-12-01",
        valid_to="2026-12-31",
        source_url="https://example.org/operator",
        source_checked_on=date.today().isoformat(),
    )
    return e.client.post(TARIFFS, json=payload | changes)


def finish(e, *, started=WHEN, ended=None, kwh=2, start_fields=None, end_fields=None):
    e.current[0] = e.user
    row = MobileChargingSession(
        user_id=e.user.id,
        driver_id=e.driver.id,
        vehicle_id=e.trip.vehicle_id,
        started_at=started,
        **(start_fields if start_fields is not None else dict(lat=21, lng=72)),
    )
    e.db.add(row)
    e.db.commit()
    body = dict(
        charging_session_id=row.id,
        ended_at=(ended or started + timedelta(minutes=30)).isoformat(),
    )
    if kwh is not None:
        body["charged_kwh"] = kwh
    result = data(
        e.client.post("/api/v1/mobile/charging/end", json=body | (end_fields or {}))
    )
    assert result["context"].get("charged_kwh") == kwh
    return row.id


def receipt(e, sid):
    return data(
        e.client.get(f"{MOBILE}/charging/{sid}", params={"asset_id": e.asset.id})
    )


def edit(e, sid, receipt_revision, mode, action, **values):
    return e.client.post(
        f"{MOBILE}/charging/{sid}",
        json=dict(
            asset_id=e.asset.id,
            expected_revision=receipt_revision,
            mode=mode,
            action_id=action,
        )
        | values,
    )


def test_purchase_estimate_and_consumption_are_distinct(e):
    data(tariff(e))
    sid = finish(e)
    view = receipt(e, sid)
    assert (view["status"], view["amount"], view["energy_source"]) == (
        "estimated",
        24,
        "driver_reported",
    )
    assert view["unit_price_per_kwh"] == 10 and view["charging_efficiency"] == 0.8
    data(
        statement(
            e,
            dict(
                asset_id=e.asset.id,
                action_id="trip",
                expected_revision=0,
                mode="manual",
                amount=100,
                energy_kwh=0.8,
            ),
        )
    )
    complete(e)
    result = summary(e)
    assert result["charging_sessions"][0]["session_id"] == sid
    for day in [result["daily"][0], result["totals"][0], result["chart_daily"][0]]:
        assert (day["energy_cost"], day["net"], day["charging_cash_paid"]) == (
            12,
            88,
            0,
        )
        assert (
            day["charging_estimated_cost"],
            day["charging_cost_total"],
            day["estimated_cash_after_costs"],
        ) == (24, 24, 76)


def test_manual_payment_replay_void_and_sticky_exclusion(e):
    data(tariff(e))
    sid = finish(e)
    original = receipt(e, sid)

    def manual(amount=18):
        return edit(
            e,
            sid,
            original["revision"],
            "manual",
            "manual",
            amount=amount,
            note="Paid at depot",
        )

    corrected = data(manual())
    assert corrected["amount"] == 18 and corrected["estimated_amount"] == 24
    assert data(manual()) == corrected and manual(17).status_code == 409
    assert (
        edit(
            e, sid, original["revision"], "exclude", "stale", note="Wrong stop"
        ).status_code
        == 409
    )
    assert (
        edit(
            e, sid, corrected["revision"], "estimate", "retry", replace_manual=True
        ).status_code
        == 409
    )
    day = summary(e)["daily"][0]
    assert (
        day["charging_estimated_cost"],
        day["charging_cash_paid"],
        day["charging_cost_total"],
    ) == (0, 18, 18)
    expense = day["expenses"][0]
    payload = dict(
        asset_id=e.asset.id,
        entry_id="duplicate",
        charging_session_id=sid,
        category="charging",
        local_date=view_day(original),
        amount=16,
        expected_revision=0,
        action_id="duplicate",
        note="Receipt amount verified",
    )
    assert e.client.post(MOBILE + "/expenses", json=payload).status_code == 409
    payload.update(
        entry_id=expense["entry_id"],
        expected_revision=expense["revision"],
        action_id="change",
    )
    changed = data(e.client.post(MOBILE + "/expenses", json=payload))
    assert receipt(e, sid)["amount"] == 16
    assert data(e.client.post(MOBILE + "/expenses", json=payload)) == changed
    payload.update(
        expected_revision=changed["revision"], action_id="void", is_void=True
    )
    data(e.client.post(MOBILE + "/expenses", json=payload))
    restored = receipt(e, sid)
    assert restored["amount"] == 24 and restored["status"] == "estimated"
    excluded = data(
        edit(e, sid, restored["revision"], "exclude", "ignore", note="Personal charge")
    )
    assert excluded["amount"] is None
    assert edit(e, sid, excluded["revision"], "estimate", "normal").status_code == 409
    assert (
        data(
            edit(
                e,
                sid,
                excluded["revision"],
                "estimate",
                "replace",
                replace_manual=True,
                note="Verified actual stop",
            )
        )["amount"]
        == 24
    )


def view_day(view):
    return view["local_date"]


def test_reviewed_tariff_replay_supersession_and_historical_amount(e):
    first = data(tariff(e))
    assert data(tariff(e))["id"] == first["id"]
    assert tariff(e, session_fee=9).status_code == 409
    sid = finish(e)
    replacement = data(
        tariff(
            e,
            action_id="new",
            supersedes_tariff_id=first["id"],
            unit_price_per_kwh=0,
            session_fee=0,
        )
    )
    assert receipt_after_driver(e, sid)["amount"] == 24
    assert receipt(e, finish(e))["amount"] == 0
    e.current[0] = e.admin
    url = TARIFFS + "/" + replacement["id"] + "/retire"
    body = dict(partner_id=e.partner.id, action_id="retire", note="Contract ended")
    assert not data(e.client.post(url, json=body))["is_active"]
    assert not data(e.client.post(url, json=body))["is_active"]
    assert e.client.post(url, json=body | dict(note="different")).status_code == 409
    assert receipt(e, finish(e))["amount"] is None


def receipt_after_driver(e, sid):
    e.current[0] = e.user
    return receipt(e, sid)


def test_unknown_ambiguous_currency_and_exact_station(e):
    data(tariff(e))
    data(tariff(e, action_id="overlap", name="Depot B"))
    assert receipt(e, finish(e))["status"] == "unavailable"
    data(
        tariff(e, action_id="station", station_place_id="chosen", unit_price_per_kwh=15)
    )
    sid = finish(e, start_fields=dict(lat=21, lng=72, charger_place_id="chosen"))
    assert receipt(e, sid)["amount"] == 34
    bad = data(
        edit(
            e,
            sid,
            receipt(e, sid)["revision"],
            "estimate",
            "usd",
            currency="USD",
            note="USD settlement",
        )
    )
    assert bad["amount"] is None
    incomplete = summary(e)["totals"]
    assert all(
        r["charging_cost_total"] is None and r["missing_charging_cost_count"] == 1
        for r in incomplete
    )


def test_soc_with_efficiency_and_missing_energy(e):
    data(tariff(e))
    e.db.get(Vehicle, e.trip.vehicle_id).battery_capacity_kwh = 8
    e.db.commit()
    view = receipt(
        e,
        finish(
            e,
            kwh=None,
            start_fields=dict(lat=21, lng=72, soc_start=20),
            end_fields={"soc_end": 45},
        ),
    )
    assert view["energy_kwh"] == 2.5 and view["amount"] == 29
    for end in (15, None):
        view = receipt(
            e,
            finish(
                e,
                kwh=None,
                start_fields=dict(lat=21, lng=72, soc_start=20),
                end_fields={"soc_end": end},
            ),
        )
        assert view["amount"] is None and view["energy_kwh"] is None


def test_reassigned_session_history_and_local_midnight(e):
    sid = finish(e, started=datetime(2026, 12, 4, 18, 20))
    assert receipt(e, sid)["local_date"] == "2026-12-05"
    e.db.delete(e.job)
    e.asset.operational_driver_id = None
    e.asset.enrollment_active = False
    e.db.commit()
    assert not receipt(e, sid)["can_edit"]
    assert data(e.client.get(MOBILE + "/context"))["assets"][0]["id"] == e.asset.id
    assert (
        edit(
            e,
            sid,
            receipt(e, sid)["revision"],
            "manual",
            "denied",
            amount=2,
            note="Receipt",
        ).status_code
        == 403
    )
    e.current[0] = e.outsider
    assert e.client.get(
        f"{MOBILE}/charging/{sid}", params={"asset_id": e.asset.id}
    ).status_code in (403, 404)


def test_worker_rechecks_after_lookup_and_keeps_manual_payment(e, monkeypatch):
    from app.services import charging_price_lookup
    from app.models import FinanceChargingCost

    raced = []

    def lookup(**kwargs):
        # This request takes a second session and creates a payment while the worker is in I/O.
        current = e.db.query(FinanceChargingCost).filter_by(status="pending").one()
        raced.append(
            data(
                edit(
                    e,
                    current.session_id,
                    current.revision,
                    "manual",
                    "race",
                    amount=12,
                    note="Printed receipt",
                )
            )
        )
        return {
            "status": "available",
            "ledger_eligible": False,
            "unit_price_per_kwh": 75,
            "location": {"station_name": "Ephemeral name", "area": "Ephemeral address"},
            "google_search_html": "ephemeral html",
        }

    monkeypatch.setattr(charging_price_lookup, "lookup_charging_price", lookup)
    sid = finish(e)
    view = receipt(e, sid)
    assert raced and view["status"] == "manual" and view["amount"] == 12
    assert (
        view["estimated_amount"] is None
        and e.db.query(FinanceChargingCost).count() == 2
    )
    assert view["location"]["area"] is None and view["google_search_html"] is None


@pytest.mark.parametrize("provider_behavior", ["failure", "ineligible", "revoked"])
def test_ineligible_source_and_revocation_never_price_a_receipt(
    e, monkeypatch, provider_behavior
):
    from app.services import charging_price_lookup

    def lookup(**kwargs):
        if provider_behavior == "failure":
            raise TimeoutError("unavailable")
        if provider_behavior == "revoked":
            e.asset.enrollment_active = False
            e.db.commit()
        return {
            "status": "available",
            "source": "google_search",
            "ledger_eligible": False,
            "unit_price_per_kwh": 5,
            "session_fee": 0,
            "currency": "INR",
            "location": {
                "place_id": "Station",
                "station_name": "Restricted provider",
                "area": "Restricted address",
            },
            "google_search_html": "restricted html",
        }

    monkeypatch.setattr(charging_price_lookup, "lookup_charging_price", lookup)
    view = receipt(e, finish(e))
    assert view["amount"] is None and view["google_search_html"] is None
    assert "Restricted" not in str(view)
    assert view["status"] == (
        "pending" if provider_behavior == "revoked" else "unavailable"
    )


def test_worker_command_retries_only_latest_pending_and_repeated_end_is_immutable(
    e, monkeypatch
):
    from app.workers import charging_costs

    with monkeypatch.context() as patch:
        patch.setattr(charging_costs, "resolve_one", lambda receipt_id: False)
        data(tariff(e))
        sid = finish(e)
        assert receipt(e, sid)["status"] == "pending"
    assert charging_costs.run_once() == 1 and charging_costs.run_once() == 0
    prior = receipt(e, sid)
    op = data(
        e.client.post(
            "/api/v1/mobile/charging/end",
            json=dict(charging_session_id=sid, charged_kwh=90),
        )
    )
    assert op["context"]["charged_kwh"] == 2 and receipt(e, sid) == prior


@pytest.mark.parametrize(
    ("age", "own", "expect"), [(2, True, 24), (10, True, None), (2, False, None)]
)
def test_gps_fallback_requires_fresh_own_sample(e, age, own, expect):
    data(tariff(e))
    e.db.add(
        MobileLocationPoint(
            user_id=e.user.id if own else e.outsider.id,
            driver_id=e.driver.id,
            vehicle_id=e.trip.vehicle_id,
            captured_at=WHEN + timedelta(minutes=30 - age),
            lat=21,
            lng=72,
        )
    )
    e.db.commit()
    sid = finish(e, start_fields={})
    assert receipt(e, sid)["amount"] == expect


def test_expense_edit_invalidates_stale_manual_form(e):
    sid = finish(e)
    view = receipt(e, sid)
    body = dict(
        asset_id=e.asset.id,
        entry_id="receipt-external",
        action_id="external",
        expected_revision=0,
        local_date=view["local_date"],
        category="charging",
        charging_session_id=sid,
        amount=11,
        note="Receipt checked",
    )
    data(e.client.post(MOBILE + "/expenses", json=body))
    assert (
        edit(
            e, sid, view["revision"], "manual", "stale", amount=19, note="Old form"
        ).status_code
        == 409
    )
    view = receipt(e, sid)
    assert view["amount"] == 11 and view["linked_expense_id"] == "receipt-external"
    data(
        e.client.post(
            MOBILE + "/expenses",
            json=body | dict(expected_revision=1, action_id="void", is_void=True),
        )
    )
    assert (
        edit(
            e,
            sid,
            view["revision"],
            "manual",
            "stale-again",
            amount=15,
            note="Other form",
        ).status_code
        == 409
    )


def test_future_and_expired_prior_purchases_cannot_price_consumption(e):
    data(tariff(e, valid_from="2026-11-01"))
    finish(e, started=WHEN - timedelta(days=8))
    finish(e, started=WHEN + timedelta(hours=3))
    data(
        statement(
            e,
            dict(
                asset_id=e.asset.id,
                action_id="trip",
                expected_revision=0,
                mode="manual",
                amount=90,
                energy_kwh=1,
            ),
        )
    )
    complete(e)
    assert summary(e)["daily"][0]["energy_cost"] is None
    finish(
        e, started=WHEN, start_fields=dict(lat=21, lng=72, trip_session_id=e.trip.id)
    )
    assert summary(e)["daily"][0]["energy_cost"] == 15
    data(
        statement(
            e,
            dict(
                asset_id=e.asset.id,
                action_id="trip-fix",
                expected_revision=1,
                mode="manual",
                amount=90,
                energy_kwh=1,
                energy_cost=8,
            ),
        )
    )
    assert summary(e)["daily"][0]["net"] == 82
    complete(
        e,
        action_id="day-fix",
        expected_revision=1,
        energy_cost_override=6,
        energy_reference="Meter diary",
    )
    assert summary(e)["daily"][0]["net"] == 84


def test_driver_new_enrollment_cannot_change_old_receipt(e):
    sid = finish(e)
    original = receipt(e, sid)
    e.asset.enrolled_at = WHEN + timedelta(days=1)
    e.db.commit()
    assert not receipt(e, sid)["can_edit"]
    assert (
        edit(
            e,
            sid,
            original["revision"],
            "manual",
            "late",
            amount=12,
            note="Prior enrollment",
        ).status_code
        == 403
    )


def test_manual_location_correction_keeps_operational_location_intact(e):
    sid = finish(e)
    corrected = data(
        edit(
            e,
            sid,
            receipt(e, sid)["revision"],
            "manual",
            "other-place",
            amount=9,
            latitude=23,
            longitude=75,
            station_name="Private yard",
            note="Actual home meter",
        )
    )
    assert (
        corrected["location"]["latitude"] == 23
        and corrected["location"]["station_name"] == "Private yard"
    )
    row = e.db.get(MobileChargingSession, sid)
    assert (row.lat, row.lng) == (21, 72)


def test_home_charge_does_not_silently_pick_a_public_geofence(e):
    data(tariff(e))
    sid = finish(e, start_fields=dict(lat=21, lng=72, charger_name="Home"))
    assert receipt(e, sid)["amount"] is None


@pytest.mark.parametrize("meter_kwh", ["2", None])
def test_home_cost_report_preview_save_and_read(e, meter_kwh):
    e.current[0] = e.user
    cost = dict(
        source_kind="driver_reported", operator="Home", station_name="Home",
        latitude=9.98, longitude=76.28, started_at="2026-12-04T07:00:00Z",
        duration_minutes=30, meter_kwh=meter_kwh, reported_amount="14.50",
        energy={"distance_km": 10},
    )
    payload = dict(asset_id=e.asset.id, cost=cost)
    preview = data(e.client.post(f"{MOBILE}/cost-preview", json=payload))
    assert preview["reference_estimate"] is None
    assert preview["amount"] == "14.50"
    saved = data(e.client.post(f"{MOBILE}/cost-reports", json={
        **payload, "action_id": "home-charge", "expected_revision": 0,
    }))
    stored = receipt(e, saved["session_id"])["costing"]
    assert stored["location"]["operator"] == "Home"
    assert stored["reference_estimate"] is None
    assert stored["wall_kwh"] == preview["wall_kwh"]
    assert stored["amount"] == preview["amount"]


def test_signed_plugged_telemetry_and_inadequate_coverage(e):
    from app.models import Telemetry
    from test_finance_economics import rate

    rate(e)  # explicitly reviewed positive current = discharge
    data(tariff(e))
    for minute in (0, 5, 10, 15, 20, 25, 30):
        e.db.add(
            Telemetry(
                vehicle_id=e.trip.vehicle_id,
                driver_id=e.driver.id,
                recorded_at=WHEN + timedelta(minutes=minute),
                current=-20,
                battery_voltage=100,
                soc=50,
                speed=0,
                temp_max=30,
                soh=95,
                charge_plug=True,
            )
        )
    e.db.commit()
    view = receipt(e, finish(e, kwh=None))
    assert (view["energy_kwh"], view["energy_source"], view["amount"]) == (
        1.25,
        "charging_telemetry",
        16.5,
    )
    e.db.query(Telemetry).filter(
        Telemetry.recorded_at < WHEN + timedelta(minutes=15)
    ).delete()
    e.db.commit()
    assert receipt(e, finish(e, kwh=None))["energy_kwh"] is None


def test_expired_tariff_and_groundless_station_selection_are_ineligible(e):
    data(tariff(e, valid_to="2026-12-03"))
    data(tariff(e, action_id="public", station_place_id="different-depot"))
    sid = finish(e)
    assert receipt(e, sid)["amount"] is None
    assert (
        tariff(
            e,
            action_id="stale",
            source_checked_on=(date.today() - timedelta(days=91)).isoformat(),
        ).status_code
        == 422
    )


def test_admin_and_partner_scopes_for_tariffs_and_corrections(e):
    from app.models import User
    from app.models.finance import FinanceMembership

    data(tariff(e))
    sid = finish(e)
    url = "/api/v1/admin/finance/economics/charging/" + sid
    body = dict(
        asset_id=e.asset.id,
        action_id="admin-edit",
        expected_revision=receipt(e, sid)["revision"],
        mode="manual",
        amount=40,
        note="Paper receipt",
    )
    assert (
        e.client.post(url, json=body | {"partner_id": e.partner.id}).status_code == 403
    )
    e.current[0] = e.admin
    assert e.client.post(url, json=body).status_code == 422
    assert e.client.post(url, json=body | {"partner_id": e.other.id}).status_code == 404
    assert (
        data(e.client.post(url, json=body | {"partner_id": e.partner.id}))["amount"]
        == 40
    )
    partner_user = User(
        email="finance@example.org", full_name="Finance", role="finance_partner"
    )
    e.db.add(partner_user)
    e.db.flush()
    e.db.add(FinanceMembership(partner_id=e.partner.id, user_id=partner_user.id))
    e.db.commit()
    e.current[0] = partner_user
    finance = "/api/v1/finance/economics"
    assert (
        data(
            e.client.get(
                finance + "/charging-tariffs", params={"partner_id": e.partner.id}
            )
        )[0]["name"]
        == "Depot A"
    )
    assert (
        e.client.get(
            finance + "/charging-tariffs", params={"partner_id": e.other.id}
        ).status_code
        == 403
    )
    assert (
        e.client.post(url, json=body | {"partner_id": e.partner.id}).status_code == 403
    )
    view = data(
        e.client.get(
            finance,
            params=dict(
                asset_id=e.asset.id,
                partner_id=e.partner.id,
                start_date="2026-12-04",
                end_date="2026-12-04",
            ),
        )
    )["charging_sessions"][0]
    assert not view["can_edit"] and view["amount"] == 40


def test_pre_migration_charge_bound_to_confirmed_trip_can_be_reviewed(e):
    linked = MobileChargingSession(
        user_id=e.user.id,
        driver_id=e.driver.id,
        vehicle_id=e.trip.vehicle_id,
        trip_session_id=e.trip.id,
        started_at=e.trip.started_at,
        ended_at=e.trip.started_at + timedelta(minutes=5),
        lat=21,
        lng=72,
    )
    e.db.add(linked)
    e.db.commit()
    e.current[0] = e.user
    view = receipt(e, linked.id)
    assert (
        view["revision"] == 0
        and view["amount"] is None
        and view["owner_key"] == e.driver.id
    )
    assert summary(e)["charging_sessions"][0]["session_id"] == linked.id
    assert summary(e)["daily"][0]["missing_charging_cost_count"] == 1
    fixed = data(
        edit(e, linked.id, 0, "manual", "historic", amount=29, note="Kept receipt")
    )
    assert fixed["revision"] == 1 and fixed["amount"] == 29
    assert (
        len(summary(e)["charging_sessions"]) == 1
        and summary(e)["daily"][0]["charging_cost_total"] == 29
    )


def test_new_unpriced_charge_manual_amount_in_explicit_currency(e):
    sid = finish(e)
    view = receipt(e, sid)
    fixed = data(
        edit(
            e,
            sid,
            view["revision"],
            "manual",
            "usd-payment",
            amount=3,
            currency="USD",
            note="USD settlement",
        )
    )
    assert fixed["amount"] == 3 and fixed["currency"] == "USD"
    assert (
        next(x for x in summary(e)["totals"] if x["currency"] == "USD")[
            "charging_cost_total"
        ]
        == 3
    )


def test_estimate_rechecks_actor_role_after_external_io(e, monkeypatch):
    from app.services import charging_price_lookup

    sid = finish(e)
    previous = receipt(e, sid)

    def lookup(**kwargs):
        with database.SessionLocal() as second:
            from app.models import User

            actor = second.get(User, e.user.id)
            actor.role = "finance_partner"
            second.commit()
        return {"status": "unavailable", "reason": "No verified source"}

    monkeypatch.setattr(charging_price_lookup, "lookup_charging_price", lookup)
    result = edit(e, sid, previous["revision"], "estimate", "cross-role")
    assert result.status_code == 403


def test_voided_payment_entry_can_be_relinked_without_double_count(e):
    data(tariff(e))
    first, second = finish(e), finish(e)
    body = dict(
        asset_id=e.asset.id,
        entry_id="paper",
        action_id="create",
        expected_revision=0,
        local_date="2026-12-04",
        category="charging",
        charging_session_id=first,
        amount=10,
        note="Payment checked against statement",
    )
    data(e.client.post(MOBILE + "/expenses", json=body))
    assert (
        e.client.post(
            MOBILE + "/expenses",
            json=body
            | dict(expected_revision=1, action_id="move", charging_session_id=second),
        ).status_code
        == 409
    )
    data(
        e.client.post(
            MOBILE + "/expenses",
            json=body | dict(expected_revision=1, action_id="void", is_void=True),
        )
    )
    data(
        e.client.post(
            MOBILE + "/expenses",
            json=body
            | dict(expected_revision=2, action_id="relink", charging_session_id=second),
        )
    )
    assert receipt(e, first)["amount"] == 24 and receipt(e, second)["amount"] == 10
    assert summary(e)["daily"][0]["charging_cost_total"] == 34


def test_openapi_publishes_charging_receipt_wire_contract(e):
    schema = e.client.app.openapi()
    path = "/api/v1/mobile/finance/economics/charging/{session_id}"
    energy_source = schema["components"]["schemas"]["ChargingCostView"]["properties"][
        "energy_source"
    ]
    assert any(
        set(option.get("enum", []))
        == {"driver_reported", "charging_telemetry", "battery_capacity_soc", "engineering_model"}
        for option in energy_source["anyOf"]
    )
    for method in ("get", "post"):
        response = schema["paths"][path][method]["responses"]["200"]["content"][
            "application/json"
        ]["schema"]
        model = schema["components"]["schemas"][response["$ref"].split("/")[-1]]
        assert {"$ref": "#/components/schemas/ChargingCostView"} in model["properties"][
            "data"
        ]["anyOf"]


@pytest.mark.parametrize("transition", ["payment", "void"])
def test_review_daily_snapshot_is_coherent_during_payment_change(e, transition):
    from sqlalchemy import event
    from app.models import User
    from app.schemas.finance_charging import ChargingCostCommand
    from app.schemas.finance_economics import ExpenseCommand
    from app.services.finance_charging import record_charging
    from app.services.finance_economics import driver_scope, record_expense

    data(tariff(e))
    sid = finish(e)
    asset_id, user_id = e.asset.id, e.user.id
    original = receipt(e, sid)
    if transition == "void":
        manual = data(
            edit(
                e,
                sid,
                original["revision"],
                "manual",
                "paid",
                amount=19,
                note="Receipt",
            )
        )
    committed = []

    def interleave(state):
        result = state.invoke_statement()
        if (
            not state.is_select
            or committed
            or "FROM finance_expenses" not in str(state.statement)
        ):
            return result
        frozen = (
            result.freeze()
        )  # Materialize this read before transitioning on another Session.
        with database.SessionLocal() as writer:
            user = writer.get(User, user_id)
            scope = driver_scope(writer, user, asset_id, write=True)
            if transition == "payment":
                record_charging(
                    writer,
                    scope,
                    sid,
                    ChargingCostCommand(
                        asset_id=asset_id,
                        expected_revision=original["revision"],
                        action_id="concurrent",
                        mode="manual",
                        amount=19,
                        note="Receipt",
                    ),
                    user,
                )
            else:
                record_expense(
                    writer,
                    scope,
                    ExpenseCommand(
                        asset_id=asset_id,
                        charging_session_id=sid,
                        entry_id=manual["linked_expense_id"],
                        expected_revision=1,
                        action_id="void",
                        is_void=True,
                        local_date=original["local_date"],
                        currency="INR",
                        category="charging",
                        amount=19,
                        note="Duplicate",
                    ),
                    user,
                    user.driver_id,
                )
            writer.commit()
            committed.append(True)
        return frozen()

    event.listen(e.db, "do_orm_execute", interleave, retval=True)
    try:
        snapshot = summary(e)
    finally:
        event.remove(e.db, "do_orm_execute", interleave)
    assert committed
    view = snapshot["charging_sessions"][0]
    day = snapshot["daily"][0]
    assert (
        view["status"],
        view["amount"],
        day["charging_cash_paid"],
        day["charging_estimated_cost"],
        day["charging_cost_total"],
        len(day["expenses"]),
    ) in {("manual", 19, 19, 0, 19, 1), ("estimated", 24, 0, 24, 24, 0)}
    assert receipt(e, sid)["status"] == (
        "manual" if transition == "payment" else "estimated"
    )


def test_review_unmatched_place_id_does_not_inherit_geofence(e):
    data(tariff(e))
    sid = finish(
        e, start_fields=dict(lat=21, lng=72, charger_place_id="other-business")
    )
    view = receipt(e, sid)
    assert view["status"] == "unavailable" and view["amount"] is None
    assert (
        view["location"]["place_id"] == "other-business" and view["tariff_id"] is None
    )


def test_review_new_manual_payment_after_relink_of_generated_entry(e):
    data(tariff(e))
    first, second = finish(e), finish(e)
    manual = data(
        edit(
            e,
            first,
            receipt(e, first)["revision"],
            "manual",
            "first",
            amount=19,
            note="Receipt one",
        )
    )
    entry = manual["linked_expense_id"]
    body = dict(
        asset_id=e.asset.id,
        entry_id=entry,
        charging_session_id=first,
        local_date=manual["local_date"],
        category="charging",
        amount=19,
        expected_revision=1,
        action_id="void",
        is_void=True,
        note="Receipt charged to the second stop",
    )
    data(e.client.post(MOBILE + "/expenses", json=body))
    data(
        e.client.post(
            MOBILE + "/expenses",
            json=body
            | dict(
                charging_session_id=second,
                expected_revision=2,
                action_id="relink",
                is_void=False,
            ),
        )
    )
    revision = receipt(e, first)["revision"]

    def pay_again():
        return data(
            edit(
                e,
                first,
                revision,
                "manual",
                "new-payment",
                amount=12,
                note="Receipt two",
            )
        )

    fresh = pay_again()
    assert fresh["linked_expense_id"] != entry and pay_again() == fresh
    assert receipt(e, second)["linked_expense_id"] == entry
    assert summary(e)["daily"][0]["charging_cost_total"] == 31


@pytest.mark.parametrize("replacement_rate", [False, True])
def test_review_corrected_location_requires_applicable_efficiency(e, replacement_rate):
    data(tariff(e))
    if replacement_rate:
        data(
            tariff(
                e,
                action_id="yard",
                name="Private yard",
                latitude=23,
                longitude=75,
                charging_efficiency=0.5,
            )
        )
    sid = finish(e)
    fixed = data(
        edit(
            e,
            sid,
            receipt(e, sid)["revision"],
            "manual",
            "moved",
            amount=10,
            charged_kwh=2,
            latitude=23,
            longitude=75,
            station_name="Private yard",
            note="Actual metered yard",
        )
    )
    assert fixed["amount"] == 10 and fixed["estimated_amount"] == 24
    expected_efficiency = 0.5 if replacement_rate else None
    assert fixed["charging_efficiency"] == expected_efficiency
    data(
        statement(
            e,
            dict(
                asset_id=e.asset.id,
                action_id="work",
                expected_revision=0,
                mode="manual",
                amount=100,
                energy_kwh=1,
            ),
        )
    )
    complete(e)
    day = summary(e)["daily"][0]
    assert day["charging_cash_paid"] == 10 and day["charging_cost_total"] == 10
    assert day["energy_cost"] == (10 if replacement_rate else None)
    assert day["net"] == (90 if replacement_rate else None)
    data(
        e.client.post(
            MOBILE + "/expenses",
            json=dict(
                asset_id=e.asset.id,
                entry_id=fixed["linked_expense_id"],
                action_id="change",
                expected_revision=1,
                charging_session_id=sid,
                local_date=fixed["local_date"],
                category="charging",
                amount=12,
                note="Corrected after statement review",
            ),
        )
    )
    assert receipt(e, sid)["charging_efficiency"] == expected_efficiency
    assert summary(e)["daily"][0]["energy_cost"] == (12 if replacement_rate else None)


def test_audit_estimate_permissions_follow_current_enrollment(e):
    sid = finish(e)
    assert receipt(e, sid)["can_estimate"] is True
    params = dict(
        partner_id=e.partner.id,
        asset_id=e.asset.id,
        start_date="2026-12-04",
        end_date="2026-12-04",
    )
    e.current[0] = e.admin
    url = "/api/v1/finance/economics"
    assert (
        data(e.client.get(url, params=params))["charging_sessions"][0]["can_estimate"]
        is True
    )
    e.asset.enrollment_active = False
    e.db.commit()
    admin_view = data(e.client.get(url, params=params))["charging_sessions"][0]
    assert admin_view["can_edit"] is True and admin_view["can_estimate"] is False
    endpoint = f"/api/v1/admin/finance/economics/charging/{sid}"
    command = dict(
        partner_id=e.partner.id,
        asset_id=e.asset.id,
        expected_revision=admin_view["revision"],
        action_id="after-reassignment",
    )
    assert (
        e.client.post(endpoint, json=command | {"mode": "estimate"}).status_code == 403
    )
    assert (
        data(
            e.client.post(
                endpoint,
                json=command
                | {
                    "mode": "manual",
                    "note": "Historical receipt",
                    "amount": 2,
                },
            )
        )["can_estimate"]
        is False
    )
    e.current[0] = e.user
    assert receipt(e, sid)["can_estimate"] is False


def test_audit_estimate_reason_depends_on_semantic_changes(e):
    data(tariff(e))
    e.db.get(Vehicle, e.trip.vehicle_id).battery_capacity_kwh = 8
    e.db.commit()
    sid = finish(
        e,
        kwh=None,
        start_fields=dict(lat=21, lng=72, soc_start=20),
        end_fields={"soc_end": 45},
    )
    earliest = receipt(e, sid)
    no_op = data(
        edit(
            e, sid, earliest["revision"], "estimate", "retry", latitude=21, longitude=72
        )
    )
    assert (
        no_op["energy_source"] == "battery_capacity_soc" and no_op["energy_kwh"] == 2.5
    )
    for change in (
        {"latitude": 23, "longitude": 75},
        {"station_name": "Different station"},
        {"charged_kwh": 4},
        {"tariff_id": "reviewed-tariff"},
    ):
        rejected = edit(e, sid, no_op["revision"], "estimate", "no-reason", **change)
        assert rejected.status_code == 422 and "reason" in rejected.text.lower()
    excluded = data(
        edit(
            e,
            sid,
            no_op["revision"],
            "exclude",
            "exclude",
            note="Removed duplicate stop",
        )
    )
    assert (
        edit(
            e, sid, excluded["revision"], "estimate", "restore", replace_manual=True
        ).status_code
        == 422
    )
    assert (
        data(
            edit(
                e,
                sid,
                excluded["revision"],
                "estimate",
                "restore",
                replace_manual=True,
                note="Confirmed genuine stop",
            )
        )["status"]
        == "estimated"
    )


def test_audit_explicit_null_clears_wrong_evidence_and_changes_the_action(e):
    rate = data(tariff(e, station_place_id="chosen"))
    sid = finish(
        e,
        start_fields=dict(
            lat=21, lng=72, charger_place_id="chosen", charger_name="Depot A"
        ),
    )
    initial = receipt(e, sid)
    selected = data(
        edit(
            e,
            sid,
            initial["revision"],
            "estimate",
            "choose",
            tariff_id=rate["id"],
            note="Operator price confirmed",
        )
    )
    assert selected["amount"] == 24
    params = dict(
        station_place_id=None, station_name=None, tariff_id=None, charged_kwh=None
    )
    assert (
        edit(e, sid, selected["revision"], "estimate", "clear", **params).status_code
        == 422
    )
    corrected = data(
        edit(
            e,
            sid,
            selected["revision"],
            "estimate",
            "clear",
            note="Wrong stop and meter",
            **params,
        )
    )
    assert (
        corrected["location"]["place_id"] is None
        and corrected["location"]["station_name"] is None
    )
    assert corrected["tariff_id"] is None and corrected["energy_source"] is None
    assert (
        edit(
            e,
            sid,
            selected["revision"],
            "estimate",
            "clear",
            note="Wrong stop and meter",
        ).status_code
        == 409
    )
    assert (
        data(
            edit(
                e,
                sid,
                selected["revision"],
                "estimate",
                "clear",
                note="Wrong stop and meter",
                **params,
            )
        )
        == corrected
    )
    original = e.db.get(MobileChargingSession, sid)
    assert (
        original.charger_place_id == "chosen" and original.context["charged_kwh"] == 2
    )


def test_audit_linked_payment_requires_reason_on_create_edit_and_void(e):
    sid = finish(e)
    view = receipt(e, sid)
    body = dict(
        asset_id=e.asset.id,
        entry_id="audited-payment",
        local_date=view["local_date"],
        category="charging",
        amount=18,
        expected_revision=0,
        action_id="receipt",
    )
    assert (
        data(
            e.client.post(
                MOBILE + "/expenses",
                json=body | {"entry_id": "standalone", "action_id": "unlinked"},
            )
        )["note"]
        == ""
    )
    linked = body | {"charging_session_id": sid}
    assert e.client.post(MOBILE + "/expenses", json=linked).status_code == 422
    created = data(
        e.client.post(MOBILE + "/expenses", json=linked | {"note": "  Paper receipt  "})
    )
    assert created["note"] == "Paper receipt"
    update = body | {"expected_revision": 1, "action_id": "edit", "amount": 23}
    assert (
        e.client.post(MOBILE + "/expenses", json=update | {"note": "   "}).status_code
        == 422
    )
    edited = data(
        e.client.post(MOBILE + "/expenses", json=update | {"note": "Tax included"})
    )
    assert edited["charging_session_id"] == sid
    void = body | {"expected_revision": 2, "action_id": "void", "is_void": True}
    assert (
        e.client.post(MOBILE + "/expenses", json=void | {"note": "?"}).status_code
        == 422
    )
    data(
        e.client.post(
            MOBILE + "/expenses", json=void | {"note": "Duplicated bank charge"}
        )
    )
    assert receipt(e, sid)["correction_note"] == "Duplicated bank charge"


def test_audit_a_meter_only_payment_edit_keeps_historical_tariff_evidence(e):
    published = data(tariff(e))
    e.db.get(Vehicle, e.trip.vehicle_id).battery_capacity_kwh = 8
    e.db.commit()
    sid = finish(
        e, start_fields=dict(lat=21, lng=72, soc_start=20), end_fields={"soc_end": 45}
    )
    original = receipt(e, sid)
    e.current[0] = e.admin
    data(
        e.client.post(
            f"{TARIFFS}/{published['id']}/retire",
            json=dict(
                partner_id=e.partner.id,
                action_id="retire-historical",
                note="Contract expired",
            ),
        )
    )
    e.current[0] = e.user
    paid = data(
        edit(
            e,
            sid,
            original["revision"],
            "manual",
            "paid-changed-meter",
            amount=25,
            charged_kwh=3,
            note="Meter confirmed on invoice",
        )
    )
    cleared = data(
        edit(
            e,
            sid,
            paid["revision"],
            "manual",
            "paid-clear-meter",
            amount=25,
            charged_kwh=None,
            note="Use vehicle estimate instead",
        )
    )
    assert (
        paid["energy_source"] == "driver_reported"
        and paid["charging_efficiency"] == 0.8
    )
    assert (
        cleared["energy_source"] == "battery_capacity_soc"
        and cleared["energy_kwh"] == 2.5
    )
    assert (
        cleared["charging_efficiency"] == 0.8
        and cleared["source_url"] == published["source_url"]
    )

    body = dict(
        asset_id=e.asset.id,
        charging_session_id=sid,
        entry_id=cleared["linked_expense_id"],
        expected_revision=2,
        action_id="void-cleared-meter-payment",
        local_date=cleared["local_date"],
        category="charging",
        amount=25,
        is_void=True,
        note="Payment later refunded",
    )
    data(e.client.post(MOBILE + "/expenses", json=body))
    voided = receipt(e, sid)
    assert voided["linked_expense_id"] is None
    assert voided["energy_source"] == "battery_capacity_soc"
    assert voided["energy_kwh"] == 2.5
    assert voided["amount"] == 29 and voided["estimated_amount"] == 24

    data(
        statement(
            e,
            dict(
                asset_id=e.asset.id,
                action_id="trip-after-corrected-charge",
                expected_revision=0,
                mode="manual",
                amount=100,
                energy_kwh=0.8,
            ),
        )
    )
    complete(e)
    day = summary(e)["daily"][0]
    assert day["charging_cash_paid"] == 0 and day["charging_cost_total"] == 29
    assert day["energy_cost"] == 11.6

    replacement = data(
        edit(
            e,
            sid,
            voided["revision"],
            "manual",
            "new-payment",
            amount=27,
            note="Replacement receipt received",
        )
    )
    assert replacement["linked_expense_id"] != body["entry_id"]
    assert replacement["energy_source"] == "battery_capacity_soc"
    assert replacement["energy_kwh"] == 2.5
    assert replacement["charging_efficiency"] == 0.8
    assert replacement["amount"] == 27 and replacement["estimated_amount"] == 24
    assert e.db.get(MobileChargingSession, sid).context["charged_kwh"] == 2


def test_review_void_does_not_revive_cleared_station_or_price(e):
    data(tariff(e, station_place_id="wrong-place"))
    sid = finish(
        e,
        start_fields=dict(
            lat=21,
            lng=72,
            charger_name="Wrong station",
            charger_place_id="wrong-place",
        ),
    )
    original = receipt(e, sid)
    corrected = data(
        edit(
            e,
            sid,
            original["revision"],
            "manual",
            "correct-station",
            amount=25,
            latitude=None,
            longitude=None,
            station_name=None,
            station_place_id=None,
            note="The invoice belongs to a different location",
        )
    )
    data(
        e.client.post(
            MOBILE + "/expenses",
            json=dict(
                asset_id=e.asset.id,
                charging_session_id=sid,
                entry_id=corrected["linked_expense_id"],
                expected_revision=1,
                action_id="void-corrected-station",
                local_date=corrected["local_date"],
                category="charging",
                amount=25,
                is_void=True,
                note="Payment later refunded",
            ),
        )
    )
    voided = receipt(e, sid)
    assert voided["location"]["station_name"] is None
    assert (
        voided["location"]["place_id"] is None
        and voided["location"]["latitude"] is None
    )
    assert voided["status"] == "unavailable" and voided["amount"] is None
    assert voided["tariff_id"] is None and voided["estimated_amount"] == 24


@pytest.mark.parametrize("legacy", [False, True])
@pytest.mark.parametrize("explicit_first", [False, True])
def test_review_replay_distinguishes_omitted_currency_from_explicit_default(
    e, legacy, explicit_first
):
    from app.models import FinanceChargingCost
    from app.schemas.finance_charging import ChargingCostCommand
    from app.services.finance_ingest import digest

    sid = finish(e, start_fields={})
    initial = receipt(e, sid)
    usd = data(
        edit(
            e,
            sid,
            initial["revision"],
            "estimate",
            "change-to-usd",
            currency="USD",
            note="Record in USD",
        )
    )
    action = "currency-presence"
    first_values = {"currency": "INR"} if explicit_first else {}
    changed_values = {} if explicit_first else {"currency": "INR"}
    request = dict(
        asset_id=e.asset.id,
        expected_revision=usd["revision"],
        mode="estimate",
        action_id=action,
        note="Check accounting currency",
    )
    url = f"{MOBILE}/charging/{sid}"
    first = data(e.client.post(url, json=request | first_values))
    assert first["currency"] == ("INR" if explicit_first else "USD")
    if legacy:
        stored = e.db.query(FinanceChargingCost).filter_by(action_id=action).one()
        encoded = ChargingCostCommand(**(request | first_values)).model_dump(
            mode="json"
        )
        stored.command_hash = digest(encoded | {"session_id": sid})
        e.db.commit()
    assert data(e.client.post(url, json=request | first_values)) == first
    assert e.client.post(url, json=request | changed_values).status_code == 409
    assert receipt(e, sid)["revision"] == first["revision"]


def admin_cost(e, sid, revision, mode, action, **fields):
    e.current[0] = e.admin
    return e.client.post(
        f"/api/v1/admin/finance/economics/charging/{sid}",
        json=dict(
            partner_id=e.partner.id,
            asset_id=e.asset.id,
            action_id=action,
            expected_revision=revision,
            mode=mode,
            **fields,
        ),
    )


def admin_void(e, paid):
    e.current[0] = e.admin
    return data(
        e.client.post(
            "/api/v1/admin/finance/economics/expenses",
            json={
                "partner_id": e.partner.id,
                "asset_id": e.asset.id,
                "owner_key": e.driver.id,
                "entry_id": paid["linked_expense_id"],
                "charging_session_id": paid["session_id"],
                "expected_revision": 1,
                "action_id": "void-payment",
                "is_void": True,
                "local_date": paid["local_date"],
                "currency": paid["currency"],
                "category": "charging",
                "amount": paid["amount"],
                "note": "Payment refunded",
            },
        )
    )


def test_final_original_amount_currency_and_note_survive_all_decisions(e):
    data(tariff(e))
    data(
        tariff(e, action_id="usd", currency="USD", unit_price_per_kwh=2, session_fee=1)
    )
    sid = finish(e)
    first = receipt(e, sid)
    corrected = data(
        edit(
            e,
            sid,
            first["revision"],
            "estimate",
            "meter",
            charged_kwh=3,
            currency="USD",
            note="USD meter invoice",
        )
    )
    refreshed = data(edit(e, sid, corrected["revision"], "estimate", "refresh"))
    unavailable = data(
        edit(
            e,
            sid,
            refreshed["revision"],
            "estimate",
            "clear-position",
            latitude=None,
            longitude=None,
            note="Incorrect GPS",
        )
    )
    excluded = data(
        edit(e, sid, unavailable["revision"], "exclude", "exclude", note="Personal use")
    )
    paid = data(
        edit(
            e,
            sid,
            excluded["revision"],
            "manual",
            "payment",
            amount=9,
            currency="USD",
            note="Verified payment",
        )
    )
    admin_void(e, paid)
    voided = receipt_after_driver(e, sid)
    assert corrected["amount"] == refreshed["amount"] == 7
    assert refreshed["correction_note"] == "USD meter invoice"
    assert unavailable["status"] == "unavailable"
    assert voided["status"] == excluded["status"] == "excluded"
    assert paid["amount"] == 9
    for view in (first, corrected, refreshed, unavailable, excluded, paid, voided):
        assert (view["estimated_amount"], view["estimated_currency"]) == (24, "INR")


@pytest.mark.parametrize("with_frozen_rate", [True, False])
def test_final_historical_manual_void_uses_only_applicable_frozen_evidence(
    e, with_frozen_rate
):
    data(tariff(e))
    sid = finish(
        e,
        start_fields={
            "lat": 21 if with_frozen_rate else 20,
            "lng": 72,
            "soc_start": 10,
        },
        end_fields={"soc_end": 30},
    )
    first = receipt(e, sid)
    e.asset.enrollment_active = False
    e.db.get(Vehicle, e.trip.vehicle_id).battery_capacity_kwh = 50
    e.db.commit()
    correction = (
        {"charged_kwh": None} if with_frozen_rate else {"latitude": 21, "longitude": 72}
    )
    paid = data(
        admin_cost(
            e,
            sid,
            first["revision"],
            "manual",
            "historical-payment",
            amount=10,
            note="Historical correction",
            **correction,
        )
    )
    admin_void(e, paid)
    restored = receipt_after_driver(e, sid)
    assert not restored["can_estimate"] and restored["amount"] is None
    assert restored["status"] == "unavailable"
    assert restored["estimated_amount"] == first["amount"]


def test_final_replacement_account_cannot_read_original_linked_purchase_or_activity(e):
    sid = finish(e)
    paid = data(
        admin_cost(
            e,
            sid,
            receipt(e, sid)["revision"],
            "manual",
            "admin-payment",
            amount=37,
            note="Original account invoice",
        )
    )
    e.current[0] = e.user
    trip = data(
        e.client.post(
            "/api/v1/mobile/trips/start", json={"vehicle_id": e.trip.vehicle_id}
        )
    )
    charge = data(
        e.client.post(
            "/api/v1/mobile/charging/start",
            json={
                "vehicle_id": e.trip.vehicle_id,
                "location": {"lat": 21, "lng": 72},
                "charger_name": "Original station",
            },
        )
    )
    e.outsider.driver_id = e.driver.id
    e.db.commit()
    e.current[0] = e.outsider
    other = summary(e)
    assert other["charging_sessions"] == [] and other["trips"] == []
    assert not any(day["expenses"] for day in other["daily"])
    me = data(e.client.get("/api/v1/mobile/me"))
    assert me["active_trip"] is None and me["active_charging"] is None
    assert (
        e.client.get(
            f"{MOBILE}/charging/{sid}", params={"asset_id": e.asset.id}
        ).status_code
        == 404
    )
    e.current[0] = e.user
    own = summary(e)
    assert own["daily"][0]["expenses"][0]["entry_id"] == paid["linked_expense_id"]
    assert own["daily"][0]["charging_cash_paid"] == 37 and len(own["trips"]) == 1
    me = data(e.client.get("/api/v1/mobile/me"))
    assert (
        me["active_trip"]["id"] == trip["id"]
        and me["active_charging"]["id"] == charge["id"]
    )


def test_final_recording_rejects_inactive_trip_and_projection_ignores_stale_link(e):
    data(tariff(e))
    e.current[0] = e.user
    late = e.trip.ended_at + timedelta(days=1)
    response = e.client.post(
        "/api/v1/mobile/charging/start",
        json={
            "started_at": late.isoformat(),
            "trip_session_id": e.trip.id,
            "vehicle_id": e.trip.vehicle_id,
        },
    )
    assert response.status_code in {404, 409, 422}
    finish(
        e,
        started=late,
        start_fields={"lat": 21, "lng": 72, "trip_session_id": e.trip.id},
    )
    data(
        statement(
            e,
            {
                "asset_id": e.asset.id,
                "action_id": "work",
                "expected_revision": 0,
                "mode": "manual",
                "amount": 100,
                "energy_kwh": 1,
            },
        )
    )
    assert summary(e)["daily"][0]["energy_cost"] is None
    finish(
        e,
        started=e.trip.started_at + timedelta(minutes=3),
        start_fields={"lat": 21, "lng": 72, "trip_session_id": e.trip.id},
    )
    assert summary(e)["daily"][0]["energy_cost"] == 15


def test_final_downgrade_to_read_only_during_lookup_preserves_receipt(e, monkeypatch):
    from app.models import User
    from app.services import charging_price_lookup

    sid = finish(e)
    before = receipt(e, sid)

    def downgrade(**kwargs):
        with database.SessionLocal() as second:
            second.get(User, e.admin.id).access_mode = "read_only"
            second.commit()
        return {"status": "unavailable", "reason": "No reviewed price"}

    monkeypatch.setattr(charging_price_lookup, "lookup_charging_price", downgrade)
    result = admin_cost(e, sid, before["revision"], "estimate", "downgraded")
    assert result.status_code == 403
    assert receipt_after_driver(e, sid)["revision"] == before["revision"]


def test_final_legacy_cleared_receipt_recovers_first_amount_on_read_and_first_write(e):
    from app.models import FinanceChargingCost

    data(tariff(e))
    data(tariff(e, action_id="usd", currency="USD", unit_price_per_kwh=2))
    sid = finish(e)
    corrected = data(
        edit(
            e,
            sid,
            receipt(e, sid)["revision"],
            "estimate",
            "usd-change",
            currency="USD",
            note="Paid in USD",
        )
    )
    cleared = data(
        edit(
            e,
            sid,
            corrected["revision"],
            "estimate",
            "loc-clear",
            latitude=None,
            longitude=None,
            note="Wrong location",
        )
    )
    # Model the pre-lineage JSON shape, which only stored the latest estimate.
    for row in e.db.query(FinanceChargingCost).filter_by(session_id=sid):
        row.basis = {
            key: value
            for key, value in row.basis.items()
            if not key.startswith("original_estimated_")
        }
    e.db.commit()
    original_read = receipt(e, sid)
    assert original_read["amount"] is None and original_read["currency"] == "USD"
    paid = data(
        edit(
            e,
            sid,
            cleared["revision"],
            "manual",
            "legacy-payment",
            currency="USD",
            amount=6,
            note="Original payment slip",
        )
    )
    for view in (original_read, paid):
        assert (view["estimated_amount"], view["estimated_currency"]) == (24, "INR")


def test_final_historical_meter_correction_keeps_frozen_rate_even_after_retirement(e):
    published = data(tariff(e))
    sid = finish(e)
    initial = receipt(e, sid)
    e.asset.enrollment_active = False
    e.db.commit()
    e.current[0] = e.admin
    data(
        e.client.post(
            TARIFFS + "/" + published["id"] + "/retire",
            json={
                "partner_id": e.partner.id,
                "action_id": "retire-rate",
                "note": "Rate retired",
            },
        )
    )
    paid = data(
        admin_cost(
            e,
            sid,
            initial["revision"],
            "manual",
            "meter-revision",
            amount=28,
            charged_kwh=3,
            note="Verified historical meter",
        )
    )
    admin_void(e, paid)
    restored = receipt_after_driver(e, sid)
    assert restored["status"] == "estimated" and not restored["can_estimate"]
    assert (
        restored["amount"],
        restored["estimated_amount"],
        restored["tariff_id"],
    ) == (34, 24, published["id"])


def test_recovery_historical_location_returns_to_original_frozen_evidence(
    e, monkeypatch
):
    from app.services import finance_charging as ledger

    rate = data(tariff(e))
    sid = finish(e)
    original = receipt(e, sid)
    e.asset.enrollment_active = False
    e.db.commit()

    def forbidden(*args, **kwargs):
        pytest.fail("Historical edit consulted a current rate or vehicle calibration")

    monkeypatch.setattr(ledger, "estimate", forbidden)
    monkeypatch.setattr(ledger, "purchased_energy", forbidden)
    moved = data(
        admin_cost(
            e,
            sid,
            original["revision"],
            "manual",
            "moved-away",
            latitude=20,
            longitude=71,
            amount=26,
            note="Investigate alternate site",
        )
    )
    assert moved["tariff_id"] is None
    restored = data(
        admin_cost(
            e,
            sid,
            moved["revision"],
            "manual",
            "returned",
            latitude=21,
            longitude=72,
            amount=26,
            note="Verified original site",
        )
    )
    assert restored["tariff_id"] == rate["id"] and not restored["can_estimate"]
    data(
        e.client.post(
            "/api/v1/admin/finance/economics/expenses",
            json={
                "partner_id": e.partner.id,
                "asset_id": e.asset.id,
                "owner_key": e.driver.id,
                "entry_id": restored["linked_expense_id"],
                "expected_revision": 2,
                "action_id": "refund",
                "category": "charging",
                "amount": 26,
                "local_date": restored["local_date"],
                "is_void": True,
                "note": "Refund verified",
            },
        )
    )
    final = receipt_after_driver(e, sid)
    assert (
        final["status"],
        final["amount"],
        final["estimated_amount"],
        final["tariff_id"],
    ) == ("estimated", 24, 24, rate["id"])


def test_recovery_start_lookup_has_no_write_and_validates_owner_and_vehicle(e):
    e.current[0] = e.user
    path = "/api/v1/mobile/charging/submission"
    params = {"action_id": "attempt-1", "vehicle_id": e.trip.vehicle_id}
    assert data(e.client.get(path, params=params)) is None
    start = {"idempotency_key": "attempt-1", "vehicle_id": e.trip.vehicle_id}
    row = data(e.client.post("/api/v1/mobile/charging/start", json=start))
    assert data(e.client.get(path, params=params))["status"] == "active"
    assert data(e.client.get(path, params=params | {"vehicle_id": "other"})) is None
    e.outsider.driver_id = e.driver.id
    e.db.commit()
    e.current[0] = e.outsider
    assert data(e.client.get(path, params=params)) is None
    e.current[0] = e.user
    data(
        e.client.post(
            "/api/v1/mobile/charging/end", json={"charging_session_id": row["id"]}
        )
    )
    matched = data(e.client.get(path, params=params))
    assert matched["id"] == row["id"] and matched["status"] == "completed"
    assert e.db.query(MobileChargingSession).count() == 1


def test_recovery_admin_cancels_orphan_without_recording_a_purchase(e):
    from app.models import FinanceChargingCost, SecurityEvent
    from app.models.finance_economics import FinanceExpense
    from app.services.finance_charging import enqueue_charging
    from app.services.serializers import mobile_charging_session_dict

    charge = MobileChargingSession(
        user_id=e.user.id,
        driver_id=e.driver.id,
        vehicle_id=e.trip.vehicle_id,
        trip_session_id=e.trip.id,
        charger_name="Original station",
        started_at=e.trip.started_at,
        idempotency_key="orphan",
        lat=21,
        lng=72,
    )
    e.db.add(charge)
    e.user.is_active = False
    e.outsider.driver_id = e.driver.id
    e.db.commit()
    listing = "/api/v1/admin/charging/open"
    endpoint = f"/api/v1/admin/charging/{charge.id}/cancel"
    command = {
        "action_id": "cancel-1",
        "reason": "Original account disabled during reassignment",
    }
    e.current[0] = e.outsider
    assert e.client.get(listing).status_code == 403
    assert e.client.post(endpoint, json=command).status_code == 403
    assert (
        e.client.post(
            "/api/v1/mobile/charging/start", json={"vehicle_id": e.trip.vehicle_id}
        ).status_code
        == 409
    )
    e.current[0] = e.admin
    assert [row["id"] for row in data(e.client.get(listing))] == [charge.id]
    e.admin.access_mode = "read_only"
    e.db.commit()
    assert e.client.post(endpoint, json=command).status_code == 403
    e.admin.access_mode = "full"
    e.db.commit()
    assert e.client.post(endpoint, json=command | {"reason": "?"}).status_code == 422
    cancelled = data(e.client.post(endpoint, json=command))
    assert data(e.client.post(endpoint, json=command)) == cancelled
    assert (
        e.client.post(
            endpoint, json=command | {"reason": "Changed explanation"}
        ).status_code
        == 409
    )
    assert data(e.client.get(listing)) == []
    assert cancelled["status"] == "cancelled" and cancelled["ended_at"] is None
    assert (
        cancelled["charger_name"] == "Original station"
        and cancelled["user_id"] == e.user.id
    )
    assert mobile_charging_session_dict(charge)["status"] == "cancelled"
    audit = (
        e.db.query(SecurityEvent)
        .filter_by(event_type="charging_session_cancelled")
        .one()
    )
    assert (
        audit.user_id == e.admin.id
        and audit.event_metadata["reason"] == command["reason"]
    )
    assert (
        e.db.query(FinanceChargingCost).count()
        == e.db.query(FinanceExpense).count()
        == 0
    )
    assert enqueue_charging(e.db, charge) == []
    e.user.is_active = True
    e.db.commit()
    e.current[0] = e.user
    assert data(e.client.get("/api/v1/mobile/me"))["active_charging"] is None
    assert (
        e.client.post(
            "/api/v1/mobile/charging/end", json={"charging_session_id": charge.id}
        ).status_code
        == 409
    )
    assert (
        summary(e)["charging_sessions"] == []
        and summary(e)["daily"][0]["charging_stop_count"] == 0
    )
    e.current[0] = e.outsider
    fresh = data(
        e.client.post(
            "/api/v1/mobile/charging/start", json={"vehicle_id": e.trip.vehicle_id}
        )
    )
    assert fresh["id"] != charge.id and fresh["status"] == "active"
    data(
        e.client.post(
            "/api/v1/mobile/charging/end", json={"charging_session_id": fresh["id"]}
        )
    )
    e.current[0] = e.admin
    assert (
        e.client.post(
            f"/api/v1/admin/charging/{fresh['id']}/cancel", json=command
        ).status_code
        == 409
    )


def test_recovery_cancelled_legacy_trip_stop_never_enters_virtual_finance(e):
    from app.services.finance_charging import enqueue_charging

    row = MobileChargingSession(
        trip_session_id=e.trip.id,
        vehicle_id=e.trip.vehicle_id,
        driver_id=e.driver.id,
        user_id=e.user.id,
        started_at=e.trip.started_at,
        ended_at=e.trip.ended_at,
        context={"cancelled_at": e.trip.ended_at.isoformat() + "Z"},
    )
    e.db.add(row)
    e.db.commit()
    e.current[0] = e.user
    assert enqueue_charging(e.db, row) == []
    assert (
        e.client.get(
            f"{MOBILE}/charging/{row.id}", params={"asset_id": e.asset.id}
        ).status_code
        == 404
    )
    assert summary(e)["charging_sessions"] == []
    # A legacy pending row also cannot be projected, refreshed or retried.
    from app.services.finance_charging import initial_receipt, resolve_pending

    pending = initial_receipt(e.partner, e.asset.id, row, queued=True)
    e.db.add(pending)
    e.db.commit()
    assert not resolve_pending(e.db, pending.id)
    assert (
        e.client.get(
            f"{MOBILE}/charging/{row.id}", params={"asset_id": e.asset.id}
        ).status_code
        == 404
    )
    assert summary(e)["charging_sessions"] == []


def test_recovery_delayed_old_start_cannot_reopen_after_new_stop_finished(e):
    sid = finish(e)
    late_request = {
        "started_at": (WHEN - timedelta(minutes=5)).isoformat(),
        "idempotency_key": "arrived-late",
        "vehicle_id": e.trip.vehicle_id,
    }
    response = e.client.post("/api/v1/mobile/charging/start", json=late_request)
    assert response.status_code == 409 and sid not in response.text
    assert e.db.query(MobileChargingSession).count() == 1
