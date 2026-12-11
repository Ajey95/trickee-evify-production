"""Record authorization of each corrected interval in the source transaction."""

# Match the original authoritative completion, whose creation time is supplied
# by the finance service, with the independent database-owned first dirty mark.
# A corrected end is never substituted for that original completion.
ORIGINAL_RECEIPT = """EXISTS(SELECT 1 FROM finance_earnings_outbox j WHERE j.id=f.job_id
    AND j.origin='mobile_session' AND j.origin_id=f.trip_id AND j.asset_id=f.asset_id AND j.partner_id=f.partner_id
    AND j.completed_at=f.original_end AND j.created_at>=f.original_end AND EXISTS(
      SELECT 1 FROM programme_pending_windows w WHERE w.job_id=f.job_id AND w.accounting_at=f.original_end
        AND w.generation=(SELECT min(first.generation) FROM programme_pending_windows first WHERE first.job_id=f.job_id)
        AND w.known_from>=f.original_end))"""


def finished_interval(pg, start, end, *, pg_clock="statement_timestamp()"):
    if pg:
        return f"({end}>{start} AND {end}<={start}+interval '24 hours' AND {end}<=timezone('UTC',{pg_clock}))"
    # Preserve stored fractional seconds. Use the preceding complete SQLite clock tick.
    latest = "(strftime('%Y-%m-%d %H:%M:%f','now','-0.001 seconds')||'000')"
    one_day = f"(date(substr({start},1,10),'+1 day')||substr({start},11))"
    return f"({end}>{start} AND {end}<={one_day} AND {end}<={latest})"


def interval_insert(scope, complete, original_valid="true"):
    return f"""INSERT INTO programme_interval_revisions(job_id,revision,started_at,ended_at,enrolled_from,asset_epoch,verified)
        SELECT q.job_id,coalesce((SELECT max(i.revision) FROM programme_interval_revisions i WHERE i.job_id=q.job_id),0)+1,
            q.started_at,q.ended_at,f.enrolled_from,f.asset_epoch,
            coalesce(f.enrolled_from<=q.started_at AND t.started_at=q.started_at AND t.ended_at=q.ended_at
                AND t.user_id=f.beneficiary_id AND t.driver_id=f.driver_id AND t.vehicle_id=f.vehicle_id AND t.status='completed' AND {complete}
                AND ((q.started_at>=f.original_start AND q.ended_at<=f.original_end AND {original_valid}) OR
                    (a.enrollment_active AND a.operational_driver_id=f.driver_id AND a.operational_vehicle_id=f.vehicle_id
                     AND a.enrolled_at=f.enrolled_from AND coalesce(e.epoch,0)=f.asset_epoch)),false)
        FROM programme_trips q JOIN programme_attributions f ON f.job_id=q.job_id
        JOIN finance_earnings_outbox j ON j.id=q.job_id AND j.origin='mobile_session' AND j.origin_id=f.trip_id
            AND j.asset_id=f.asset_id AND j.partner_id=f.partner_id
        JOIN mobile_trip_sessions t ON t.id=j.origin_id JOIN finance_assets a ON a.id=f.asset_id AND a.partner_id=f.partner_id
        LEFT JOIN finance_planner_assignment_epochs e ON e.subject_kind='finance_assets' AND e.subject_id=f.asset_id WHERE {scope}"""


def install_intervals(conn, *, upgrade=False):
    pg = conn.dialect.name == "postgresql"
    run = conn.exec_driver_sql
    # Retain the predicate used when installing the 0024 predecessor.
    complete = finished_interval(
        pg, "q.started_at", "q.ended_at", pg_clock="transaction_timestamp()"
    )
    changed = "NEW.started_at IS DISTINCT FROM OLD.started_at OR NEW.ended_at IS DISTINCT FROM OLD.ended_at"
    capture = interval_insert("q.job_id=NEW.job_id", complete)
    if pg:
        schema = conn.dialect.identifier_preparer.quote_identifier(
            run("SELECT current_schema()").scalar_one()
        )
        run(f"""CREATE FUNCTION programme_capture_interval() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
            SET search_path=pg_catalog,{schema},pg_temp AS $$ BEGIN {capture}; RETURN NEW; END $$""")
        run("REVOKE ALL ON FUNCTION programme_capture_interval() FROM PUBLIC")
        run(f"""CREATE TRIGGER programme_capture_interval AFTER UPDATE OF started_at,ended_at ON programme_trips
            FOR EACH ROW WHEN ({changed}) EXECUTE FUNCTION programme_capture_interval()""")
    else:
        run(f"""CREATE TRIGGER programme_capture_interval AFTER UPDATE OF started_at,ended_at ON programme_trips
            WHEN ({changed}) BEGIN {capture}; END""")
    if pg:
        run(f"""CREATE FUNCTION programme_guard_interval_revision() RETURNS trigger LANGUAGE plpgsql
            SET search_path=pg_catalog,{schema},pg_temp AS $$ BEGIN RAISE EXCEPTION 'Immutable programme interval revision'; END $$""")
        run("REVOKE ALL ON FUNCTION programme_guard_interval_revision() FROM PUBLIC")
        run("""CREATE TRIGGER programme_guard_interval_revision BEFORE UPDATE OR DELETE ON programme_interval_revisions
            FOR EACH ROW EXECUTE FUNCTION programme_guard_interval_revision()""")
    else:
        for operation in ("UPDATE", "DELETE"):
            run(f"""CREATE TRIGGER programme_guard_interval_{operation} BEFORE {operation} ON programme_interval_revisions
                BEGIN SELECT RAISE(ABORT,'Immutable programme interval revision'); END""")
    if upgrade:
        # 0023 did not store assignment proof for an extended interval. Only
        # the original envelope or still-matching enrollment can attest to it.
        run(
            interval_insert(
                "q.started_at IS DISTINCT FROM f.original_start OR q.ended_at IS DISTINCT FROM f.original_end",
                complete,
                ORIGINAL_RECEIPT,
            )
        )
        run("""UPDATE programme_trips SET generation=generation+1,pending=true
            WHERE job_id IN (SELECT job_id FROM programme_interval_revisions)""")
