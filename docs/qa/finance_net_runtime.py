"""Local-only synthetic finance fixture; never import in production."""

import os, sys, json
from pathlib import Path
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[2]
if not os.environ.get("TRICKEE_FINANCE_NET_QA_DIR"):
    raise RuntimeError(
        "Set TRICKEE_FINANCE_NET_QA_DIR to an isolated temporary directory"
    )
HERE = Path(os.environ["TRICKEE_FINANCE_NET_QA_DIR"]).resolve()
if HERE == ROOT or ROOT in HERE.parents:
    raise RuntimeError("Keep synthetic QA data outside the repository")
HERE.mkdir(parents=True, exist_ok=True)
os.environ.update(
    DATABASE_URL="sqlite:///" + str(HERE / "qa.db").replace("\\", "/"),
    FINANCE_ENABLED="true",
    DEMO_SEED="false",
    SUPABASE_JWT_SECRET="finance-net-isolated-qa-only",
    SUPABASE_URL="",
    SECRET_KEY="finance-net-local-only",
)
sys.path.insert(0, str(ROOT / "production/backend"))
from app.database import Base, engine, SessionLocal
from app.models import User, Fleet, Driver, Vehicle, MobileTripSession
from app.models.finance import FinancePartner, FinanceMembership, FinanceAsset
from app.schemas.finance_economics import (
    RateCommand,
    TripCommand,
    CoverageCommand,
    ExpenseCommand,
)
from app.services.finance_economics import (
    publish_rate,
    record_statement,
    record_expense,
    record_coverage,
)
from app.services.finance_access import FinanceScope
from app.services.finance_completion import enqueue_completion
from app.services.finance_ingest import import_records
from jose import jwt
from app.main import app

if __name__ == "__main__" and "--cleanup" in sys.argv:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    (HERE / "sessions.json").unlink(missing_ok=True)
    print("Cleared all isolated synthetic QA records and sessions")
    raise SystemExit(0)
