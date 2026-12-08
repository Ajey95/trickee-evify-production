"""Real source-clock boundary, intervening transfer, and late worker reconciliation."""

from datetime import datetime, timedelta, timezone
from time import sleep

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import MobileTripSession
from app.models.entities import MobileLocationPoint
from app.models.finance import FinanceAsset
from app.models.finance_economics import FinanceTripStatement
from app.models.programmes import ProgrammeTrip
from app.services.programme_worker import reconcile
from test_finance_economics import env as env
from test_programme_corrections import prepared
from test_programme_review_pg import private as private
from test_voice_pilot_postgres_migration import migration_db as migration_db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def exercise(source, worker, trip_id, job_id, partner_id, asset_id):
    trip = source.get(MobileTripSession, trip_id)
    start = utcnow() - timedelta(seconds=75)
    trip.started_at = start
    trip.ended_at = start + timedelta(seconds=70)
    for offset in range(0, 70, 5):
        stamp = start + timedelta(seconds=offset)
        source.add(
            MobileLocationPoint(
                user_id=trip.user_id,
                driver_id=trip.driver_id,
                vehicle_id=trip.vehicle_id,
                lat=0,
                lng=0,
                accuracy_m=5,
                speed_mps=8,
                captured_at=stamp,
                received_at=stamp,
            )
        )
    source.commit()

    def result():
        assert reconcile(worker, partner_id, 5) == 1
        worker.expire_all()
        return worker.get(ProgrammeTrip, job_id).snapshot

    initial = result()
    assert initial["points"] == 10 and initial["carbon"]["state"] == "available"
    # Both clocks run normally. Transfer before the proposed end, then wait until it has passed.
    end = utcnow() + timedelta(seconds=2)
    trip.ended_at = end
    source.commit()
    source.get(FinanceAsset, asset_id).enrollment_active = False
    source.commit()
    assert utcnow() < end
    sleep(max((end - utcnow()).total_seconds(), 0) + 0.05)
    point = source.scalar(
        select(MobileLocationPoint).where(MobileLocationPoint.captured_at == start)
    )
    point.speed_mps = 8.1
    source.commit()
    late = result()
    assert (late["points"], late["carbon"]["state"]) == (0, "unavailable")
    if worker.get_bind().dialect.name == "postgresql":
        assert (
            worker.scalar(
                text("SELECT count(*) FROM programme_source_points(:job)"),
                dict(job=job_id),
            )
            == 0
        )


def test_sqlite_future_interval_stays_unverified_after_transfer(env):
    prepared(env)
    exercise(env.db, env.db, env.trip.id, env.job.id, env.partner.id, env.asset.id)


