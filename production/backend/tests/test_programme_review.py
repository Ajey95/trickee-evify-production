from datetime import datetime, timezone, timedelta
from decimal import Decimal
from types import SimpleNamespace
import csv, io
from sqlalchemy import select
from test_finance_economics import env as env, rate, command, statement
from test_programme_corrections import prepared
from test_programmes import PREFIX
from app.models.programmes import ProgrammeEntry as E, ProgrammePolicy
from app.services.programme_worker import reconcile


def test_correct_distance_reprices_pinned_benchmark(env):
    from app.services.finance_ingest import import_records
    from app.services.finance_access import FinanceScope

    e = env
    e.db.add(ProgrammePolicy.demo(e.partner.id, e.asset.id, datetime(2025, 1, 1)))
    e.db.commit()
    card = rate(e)
    args = command(e, card)
    args.pop("energy_kwh")
    args.pop("distance_km")
    # Ten minutes at 60 km/h with eleven measured odometer observations.
    e.trip.ended_at = e.trip.started_at + timedelta(minutes=10)

    def odos(scale):
        records = [
            dict(
                asset_id=e.asset.external_asset_id,
                event_id=str(i),
                event_at=(e.trip.started_at + timedelta(minutes=i)).isoformat() + "Z",
                odometer_km=100 + scale * i,
            )
            for i in range(11)
        ]
        import_records(
            e.db,
            FinanceScope(e.admin.id, e.partner.id, True),
            e.asset.source,
            records,
            {},
            preview=False,
        )
        e.db.commit()

    odos(1)
    assert statement(e, args).status_code == 200

    def carbon():
        assert reconcile(e.db, e.partner.id, 5) == 1
        return e.db.scalar(
            select(E).where(E.kind == "trip").order_by(E.created_at.desc()).limit(1)
        ).payload["carbon"]

    assert Decimal(carbon()["wall_kwh"]) == Decimal(".444444")
    odos(2)
    assert Decimal(carbon()["wall_kwh"]) == Decimal(".888889")


def test_pin_enrollment_boundary_on_correction(env):
    e = env
    prepared(e)

    def move(start):
        e.trip.started_at = start
        e.trip.ended_at = start + timedelta(minutes=24)
        e.db.commit()
        reconcile(e.db, e.partner.id, 3)
        return e.db.scalar(
            select(E).filter_by(kind="trip").order_by(E.created_at.desc()).limit(1)
        ).payload

    assert move(datetime(2026, 2, 1))["carbon"]["state"] == "available"
    assert move(datetime(2025, 12, 30))["carbon"]["state"] == "unavailable"


def test_correction_legs_share_posting_instant(env):
    e = env
    q = prepared(e)
    first = e.client.get(PREFIX + "/carbon", params=q).json()["data"]
    e.trip.status = "cancelled"
    e.db.commit()
    reconcile(e.db, e.partner.id, 3)
    legs = e.db.scalars(select(E).order_by(E.created_at.desc()).limit(2)).all()
    assert legs[0].created_at == legs[1].created_at
    cutoff = legs[0].created_at.replace(tzinfo=timezone.utc)

    def get(at):
        return e.client.get(
            PREFIX + "/carbon", params=q | dict(as_of=at.isoformat())
        ).json()["data"]

    assert Decimal(
        get(cutoff - timedelta(microseconds=1))["avoided_kg_co2"]
    ) == Decimal(first["avoided_kg_co2"])
    assert Decimal(get(cutoff)["avoided_kg_co2"]) == 0


def test_pending_export_both_periods_and_historical_coverage(env):
    e = env
    q = prepared(e)
    before = e.client.get(PREFIX + "/carbon", params=q).json()["data"]
    e.trip.started_at -= timedelta(days=10)
    e.trip.ended_at -= timedelta(days=10)
    e.db.commit()
    pending_at = datetime.now(timezone.utc).isoformat()
    for month in ("2026-11-01", "2026-12-01"):
        args = q | dict(month=month)
        now = e.client.get(PREFIX + "/carbon", params=args).json()["data"]
        assert now.get("pending_trips") == 1 and now["state"] == "pending"
        row = next(
            csv.DictReader(
                io.StringIO(e.client.get(PREFIX + "/carbon/export", params=args).text)
            )
        )
        assert row["state"] == "pending" and row["pending_trips"] == "1"
    reconcile(e.db, e.partner.id, 3)
    assert (
        e.client.get(PREFIX + "/carbon", params=q | dict(as_of=before["as_of"])).json()[
            "data"
        ]
        == before
    )
    assert (
        e.client.get(PREFIX + "/carbon", params=q | dict(as_of=pending_at)).json()[
            "data"
        ]["pending_trips"]
        == 1
    )


def test_stationary_metered_emissions_are_negative():
    from app.services.carbon_accounting import avoided

    result = avoided(0, "1.50", "wall", "petrol", "45", ".9")
    assert result["state"] == "available" and Decimal(
        result["avoided_kg_co2"]
    ) == Decimal("-1.065")
    assert avoided(None, 1, "wall", "petrol", 45, ".9")["state"] == "unavailable"


