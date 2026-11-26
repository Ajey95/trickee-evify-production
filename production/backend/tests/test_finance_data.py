from datetime import datetime, timedelta
import pytest
from fastapi import HTTPException
from app.models import User
from app.models.finance import FinancePartner, FinanceAsset, FinanceTelemetryEvent
from app.services.finance_access import FinanceScope


@pytest.fixture
def finance(db_session):
    user = User(email="admin@finance.test", full_name="Admin", role="trickee_admin")
    p = FinancePartner(name="Pilot")
    db_session.add_all([user, p])
    db_session.commit()
    return db_session, FinanceScope(user.id, p.id, True)


def test_import_preserves_sparse_values_and_is_idempotent(finance):
    from app.services.finance_ingest import import_records

    db, scope = finance
    rows = [
        {
            "asset_id": "EV1",
            "event_at": "2026-11-01T00:00:00Z",
            "soc": 0,
            "odometer_km": 10,
        }
    ]
    first = import_records(db, scope, "pilot", rows, {}, preview=False)
    second = import_records(db, scope, "pilot", rows, {}, preview=False)
    assert first["accepted"] == 1 and second["duplicates"] == 1
    row = db.query(FinanceTelemetryEvent).one()
    assert row.data_tag == "finance" and row.partner_id == scope.partner_id
    assert row.values["soc"] == 0 and row.values.get("current") is None
    assert row.raw_payload == rows[0]


def test_invalid_time_quarantines_without_inventing_now(finance):
    from app.services.finance_ingest import import_records

    db, scope = finance
    result = import_records(
        db, scope, "pilot", [{"asset_id": "EV1", "event_at": "bad"}], {}, preview=False
    )
    assert result["quarantined"] == 1
    assert db.query(FinanceTelemetryEvent).count() == 0


def test_metrics_use_only_own_accepted_revisions_and_not_seeds(finance):
    from app.services.finance_ingest import import_records
    from app.services.finance_metrics import asset_metrics

    db, scope = finance
    rows = [
        {
            "asset_id": "D2",
            "event_id": str(i),
            "event_at": f"2026-11-01T00:{i:02}:00Z",
            "odometer_km": 10 + i,
            "soc": 80 - i,
        }
        for i in range(4)
    ]
    import_records(db, scope, "pilot", rows, {}, preview=False)
    asset = db.query(FinanceAsset).one()
    result = asset_metrics(
        db, scope, asset.id, datetime(2026, 11, 1), datetime(2026, 11, 1, 18, 30)
    )
    assert len(result["metrics"]) == 20
    assert result["metrics"]["daily_km"]["value"] == 3
    assert result["metrics"]["average_current"]["value"] is None
    assert result["archetype"]["label"] == "data_poor"
    corrected = {**rows[-1], "odometer_km": 12.5}
    import_records(db, scope, "pilot", [corrected], {}, preview=False)
    after = asset_metrics(
        db, scope, asset.id, datetime(2026, 11, 1), datetime(2026, 11, 1, 18, 30)
    )
    assert after["metrics"]["daily_km"]["value"] == 2.5


def test_tag_or_partner_injection_is_rejected(finance):
    from app.services.finance_ingest import import_records

    db, scope = finance
    with pytest.raises(HTTPException):
        import_records(
            db,
            scope,
            "pilot",
            [{"partner_id": "other", "asset_id": "EV1"}],
            {},
            preview=False,
        )