def test_pg_future_interval_stays_unverified_after_transfer(private):
    with Session(private.eg) as source, Session(private.worker) as worker:
        source.add(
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
        source.commit()
        exercise(source, worker, "trip0", "job0", "p", "a")


def test_future_original_envelope_cannot_authorize_a_later_correction(env):
    from app.services.finance_completion import enqueue_completion
    from app.services.programme_sources import source as worker_source

    start = utcnow() - timedelta(minutes=3)
    trip = MobileTripSession(
        user_id=env.user.id,
        driver_id=env.driver.id,
        vehicle_id=env.trip.vehicle_id,
        status="completed",
        started_at=start,
        ended_at=utcnow() + timedelta(hours=1),
    )
    env.db.add(trip)
    env.db.flush()
    job = enqueue_completion(
        env.db,
        vehicle_id=trip.vehicle_id,
        driver_id=trip.driver_id,
        origin="mobile_session",
        origin_id=trip.id,
        completed_at=trip.ended_at,
    )[0]
    env.db.commit()
    env.asset.enrollment_active = False
    env.db.commit()
    trip.ended_at = start + timedelta(minutes=1)
    env.db.commit()
    item = env.db.get(ProgrammeTrip, job.id)
    assert not worker_source(env.db, item, "identity")[0].interval_verified


@pytest.mark.parametrize("status,duration", [("active", 60), ("completed", 86401)])
def test_only_completed_supported_interval_gets_proof(env, status, duration):
    from app.services.programme_sources import source as worker_source

    env.trip.status = status
    env.trip.ended_at = env.trip.started_at + timedelta(seconds=duration)
    env.db.commit()
    item = env.db.get(ProgrammeTrip, env.job.id)
    assert not worker_source(env.db, item, "identity")[0].interval_verified


@pytest.mark.parametrize(
    "legacy", ["0023_programme_evidence_guards", "0024_programme_interval_evidence"]
)
def test_upgrade_never_adopts_advance_interval_evidence(migration_db, legacy):
    from alembic import command
    from alembic.config import Config
    from test_voice_pilot_postgres_migration import (
        _seed_operational,
        _seed_finance_corrections,
    )

    cfg = Config("alembic.ini")
    command.upgrade(cfg, legacy)
    end = (
        utcnow() + timedelta(seconds=4)
        if legacy.startswith("0024")
        else utcnow() + timedelta(hours=1)
    )
    start = utcnow() - timedelta(minutes=2)
    with migration_db.begin() as c:
        _seed_operational(c, nullable=False)
        _seed_finance_corrections(c)
        c.exec_driver_sql(
            "UPDATE finance_assets SET enrolled_at='2026-01-01' WHERE id='a'"
        )
        c.execute(
            text("""INSERT INTO mobile_trip_sessions(id,user_id,driver_id,vehicle_id,started_at,ended_at,status,confidence,source,created_at,updated_at)
            VALUES ('trip','u','d','v',:start,:original,'completed',1,'fixture',now(),now())"""),
            dict(start=start, original=start + timedelta(minutes=1)),
        )
        c.execute(
            text("""INSERT INTO finance_earnings_outbox(id,partner_id,asset_id,data_tag,source,origin,origin_id,completed_at,status,created_at,next_attempt_at,attempt_count,driver_verified)
            VALUES ('job','p','a','finance','fixture','mobile_session','trip',:original,'queued',now(),now(),0,true)"""),
            dict(original=start + timedelta(minutes=1)),
        )
        c.execute(
            text("UPDATE mobile_trip_sessions SET ended_at=:end WHERE id='trip'"),
            dict(end=end),
        )
        if legacy.startswith("0024"):
            # This other extension was accepted only after it ended. Transfer must preserve its proof.
            c.exec_driver_sql("""INSERT INTO mobile_trip_sessions(id,user_id,driver_id,vehicle_id,started_at,ended_at,status,confidence,source,created_at,updated_at)
                SELECT 'past',user_id,driver_id,vehicle_id,started_at-interval '1 day',started_at-interval '1 day'+interval '1 minute',
                    status,confidence,source,created_at,updated_at FROM mobile_trip_sessions WHERE id='trip'""")
            c.exec_driver_sql("""INSERT INTO finance_earnings_outbox(id,partner_id,asset_id,data_tag,source,origin,origin_id,completed_at,status,created_at,next_attempt_at,attempt_count,driver_verified)
                SELECT 'past-job',partner_id,asset_id,data_tag,source,origin,'past',completed_at-interval '1 day',
                    status,created_at,next_attempt_at,attempt_count,driver_verified FROM finance_earnings_outbox WHERE id='job'""")
            c.exec_driver_sql(
                "UPDATE mobile_trip_sessions SET ended_at=ended_at+interval '30 seconds' WHERE id='past'"
            )
            c.exec_driver_sql(
                "UPDATE programme_trips SET pending=false,processed=generation,source_through=timezone('UTC',clock_timestamp()) WHERE job_id IN ('job','past-job')"
            )
            # A separate original completion predates both the server receipt and its
            # DB capture. It remains attributable after the transfer without a correction.
            c.exec_driver_sql("""INSERT INTO mobile_trip_sessions(id,user_id,driver_id,vehicle_id,started_at,ended_at,status,confidence,source,created_at,updated_at)
                SELECT 'original',user_id,driver_id,vehicle_id,started_at-interval '1 day',ended_at-interval '1 day',
                    status,confidence,source,created_at,updated_at FROM mobile_trip_sessions WHERE id='past'""")
            c.exec_driver_sql("""INSERT INTO finance_earnings_outbox(id,partner_id,asset_id,data_tag,source,origin,origin_id,completed_at,status,created_at,next_attempt_at,attempt_count,driver_verified)
                SELECT 'original-job',partner_id,asset_id,data_tag,source,origin,'original',(SELECT ended_at FROM mobile_trip_sessions WHERE id='original'),
                    status,created_at,next_attempt_at,attempt_count,driver_verified FROM finance_earnings_outbox WHERE id='past-job'""")
            c.exec_driver_sql(
                "UPDATE programme_trips SET pending=false,processed=generation,source_through=timezone('UTC',clock_timestamp()) WHERE job_id='original-job'"
            )
            # Restore the positive fact that pre-fix 0024 stored for this correction.
            c.exec_driver_sql("""INSERT INTO programme_interval_revisions(job_id,revision,started_at,ended_at,enrolled_from,asset_epoch,verified)
                SELECT job_id,revision+1,started_at,ended_at,enrolled_from,asset_epoch,true FROM programme_interval_revisions WHERE job_id='job'""")
            c.exec_driver_sql(
                "UPDATE finance_assets SET enrollment_active=false WHERE id='a'"
            )
            assert utcnow() < end
    if legacy.startswith("0024"):
        sleep(max((end - utcnow()).total_seconds(), 0) + 0.05)
    command.upgrade(cfg, "head")
    with migration_db.connect() as c:
        assert not c.scalar(
            text(
                "SELECT verified FROM programme_interval_revisions WHERE job_id='job' ORDER BY revision DESC LIMIT 1"
            )
        )
        assert c.scalar(text("SELECT pending FROM programme_trips WHERE job_id='job'"))
        if legacy.startswith("0024"):
            assert not c.scalar(
                text("SELECT pending FROM programme_trips WHERE job_id='original-job'")
            )
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM programme_interval_revisions WHERE job_id='original-job'"
                    )
                )
                == 0
            )
            assert c.execute(
                text(
                    "SELECT revision,verified FROM programme_interval_revisions WHERE job_id='past-job'"
                )
            ).all() == [(1, True)]
            assert not c.scalar(
                text("SELECT pending FROM programme_trips WHERE job_id='past-job'")
            )


