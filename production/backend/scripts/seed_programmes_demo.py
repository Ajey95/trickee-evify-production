"""Build a dedicated SQLite demo from packaged facts and explicit synthetic declarations.

Use a new or previously seeded programme-demo*.sqlite file or a dedicated migrated programme_demo_* PostgreSQL schema.
"""

import argparse
from calendar import monthrange
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from decimal import Decimal
from zoneinfo import ZoneInfo
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session
from app.database import Base
from app.models import (
    Driver,
    Fleet,
    MobileLocationPoint,
    MobileTripSession,
    User,
    Vehicle,
)
from app.models.finance import FinanceAsset, FinancePartner, FinanceInsurancePlan
from app.models.programmes import ProgrammePolicy, ProgrammeTrip
from app.schemas.finance_economics import TripCommand
from app.schemas.planning import GoalCommand, WorkdayCommand, SharingCommand
from app.schemas.programmes import Service, Credit, SHARED_FIELDS, PURPOSE
from app.services.carbon_accounting import catalogue
from app.services.finance_access import FinanceScope
from app.services.finance_completion import enqueue_completion
from app.services.finance_economics import record_statement
from app.services.planning_access import authorize
from app.services.planning_commands import save
from app.services.programme_commands import record_service, credit
from app.services.programme_worker import project

TENANT = "isolated-programme-demo"
ASSET = "demo-scooter"
DRIVER = "demo-driver"
OWNER = "demo-beneficiary"
VEHICLE = "demo-synthetic-vehicle"
ZONE = ZoneInfo("Asia/Kolkata")