def test_earnings_totals_do_not_invent_projection(finance):
    from app.services.finance_earnings import accept_bill, earnings_summary

    db, scope = finance
    asset = FinanceAsset(
        partner_id=scope.partner_id, source="pilot", external_asset_id="EV1"
    )
    db.add(asset)
    db.commit()
    bill = {
        "ride_id": "ride-1",
        "completed_at": "2026-11-01T12:00:00Z",
        "gross": "500",
        "payout": "400",
        "currency": "INR",
        "source_reference": "statement:1",
    }
    accept_bill(db, scope, asset.id, bill, evidence_level="documented")
    db.commit()
    accept_bill(db, scope, asset.id, bill, evidence_level="documented")
    db.commit()
    result = earnings_summary(
        db, scope, asset.id, datetime(2026, 11, 1), datetime(2026, 12, 1)
    )
    assert result["totals"][0]["gross"] == 500
    assert result["totals"][0]["payout"] == 400
    assert result["totals"][0]["ride_count"] == 1
    assert result["projection"] is None
    assert "coverage" in result["projection_reason"].lower()


def test_projection_requires_covered_zero_days_and_verified_driver(finance):
    from app.services.finance_earnings import accept_bill, earnings_summary

    db, scope = finance
    a = FinanceAsset(
        partner_id=scope.partner_id,
        source="test",
        external_asset_id="E2",
        driver_verified=True,
        driver_reference="verified",
        mapping={
            "earnings_coverage": {
                "dates": [f"2026-11-{i:02}" for i in range(1, 8)],
                "currency": "INR",
                "evidence_level": "documented",
                "source_reference": "daily settlement",
            }
        },
    )
    db.add(a)
    db.commit()
    accept_bill(
        db,
        scope,
        a.id,
        {
            "ride_id": "r1",
            "completed_at": "2026-11-01T12:00:00Z",
            "payout": "7000",
            "source_reference": "settlement",
        },
        evidence_level="documented",
    )
    db.commit()
    result = earnings_summary(
        db, scope, a.id, datetime(2026, 11, 1), datetime(2026, 11, 8, 6)
    )
    assert result["projection"]["value"] == 30000
    a.mapping = {
        **a.mapping,
        "earnings_coverage": {
            **a.mapping["earnings_coverage"],
            "dates": ["2026-11-01"],
        },
    }
    db.commit()
    assert (
        earnings_summary(
            db, scope, a.id, datetime(2026, 11, 1), datetime(2026, 11, 8, 6)
        )["projection"]
        is None
    )


def test_same_commercial_ride_cannot_be_counted_under_another_asset(finance):
    from app.services.finance_earnings import accept_bill

    db, scope = finance
    a = FinanceAsset(
        partner_id=scope.partner_id, source="platform", external_asset_id="A"
    )
    b = FinanceAsset(
        partner_id=scope.partner_id, source="platform", external_asset_id="B"
    )
    db.add_all([a, b])
    db.commit()
    bill = {
        "ride_id": "unique-commercial-ride",
        "completed_at": "2026-11-01T12:00:00Z",
        "payout": "100",
        "source_reference": "statement",
    }
    accept_bill(db, scope, a.id, bill, evidence_level="documented")
    db.commit()
    with pytest.raises(HTTPException) as error:
        accept_bill(db, scope, b.id, bill, evidence_level="documented")
    assert error.value.status_code == 409


def test_month_to_date_and_weekly_cards_do_not_shrink_with_one_day_filter(finance):
    from app.services.finance_ingest import import_records
    from app.services.finance_metrics import asset_metrics

    db, scope = finance
    rows = []
    for day in range(1, 11):
        for minute in range(2):
            rows.append(
                {
                    "asset_id": "MONTH",
                    "event_at": f"2026-11-{day:02}T12:{minute:02}:00Z",
                    "odometer_km": day * 10 + minute,
                    "soc": 80,
                }
            )
    import_records(db, scope, "test", rows, {}, preview=False)
    asset = db.query(FinanceAsset).filter_by(external_asset_id="MONTH").one()
    result = asset_metrics(
        db, scope, asset.id, datetime(2026, 11, 10), datetime(2026, 11, 10, 18, 30)
    )
    assert result["metrics"]["daily_km"]["value"] == 1
    assert result["metrics"]["weekly_km"]["value"] == 7
    assert result["metrics"]["monthly_km"]["value"] == 10
    assert len(result["daily"]) == 1