if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.query(FinancePartner).count():
            raise SystemExit("QA already seeded")
        fleet = Fleet(name="Synthetic net-earnings QA", city="Test locality")
        partner = FinancePartner(name="Synthetic finance earnings QA")
        other = FinancePartner(name="Other company isolation QA")
        db.add_all([fleet, partner, other])
        db.flush()
        driver = Driver(
            fleet_id=fleet.id, driver_code="QA-NET", full_name="Synthetic driver"
        )
        vehicle = Vehicle(fleet_id=fleet.id, vehicle_code="QA-NET")
        db.add_all([driver, vehicle])
        db.flush()
        admin = User(
            email="admin@net-qa.test",
            full_name="QA Admin",
            role="trickee_admin",
            supabase_user_id="net-qa-admin",
        )
        viewer = User(
            email="finance@net-qa.test",
            full_name="QA Finance",
            role="finance_partner",
            supabase_user_id="net-qa-viewer",
        )
        user = User(
            email="driver@net-qa.test",
            full_name="QA Driver",
            role="driver",
            driver_id=driver.id,
            supabase_user_id="net-qa-driver",
        )
        db.add_all([admin, viewer, user])
        db.flush()
        db.add(FinanceMembership(partner_id=partner.id, user_id=viewer.id))
        asset = FinanceAsset(
            partner_id=partner.id,
            source="synthetic-net-qa",
            external_asset_id="QA-NET-EV",
            label="Synthetic work vehicle",
            driver_reference="Synthetic driver",
            driver_verified=True,
            operational_driver_id=driver.id,
            operational_vehicle_id=vehicle.id,
            enrollment_active=True,
            enrolled_at=datetime(2026, 1, 1),
        )
        db.add(asset)
        db.flush()
        now = datetime.now(timezone.utc).replace(tzinfo=None, second=0, microsecond=0)
        today = now.date()
        card = publish_rate(
            db,
            RateCommand(
                partner_id=partner.id,
                name="SYNTHETIC TEST RATES - not a market price",
                region="QA locality",
                work_type="ride",
                vehicle_type="two_wheeler",
                currency="INR",
                valid_from=today - timedelta(days=30),
                valid_to=today + timedelta(days=30),
                source_url="https://example.org/synthetic-qa",
                source_checked_on=today,
                rates=dict(
                    base_fare=20,
                    per_km=10,
                    per_minute=0,
                    minimum_fare=20,
                    fee_percent=10,
                    energy_price_per_kwh=10,
                    charging_efficiency="0.9",
                    benchmark_wh_per_km=40,
                    benchmark_context="Synthetic comparable urban vehicle work",
                    positive_current="discharge",
                ),
            ),
            admin,
        )
        asset.mapping = {"economics_rate_card_ids": [card["id"]]}
        db.flush()
        jobs = []
        for i in range(3):
            end = now - timedelta(days=i + 1)
            start = end - timedelta(minutes=24)
            trip = MobileTripSession(
                user_id=user.id,
                driver_id=driver.id,
                vehicle_id=vehicle.id,
                started_at=start,
                ended_at=end,
                status="completed",
            )
            db.add(trip)
            db.flush()
            job = enqueue_completion(
                db,
                vehicle_id=vehicle.id,
                driver_id=driver.id,
                origin="mobile_session",
                origin_id=trip.id,
                completed_at=end,
            )[0]
            jobs.append(job.id)
            rows = [
                dict(
                    asset_id=asset.external_asset_id,
                    event_at=(start + timedelta(minutes=n * 6)).isoformat() + "Z",
                    odometer_km=1000 + 100 * i + 3 * n,
                    current=10,
                    battery_voltage=100,
                    charge_plug=False,
                    soc=80 - n,
                    speed=30,
                    temp_max=30,
                )
                for n in range(5)
            ]
            import_records(
                db,
                FinanceScope(admin.id, partner.id, True),
                asset.source,
                rows,
                {},
                preview=False,
            )
            if i < 2:
                record_statement(
                    db,
                    FinanceScope(user.id, partner.id),
                    job.id,
                    TripCommand(
                        asset_id=asset.id,
                        action_id="qa-trip-" + str(i),
                        expected_revision=0,
                        mode="manual" if i == 0 else "local_rate",
                        amount="250" if i == 0 else None,
                        currency="INR",
                        rate_card_id=card["id"],
                        region="QA locality",
                        vehicle_type="two_wheeler",
                    ),
                    user,
                    driver.id,
                )
                from zoneinfo import ZoneInfo

                day = (
                    end.replace(tzinfo=timezone.utc)
                    .astimezone(ZoneInfo(partner.timezone))
                    .date()
                )
                record_coverage(
                    db,
                    FinanceScope(user.id, partner.id),
                    CoverageCommand(
                        asset_id=asset.id,
                        action_id="qa-day-" + str(i),
                        expected_revision=0,
                        local_date=day,
                        currency="INR",
                        earnings_complete=True,
                        expenses_complete=True,
                    ),
                    user,
                    driver.id,
                )
                record_expense(
                    db,
                    FinanceScope(user.id, partner.id),
                    ExpenseCommand(
                        asset_id=asset.id,
                        entry_id="qa-exp-" + str(i),
                        action_id="qa-exp-" + str(i),
                        expected_revision=0,
                        local_date=day,
                        currency="INR",
                        category="toll",
                        amount=20,
                        note="Synthetic test expense",
                    ),
                    user,
                    driver.id,
                )
        db.commit()

        def session(u):
            token = jwt.encode(
                {
                    "sub": u.supabase_user_id,
                    "email": u.email,
                    "aud": "authenticated",
                    "exp": datetime.now(timezone.utc) + timedelta(hours=6),
                    "app_metadata": {"provider": "google"},
                    "amr": [{"method": "oauth"}],
                },
                os.environ["SUPABASE_JWT_SECRET"],
                algorithm="HS256",
            )
            return dict(
                token=token,
                profile=dict(
                    id=u.id,
                    email=u.email,
                    full_name=u.full_name,
                    role=u.role,
                    is_active=True,
                ),
            )

        (HERE / "sessions.json").write_text(
            json.dumps(
                dict(
                    partner_id=partner.id,
                    asset_id=asset.id,
                    admin=session(admin),
                    viewer=session(viewer),
                    driver=session(user),
                    jobs=jobs,
                )
            ),
            encoding="utf-8",
        )
        print(
            "Seeded isolated synthetic net-earnings QA: 2 companies, 1 asset, 3 trips, reviewed synthetic rate and 2 complete work days"
        )
