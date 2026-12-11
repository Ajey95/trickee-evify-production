"""Local-only migration, actual LOGIN authorization and competing command transactions."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from secrets import token_urlsafe
from uuid import uuid4
import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from test_voice_pilot_postgres_migration import (
    migration_db as migration_db,
    _seed_operational,
    _seed_finance_corrections,
)
from test_financial_planning import goal


def test_server_role_readback_pool_reset_and_revision_races(migration_db, monkeypatch):
    from app.services.planning_access import authorize, planner_session
    from app.services.planning_commands import save, lookup_goal
    from app.services.planning_sources import read_days
    from app.schemas.planning import GoalCommand, SharingCommand
    from scripts.provision_planner import provision

    engine = migration_db
    command.upgrade(Config("alembic.ini"), "head")
    role = "planner_qa_" + uuid4().hex
    password = token_urlsafe(32)
    auth_role = "auth_qa_" + uuid4().hex
    auth_password = token_urlsafe(32)
    with engine.begin() as c:
        _seed_operational(c, nullable=False)
        _seed_finance_corrections(c)
        c.execute(text("UPDATE mobile_charging_sessions SET created_at='2026-12-08'"))
        c.execute(
            text(
                """UPDATE finance_charging_costs SET payment='{"amount":"18","currency":"INR","entry_id":"payment"}' WHERE status='manual'"""
            )
        )
        c.execute(text("UPDATE finance_expenses SET owner_key='d'"))
        c.execute(
            text(
                "INSERT INTO mobile_trip_sessions(id,user_id,driver_id,vehicle_id,started_at,ended_at,status,confidence,source,created_at,updated_at) VALUES ('trip','u','d','v','2026-12-08 01:00','2026-12-08 01:30','completed',1,'action_button','2026-12-08','2026-12-08')"
            )
        )
        c.execute(
            text(
                "INSERT INTO finance_earnings_outbox(id,partner_id,asset_id,data_tag,source,origin,origin_id,completed_at,status,created_at,next_attempt_at,attempt_count,driver_verified) VALUES ('job','p','a','finance','fixture','mobile_session','trip','2026-12-08 01:30','queued','2026-12-08','2026-12-08',0,false)"
            )
        )
        c.execute(
            text(
                "INSERT INTO users(id,email,full_name,role,auth_provider,driver_id,is_active,created_at,updated_at) VALUES ('other','other@example.test','Other','driver','password','d',true,now(),now()),('viewer','admin@example.test','Admin','trickee_admin','password',null,true,now(),now())"
            )
        )
        c.exec_driver_sql("""INSERT INTO finance_earnings_outbox(id,partner_id,asset_id,data_tag,source,origin,origin_id,
            completed_at,status,created_at,next_attempt_at,attempt_count,driver_verified)
            SELECT 'old-'||n,'p','a','finance','fixture','legacy','old-'||n,'2024-01-01','queued','2024-01-01','2024-01-01',0,false
            FROM generate_series(1,4000) n""")
        c.exec_driver_sql("ANALYZE finance_earnings_outbox")
        c.exec_driver_sql(f"CREATE ROLE {role} LOGIN PASSWORD '{password}'")
        c.exec_driver_sql(f"CREATE ROLE {auth_role} LOGIN PASSWORD '{auth_password}'")
        schema = c.scalar(text("SELECT current_schema()"))
        c.exec_driver_sql(f"GRANT USAGE ON SCHEMA {schema} TO {auth_role}")
        c.exec_driver_sql(f"GRANT SELECT ON users TO {auth_role}")
        c.exec_driver_sql(
            f"CREATE POLICY qa_signed_in_accounts ON users FOR SELECT TO {auth_role} USING (id IN ('u','viewer'))"
        )
    login_url = engine.url.set(username=role, password=password)
    monkeypatch.setenv(
        "PLANNING_DATABASE_URL", login_url.render_as_string(hide_password=False)
    )
    runtime = create_engine(login_url, pool_size=1, max_overflow=0)
    auth_engine = create_engine(
        engine.url.set(username=auth_role, password=auth_password)
    )
    try:
        with engine.begin() as c:
            provision(c, role)
            from app.services.planning_source_queries import JOB

            execution = c.execute(
                text("EXPLAIN (ANALYZE, FORMAT JSON) " + JOB),
                dict(
                    partner="p",
                    asset="a",
                    beneficiary="u",
                    driver="d",
                    lo=datetime(2026, 12, 8),
                    hi=datetime(2026, 12, 9),
                    as_of=datetime.now(timezone.utc).replace(tzinfo=None),
                ),
            ).scalar_one()
            assert "ix_planning_job_window" in str(execution)
            assert execution[0]["Plan"]["Actual Rows"] == 1

        def compete(kind, serial):
            payload = (
                goal("a")
                if kind == "goal"
                else dict(asset_id="a", granted=True, expected_revision=0)
            )
            payload["action_id"] = f"qa-{kind}-command-{serial}"
            with Session(engine) as app:
                try:
                    with planner_session(app, write=True) as db:
                        sc = authorize(db, "u", asset="a", intent="write")
                        body = (
                            GoalCommand if kind == "goal" else SharingCommand
                        ).model_validate(payload)
                        save(db, sc, body, kind)
                    return 200
                except HTTPException as exc:
                    return exc.status_code

        for kind in ("goal", "sharing"):
            with ThreadPoolExecutor(max_workers=2) as workers:
                assert sorted(
                    workers.map(lambda idx: compete(kind, idx), range(2))
                ) == [200, 409]
        with Session(runtime) as db:
            assert db.scalar(text("SELECT current_user")) == role

            def count(table):
                return db.scalar(text(f"SELECT count(*) FROM {table}"))

            assert count("finance_planning_revisions") == 0
            assert count("finance_earnings_outbox") == 0
            sc = authorize(db, "u", asset="a")
            assert count("finance_earnings_outbox") == 1
            assert count("finance_planning_revisions") == 2
            g = lookup_goal(
                db,
                sc,
                date(2026, 6, 1),
                "INR",
                datetime.now(timezone.utc).replace(tzinfo=None),
            )
            assert g.payload["snapshot"]["cash"] == "500"
            day = date(2026, 12, 8)
            days, refs = read_days(
                db, sc, day, day, "INR", datetime.now(timezone.utc).replace(tzinfo=None)
            )
            assert days[day].purchases == 18
            assert {"expenses", "receipts", "job"} <= {r["kind"] for r in refs}
            handle = db.scalar(
                text(
                    "SELECT handle FROM finance_planning_revisions WHERE kind='sharing'"
                )
            )
            db.rollback()
            assert count("finance_planning_revisions") == 0
            from fastapi.testclient import TestClient
            from app.main import app
            from app.database import get_db
            from app.services.auth import create_access_token
            from app.config import get_settings

            monkeypatch.setenv("FINANCE_ENABLED", "true")
            get_settings.cache_clear()
            # This RLS test uses a valid Google session under both legacy and
            # Google-only runner policy; provider rejection has separate tests.
            with engine.begin() as c:
                c.execute(text("UPDATE users SET auth_provider='google' WHERE id IN ('u','viewer')"))

            def auth_session():
                with Session(auth_engine) as session:
                    yield session

            monkeypatch.setitem(app.dependency_overrides, get_db, auth_session)
            client = TestClient(app)

            def signed_in(subject):
                return {
                    "Authorization": "Bearer " + create_access_token({"sub": subject, "auth_provider": "google"})
                }

            path = "/api/v1/mobile/finance/planning/forecast"
            q = {"asset_id": "a", "month": "2026-06-01"}
            response = client.get(path, headers=signed_in("u"), params=q)
            assert response.status_code == 200, response.text
            assert response.json()["data"]["snapshot"]["cash"] == "500"
            share_path = f"/api/v1/finance/planning/{handle}/forecast"
            shared_response = client.get(
                share_path,
                headers=signed_in("viewer"),
                params={"partner_id": "p", "month": "2026-06-01"},
            )
            assert shared_response.status_code == 200, shared_response.text
            assert "snapshot" not in shared_response.json()["data"]
            with pytest.raises(HTTPException):
                authorize(db, "viewer", handle=handle, partner="another-partner")
            assert count("finance_earnings_outbox") == 0
            shared = authorize(db, "viewer", handle=handle, partner="p")
            assert (
                shared.beneficiary_id == "u" and count("finance_earnings_outbox") == 1
            )
            db.commit()
            with engine.begin() as c:
                c.execute(
                    text(
                        "UPDATE finance_assets SET enrollment_active=false WHERE id='a'"
                    )
                )
                c.execute(
                    text(
                        "UPDATE finance_assets SET enrollment_active=true WHERE id='a'"
                    )
                )
            with pytest.raises(HTTPException):
                authorize(db, "viewer", handle=handle, partner="p")
            assert count("finance_planning_revisions") == 0
            authorize(db, "other", asset="a")
            assert (
                count("finance_earnings_outbox")
                == count("finance_planning_revisions")
                == 0
            )
            db.commit()
            assert count("finance_planning_revisions") == 0
            with pytest.raises(HTTPException):
                authorize(db, "viewer", handle="wrong", partner="p")
            assert count("finance_planning_revisions") == 0
        with Session(runtime) as reused:
            assert (
                reused.scalar(text("SELECT count(*) FROM finance_earnings_outbox")) == 0
            )
    finally:
        runtime.dispose()
        auth_engine.dispose()
        from app.services.planning_access import planner_engine

        planner_engine(login_url.render_as_string(hide_password=False)).dispose()
        with engine.begin() as c:
            c.exec_driver_sql(f"DROP OWNED BY {role}")
            c.exec_driver_sql(f"DROP ROLE {role}")
            c.exec_driver_sql(f"DROP OWNED BY {auth_role}")
            c.exec_driver_sql(f"DROP ROLE {auth_role}")
