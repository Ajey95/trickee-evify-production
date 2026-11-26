"""Regression cases from the independent finance review."""

from datetime import datetime
import pytest
from fastapi import HTTPException
from app.models import User
from app.models.finance import FinanceAsset, FinanceTelemetryEvent, FinanceInsurancePlan
from app.services.finance_access import FinanceScope
from test_finance_data import finance
from test_finance_completion import enrolled


@pytest.fixture(autouse=True)
def enabled(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("FINANCE_ENABLED", "true")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_reimport_with_corrected_units_revises_normalized_values(finance):
    from app.services.finance_ingest import import_records

    db, scope = finance
    raw = [
        {
            "asset_id": "EV",
            "event_id": "e1",
            "event_at": "2026-11-01T12:00:00Z",
            "odometer_km": 100,
        }
    ]
    import_records(db, scope, "test", raw, {"odometer_unit": "km"}, preview=False)
    result = import_records(
        db,
        scope,
        "test",
        raw,
        {"odometer_unit": "miles", "version": "v2"},
        preview=False,
    )
    assert result["accepted"] == 1 and result["revisions"] == 1
    rows = (
        db.query(FinanceTelemetryEvent).order_by(FinanceTelemetryEvent.revision).all()
    )
    assert rows[-1].values["odometer_km"] == pytest.approx(160.9344)


def test_calendar_cards_do_not_present_october_as_november(finance):
    from app.services.finance_ingest import import_records
    from app.services.finance_metrics import asset_metrics

    db, scope = finance
    import_records(
        db,
        scope,
        "test",
        [
            {
                "asset_id": "STALE",
                "event_at": "2026-10-01T12:00:00Z",
                "odometer_km": 10,
            },
            {
                "asset_id": "STALE",
                "event_at": "2026-10-01T12:01:00Z",
                "odometer_km": 11,
            },
        ],
        {},
        preview=False,
    )
    a = db.query(FinanceAsset).one()
    result = asset_metrics(
        db, scope, a.id, datetime(2026, 10, 1), datetime(2026, 11, 15)
    )
    for key in ("daily_km", "weekly_km", "monthly_km"):
        assert result["metrics"][key]["value"] is None


def test_future_policy_cannot_hide_an_applicable_policy(finance):
    from app.routers.finance import latest_plan

    db, scope = finance
    a = FinanceAsset(partner_id=scope.partner_id, source="test", external_asset_id="EV")
    db.add(a)
    db.flush()
    current = FinanceInsurancePlan(
        partner_id=scope.partner_id,
        asset_id=a.id,
        policy_reference="now",
        insurer="test",
        premium=600,
        effective_at=datetime(2020, 1, 1),
        source_reference="current",
    )
    future = FinanceInsurancePlan(
        partner_id=scope.partner_id,
        asset_id=a.id,
        policy_reference="future",
        insurer="test",
        premium=900,
        effective_at=datetime(2100, 1, 1),
        source_reference="future",
    )
    db.add_all([current, future])
    db.flush()
    assert latest_plan(db, scope, a.id).id == current.id


def test_worker_lock_order_matches_bill_submission(enrolled, monkeypatch):
    from sqlalchemy.orm import Query
    from app.services.finance_completion import enqueue_completion, collect_job

    db, p, a, u, d, v = enrolled
    job = enqueue_completion(
        db,
        vehicle_id=v.id,
        driver_id=d.id,
        origin="mobile_session",
        origin_id="lock",
        completed_at=datetime(2026, 11, 1),
        ride_id="r",
    )[0]
    db.commit()
    locks = []
    original = Query.with_for_update

    def watch(self, *args, **kwargs):
        locks.append(self.column_descriptions[0]["entity"].__tablename__)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Query, "with_for_update", watch)
    collect_job(db, job.id, now=datetime(2026, 11, 2))
    assert locks[:3] == [
        "finance_partners",
        "finance_assets",
        "finance_earnings_outbox",
    ]


def test_label_patch_preserves_enrolled_vehicle_and_driver_links(enrolled):
    from app.routers.finance import update_asset, AssetUpdate

    db, p, a, u, d, v = enrolled
    admin = User(email="patch@admin.test", full_name="Admin", role="trickee_admin")
    db.add(admin)
    db.commit()
    update_asset(a.id, AssetUpdate(partner_id=p.id, label="Renamed"), db, admin)
    assert (
        a.operational_vehicle_id == v.id
        and a.operational_driver_id == d.id
        and a.enrollment_active
    )


def test_import_mapping_cannot_write_internal_coverage(finance):
    from app.services.finance_ingest import import_records

    db, scope = finance
    with pytest.raises(HTTPException) as error:
        import_records(
            db,
            scope,
            "test",
            [{"asset_id": "EV", "event_at": "2026-11-01T12:00:00Z", "soc": 80}],
            {"earnings_coverage": "bad"},
            preview=False,
        )
    assert error.value.status_code == 422


