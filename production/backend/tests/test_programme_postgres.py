"""Exercise actual nonowner reader and tenant worker connections through the private schema."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from secrets import token_urlsafe
from uuid import uuid4
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from test_voice_pilot_postgres_migration import (
    migration_db as migration_db,
    _seed_operational,
    _seed_finance_corrections,
)


def test_worker_scoped_sources_private_wallet_race_and_revoke(migration_db):
    from scripts.provision_programmes import provision
    from app.models.programmes import ProgrammePolicy, ProgrammeTrip, ProgrammeWallet
    from app.services.programme_sources import source
    from app.services.programme_worker import reconcile
    from app.services.planning_access import authorize
    from app.services.planning_commands import save
    from app.schemas.planning import SharingCommand
    from app.schemas.programmes import Reserve, PURPOSE, SHARED_FIELDS
    from app.services.rewards import action

    eg = migration_db
    command.upgrade(Config("alembic.ini"), "head")
    roles = ["prog_qa_" + uuid4().hex for _ in range(2)]
    passwords = [token_urlsafe(32), token_urlsafe(32)]
    clients = [
        create_engine(eg.url.set(username=r, password=p), pool_size=2)
        for r, p in zip(roles, passwords)
    ]
    at = datetime(2026, 12, 4)
    try:
        with eg.begin() as c:
            _seed_operational(c, nullable=False)
            _seed_finance_corrections(c)
            c.exec_driver_sql(
                "UPDATE finance_assets SET enrolled_at='2026-01-01' WHERE id='a'"
            )
            c.exec_driver_sql("""INSERT INTO mobile_trip_sessions(id,user_id,driver_id,vehicle_id,started_at,ended_at,status,confidence,source,created_at,updated_at)
                VALUES ('trip','u','d','v','2026-12-04','2026-12-04 00:01:10','completed',1,'test',now(),now())""")
            c.exec_driver_sql("""INSERT INTO finance_earnings_outbox(id,partner_id,asset_id,data_tag,source,origin,origin_id,completed_at,status,created_at,next_attempt_at,attempt_count,driver_verified)
                VALUES ('job','p','a','finance','test','mobile_session','trip','2026-12-04 00:01:10','queued',now(),now(),0,false)""")
            c.exec_driver_sql("""INSERT INTO mobile_location_points(id,user_id,driver_id,vehicle_id,lat,lng,speed_mps,accuracy_m,tracking_state,source,captured_at,received_at)
                SELECT 'p'||n,'u','d','v',0,0,10,5,'ready','test','2026-12-04'::timestamp+n*interval '1 second','2026-12-04'::timestamp+n*interval '1 second' FROM generate_series(0,69)n""")
            c.exec_driver_sql("""INSERT INTO users(id,email,full_name,role,auth_provider,driver_id,is_active,created_at,updated_at)
                 VALUES ('other','other@prog.test','Other','driver','password','d',true,now(),now()),
                 ('viewer','viewer@prog.test','Viewer','trickee_admin','password',null,true,now(),now())""")
            for r, p in zip(roles, passwords):
                c.exec_driver_sql(f"CREATE ROLE {r} LOGIN PASSWORD '{p}'")
            provision(c, *roles, "p")
        with Session(eg) as db:
            db.add(ProgrammePolicy.demo("p", "a", at - timedelta(days=10)))
            db.commit()
        # Two empty-wallet creations on distinct transactions must converge before any award strikes.
        from app.services.rewards import lock_wallet

        def initialize(i):
            with Session(clients[1]) as db:
                assert lock_wallet(db, "p", "u").balance == 0
                db.commit()

        with ThreadPoolExecutor(2) as executor:
            list(executor.map(initialize, [1, 2]))
        with Session(clients[1]) as db:
            assert db.scalar(text("SELECT current_user")) == roles[1]
            assert len(source(db, db.get(ProgrammeTrip, "job"), "points")) == 70
            assert (
                db.scalar(
                    text("SELECT count(*) FROM programme_source_points('absent')")
                )
                == 0
            )
            with pytest.raises(PermissionError):
                reconcile(db, "elsewhere", 1)
        # A late point must commit while the worker is still reading. Its newer generation then wins.
        from threading import Event
        from sqlalchemy import event

        reading, unblock = Event(), Event()

        def pause_source(conn, cursor, sql, params, ctx, many):
            if "programme_source_points(" in sql:
                reading.set()
                assert unblock.wait(10)

        def slow_projection():
            with Session(clients[1]) as db:
                return reconcile(db, "p", 1)

        event.listen(clients[1], "before_cursor_execute", pause_source)
        try:
            with ThreadPoolExecutor(1) as pool:
                future = pool.submit(slow_projection)
                try:
                    assert reading.wait(10)
                    with eg.begin() as conn:
                        conn.exec_driver_sql("SET LOCAL lock_timeout='900ms'")
                        conn.exec_driver_sql(
                            "UPDATE mobile_location_points SET speed_mps=8 WHERE id='p1'"
                        )
                finally:
                    unblock.set()
                assert future.result(timeout=10) == 0
        finally:
            event.remove(clients[1], "before_cursor_execute", pause_source)
        with Session(clients[1]) as db:
            assert reconcile(db, "p", 2) == 1
        with Session(clients[0]) as db:
            from app.services.programme_views import summary
            from app.services.programme_commands import record_service, meter_command
            from app.schemas.programmes import Service, Meter

            sc = authorize(db, "u", asset="a", purpose=PURPOSE, intent="write")
            assert (
                summary(db, sc, at.date().replace(day=1), datetime.now(), at.date())[
                    "rewards"
                ]["balance"]
                == 10
            )
            s = Service(
                asset_id="a",
                action_id="service-1",
                record_key="baseline",
                expected_revision=0,
                serviced_on=at.date(),
                odometer_km=100,
                service_type="routine",
                source="physical observation",
            )
            assert record_service(db, sc, "u", s, at.date())["revision"] == 1
            m = Meter(
                asset_id="a",
                action_id="meter-1",
                trip_id="trip",
                expected_revision=0,
                receipt_reference="dedicated",
                wall_kwh="1.5",
                allocation="entire_meter_reading_exclusively_for_this_trip",
            )
            assert meter_command(db, sc, m)["revision"] == 1
            db.commit()
        with Session(clients[1]) as db:
            assert (
                source(db, db.get(ProgrammeTrip, "job"), "meter")[0].wall_kwh
                == "1.500000"
            )
            assert reconcile(db, "p", 2) == 1

        def reserve(i):
            with Session(clients[0]) as db:
                sc = authorize(db, "u", asset="a", purpose=PURPOSE, intent="write")
                try:
                    action(
                        db,
                        sc,
                        Reserve(
                            asset_id="a",
                            action_id="race-" + str(i),
                            benefit="pilot_badge",
                        ),
                        "reserve",
                        None,
                        at.date(),
                        at,
                    )
                    db.commit()
                    return 200
                except HTTPException as exc:
                    return exc.status_code

        with ThreadPoolExecutor(2) as executor:
            assert sorted(executor.map(reserve, [1, 2])) == [200, 409]
        with Session(clients[0]) as db:
            assert db.scalar(text("SELECT count(*) FROM programme_entries")) == 0
            sc = authorize(db, "u", asset="a", purpose=PURPOSE, intent="write")
            assert db.get(ProgrammeWallet, ("p", "u")).balance == 0
            assert db.scalar(text("SELECT count(*) FROM programme_entries")) == 4
            cmd = dict(
                asset_id="a", expected_revision=0, action_id="allow", granted=True
            )
            grant = save(
                db,
                sc,
                SharingCommand(**cmd),
                "sharing",
                purpose=PURPOSE,
                shared_fields=SHARED_FIELDS,
            )
            db.commit()
            assert db.scalar(text("SELECT count(*) FROM programme_entries")) == 0
            authorize(db, "other", asset="a", purpose=PURPOSE)
            assert db.scalar(text("SELECT count(*) FROM programme_entries")) == 0
            db.rollback()
            authorize(
                db, "viewer", partner="p", handle=grant["share_id"], purpose=PURPOSE
            )
            assert db.scalar(text("SELECT count(*) FROM programme_entries")) == 0
            assert db.scalar(text("SELECT count(*) FROM programme_wallets")) == 0
            db.commit()
            sc = authorize(db, "u", asset="a", purpose=PURPOSE, intent="revoke")
            save(
                db,
                sc,
                SharingCommand(
                    **(cmd | dict(expected_revision=1, action_id="deny", granted=False))
                ),
                "sharing",
                purpose=PURPOSE,
                shared_fields=SHARED_FIELDS,
            )
            db.commit()
            with pytest.raises(HTTPException):
                authorize(
                    db, "viewer", partner="p", handle=grant["share_id"], purpose=PURPOSE
                )
            assert db.scalar(text("SELECT count(*) FROM programme_entries")) == 0
    finally:
        for client in clients:
            client.dispose()
        with eg.begin() as c:
            for r in roles:
                if c.scalar(
                    text("SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)"),
                    dict(r=r),
                ):
                    c.exec_driver_sql(f"DROP OWNED BY {r}")
                    c.exec_driver_sql(f"DROP ROLE {r}")
