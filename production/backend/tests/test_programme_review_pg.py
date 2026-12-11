from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4
from secrets import token_urlsafe
from threading import Barrier
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session
from sqlalchemy.exc import DBAPIError
from fastapi import HTTPException
from test_voice_pilot_postgres_migration import (
    migration_db as migration_db,
    _seed_operational,
    _seed_finance_corrections,
)


@pytest.fixture
def private(migration_db, monkeypatch):
    from scripts.provision_programmes import provision
    from app.services.planning_access import planner_engine, authorize
    from app.services.planning_commands import save
    from app.schemas.planning import SharingCommand
    from app.schemas.programmes import PURPOSE, SHARED_FIELDS
    from app.models.programmes import ProgrammePolicy

    eg = migration_db
    command.upgrade(Config("alembic.ini"), "head")
    names = ["prog_review_" + uuid4().hex for _ in range(2)]
    passes = [token_urlsafe(32), token_urlsafe(32)]
    urls = [
        eg.url.set(username=r, password=p).render_as_string(hide_password=False)
        for r, p in zip(names, passes)
    ]
    clients = [planner_engine(urls[0]), create_engine(urls[1])]
    monkeypatch.setenv("PLANNING_DATABASE_URL", urls[0])
    try:
        with eg.begin() as c:
            _seed_operational(c, nullable=False)
            _seed_finance_corrections(c)
            c.exec_driver_sql(
                "UPDATE finance_assets SET enrolled_at='2026-01-01' WHERE id='a'"
            )
            c.exec_driver_sql("""INSERT INTO users(id,email,full_name,role,auth_provider,is_active,created_at,updated_at)
              VALUES ('viewer','viewer@pg.invalid','Partner','finance_partner','password',true,now(),now()),
                     ('admin','admin@pg.invalid','Admin','trickee_admin','password',true,now(),now())""")
            c.exec_driver_sql(
                """INSERT INTO finance_partner_memberships(id,partner_id,user_id,is_active,created_at) VALUES ('member','p','viewer',true,now())"""
            )
            c.exec_driver_sql(
                """INSERT INTO finance_partners(id,name,timezone,is_active,created_at) VALUES ('p2','Other','Asia/Kolkata',true,now())"""
            )
            c.exec_driver_sql("""INSERT INTO finance_assets(id,partner_id,source,external_asset_id,operational_vehicle_id,operational_driver_id,driver_verified,enrollment_active,enrolled_at,mapping,created_at)
              SELECT 'a2','p2',source,'EV2','v','d',true,true,enrolled_at,'{}',now() FROM finance_assets WHERE id='a'""")
            for i, (tenant, asset) in enumerate([("p", "a"), ("p2", "a2")]):
                tid = "trip" + str(i)
                c.execute(
                    text("""INSERT INTO mobile_trip_sessions(id,user_id,driver_id,vehicle_id,started_at,ended_at,status,confidence,source,created_at,updated_at)
                  VALUES(:id,'u','d','v',:start,:end,'completed',1,'fixture',now(),now())"""),
                    dict(
                        id=tid,
                        start=datetime(2026, 12, 1 + i, 1),
                        end=datetime(2026, 12, 1 + i, 1, 1, 10),
                    ),
                )
                c.execute(
                    text("""INSERT INTO finance_earnings_outbox(id,partner_id,asset_id,data_tag,source,origin,origin_id,completed_at,status,created_at,next_attempt_at,attempt_count,driver_verified)
                  VALUES (:id,:tenant,:asset,'finance','fixture','mobile_session',:trip,:end,'queued',now(),now(),0,true)"""),
                    dict(
                        id="job" + str(i),
                        tenant=tenant,
                        asset=asset,
                        trip=tid,
                        end=datetime(2026, 12, 1 + i, 1, 1, 10),
                    ),
                )
            for r, p in zip(names, passes):
                c.exec_driver_sql(f"CREATE ROLE {r} LOGIN PASSWORD '{p}'")
            provision(c, *names, "p")
        with Session(eg) as db:
            db.add(ProgrammePolicy.demo("p", "a", datetime(2026, 1, 1)))
            db.commit()
        from app.services.programme_worker import reconcile

        with Session(clients[1]) as db:
            assert reconcile(db, "p", 10) == 1
        with Session(clients[0]) as db:
            from app.services.programme_commands import record_service
            from app.schemas.programmes import Service

            sc = authorize(db, "u", asset="a", purpose=PURPOSE, intent="write")
            from zoneinfo import ZoneInfo

            today = datetime.now(ZoneInfo(sc.timezone)).date()
            record_service(
                db,
                sc,
                "u",
                Service(
                    asset_id="a",
                    action_id="service",
                    record_key="first",
                    expected_revision=0,
                    serviced_on=today,
                    odometer_km=100,
                    service_type="routine",
                    source="private-source-reference",
                ),
                today,
            )
            handle = save(
                db,
                sc,
                SharingCommand(
                    asset_id="a", action_id="grant", granted=True, expected_revision=0
                ),
                "sharing",
                purpose=PURPOSE,
                shared_fields=SHARED_FIELDS,
            )["share_id"]
            db.commit()
        yield SimpleNamespace(
            eg=eg, ui=clients[0], worker=clients[1], handle=handle, names=names
        )
    finally:
        for c in clients:
            c.dispose()
        with eg.begin() as c:
            for r in names:
                if c.scalar(
                    text("SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)"),
                    dict(r=r),
                ):
                    c.exec_driver_sql(f"DROP OWNED BY {r}")
                    c.exec_driver_sql(f"DROP ROLE {r}")


