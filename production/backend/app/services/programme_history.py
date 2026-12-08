"""Capture immutable subject provenance and bounded dirty periods in source transactions."""


def install_history(conn, *, upgrade=False):
    pg = conn.dialect.name == "postgresql"
    run = conn.exec_driver_sql
    clock = (
        "timezone('UTC',clock_timestamp())"
        if pg
        else "strftime('%Y-%m-%d %H:%M:%f','now')"
    )
    schema = (
        conn.dialect.identifier_preparer.quote(
            run("SELECT current_schema()").scalar_one()
        )
        if pg
        else None
    )

    def trigger(name, table, action, body, when="", before=False):
        timing = "BEFORE" if before else "AFTER"
        condition = f" WHEN ({when})" if when else ""
        if pg:
            run(
                f"CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,{schema},pg_temp AS $$ BEGIN {body} RETURN NEW; END $$"
            )
            run(f"REVOKE ALL ON FUNCTION {name}() FROM PUBLIC")
            run(
                f"CREATE TRIGGER {name} {timing} {action} ON {table} FOR EACH ROW{condition} EXECUTE FUNCTION {name}()"
            )
        else:
            run(
                f"CREATE TRIGGER {name} {timing} {action} ON {table}{condition} BEGIN {body} END"
            )

    capture = """INSERT INTO programme_attributions(job_id,trip_id,partner_id,asset_id,beneficiary_id,driver_id,vehicle_id,enrolled_from,original_start,original_end,asset_epoch)
        SELECT q.job_id,q.trip_id,q.partner_id,q.asset_id,q.beneficiary_id,q.driver_id,q.vehicle_id,
            CASE WHEN q.enrollment_verified AND a.enrollment_active AND a.operational_vehicle_id=q.vehicle_id AND a.operational_driver_id=q.driver_id
                 AND a.enrolled_at<=q.started_at AND t.status='completed' AND t.ended_at=j.completed_at AND t.started_at<t.ended_at AND t.user_id=q.beneficiary_id AND t.driver_id=q.driver_id AND t.vehicle_id=q.vehicle_id
                 {historical} THEN a.enrolled_at END,
            q.started_at,q.ended_at,coalesce(e.epoch,0)
        FROM programme_trips q JOIN finance_earnings_outbox j ON j.id=q.job_id AND j.origin='mobile_session' AND j.origin_id=q.trip_id
             AND j.partner_id=q.partner_id AND j.asset_id=q.asset_id JOIN mobile_trip_sessions t ON t.id=j.origin_id
             JOIN finance_assets a ON a.id=q.asset_id AND a.partner_id=q.partner_id
             LEFT JOIN finance_planner_assignment_epochs e ON e.subject_kind='finance_assets' AND e.subject_id=a.id WHERE {match};"""

    def mark(stamp):
        return f"""INSERT INTO programme_pending_windows(job_id,accounting_at,generation,known_from)
            SELECT NEW.job_id,{stamp},NEW.generation,{clock} WHERE {stamp} IS NOT NULL AND NOT EXISTS(
            SELECT 1 FROM programme_pending_windows w WHERE w.job_id=NEW.job_id AND w.accounting_at={stamp} AND w.cleared_at IS NULL)
            ON CONFLICT(job_id,accounting_at,generation) DO NOTHING;"""

    trigger(
        "programme_capture_attribution",
        "programme_trips",
        "INSERT",
        capture.format(match="q.job_id=NEW.job_id", historical="")
        + mark("coalesce(NEW.ended_at,NEW.started_at)"),
    )
    trigger(
        "programme_mark_window",
        "programme_trips",
        "UPDATE OF pending,ended_at,started_at",
        mark("coalesce(OLD.ended_at,OLD.started_at)")
        + mark("coalesce(NEW.ended_at,NEW.started_at)"),
        when="NEW.pending AND (NOT OLD.pending OR NEW.ended_at IS DISTINCT FROM OLD.ended_at OR NEW.started_at IS DISTINCT FROM OLD.started_at)",
    )
    trigger(
        "programme_close_windows",
        "programme_trips",
        "UPDATE OF pending",
        "UPDATE programme_pending_windows SET cleared_at=NEW.source_through WHERE job_id=NEW.job_id AND cleared_at IS NULL;",
        when="OLD.pending AND NOT NEW.pending",
    )
    immutable = (
        "job_id",
        "trip_id",
        "partner_id",
        "asset_id",
        "beneficiary_id",
        "driver_id",
        "vehicle_id",
        "enrollment_verified",
    )
    fail = (
        "RAISE EXCEPTION 'Immutable programme subject';"
        if pg
        else "SELECT RAISE(ABORT,'Immutable programme subject');"
    )
    trigger(
        "programme_immutable_subject",
        "programme_trips",
        "UPDATE OF " + ",".join(immutable),
        fail,
        when=" OR ".join(f"OLD.{c} IS DISTINCT FROM NEW.{c}" for c in immutable),
        before=True,
    )
    trigger(
        "programme_immutable_attribution",
        "programme_attributions",
        "UPDATE",
        fail,
        before=True,
    )
    run(f"INSERT INTO programme_tracking_start(id,started_at) VALUES (1,{clock})")
    if upgrade:
        run("""INSERT INTO programme_legacy_postings(entry_id,posted_at)
            SELECT r.id,min(n.created_at) FROM programme_entries r JOIN programme_entries n ON n.kind='trip'
            AND n.partner_id=r.partner_id AND n.asset_id=r.asset_id AND n.beneficiary_id=r.beneficiary_id
            AND n.driver_id=r.driver_id AND n.subject=r.subject AND n.command_hash=r.command_hash AND n.created_at>=r.created_at
            WHERE r.kind='trip_reversal' GROUP BY r.id""")
        run(
            capture.format(
                match="true",
                historical="AND coalesce(e.epoch,0)=0 AND j.completed_at=q.ended_at",
            )
        )
        run("UPDATE programme_trips SET generation=generation+1,pending=true")
        run("""INSERT INTO programme_pending_windows(job_id,accounting_at,generation,known_from)
                SELECT job_id,coalesce(ended_at,started_at),generation,(SELECT started_at FROM programme_tracking_start WHERE id=1) FROM programme_trips q
                WHERE NOT EXISTS(SELECT 1 FROM programme_pending_windows w WHERE w.job_id=q.job_id AND w.cleared_at IS NULL)""")
        # The 0022 queue kept only the corrected interval. A posted month's evidence
        # can still be stale when its trip has already moved to another month.
        if pg:
            run("""INSERT INTO programme_pending_windows(job_id,accounting_at,generation,known_from)
                SELECT q.job_id,((e.day+time '12:00') AT TIME ZONE f.timezone) AT TIME ZONE 'UTC',q.generation,s.started_at
                FROM programme_trips q JOIN programme_entries e ON e.id=q.snapshot->>'entry_id' AND e.kind='trip'
                  AND e.partner_id=q.partner_id AND e.asset_id=q.asset_id AND e.beneficiary_id=q.beneficiary_id AND e.driver_id=q.driver_id
                JOIN finance_partners f ON f.id=q.partner_id CROSS JOIN programme_tracking_start s
                WHERE date_trunc('month',e.day)<>date_trunc('month',(coalesce(q.ended_at,q.started_at) AT TIME ZONE 'UTC') AT TIME ZONE f.timezone)
                ON CONFLICT DO NOTHING""")
        else:
            from datetime import date, datetime, time, timezone
            from zoneinfo import ZoneInfo

            for (
                job,
                generation,
                stamp,
                day,
                zone,
            ) in run("""SELECT q.job_id,q.generation,coalesce(q.ended_at,q.started_at),e.day,f.timezone
                FROM programme_trips q JOIN programme_entries e ON e.id=json_extract(q.snapshot,'$.entry_id') AND e.kind='trip'
                  AND e.partner_id=q.partner_id AND e.asset_id=q.asset_id AND e.beneficiary_id=q.beneficiary_id AND e.driver_id=q.driver_id
                JOIN finance_partners f ON f.id=q.partner_id"""):
                local = ZoneInfo(zone)
                current = (
                    datetime.fromisoformat(stamp)
                    .replace(tzinfo=timezone.utc)
                    .astimezone(local)
                )
                posted = date.fromisoformat(day)
                if (current.year, current.month) != (posted.year, posted.month):
                    noon = (
                        datetime.combine(posted, time(12), local)
                        .astimezone(timezone.utc)
                        .replace(tzinfo=None)
                    )
                    run(
                        """INSERT OR IGNORE INTO programme_pending_windows(job_id,accounting_at,generation,known_from)
                        SELECT ?,?,?,started_at FROM programme_tracking_start WHERE id=1""",
                        (job, noon, generation),
                    )