def test_pg_worker_cannot_reuse_future_original_envelope(private):
    start = utcnow() - timedelta(minutes=3)
    future = start + timedelta(hours=1)
    with private.eg.begin() as c:
        c.execute(
            text("""INSERT INTO mobile_trip_sessions(id,user_id,driver_id,vehicle_id,started_at,ended_at,status,confidence,source,created_at,updated_at)
            VALUES ('future-trip','u','d','v',:start,:end,'completed',1,'fixture',now(),now())"""),
            dict(start=start, end=future),
        )
        c.execute(
            text("""INSERT INTO finance_earnings_outbox(id,partner_id,asset_id,data_tag,source,origin,origin_id,completed_at,status,created_at,next_attempt_at,attempt_count,driver_verified)
            VALUES ('future-job','p','a','finance','fixture','mobile_session','future-trip',:end,'queued',now(),now(),0,true)"""),
            dict(end=future),
        )
        c.exec_driver_sql(
            "UPDATE finance_assets SET enrollment_active=false WHERE id='a'"
        )
        c.execute(
            text(
                "UPDATE mobile_trip_sessions SET ended_at=:past WHERE id='future-trip'"
            ),
            dict(past=start + timedelta(minutes=2)),
        )
    with private.worker.connect() as c:
        evidence = c.scalar(
            text("SELECT * FROM programme_source_identity('future-job')")
        )
        assert evidence["interval_verified"] is False