def test_stationary_trip_with_dedicated_meter_posts_negative_carbon(env):
    from app.services.finance_ingest import import_records
    from app.services.finance_access import FinanceScope

    e = env
    q = prepared(e)
    data = [
        dict(
            asset_id=e.asset.external_asset_id,
            event_id=f"odo{i}",
            event_at=(e.trip.started_at + timedelta(minutes=i)).isoformat() + "Z",
            odometer_km=105,
        )
        for i in range(25)
    ]
    import_records(
        e.db,
        FinanceScope(e.admin.id, e.partner.id, True),
        e.asset.source,
        data,
        {},
        preview=False,
    )
    e.db.commit()
    cmd = dict(
        asset_id=e.asset.id,
        action_id="stationary",
        trip_id=e.trip.id,
        receipt_reference="stationary meter",
        expected_revision=0,
        wall_kwh="1.50",
        allocation="entire_meter_reading_exclusively_for_this_trip",
    )
    assert e.client.post(PREFIX + "/carbon/meter", json=cmd).status_code == 200
    assert reconcile(e.db, e.partner.id, 4) == 1
    result = e.client.get(PREFIX + "/carbon", params=q).json()["data"]
    assert result["eligible_trips"] == 1 and Decimal(
        result["avoided_kg_co2"]
    ) == Decimal("-1.065")


def test_odometer_order_requires_explicit_correction(env):
    e = env
    prepared(e)
    from zoneinfo import ZoneInfo

    today = datetime.now(ZoneInfo(e.partner.timezone)).date()
    args = dict(
        asset_id=e.asset.id,
        record_key="commission",
        action_id="s1",
        expected_revision=0,
        serviced_on=str(today - timedelta(days=10)),
        service_type="commissioning",
        odometer_km="100",
        source="documented service",
    )
    assert e.client.post(PREFIX + "/services", json=args).status_code == 200
    reading = args | dict(
        record_key="reading",
        action_id="s2",
        serviced_on=str(today),
        service_type="odometer_observation",
        odometer_km="3200",
    )
    assert e.client.post(PREFIX + "/services", json=reading).status_code == 200
    smaller = reading | dict(
        record_key="new-reading", action_id="s3", odometer_km="3050"
    )
    assert e.client.post(PREFIX + "/services", json=smaller).status_code == 422
    assert (
        e.client.post(
            PREFIX + "/services",
            json=reading
            | dict(action_id="correct", expected_revision=1, odometer_km="3050"),
        ).status_code
        == 200
    )


def test_exact_finance_premium_persisted(env):
    from app.models.finance import FinanceAssessment, FinanceInsurancePlan
    from app.services.finance_insurance import assess

    e = env
    rules = dict(
        version="exact",
        min_samples=5,
        min_days=1,
        require_verified_driver=True,
        conditions=[
            dict(
                metric="average_temperature",
                op="gte",
                threshold=0,
                outcome="maintain",
                reason="demo",
                premium_multiplier="1.1111",
            )
        ],
    )
    plan = FinanceInsurancePlan(
        partner_id=e.partner.id,
        asset_id=e.asset.id,
        insurer="example",
        policy_reference="q",
        source_reference="supplied",
        premium=Decimal("99999999999999.99"),
        effective_at=datetime(2026, 1, 1),
        rules=rules,
    )
    e.db.add(plan)
    e.db.flush()
    metric = dict(
        input_hash="exact",
        quality={"sample_count": 10},
        event_ids=[],
        archetype={},
        metrics={
            "average_temperature": dict(value=30, sample_count=10, observed_days=1)
        },
    )
    response = assess(
        e.db,
        SimpleNamespace(partner_id=e.partner.id),
        e.asset,
        metric,
        plan,
        datetime(2026, 1, 1),
        datetime(2026, 2, 1),
    )
    assert isinstance(response["proposed_premium"], float)
    assert (
        e.db.get(FinanceAssessment, response["id"]).payload["proposed_premium"]
        == "111109999999999.99"
    )