def stage(db, today):
    facts = catalogue()
    d = facts["demo_assumptions"]
    month = today.replace(day=1)
    last = month.replace(day=monthrange(month.year, month.month)[1])
    yesterday = today - timedelta(days=1)
    start = datetime.combine(yesterday, time(5))
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    fleet = Fleet(
        id="demo-prog-fleet", name="Isolated programme simulation", city="Surat"
    )
    p = FinancePartner(
        id=TENANT, name="Isolated programme simulation", timezone="Asia/Kolkata"
    )
    db.add_all([fleet, p])
    db.flush()
    vehicle = Vehicle(
        id=VEHICLE,
        vehicle_code="PROG-DEMO",
        fleet_id=fleet.id,
        make="Synthetic",
        model="Pilot scooter (simulated)",
        battery_capacity_kwh=1.824,
        max_range_km=85,
        safety_hold_reason="reported_battery_fault",
        safety_hold_at=start,
        safety_revision=1,
    )
    driver = Driver(
        id=DRIVER, driver_code="PROG-DEMO", fleet_id=fleet.id, full_name="Demo driver"
    )
    db.add_all([driver, vehicle])
    db.flush()
    owner = User(
        id=OWNER,
        role="driver",
        email="driver@programme.invalid",
        driver_id=DRIVER,
        full_name="Demo driver",
    )
    admin = User(
        id="demo-internal-reviewer",
        role="trickee_admin",
        email="reviewer@programme.invalid",
        full_name="Demo internal reviewer",
    )
    a = FinanceAsset(
        id=ASSET,
        partner_id=TENANT,
        source="isolated-synthetic",
        external_asset_id="demo-scooter",
        label="Synthetic scooter",
        enrollment_active=True,
        enrolled_at=start - timedelta(days=120),
        operational_vehicle_id=VEHICLE,
        operational_driver_id=DRIVER,
        driver_reference="Synthetic driver",
        driver_verified=True,
    )
    db.add_all([owner, admin, a])
    db.flush()
    policy = ProgrammePolicy.demo(
        TENANT,
        ASSET,
        start - timedelta(days=100),
        seed_anchor=str(today),
        comparator_reference="Synthetic comparable scooter at 45 km/l; emissions factors "
        + facts["version"],
    )
    db.add(policy)
    db.add(
        FinanceInsurancePlan(
            partner_id=TENANT,
            asset_id=ASSET,
            insurer="Independent pilot simulation",
            policy_reference="local-synthetic-policy",
            source_reference="Synthetic demo premium and driving rule, independent of published insurer product identity",
            currency="INR",
            frequency="annual",
            premium=Decimal(d["annual_insurance_premium_inr"]),
            effective_at=start - timedelta(days=10),
            rules=dict(
                version="timed-speed-demo-v1",
                purpose="driving_behaviour",
                provenance="synthetic_demo_assumptions",
                min_samples=6,
                min_moving_seconds=60,
                min_days=1,
                require_verified_driver=True,
                conditions=[
                    dict(
                        metric="harsh_events_per_moving_hour",
                        op="lte",
                        threshold=0,
                        outcome="maintain",
                        reason="Illustrative internal pilot rule",
                        premium_multiplier="1.00",
                    )
                ],
            ),
        )
    )
    db.flush()

    def point(trip, offset, speed):
        stamp = trip.started_at + timedelta(seconds=offset)
        db.add(
            MobileLocationPoint(
                user_id=OWNER,
                driver_id=DRIVER,
                vehicle_id=VEHICLE,
                lat=21.17,
                lng=72.83,
                speed_mps=speed,
                accuracy_m=5,
                captured_at=stamp,
                received_at=stamp,
                source="isolated_simulation",
            )
        )

    for i, (seconds, km, kwh) in enumerate(
        [(1200, "9.6", "0.22"), (150, "1.2", "0.20"), (65, "0.5", None)]
    ):
        t0 = start + timedelta(hours=i)
        trip = MobileTripSession(
            id=f"demo-trip-{i}",
            vehicle_id=VEHICLE,
            user_id=OWNER,
            driver_id=DRIVER,
            started_at=t0,
            ended_at=t0 + timedelta(seconds=seconds),
            status="completed",
            source="isolated_simulation",
        )
        db.add(trip)
        db.flush()
        job = enqueue_completion(
            db,
            vehicle_id=VEHICLE,
            driver_id=DRIVER,
            origin="mobile_session",
            origin_id=trip.id,
            completed_at=trip.ended_at,
        )[0]
        if i < 2:
            for offset in range(0, seconds, 5):
                point(trip, offset, 8)
        payout = Decimal(km) * Decimal(d["demo_payout_per_paid_km_inr"])
        record_statement(
            db,
            FinanceScope(OWNER, TENANT),
            job.id,
            TripCommand(
                asset_id=ASSET,
                action_id=f"demo-statement-{i}",
                expected_revision=0,
                mode="manual",
                amount=payout,
                distance_km=km,
                energy_kwh=kwh,
            ),
            owner,
            DRIVER,
        )
        db.flush()

    def materialize():
        db.flush()
        for item in db.scalars(
            select(ProgrammeTrip)
            .filter_by(partner_id=TENANT, pending=True)
            .execution_options(populate_existing=True)
        ):
            project(db, item, now)
        db.flush()

    materialize()
    point(db.get(MobileTripSession, "demo-trip-0"), 599, 15)
    materialize()
    sc = authorize(db, OWNER, asset=ASSET, purpose=PURPOSE, intent="write")
    record_service(
        db,
        sc,
        OWNER,
        Service(
            asset_id=ASSET,
            action_id="demo-service",
            record_key="demo-commissioning",
            expected_revision=0,
            serviced_on=today - timedelta(days=91),
            odometer_km="0",
            service_type="commissioning",
            source="Synthetic commissioning observation",
        ),
        today,
    )
    # All 28 completed local dates are explicitly reviewed, including unpaid/deadhead km and shift-wide energy.
    for i in range(28):
        day = yesterday - timedelta(days=i)
        save(
            db,
            sc,
            WorkdayCommand(
                asset_id=ASSET,
                action_id="demo-" + str(day),
                expected_revision=0,
                day=day,
                currency="INR",
                provenance="demo",
                classification="worked" if i == 0 else "no_work",
                all_work_km="13.3" if i == 0 else "0",
                deadhead_km="2" if i == 0 else "0",
                all_distance_complete=True,
                earnings_complete=True,
                expenses_complete=True,
                other_expenses_reviewed=True,
                cash_receipts="135.60" if i == 0 else "0",
                additional_cash_out="0",
                full_energy_cost="4.80" if i == 0 else "0",
                energy_reference="Synthetic full-shift 0.60 wall kWh at INR 8 per kWh"
                if i == 0
                else "Synthetic no-work day",
                evidence_reference="Isolated demo close",
            ),
            "workday",
        )
    obligations = [
        ("home", "essentials", d["monthly_household_inr"]),
        ("emi", "emi", d["monthly_emi_inr"]),
        ("save", "savings", d["monthly_savings_inr"]),
        ("premium", "annual_insurance", d["annual_insurance_premium_inr"]),
    ]
    save(
        db,
        sc,
        GoalCommand(
            asset_id=ASSET,
            action_id="demo-goal",
            expected_revision=0,
            month=month,
            effective_from=month,
            currency="INR",
            provenance="demo",
            snapshot=dict(
                close=yesterday,
                cash="4500",
                earmarks={"emi": "2000"},
                paid_at_close={key: "0" for key, _, _ in obligations},
            ),
            obligations=[
                dict(
                    id=key,
                    kind=kind,
                    amount=str(amount),
                    paid="0",
                    observed_on=yesterday,
                    due=last,
                )
                for key, kind, amount in obligations
            ],
            work_dates=[
                dict(day=today + timedelta(days=n), expected_km=55, maximum_km=100)
                for n in range((last - today).days + 1)
            ],
            settlements=dict(through=yesterday, receivables=[]),
            assumptions=dict(
                buffer=500,
                downside_payout_factor=".8",
                settlement_lag_days=0,
                purchase_cost_per_km=".36",
            ),
        ),
        "goal",
    )
    case = dict(
        case_id="demo-case",
        asset_id=ASSET,
        month=yesterday.replace(day=1),
        evidence_reference="Synthetic internal review exercise",
    )
    for i, transition in enumerate(("draft", "submit")):
        credit(
            db,
            sc,
            OWNER,
            Credit(
                **case,
                transition=transition,
                action_id="demo-" + transition,
                expected_revision=i,
            ),
            datetime.now(timezone.utc).replace(tzinfo=None),
        )
    grant = save(
        db,
        sc,
        SharingCommand(
            asset_id=ASSET, action_id="demo-share", expected_revision=0, granted=True
        ),
        "sharing",
        purpose=PURPOSE,
        shared_fields=SHARED_FIELDS,
    )
    review = authorize(
        db, admin.id, partner=TENANT, handle=grant["share_id"], purpose=PURPOSE
    )
    credit(
        db,
        review,
        admin.id,
        Credit(
            **case, transition="review", action_id="demo-review", expected_revision=2
        ),
        datetime.now(timezone.utc).replace(tzinfo=None),
        admin=True,
    )
    save(
        db,
        sc,
        SharingCommand(
            asset_id=ASSET, action_id="demo-revoke", expected_revision=1, granted=False
        ),
        "sharing",
        purpose=PURPOSE,
        shared_fields=SHARED_FIELDS,
    )


