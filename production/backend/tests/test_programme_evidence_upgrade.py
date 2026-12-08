"""Adopt populated 0022 postings and fail closed until the revised credentials are provisioned."""

from datetime import datetime
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from test_voice_pilot_postgres_migration import (
    migration_db as migration_db,
    _seed_operational,
    _seed_finance_corrections,
)


def test_populated_upgrade_backfills_posting_boundary_and_both_pending_periods(
    migration_db,
):
    config = Config("alembic.ini")
    command.upgrade(config, "0022_operational_programmes")
    with migration_db.begin() as c:
        _seed_operational(c, nullable=False)
        _seed_finance_corrections(c)
        c.exec_driver_sql("""INSERT INTO mobile_trip_sessions(id,user_id,driver_id,vehicle_id,started_at,ended_at,status,confidence,source,created_at,updated_at)
            VALUES ('trip','u','d','v','2026-12-01 04:00','2026-12-01 05:00','completed',1,'fixture',now(),now())""")
        c.exec_driver_sql("""INSERT INTO finance_earnings_outbox(id,partner_id,asset_id,data_tag,source,origin,origin_id,completed_at,status,created_at,next_attempt_at,attempt_count,driver_verified)
            VALUES ('job','p','a','finance','fixture','mobile_session','trip','2026-12-01 05:00','queued',now(),now(),0,true)""")
        for key, kind, amount, prior, stamp in (
            ("old", "trip", 1, None, 1),
            ("reverse", "trip_reversal", -1, "old", 2),
            ("new", "trip", 1, None, 3),
        ):
            c.execute(
                text("""INSERT INTO programme_entries(id,partner_id,asset_id,beneficiary_id,driver_id,vehicle_id,subject,kind,action_id,command_hash,day,points,avoided,reversal_of,payload,created_at)
             VALUES (:id,'p','a','u','d','v','trip',:kind,:id,:hash,'2026-12-01',:amount,:amount,:prior,'{}',:stamp)"""),
                dict(
                    id=key,
                    kind=kind,
                    amount=amount,
                    prior=prior,
                    stamp=datetime(2026, 12, 1, 7, 0, 0, stamp),
                    hash="first" if key == "old" else "replacement",
                ),
            )
        c.exec_driver_sql(
            """UPDATE programme_trips SET snapshot='{"entry_id":"new"}',pending=false WHERE job_id='job'"""
        )
        c.exec_driver_sql(
            """UPDATE mobile_trip_sessions SET started_at='2026-11-29',ended_at='2026-11-29 01:00' WHERE id='trip'"""
        )
        # Model the old routine ACL without granting access to a real user or operational data.
        c.exec_driver_sql(
            "CREATE FUNCTION programme_health(varchar) RETURNS integer LANGUAGE sql AS 'SELECT 0'"
        )
        c.exec_driver_sql(
            "GRANT EXECUTE ON FUNCTION programme_health(varchar) TO PUBLIC"
        )
    command.upgrade(config, "head")
    with migration_db.connect() as c:
        assert c.scalar(
            text(
                "SELECT posted_at FROM programme_legacy_postings WHERE entry_id='reverse'"
            )
        ) == datetime(2026, 12, 1, 7, 0, 0, 3)
        assert c.execute(
            text("SELECT job_id,enrolled_from FROM programme_attributions")
        ).one() == ("job", None)
        assert c.execute(
            text(
                """SELECT DISTINCT date_trunc('month',accounting_at)::date FROM programme_pending_windows WHERE job_id='job' AND cleared_at IS NULL ORDER BY 1"""
            )
        ).scalars().all() == [
            datetime(2026, 11, 1).date(),
            datetime(2026, 12, 1).date(),
        ]
        assert not c.scalar(
            text("""SELECT EXISTS(SELECT FROM pg_proc p,LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
        WHERE p.oid='programme_health(varchar)'::regprocedure AND a.grantee=0 AND a.privilege_type='EXECUTE')""")
        )


def test_populated_0023_captures_supported_intervals_before_later_transfer(
    migration_db,
):
    config = Config("alembic.ini")
    command.upgrade(config, "0023_programme_evidence_guards")
    with migration_db.begin() as c:
        _seed_operational(c, nullable=False)
        _seed_finance_corrections(c)
        c.exec_driver_sql(
            "UPDATE finance_assets SET enrolled_at='2026-01-01' WHERE id='a'"
        )
        c.exec_driver_sql("""INSERT INTO finance_assets(id,partner_id,source,external_asset_id,operational_vehicle_id,operational_driver_id,
            driver_verified,enrollment_active,enrolled_at,mapping,created_at)
            SELECT 'b',partner_id,source,'EV2','v','d',true,true,enrolled_at,'{}',now() FROM finance_assets WHERE id='a'""")
        for i, (key, asset) in enumerate(
            (("accepted", "a"), ("uncertain", "b")), start=1
        ):
            start = datetime(2026, 11, i, 8)
            end = datetime(2026, 11, i, 9)
            c.execute(
                text("""INSERT INTO mobile_trip_sessions(id,user_id,driver_id,vehicle_id,started_at,ended_at,status,confidence,source,created_at,updated_at)
                VALUES (:key,'u','d','v',:start,:end,'completed',1,'fixture',now(),now())"""),
                dict(key=key, start=start, end=end),
            )
            c.execute(
                text("""INSERT INTO finance_earnings_outbox(id,partner_id,asset_id,data_tag,source,origin,origin_id,completed_at,status,created_at,next_attempt_at,attempt_count,driver_verified)
                VALUES (:key,'p',:asset,'finance','fixture','mobile_session',:key,:end,'queued',now(),now(),0,true)"""),
                dict(key=key, asset=asset, end=end),
            )
        c.exec_driver_sql(
            "UPDATE mobile_trip_sessions SET started_at=started_at-interval '1 second'"
        )
        c.exec_driver_sql(
            "UPDATE finance_assets SET enrollment_active=false WHERE id='b'"
        )
    command.upgrade(config, "head")
    with migration_db.begin() as c:
        facts = c.execute(
            text(
                """SELECT job_id,revision,verified FROM programme_interval_revisions ORDER BY job_id"""
            )
        ).all()
        assert facts == [("accepted", 1, True), ("uncertain", 1, False)]
        assert c.scalar(text("SELECT bool_and(pending) FROM programme_trips"))
        c.exec_driver_sql(
            "UPDATE finance_assets SET enrollment_active=false WHERE id='a'"
        )
        c.exec_driver_sql(
            "UPDATE mobile_trip_sessions SET started_at='2026-11-01 07:59:58' WHERE id='accepted'"
        )
        assert c.execute(
            text(
                "SELECT revision,verified FROM programme_interval_revisions WHERE job_id='accepted' ORDER BY revision"
            )
        ).all() == [(1, True), (2, False)]