def test_worker_grants_and_bound_sources(private):
    from scripts.provision_programmes import provision

    with private.worker.connect() as c:
        assert not c.scalar(
            text(
                "SELECT has_column_privilege(current_user,'programme_trips','beneficiary_id','UPDATE')"
            )
        )
        for col in (
            "trip_id",
            "job_id",
            "driver_id",
            "vehicle_id",
            "partner_id",
            "asset_id",
            "generation",
            "started_at",
            "ended_at",
            "enrollment_verified",
        ):
            assert not c.scalar(
                text(
                    "SELECT has_column_privilege(current_user,'programme_trips',:col,'UPDATE')"
                ),
                dict(col=col),
            )
        assert (
            c.scalar(text("SELECT count(*) FROM programme_source_identity('job0')"))
            == 1
        )
        assert (
            c.scalar(text("SELECT count(*) FROM programme_source_identity('job1')"))
            == 0
        )
        with pytest.raises(DBAPIError), c.begin_nested():
            c.execute(
                text(
                    "UPDATE programme_trips SET beneficiary_id=beneficiary_id WHERE false"
                )
            )
    # Reprovisioning an existing worker must remove obsolete direct column grants too.
    with private.eg.begin() as c:
        c.exec_driver_sql(
            f"GRANT UPDATE(started_at) ON programme_trips TO {private.names[1]}"
        )
        provision(c, *private.names, "p")
    with private.worker.connect() as c:
        assert not c.scalar(
            text(
                "SELECT has_column_privilege(current_user,'programme_trips','started_at','UPDATE')"
            )
        )
    with private.eg.begin() as c:
        c.exec_driver_sql("GRANT UPDATE(started_at) ON programme_trips TO PUBLIC")
        with pytest.raises(ValueError, match="Inherited worker"):
            provision(c, *private.names, "p")
        c.exec_driver_sql("REVOKE UPDATE(started_at) ON programme_trips FROM PUBLIC")
    for grant in ("DELETE", "TRUNCATE"):
        with private.eg.begin() as c:
            c.exec_driver_sql(
                f"GRANT {grant} ON mobile_location_points TO {private.names[1]}"
            )
            with pytest.raises(ValueError):
                provision(c, *private.names, "p")
            c.exec_driver_sql(
                f"REVOKE {grant} ON mobile_location_points FROM {private.names[1]}"
            )


def test_partner_sees_only_summary_cannot_write_services(private):
    from app.services.planning_access import authorize
    from app.schemas.programmes import PURPOSE
    from app.routers.programmes import get_shared, shared_export

    u = SimpleNamespace(id="viewer")
    with Session(private.ui) as db:
        authorize(db, "viewer", partner="p", handle=private.handle, purpose=PURPOSE)
        for table in ("programme_entries", "programme_trips", "programme_services"):
            assert db.scalar(text("SELECT count(*) FROM " + table)) == 0
        with pytest.raises(DBAPIError), db.begin_nested():
            db.execute(
                text("""INSERT INTO programme_services(id,created_at,vehicle_id,partner_id,actor,record_key,revision,action_id,command_hash,serviced_on,service_type,source,is_void)
               VALUES ('denial-probe',now(),'v','p','','probe',1,'probe','probe',current_date,'routine','fixture',false)""")
            )
        assert (
            db.scalar(
                text(
                    "SELECT programme_service_validation('v','first',current_date,100)"
                )
            )
            is None
        )
        schedule = db.scalar(text("SELECT programme_service_schedule()"))
        assert set(schedule) == {"state", "policy_id", "next_date", "next_odometer_km"}
        assert db.scalar(text("SELECT count(*) FROM programme_health('v')")) == 0
    with Session(private.eg) as app:
        data = get_shared(private.handle, "p", datetime(2026, 12, 1).date(), app, u)[
            "data"
        ]
        assert (
            data["carbon"]["missing_trips"] == 1
            and data["maintenance"]["state"] == "current"
        )
        export = shared_export(
            private.handle, "p", datetime(2026, 12, 1).date(), app, u
        )
        assert (
            b"kgCO2" in export.body and b"private-source-reference" not in export.body
        )