def seed(path, tenant, environment):
    path = Path(path)
    if (
        tenant != TENANT
        or environment != "isolated-demo"
        or not path.is_absolute()
        or path.is_symlink()
        or path.suffix != ".sqlite"
        or not path.name.startswith("programme-demo")
    ):
        raise ValueError(
            "Use an explicit isolated-demo tenant and dedicated absolute programme-demo*.sqlite file"
        )
    eg = create_engine("sqlite:///" + path.as_posix(), hide_parameters=True)
    try:
        with eg.begin() as conn:
            conn.exec_driver_sql("BEGIN IMMEDIATE")
            tables = inspect(conn).get_table_names()
            if tables:
                if not {"programme_policies", "finance_partners"} <= set(tables):
                    raise ValueError("Existing non-demo database")
                with Session(bind=conn) as db:
                    tenants = db.scalars(select(FinancePartner.id)).all()
                    policy = db.scalar(
                        select(ProgrammePolicy).filter_by(
                            partner_id=TENANT, asset_id=ASSET
                        )
                    )
                    if (
                        tenants != [TENANT]
                        or not policy
                        or not policy.settings.get("seed_anchor")
                    ):
                        raise ValueError("Existing non-demo scope")
                    return "already_seeded"
            Base.metadata.create_all(conn)
            with Session(bind=conn) as db:
                stage(db, datetime.now(ZONE).date())
                db.commit()
            return "seeded"
    finally:
        eg.dispose()


