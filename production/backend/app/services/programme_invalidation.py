"""Migration 0022 trigger definitions, also used by SQLite create_all fixtures.

Timed sources only touch subject-indexed candidate trips in the supported 24-hour window.
Immutable enrollment identity is captured with the finance completion job.
"""

INDEXES = {
    "ix_programme_vehicle_clock": ("mobile_trip_sessions", "vehicle_id,started_at"),
    "ix_programme_speed_clock": (
        "mobile_location_points",
        "vehicle_id,driver_id,user_id,captured_at",
    ),
    "ix_programme_job_origin": ("finance_earnings_outbox", "origin,origin_id"),
    "ix_programme_event_revision": (
        "finance_telemetry_events",
        "partner_id,asset_id,event_key,revision",
    ),
}


def install(conn, *, backfill=False):
    pg = conn.dialect.name == "postgresql"
    run = conn.exec_driver_sql
    for name, (table, fields) in INDEXES.items():
        run(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({fields})")
    schema = (
        conn.dialect.identifier_preparer.quote(
            conn.exec_driver_sql("SELECT current_schema()").scalar_one()
        )
        if pg
        else None
    )

    def shift(stamp, seconds):
        return (
            f"({stamp}+interval '{seconds} seconds')"
            if pg
            else f"strftime('%Y-%m-%d %H:%M:%f', {stamp}, '{seconds} seconds')"
        )

    def trigger(table, event, body, tag=""):
        name = "prog_" + table + "_" + event.split()[0].lower() + tag
        if pg:
            run(f"""CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
                SET search_path=pg_catalog,{schema},pg_temp AS $$ BEGIN {body} RETURN NULL; END $$""")
            run(f"REVOKE ALL ON FUNCTION {name}() FROM PUBLIC")
            run(
                f"CREATE TRIGGER {name} AFTER {event} ON {table} FOR EACH ROW EXECUTE FUNCTION {name}()"
            )
        else:
            run(f"CREATE TRIGGER {name} AFTER {event} ON {table} BEGIN {body} END")

    new_trip = """INSERT INTO programme_trips(job_id,trip_id,partner_id,asset_id,beneficiary_id,driver_id,vehicle_id,started_at,ended_at,generation,processed,pending,enrollment_verified)
       SELECT j.id,t.id,j.partner_id,j.asset_id,t.user_id,t.driver_id,t.vehicle_id,t.started_at,t.ended_at,1,0,true,
       coalesce(a.enrollment_active AND a.operational_driver_id=t.driver_id AND a.operational_vehicle_id=t.vehicle_id
       AND u.driver_id=t.driver_id AND (a.enrolled_at IS NULL OR a.enrolled_at<=t.started_at),false)
       FROM finance_earnings_outbox j JOIN mobile_trip_sessions t ON j.origin='mobile_session' AND j.origin_id=t.id
       JOIN finance_assets a ON a.id=j.asset_id AND a.partner_id=j.partner_id JOIN users u ON u.id=t.user_id
       WHERE t.vehicle_id IS NOT NULL"""
    trigger(
        "finance_earnings_outbox",
        "INSERT",
        new_trip
        + " AND j.id=NEW.id ON CONFLICT(job_id) DO NOTHING; "
        + "UPDATE programme_trips SET generation=generation+1,pending=true WHERE trip_id=NEW.origin_id AND job_id<>NEW.id AND NEW.origin='mobile_session';",
    )
    direct = "UPDATE programme_trips SET generation=generation+1,pending=true WHERE "
    trigger("finance_trip_statements", "INSERT", direct + "job_id=NEW.job_id;")
    trigger(
        "finance_earnings_outbox",
        "UPDATE OF resolved_earnings_id,ride_id,completed_at",
        direct + "job_id=NEW.id;",
    )
    for table in ("mobile_trip_sessions", "mobile_location_points"):
        for event, aliases in (
            ("INSERT", ["NEW"]),
            ("UPDATE", ["OLD", "NEW"]),
            ("DELETE", ["OLD"]),
        ):
            body = ""
            for a in aliases:
                if table == "mobile_trip_sessions":
                    body += direct + f"trip_id={a}.id;"
                    lo = f"{a}.started_at"
                    hi = f"coalesce({a}.ended_at,CURRENT_TIMESTAMP)"
                    # An open session can conflict with all subsequent completed trips on this vehicle.
                    body += (
                        direct
                        + f"""trip_id IN (SELECT t.id FROM mobile_trip_sessions t
                        WHERE t.vehicle_id={a}.vehicle_id AND t.started_at >= {shift(lo, -86400)}
                        AND t.started_at < {hi} AND t.ended_at > {lo} AND t.id<>{a}.id);"""
                    )
                else:
                    stamp = f"{a}.captured_at"
                    body += (
                        direct
                        + f"""trip_id IN (SELECT t.id FROM mobile_trip_sessions t WHERE t.vehicle_id={a}.vehicle_id
                        AND t.user_id={a}.user_id AND t.driver_id={a}.driver_id AND t.started_at >= {shift(stamp, -86400)}
                        AND t.started_at <= {stamp} AND t.ended_at > {stamp});"""
                    )
            if table == "mobile_trip_sessions" and event == "UPDATE":
                body += "UPDATE programme_trips SET started_at=NEW.started_at,ended_at=NEW.ended_at WHERE trip_id=NEW.id;"
            trigger(table, event, body)
    # Immutable event revisions may move across trips. Look up the preceding observation by its indexed identity.
    forstamp = lambda stamp: (
        direct
        + f"""partner_id=NEW.partner_id AND asset_id=NEW.asset_id
        AND started_at BETWEEN {shift(stamp, -87000)} AND {shift(stamp, 600)} AND ended_at >= {shift(stamp, -600)};"""
    )
    # Historical physical attribution is indexed by the saved interval, independent of current vehicle assignment.
    previous = "(SELECT prior.event_at FROM finance_telemetry_events prior WHERE prior.partner_id=NEW.partner_id AND prior.asset_id=NEW.asset_id AND prior.event_key=NEW.event_key AND prior.revision<NEW.revision ORDER BY prior.revision DESC LIMIT 1)"
    trigger(
        "finance_telemetry_events",
        "INSERT",
        forstamp("NEW.event_at") + forstamp(previous),
    )
    trigger(
        "finance_ride_earnings",
        "INSERT",
        direct
        + """job_id IN (SELECT id FROM finance_earnings_outbox
       WHERE partner_id=NEW.partner_id AND asset_id=NEW.asset_id AND source=NEW.source AND ride_id=NEW.ride_id);""",
    )
    trigger(
        "programme_meter_revisions",
        "INSERT",
        direct + "job_id=(SELECT job_id FROM programme_meters WHERE id=NEW.meter_id);",
    )
    if backfill:
        # Existing jobs retain historic attribution only when completion recorded a verified driver reference.
        historical = new_trip.replace(
            "coalesce(a.enrollment_active",
            "coalesce(j.driver_verified AND j.driver_reference IS NOT NULL AND a.enrollment_active",
        )
        run(historical + " ON CONFLICT(job_id) DO NOTHING")