def test_scoped_admin_service_write(private):
    from app.routers.programmes import admin_service
    from app.schemas.programmes import Service
    from zoneinfo import ZoneInfo

    cmd = Service(
        asset_id="a",
        action_id="admin-service",
        record_key="admin-reading",
        expected_revision=0,
        serviced_on=datetime.now(ZoneInfo("Asia/Kolkata")).date(),
        odometer_km=101,
        service_type="odometer_observation",
        source="verified physical observation",
    )
    with Session(private.eg) as db:
        result = admin_service("p", cmd, db, SimpleNamespace(id="admin"))["data"]
        assert result["record_key"] == "admin-reading" and result["revision"] == 1


@pytest.mark.parametrize("shared", [False, True])
def test_concurrent_fault_wins_over_snapshot(private, shared):
    from app.routers.programmes import get_shared, get_summary

    fired = []

    def on_commit(connection):
        if not fired:
            fired.append(True)
            with private.eg.begin() as c:
                c.exec_driver_sql(
                    "UPDATE vehicles SET safety_hold_reason='reported_battery_fault',safety_revision=safety_revision+1 WHERE id='v'"
                )

    event.listen(private.ui, "commit", on_commit)
    try:
        with Session(private.eg) as app:
            month = datetime(2026, 12, 1).date()
            reply = (
                get_shared(
                    private.handle, "p", month, app, SimpleNamespace(id="viewer")
                )
                if shared
                else get_summary("a", month, app, SimpleNamespace(id="u"))
            )
            assert fired and reply["data"]["maintenance"]["state"] == "fault"
    finally:
        event.remove(private.ui, "commit", on_commit)


def test_concurrent_policy_replay_and_conflict(private):
    from app.schemas.programmes import Policy
    from app.routers.programmes import policy

    for same in (True, False):
        gate = Barrier(2)
        effective = datetime.now(timezone.utc) + timedelta(days=1 + int(same))

        def before_insert(conn, cursor, sql, params, ctx, many):
            if sql.lower().startswith("insert into programme_policies"):
                gate.wait(10)

        event.listen(private.ui, "before_cursor_execute", before_insert)

        def submit(i):
            cmd = Policy(
                asset_id="a",
                partner_id="p",
                effective_at=effective,
                vehicle_class="scooter",
                fuel="petrol",
                km_per_litre=45,
                efficiency=".9",
                award_points=10 if same else i,
                badge_cost=5,
                service_days=90,
                service_km=3000,
                comparator_reference="declared",
                provenance="synthetic_demo_assumptions",
            )
            with Session(private.eg) as app:
                try:
                    return 200, policy(cmd, app, SimpleNamespace(id="admin"))["data"][
                        "id"
                    ]
                except HTTPException as exc:
                    return exc.status_code, None

        try:
            with ThreadPoolExecutor(2) as pool:
                results = list(pool.map(submit, [1, 2]))
        finally:
            event.remove(private.ui, "before_cursor_execute", before_insert)
        assert sorted(r[0] for r in results) == ([200, 200] if same else [200, 409])
        if same:
            assert results[0][1] == results[1][1]


def test_fresh_vehicle_never_inherits_prior_schedule(private):
    from app.models import Vehicle
    from app.routers.programmes import get_summary

    with Session(private.eg) as db:
        db.add(Vehicle(id="v2", fleet_id="f", vehicle_code="Replacement"))
        db.commit()
    remapped = []

    def change_vehicle(connection):
        if not remapped:
            remapped.append(True)
            with private.eg.begin() as c:
                c.exec_driver_sql(
                    "UPDATE finance_assets SET operational_vehicle_id='v2' WHERE id='a'"
                )

    event.listen(private.ui, "commit", change_vehicle)
    try:
        with Session(private.eg) as db:
            result = get_summary(
                "a", datetime(2026, 12, 1).date(), db, SimpleNamespace(id="u")
            )["data"]["maintenance"]
            assert (
                remapped
                and result["state"] == "unknown"
                and result["routine"]["next_date"] is None
            )
    finally:
        event.remove(private.ui, "commit", change_vehicle)


