from datetime import datetime, timezone
from decimal import Decimal
import pytest
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session
from scripts.seed_programmes_demo import TENANT, ASSET, OWNER, ZONE, seed
from app.services.planning_access import authorize
from app.services.financial_planner import forecast
from app.services.programme_views import summary
from app.services.programme_commands import credit_state
from app.models.programmes import ProgrammeEntry


def test_isolated_seed_from_packaged_context_and_complete_calibration(
    tmp_path, monkeypatch
):
    from app.services.carbon_accounting import catalogue

    monkeypatch.chdir(tmp_path)
    assert len(catalogue()["vehicles"]) == 2
    path = tmp_path / "programme-demo-qualification.sqlite"
    with pytest.raises(ValueError):
        seed(path, TENANT, "production")
    assert not path.exists()
    assert seed(path, TENANT, "isolated-demo") == "seeded"
    assert seed(path, TENANT, "isolated-demo") == "already_seeded"
    engine = create_engine("sqlite:///" + path.as_posix())
    with Session(engine) as db:
        sc = authorize(db, OWNER, asset=ASSET)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        today = datetime.now(ZONE).date()
        plan = forecast(db, sc, today.replace(day=1), "INR", now)
        assert plan["calibration"]["covered_days"] == 28, plan
        assert Decimal(plan["calibration"]["contribution_per_km"]) > 0
        from datetime import timedelta

        m = (today - timedelta(days=1)).replace(day=1)
        result = summary(db, sc, m, now, today)
        assert (
            result["maintenance"]["state"] == "fault"
            and result["carbon"]["missing_trips"] == 1
        )
        assert (
            result["carbon"]["eligible_trips"] == 2
            and result["rewards"]["balance"] == 10
        )
        from app.services.programme_insurance import assess_driver

        recommendation = assess_driver(db, sc, m, now)
        assert (
            recommendation["state"] == "review_required"
            and recommendation["eligible_pairs"] > 100
        )
        assert (
            recommendation["distinct_days"] == 1
            and recommendation["provenance"] == "synthetic_demo_assumptions"
        )
        assert (
            credit_state(db, sc, "demo-case", now)["current_state"]
            == "internally_reviewed"
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(ProgrammeEntry)
                .filter_by(kind="trip_reversal")
            )
            == 1
        )
    engine.dispose()