def seed_postgres(engine, tenant, environment):
    """Import only this generated scenario, atomically, into a dedicated migrated demo schema."""
    import re
    from sqlalchemy import text

    if (
        environment != "isolated-demo"
        or tenant != TENANT
        or engine.dialect.name != "postgresql"
    ):
        raise ValueError("Explicit isolated demo PostgreSQL schema required")
    with engine.begin() as dest:
        schema = dest.scalar(text("SELECT current_schema()"))
        if not re.fullmatch(r"programme_demo_[a-z0-9_]{1,48}", schema or ""):
            raise ValueError("Choose a dedicated programme_demo_* schema")
        if not dest.scalar(
            text(
                "SELECT pg_get_userbyid(nspowner)=current_user FROM pg_namespace WHERE nspname=current_schema()"
            )
        ):
            raise ValueError("Run isolated seed with the dedicated schema owner")
        dest.execute(
            text(
                "SELECT pg_advisory_xact_lock(hashtextextended(current_schema()::text,8835))"
            )
        )
        if not dest.scalar(text("SELECT to_regclass('programme_trips') IS NOT NULL")):
            raise ValueError("Migrate the isolated demo schema first")
        # Prevent an empty local schema with a shared schema later on the search path from targeting customer tables.
        quoted = dest.dialect.identifier_preparer.quote_identifier(schema)
        dest.exec_driver_sql(f"SET LOCAL search_path=pg_catalog,{quoted},pg_temp")
        with Session(bind=dest) as db:
            tenants = db.scalars(select(FinancePartner.id)).all()
            if tenants:
                policy = db.scalar(
                    select(ProgrammePolicy).filter_by(partner_id=TENANT, asset_id=ASSET)
                )
                if (
                    tenants == [TENANT]
                    and policy
                    and policy.settings.get("seed_anchor")
                ):
                    return "already_seeded"
                raise ValueError("Existing non-demo records")
        # The only source is a fresh in-memory scenario constructed through the same commands as SQLite.
        # Never copy customer data, authentication sessions, role grants or credentials.
        tables = (
            "fleets",
            "finance_partners",
            "vehicles",
            "drivers",
            "users",
            "finance_assets",
            "mobile_trip_sessions",
            "finance_ride_earnings",
            "finance_earnings_outbox",
            "finance_trip_statements",
            "mobile_location_points",
            "finance_insurance_plans",
            "finance_planning_revisions",
            "programme_policies",
            "programme_services",
            "programme_wallets",
            "programme_entries",
        )
        for table in tables:
            if dest.scalar(text(f"SELECT EXISTS(SELECT 1 FROM {table})")):
                raise ValueError("Existing non-demo records")
        fixture = create_engine("sqlite://")
        try:
            Base.metadata.create_all(fixture)
            with Session(fixture) as src:
                stage(src, datetime.now(ZONE).date())
                src.commit()
                for name in tables:
                    table = Base.metadata.tables[name]
                    rows = [dict(r) for r in src.execute(select(table)).mappings()]
                    if name == "finance_earnings_outbox":
                        for row in rows:
                            dest.execute(
                                table.insert().values(**(row | dict(ride_id=None)))
                            )
                            dest.execute(
                                table.update()
                                .where(table.c.id == row["id"])
                                .values(ride_id=row["ride_id"])
                            )
                    else:
                        if name == "programme_entries":
                            rows.sort(
                                key=lambda row: (
                                    row["created_at"],
                                    row["reversal_of"] is not None,
                                )
                            )
                        if rows:
                            dest.execute(table.insert(), rows)
                for trip in src.scalars(select(ProgrammeTrip)):
                    # PostgreSQL's source triggers create its native queue. Keep both generations monotonic.
                    current = dest.scalar(
                        select(ProgrammeTrip.generation).where(
                            ProgrammeTrip.job_id == trip.job_id
                        )
                    )
                    if current is None:
                        raise RuntimeError(
                            "Missing generated PostgreSQL trip attribution"
                        )
                    generation = max(current, trip.generation)
                    dest.execute(
                        ProgrammeTrip.__table__.update()
                        .where(ProgrammeTrip.job_id == trip.job_id)
                        .values(
                            generation=generation,
                            processed=generation,
                            pending=False,
                            snapshot=trip.snapshot,
                            digest=trip.digest,
                            policy_id=trip.policy_id,
                            source_through=trip.source_through,
                        )
                    )
                # Preserve the generated fixture's real historical pending intervals instead of the import's trigger timing.
                from app.models.programmes import ProgrammePendingWindow as Window

                windows = Window.__table__
                dest.execute(
                    windows.delete().where(
                        windows.c.job_id.in_(
                            select(ProgrammeTrip.job_id).where(
                                ProgrammeTrip.partner_id == TENANT
                            )
                        )
                    )
                )
                dest.execute(
                    windows.insert(),
                    [dict(r) for r in src.execute(select(windows)).mappings()],
                )
        finally:
            fixture.dispose()
    return "seeded"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--database")
    target.add_argument("--postgres", action="store_true")
    for param in ("tenant", "environment"):
        parser.add_argument("--" + param, required=True)
    args = parser.parse_args()
    if args.postgres:
        import os

        engine = create_engine(
            os.environ["PROGRAMME_DEMO_DATABASE_URL"], hide_parameters=True
        )
        try:
            result = seed_postgres(engine, args.tenant, args.environment)
        finally:
            engine.dispose()
    else:
        result = seed(args.database, args.tenant, args.environment)
    print(result, catalogue()["version"])


if __name__ == "__main__":
    main()