def test_transferred_vehicle_admin_validates_private_physical_history(private):
    from decimal import Decimal
    from app.routers.programmes import admin_service, admin_scope
    from app.schemas.programmes import Service
    from zoneinfo import ZoneInfo

    with private.eg.begin() as c:
        c.exec_driver_sql(
            "UPDATE finance_assets SET enrollment_active=false WHERE id='a'"
        )
    admin = SimpleNamespace(id="admin")
    with Session(private.ui) as db:
        admin_scope(db, admin, "a2", "p2")
        assert db.scalar(text("SELECT count(*) FROM programme_services")) == 0
        check = db.scalar(
            text("SELECT programme_service_validation('v','first',current_date,100)")
        )
        assert (
            set(check) == {"previous_id", "revision", "mileage_valid"}
            and check["revision"] == 1
        )
    cmd = Service(
        asset_id="a2",
        action_id="fix-original",
        record_key="first",
        expected_revision=1,
        serviced_on=datetime.now(ZoneInfo("Asia/Kolkata")).date(),
        odometer_km=100,
        service_type="routine",
        source="current admin receipt",
    )
    with Session(private.eg) as db:
        with pytest.raises(HTTPException) as err:
            admin_service(
                "p2",
                cmd.model_copy(
                    update=dict(
                        action_id="rollback",
                        record_key="new",
                        expected_revision=0,
                        odometer_km=Decimal("80"),
                    )
                ),
                db,
                admin,
            )
        assert err.value.status_code == 422
        corrected = admin_service("p2", cmd, db, admin)["data"]
        assert (
            corrected["revision"] == 2
            and corrected["previous_id"]
            and "private-source-reference" not in str(corrected)
        )
    with Session(private.ui) as db:
        admin_scope(db, admin, "a2", "p2")
        assert db.execute(
            text("SELECT partner_id,source FROM programme_services")
        ).all() == [("p2", "current admin receipt")]


@pytest.mark.parametrize("reviewing", [False, True])
def test_pending_source_during_credit_lock_denies_transition(private, reviewing):
    from app.models.finance_economics import FinanceTripStatement
    from app.routers.programmes import credit_command, review
    from app.services.programme_worker import reconcile
    from app.schemas.programmes import Credit
    from threading import Event
    from time import monotonic, sleep

    with Session(private.eg) as db:
        db.add(
            FinanceTripStatement(
                partner_id="p",
                asset_id="a",
                job_id="job0",
                driver_id="d",
                revision=1,
                action_id="manual",
                created_by="u",
                command_hash="fixture",
                command={"distance_km": "10", "energy_kwh": ".2"},
                result={},
            )
        )
        db.commit()
    with Session(private.worker) as db:
        assert reconcile(db, "p", 10) == 1
    cmd = Credit(
        asset_id="a",
        case_id="credit",
        month=datetime(2026, 12, 1).date(),
        action_id="draft",
        transition="draft",
        expected_revision=0,
        evidence_reference="fixture",
    )
    who = SimpleNamespace(id="u")
    with Session(private.eg) as db:
        credit_command(cmd, db, who)
        if reviewing:
            credit_command(
                cmd.model_copy(
                    update=dict(
                        action_id="submit", transition="submit", expected_revision=1
                    )
                ),
                db,
                who,
            )
    waiting = Event()
    backend = []

    def before_lock(conn, cursor, sql, params, ctx, many):
        if "programme_review_lock()" in sql or (
            "programme_wallets" in sql and "FOR UPDATE" in sql
        ):
            backend.append(conn.connection.driver_connection.get_backend_pid())
            waiting.set()

    def decide():
        with Session(private.eg) as db:
            try:
                if reviewing:
                    review(
                        private.handle,
                        "p",
                        cmd.model_copy(
                            update=dict(
                                action_id="review",
                                transition="review",
                                expected_revision=2,
                            )
                        ),
                        db,
                        SimpleNamespace(id="admin"),
                    )
                else:
                    credit_command(
                        cmd.model_copy(
                            update=dict(
                                action_id="submit",
                                transition="submit",
                                expected_revision=1,
                            )
                        ),
                        db,
                        who,
                    )
                return 200
            except HTTPException as exc:
                return exc.status_code

    event.listen(private.ui, "before_cursor_execute", before_lock)
    try:
        with ThreadPoolExecutor(1) as pool:
            with private.eg.begin() as block:
                block.exec_driver_sql(
                    "SELECT 1 FROM programme_wallets WHERE partner_id='p' AND beneficiary_id='u' FOR UPDATE"
                )
                future = pool.submit(decide)
                assert waiting.wait(10)
                with private.eg.begin() as source:
                    until = monotonic() + 5
                    while not source.scalar(
                        text("SELECT cardinality(pg_blocking_pids(:pid))>0"),
                        dict(pid=backend[0]),
                    ):
                        assert monotonic() < until
                        sleep(0.02)
                    source.exec_driver_sql(
                        "UPDATE mobile_trip_sessions SET confidence=.8 WHERE id='trip0'"
                    )
            assert future.result(timeout=10) == 409
    finally:
        event.remove(private.ui, "before_cursor_execute", before_lock)