def test_ride_attribution_survives_current_asset_driver_change(finance):
    from app.services.finance_earnings import accept_bill, earnings_summary

    db, scope = finance
    a = FinanceAsset(
        partner_id=scope.partner_id,
        source="test",
        external_asset_id="EV",
        driver_reference="A",
        driver_verified=True,
    )
    db.add(a)
    db.commit()
    row = accept_bill(
        db,
        scope,
        a.id,
        {
            "ride_id": "r",
            "completed_at": "2026-11-01T12:00:00Z",
            "payout": "100",
            "source_reference": "bill",
        },
        evidence_level="documented",
    )
    db.commit()
    assert getattr(row, "driver_reference", None) == "A"
    a.driver_reference = "B"
    db.commit()
    result = earnings_summary(
        db,
        scope,
        a.id,
        datetime(2026, 11, 1),
        datetime(2026, 12, 1),
        driver_reference="A",
    )
    assert result["totals"][0]["payout"] == 100
    assert not earnings_summary(
        db,
        scope,
        a.id,
        datetime(2026, 11, 1),
        datetime(2026, 12, 1),
        driver_reference="B",
    )["totals"]


def test_insurer_rule_counts_actual_metric_evidence(finance):
    from app.services.finance_insurance import assess

    db, scope = finance
    a = FinanceAsset(
        partner_id=scope.partner_id,
        source="test",
        external_asset_id="EV",
        driver_reference="A",
        driver_verified=True,
    )
    db.add(a)
    db.flush()
    plan = FinanceInsurancePlan(
        partner_id=scope.partner_id,
        asset_id=a.id,
        policy_reference="p",
        insurer="test",
        premium=600,
        effective_at=datetime(2026, 1, 1),
        source_reference="rules",
        rules={
            "version": "test",
            "min_samples": 100,
            "min_days": 7,
            "require_verified_driver": True,
            "conditions": [
                {
                    "metric": "average_temperature",
                    "op": "gte",
                    "threshold": 60,
                    "outcome": "review_increase",
                    "reason": "supplied test rule",
                    "premium_multiplier": 1.2,
                }
            ],
        },
    )
    db.add(plan)
    db.flush()
    metrics = {
        "input_hash": "abc",
        "event_ids": [],
        "archetype": {"label": "data_poor"},
        "quality": {"sample_count": 100, "observed_days": 7},
        "metrics": {
            "average_temperature": {"value": 70, "sample_count": 1, "observed_days": 1}
        },
    }
    result = assess(
        db, scope, a, metrics, plan, datetime(2026, 11, 1), datetime(2026, 11, 10)
    )
    assert result["state"] == "insufficient_data" and result["proposed_premium"] is None


def test_finance_reuses_live_profile_boundary_and_peak_heat_logic(finance):
    from app.services.finance_ingest import import_records
    from app.services.finance_metrics import asset_metrics

    db, scope = finance
    rows = [
        {
            "asset_id": "RICH",
            "event_id": str(i),
            "event_at": f"2026-11-01T12:{i:02}:00Z",
            "soc": 20 if i == 0 else 50,
            "speed": 15,
            "current": 6,
            "temp_max": 30,
            "regen_status": True,
            "charge_plug": False,
        }
        for i in range(5)
    ]
    import_records(db, scope, "test", rows, {}, preview=False)
    a = db.query(FinanceAsset).one()
    first = asset_metrics(
        db, scope, a.id, datetime(2026, 11, 1), datetime(2026, 11, 1, 18, 30)
    )
    assert first["metrics"]["low_soc_share"]["value"] == 0
    assert first["archetype"]["label"] == "range_saver"
    rows[0] = {**rows[0], "temp_max": 80}
    import_records(db, scope, "test", [rows[0]], {}, preview=False)
    after = asset_metrics(
        db, scope, a.id, datetime(2026, 11, 1), datetime(2026, 11, 1, 18, 30)
    )
    assert after["archetype"]["label"] == "heat_stress_rider"


def test_late_bill_keeps_driver_from_completion_event(enrolled):
    from app.services.finance_completion import enqueue_completion, collect_job
    from app.models.finance import FinanceRideEarnings

    db, p, a, u, d, v = enrolled
    a.driver_reference = "driver-A"
    a.driver_verified = True
    db.commit()
    job = enqueue_completion(
        db,
        vehicle_id=v.id,
        driver_id=d.id,
        origin="mobile_session",
        origin_id="late-driver",
        completed_at=datetime(2026, 11, 1),
        ride_id="late-ride",
    )[0]
    db.commit()
    a.driver_reference = "driver-B"
    db.commit()
    collect_job(
        db,
        job.id,
        now=datetime(2026, 11, 2),
        connector=lambda _: {
            "ride_id": "late-ride",
            "completed_at": "2026-11-01T12:00:00Z",
            "payout": "100",
            "source_reference": "late-bill",
        },
    )
    assert db.query(FinanceRideEarnings).one().driver_reference == "driver-A"
