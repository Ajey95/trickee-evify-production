"""Source-transaction clock constraints on durable programme interval authorization."""

from app.services.programme_interval_history import (
    ORIGINAL_RECEIPT,
    finished_interval,
    interval_insert,
)


def install_clock_guard(conn, *, refresh_pg_functions=False):
    pg = conn.dialect.name == "postgresql"
    if refresh_pg_functions and not pg:
        return
    run = conn.exec_driver_sql
    if pg:
        # Drain old source-trigger executions before replacing their definitions.
        run("LOCK TABLE programme_trips IN SHARE ROW EXCLUSIVE MODE")
    schema = (
        conn.dialect.identifier_preparer.quote_identifier(
            run("SELECT current_schema()").scalar_one()
        )
        if pg
        else None
    )

    def complete(start, end):
        if refresh_pg_functions:
            # The request can authenticate and open its transaction before assigning the trip end.
            return finished_interval(pg, start, end)
        # Preserve the original 0025 installation and its one-time historical audit.
        return finished_interval(pg, start, end, pg_clock="transaction_timestamp()")

    def known_before_correction(end):
        # The job's first mark precedes its first correction. A mark from a
        # strictly earlier generation also predates the first appearance of
        # this corrected end. The mark for the correction itself is insufficient.
        known = (
            "w.known_from"
            if pg
            else "(strftime('%Y-%m-%d %H:%M:%f',w.known_from,'-0.001 seconds')||'000')"
        )
        return f"""(coalesce((SELECT min({known}) FROM programme_pending_windows w WHERE w.job_id=f.job_id)>={end},false)
            OR EXISTS(SELECT 1 FROM programme_pending_windows w WHERE w.job_id=f.job_id AND {known}>={end}
                AND w.generation<(SELECT min(m.generation) FROM programme_pending_windows m
                    WHERE m.job_id=f.job_id AND m.accounting_at=i.ended_at)))"""

    columns = "job_id,revision,started_at,ended_at,enrolled_from,asset_epoch,verified"
    original_valid = "NOT EXISTS(SELECT 1 FROM programme_interval_revisions z WHERE z.job_id=f.job_id AND z.revision=0 AND NOT z.verified)"
    capture = interval_insert(
        "q.job_id=NEW.job_id", complete("q.started_at", "q.ended_at"), original_valid
    )
    original = f"""INSERT INTO programme_interval_revisions({columns})
        SELECT NEW.job_id,0,NEW.original_start,NEW.original_end,NEW.enrolled_from,NEW.asset_epoch,false
        WHERE NEW.enrolled_from IS NOT NULL AND NOT coalesce({complete("NEW.original_start", "NEW.original_end")},false);"""
    if pg:
        run(f"""CREATE OR REPLACE FUNCTION programme_capture_interval() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
            SET search_path=pg_catalog,{schema},pg_temp AS $$ BEGIN {capture}; RETURN NEW; END $$""")
        run("REVOKE ALL ON FUNCTION programme_capture_interval() FROM PUBLIC")
        run(f"""CREATE OR REPLACE FUNCTION programme_guard_original_clock() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
            SET search_path=pg_catalog,{schema},pg_temp AS $$ BEGIN {original} RETURN NEW; END $$""")
        run("REVOKE ALL ON FUNCTION programme_guard_original_clock() FROM PUBLIC")
        if refresh_pg_functions:
            # 0026 keeps the existing trigger bindings, immutable evidence and ledger.
            return
        run("""CREATE TRIGGER programme_guard_original_clock AFTER INSERT ON programme_attributions
            FOR EACH ROW EXECUTE FUNCTION programme_guard_original_clock()""")
    else:
        run("DROP TRIGGER programme_capture_interval")
        run(f"""CREATE TRIGGER programme_capture_interval AFTER UPDATE OF started_at,ended_at ON programme_trips
            WHEN (NEW.started_at IS DISTINCT FROM OLD.started_at OR NEW.ended_at IS DISTINCT FROM OLD.ended_at)
            BEGIN {capture}; END""")
        run(
            f"""CREATE TRIGGER programme_guard_original_clock AFTER INSERT ON programme_attributions BEGIN {original} END"""
        )

    joins = """FROM programme_attributions f JOIN finance_assets a ON a.id=f.asset_id AND a.partner_id=f.partner_id
        LEFT JOIN finance_planner_assignment_epochs e ON e.subject_kind='finance_assets' AND e.subject_id=f.asset_id"""
    live = """(a.enrollment_active AND a.operational_driver_id=f.driver_id AND a.operational_vehicle_id=f.vehicle_id
        AND a.enrolled_at=f.enrolled_from AND coalesce(e.epoch,0)=f.asset_epoch)"""
    # A later verified extension outside the original envelope also proves the live epoch was checked again.
    inside = "(i.started_at>=f.original_start AND i.ended_at<=f.original_end)"
    corroborated_original = f"""EXISTS(SELECT 1 FROM programme_interval_revisions i WHERE i.job_id=f.job_id
        AND i.revision>0 AND i.verified AND NOT {inside} AND {known_before_correction("f.original_end")})"""
    run(f"""INSERT INTO programme_interval_revisions({columns})
        SELECT f.job_id,0,f.original_start,f.original_end,f.enrolled_from,f.asset_epoch,false {joins}
        WHERE f.enrolled_from IS NOT NULL AND NOT coalesce(
            {complete("f.original_start", "f.original_end")} AND ({live} OR {ORIGINAL_RECEIPT} OR {corroborated_original}),false)
        ON CONFLICT(job_id,revision) DO NOTHING""")

    # Preserve the 0024 ledger. Supersede only latest unsubstantiated positive proofs.
    # If the old trigger could have relied on an invalid original envelope, the old
    # correction itself cannot prove that the assignment was current.
    run(f"""CREATE TEMP TABLE programme_clock_withdrawals AS SELECT i.* {joins}
        JOIN programme_interval_revisions i ON i.job_id=f.job_id AND i.verified
        LEFT JOIN mobile_trip_sessions t ON t.id=f.trip_id AND t.user_id=f.beneficiary_id AND t.driver_id=f.driver_id AND t.vehicle_id=f.vehicle_id
        WHERE i.revision=(SELECT max(last.revision) FROM programme_interval_revisions last WHERE last.job_id=f.job_id)
        AND NOT coalesce(t.status='completed' AND t.started_at=i.started_at AND t.ended_at=i.ended_at AND
          {complete("i.started_at", "i.ended_at")} AND ({live} OR ({inside} AND {original_valid})
          OR (NOT {inside} AND {known_before_correction("i.ended_at")})),false)""")
    run(f"""INSERT INTO programme_interval_revisions({columns}) SELECT job_id,revision+1,started_at,ended_at,enrolled_from,asset_epoch,false
        FROM programme_clock_withdrawals""")
    run("""UPDATE programme_trips SET pending=true,generation=generation+1 WHERE job_id IN (
        SELECT job_id FROM programme_clock_withdrawals UNION ALL SELECT z.job_id FROM programme_interval_revisions z WHERE z.revision=0
        AND NOT EXISTS(SELECT 1 FROM programme_interval_revisions next WHERE next.job_id=z.job_id AND next.revision>0))""")
    run("DROP TABLE programme_clock_withdrawals")