def test_corrected_interval_survives_later_reassignment(env):
    from app.models import Driver
    from app.models.programmes import ProgrammeTrip
    from app.services.finance_ingest import import_records
    from app.services.finance_access import FinanceScope

    e = env
    prepared(e)
    e.trip.started_at -= timedelta(minutes=2)
    from app.models.entities import MobileLocationPoint

    for offset in range(0, 26 * 60, 10):
        stamp = e.trip.started_at + timedelta(seconds=offset)
        e.db.add(
            MobileLocationPoint(
                user_id=e.user.id,
                driver_id=e.driver.id,
                vehicle_id=e.trip.vehicle_id,
                lat=0,
                lng=0,
                accuracy_m=5,
                speed_mps=8,
                captured_at=stamp,
                received_at=stamp,
            )
        )
    e.db.commit()

    def projection():
        assert reconcile(e.db, e.partner.id, 5) == 1
        e.db.expire_all()
        return e.db.get(ProgrammeTrip, e.job.id).snapshot

    accepted = projection()
    assert accepted["carbon"]["state"] == "available" and accepted["points"] == 10
    replacement = Driver(
        fleet_id=e.driver.fleet_id,
        driver_code="OTHER-INTERVAL",
        full_name="Replacement",
    )
    e.db.add(replacement)
    e.db.flush()
    e.asset.operational_driver_id = replacement.id
    e.db.commit()
    import_records(
        e.db,
        FinanceScope(e.admin.id, e.partner.id, True),
        e.asset.source,
        [
            dict(
                asset_id=e.asset.external_asset_id,
                event_id="late",
                event_at=e.trip.started_at.isoformat() + "Z",
                speed=12,
            )
        ],
        {},
        preview=False,
    )
    e.db.commit()
    retained = projection()
    assert retained["carbon"] == accepted["carbon"] and retained["points"] == 10
    # A new extension after the transfer has no matching enrollment.
    e.trip.started_at -= timedelta(minutes=1)
    e.db.commit()
    withdrawn = projection()
    assert withdrawn["carbon"]["state"] == "unavailable" and withdrawn["points"] == 0
    # Revisiting an old interval is another revision, not a reusable authorization.
    e.trip.started_at += timedelta(minutes=1)
    e.db.commit()
    assert projection()["carbon"]["state"] == "unavailable"


def test_earlier_same_day_service_metadata_can_be_corrected(env):
    from zoneinfo import ZoneInfo

    e = env
    prepared(e)
    today = datetime.now(ZoneInfo(e.partner.timezone)).date().isoformat()
    morning = dict(
        asset_id=e.asset.id,
        record_key="morning",
        action_id="first",
        expected_revision=0,
        serviced_on=today,
        service_type="routine",
        odometer_km="100",
        source="receipt",
    )
    new = morning | dict(
        record_key="afternoon",
        action_id="later",
        odometer_km="200",
        service_type="routine",
    )
    post = lambda c: e.client.post(PREFIX + "/services", json=c)
    assert post(morning).status_code == post(new).status_code == 200
    fix = morning | dict(
        expected_revision=1, action_id="fix-label", source="correct receipt"
    )
    assert post(fix).status_code == 200
    maintenance = e.client.get(
        PREFIX + "/summary", params=dict(asset_id=e.asset.id, month="2026-12-01")
    ).json()["data"]["maintenance"]
    assert Decimal(maintenance["routine"]["next_odometer_km"]) == 3200
    assert (
        post(
            fix | dict(expected_revision=2, action_id="calibration", odometer_km="110")
        ).status_code
        == 200
    )
    assert (
        post(
            fix
            | dict(
                expected_revision=3, action_id="exceeds-afternoon", odometer_km="201"
            )
        ).status_code
        == 422
    )
    assert (
        post(
            new | dict(record_key="evening", action_id="rollback", odometer_km="190")
        ).status_code
        == 422
    )


def test_credit_case_month_matches_submission_and_unknown_coverage(env):
    from app.models import MobileTripSession
    from app.models.programmes import ProgrammeTrackingStart
    from app.services.finance_completion import enqueue_completion

    e = env
    q = prepared(e)
    trip = MobileTripSession(
        vehicle_id=e.trip.vehicle_id,
        user_id=e.user.id,
        driver_id=e.driver.id,
        started_at=datetime(2026, 11, 15, 1),
        ended_at=datetime(2026, 11, 15, 2),
        status="completed",
    )
    e.db.add(trip)
    e.db.flush()
    enqueue_completion(
        e.db,
        vehicle_id=trip.vehicle_id,
        driver_id=trip.driver_id,
        origin="mobile_session",
        origin_id=trip.id,
        completed_at=trip.ended_at,
    )
    e.db.commit()
    claim = q | dict(
        case_id="dec",
        action_id="create",
        transition="draft",
        expected_revision=0,
        evidence_reference="receipts",
    )
    assert e.client.post(PREFIX + "/credit-cases", json=claim).status_code == 200
    assert (
        e.client.post(
            PREFIX + "/credit-cases",
            json=claim
            | dict(action_id="submit", transition="submit", expected_revision=1),
        ).status_code
        == 200
    )
    case = lambda: e.client.get(
        PREFIX + "/credit-cases/dec", params={"asset_id": e.asset.id}
    ).json()["data"]["current_state"]
    assert case() == "submitted"
    # Simulate posting-only history at a cutoff that predates reliable tracking.
    e.db.get(ProgrammeTrackingStart, 1).started_at = datetime.now(timezone.utc).replace(
        tzinfo=None
    ) + timedelta(days=1)
    e.db.commit()
    assert case() == "coverage_unknown"
    draft = claim | dict(case_id="untracked", action_id="newdraft")
    assert e.client.post(PREFIX + "/credit-cases", json=draft).status_code == 200
    assert (
        e.client.post(
            PREFIX + "/credit-cases",
            json=draft
            | dict(
                action_id="unknown-submit", expected_revision=1, transition="submit"
            ),
        ).status_code
        == 409
    )
