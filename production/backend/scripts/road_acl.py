"""Closed road capabilities: ordinary API scopes and a distinct native worker."""

from sqlalchemy import text
from scripts.provision_planner import identifier

HEAD = "0027_road_authority"
TABLES = {
    "road_positions",
    "road_fix_claims",
    "road_journeys",
    "road_active",
    "road_tenants",
    "road_worker_slots",
    "road_epochs",
}
API_TABLES = TABLES - {"road_worker_slots", "road_epochs"}


# Frozen0027 shape; future ORM/DDL columns never inherit these capabilities.
COLUMN_SPEC = {
    "road_active": {
        "actor_id": ["VARCHAR(36)", False],
        "context": ["VARCHAR(64)", False],
        "driver_id": ["VARCHAR(36)", False],
        "fleet_id": ["VARCHAR(36)", False],
        "generation": ["VARCHAR(36)", False],
        "vehicle_id": ["VARCHAR(36)", False],
    },
    "road_epochs": {
        "kind": ["VARCHAR(30)", False],
        "revision": ["INTEGER", False],
        "subject": ["VARCHAR(36)", False],
    },
    "road_fix_claims": {
        "driver_id": ["VARCHAR(36)", False],
        "fleet_id": ["VARCHAR(36)", False],
        "identity": ["VARCHAR(128)", False],
        "vehicle_id": ["VARCHAR(36)", False],
    },
    "road_journeys": {
        "actor_id": ["VARCHAR(36)", False],
        "attempts": ["INTEGER", False],
        "binding": ["JSON", False],
        "binding_hash": ["VARCHAR(64)", False],
        "created_at": ["TIMESTAMP WITHOUT TIME ZONE", False],
        "distance": ["JSON", True],
        "driver_id": ["VARCHAR(36)", False],
        "expires_at": ["TIMESTAMP WITHOUT TIME ZONE", False],
        "fleet_id": ["VARCHAR(36)", False],
        "id": ["VARCHAR(36)", False],
        "lease_token": ["VARCHAR(36)", True],
        "lease_until": ["TIMESTAMP WITHOUT TIME ZONE", True],
        "leg": ["INTEGER", False],
        "leg_lengths": ["JSON", False],
        "match_state": ["JSON", False],
        "prepared_at": ["TIMESTAMP WITHOUT TIME ZONE", True],
        "reason": ["VARCHAR(80)", True],
        "revision": ["INTEGER", False],
        "routes": ["JSON", False],
        "state": ["VARCHAR(20)", False],
        "vehicle_id": ["VARCHAR(36)", False],
    },
    "road_positions": {
        "accuracy_m": ["DOUBLE PRECISION", True],
        "captured_at": ["TIMESTAMP WITHOUT TIME ZONE", True],
        "driver_id": ["VARCHAR(36)", False],
        "fleet_id": ["VARCHAR(36)", False],
        "identity": ["VARCHAR(128)", True],
        "lat": ["DOUBLE PRECISION", True],
        "lng": ["DOUBLE PRECISION", True],
        "revision": ["INTEGER", False],
        "sequence": ["BIGINT", True],
        "usable": ["BOOLEAN", False],
        "vehicle_id": ["VARCHAR(36)", False],
        "watermark_captured_at": ["TIMESTAMP WITHOUT TIME ZONE", True],
        "watermark_sequence": ["BIGINT", False],
    },
    "road_tenants": {
        "fleet_id": ["VARCHAR(36)", False],
        "served_at": ["TIMESTAMP WITHOUT TIME ZONE", False],
    },
    "road_worker_slots": {
        "journey_id": ["VARCHAR(36)", True],
        "slot": ["INTEGER", False],
        "token": ["VARCHAR(36)", True],
        "until": ["TIMESTAMP WITHOUT TIME ZONE", True],
    },
    "vehicles": {
        "battery_capacity_kwh": ["DOUBLE PRECISION", False],
        "battery_chemistry": ["VARCHAR(20)", False],
        "created_at": ["TIMESTAMP WITHOUT TIME ZONE", False],
        "deleted_at": ["TIMESTAMP WITHOUT TIME ZONE", True],
        "fleet_id": ["VARCHAR(36)", False],
        "id": ["VARCHAR(36)", False],
        "is_active": ["BOOLEAN", False],
        "make": ["VARCHAR(100)", False],
        "manufacture_year": ["INTEGER", False],
        "max_range_km": ["DOUBLE PRECISION", False],
        "model": ["VARCHAR(100)", False],
        "routing_profile": ["VARCHAR(20)", True],
        "safety_hold_at": ["TIMESTAMP WITHOUT TIME ZONE", True],
        "safety_hold_reason": ["VARCHAR(80)", True],
        "safety_reviewed_at": ["TIMESTAMP WITHOUT TIME ZONE", True],
        "safety_revision": ["INTEGER", False],
        "updated_at": ["TIMESTAMP WITHOUT TIME ZONE", True],
        "vehicle_code": ["VARCHAR(50)", False],
    },
}
PRIMARY_KEYS = {
    "road_active": ["actor_id", "vehicle_id", "context"],
    "road_epochs": ["kind", "subject"],
    "road_fix_claims": ["vehicle_id", "identity"],
    "road_journeys": ["id"],
    "road_positions": ["vehicle_id"],
    "road_tenants": ["fleet_id"],
    "road_worker_slots": ["slot"],
    "vehicles": ["id"],
}


def verify_schema(c, schema):
    from sqlalchemy import inspect, Float, DateTime

    inspector = inspect(c)

    def kind(value):
        if isinstance(value, Float):
            return "DOUBLE PRECISION"
        if isinstance(value, DateTime):
            return (
                "TIMESTAMP WITH TIME ZONE"
                if value.timezone
                else "TIMESTAMP WITHOUT TIME ZONE"
            )
        return value.compile(dialect=c.dialect)

    for table, wanted in COLUMN_SPEC.items():
        actual = {
            col["name"]: [kind(col["type"]), col["nullable"]]
            for col in inspector.get_columns(table, schema=schema)
        }
        if (
            actual != wanted
            or inspector.get_pk_constraint(table, schema=schema)["constrained_columns"]
            != PRIMARY_KEYS[table]
        ):
            raise ValueError("Unexpected road schema")


def schema_predicate(schema):
    import json

    s = identifier(schema)
    expected = {
        table: {
            name: [kind.lower().replace("varchar(", "character varying("), nullable]
            for name, (kind, nullable) in columns.items()
        }
        for table, columns in COLUMN_SPEC.items()
    }
    shapes = json.dumps(expected, sort_keys=True).replace("'", "''")
    keys = json.dumps(PRIMARY_KEYS, sort_keys=True).replace("'", "''")
    names = ",".join(repr(name) for name in COLUMN_SPEC)
    return f"""coalesce((SELECT jsonb_object_agg(shape.name,shape.columns) FROM (
      SELECT t.relname AS name,jsonb_object_agg(a.attname,jsonb_build_array(format_type(a.atttypid,a.atttypmod),NOT a.attnotnull)) AS columns
      FROM pg_class t JOIN pg_attribute a ON a.attrelid=t.oid
      WHERE t.relnamespace='{s}'::regnamespace AND t.relkind IN ('r','p') AND t.relname IN ({names}) AND a.attnum>0 AND NOT a.attisdropped GROUP BY t.relname
      ) shape)='{shapes}'::jsonb,false) AND coalesce((SELECT jsonb_object_agg(pk.name,pk.columns) FROM (
      SELECT t.relname AS name,jsonb_agg(a.attname ORDER BY k.ordinality) AS columns
      FROM pg_class t JOIN pg_constraint p ON p.conrelid=t.oid AND p.contype='p'
      CROSS JOIN LATERAL unnest(p.conkey) WITH ORDINALITY AS k(attnum,ordinality)
      JOIN pg_attribute a ON a.attrelid=t.oid AND a.attnum=k.attnum
      WHERE t.relnamespace='{s}'::regnamespace AND t.relname IN ({names}) GROUP BY t.relname
      ) pk)='{keys}'::jsonb,false)"""


def install_core(c, schema):
    s = identifier(schema)

    def fn(name, args, signature, returns, body, language="sql", volatile=False):
        c.execute(
            text(
                f"CREATE OR REPLACE FUNCTION {s}.{name}({args}) RETURNS {returns} LANGUAGE {language} {'VOLATILE' if volatile else 'STABLE'} SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $road$ {body} $road$"
            )
        )
        c.execute(text(f"REVOKE ALL ON FUNCTION {s}.{name}({signature}) FROM PUBLIC"))

    fn(
        "road_epoch_snapshot",
        "actor text,vehicle text,driver text,trip text",
        "text,text,text,text",
        "jsonb",
        f"""
      SELECT jsonb_build_object('users',coalesce((SELECT revision FROM {s}.road_epochs WHERE kind='users' AND subject=actor),0),
       'vehicles',coalesce((SELECT revision FROM {s}.road_epochs WHERE kind='vehicles' AND subject=vehicle),0),
       'drivers',coalesce((SELECT revision FROM {s}.road_epochs WHERE kind='drivers' AND subject=driver),0),
       'trips',coalesce((SELECT revision FROM {s}.road_epochs WHERE kind='trips' AND subject=trip),0))
    """,
    )
    fn(
        "road_epochs",
        "actor text,vehicle text,driver text,trip text",
        "text,text,text,text",
        "jsonb",
        f"""
      SELECT {s}.road_epoch_snapshot(actor,vehicle,driver,trip) WHERE actor=current_setting('serving.actor',true)
    """,
    )
    fn(
        "road_subject",
        "actor text,vehicle text,driver text,fleet text",
        "text,text,text,text",
        "boolean",
        f"""
      SELECT actor=current_setting('serving.actor',true) AND EXISTS(SELECT FROM {s}.users u JOIN {s}.vehicles v ON v.id=vehicle JOIN {s}.drivers d ON d.id=driver
       WHERE u.id=actor AND u.is_active AND u.deleted_at IS NULL AND v.is_active AND v.deleted_at IS NULL AND d.deleted_at IS NULL AND v.fleet_id=fleet AND d.fleet_id=fleet
       AND ((u.role='driver' AND u.driver_id=d.id) OR (u.role='fleet_operator' AND u.fleet_id=fleet) OR u.role='trickee_admin')
       AND (SELECT t.driver_id FROM {s}.telemetry t WHERE t.vehicle_id=v.id ORDER BY recorded_at DESC,id DESC LIMIT 1)=d.id
       AND (SELECT t.vehicle_id FROM {s}.telemetry t WHERE t.driver_id=d.id ORDER BY recorded_at DESC,id DESC LIMIT 1)=v.id)
    """,
    )
    fn(
        "road_capture_subject",
        "actor text,vehicle text,fleet text",
        "text,text,text",
        "boolean",
        f"""
      SELECT {s}.road_subject(actor,vehicle,(SELECT t.driver_id FROM {s}.telemetry t WHERE t.vehicle_id=vehicle ORDER BY recorded_at DESC,id DESC LIMIT 1),(SELECT v.fleet_id FROM {s}.vehicles v WHERE v.id=vehicle))
    """,
    )
    fn(
        "road_capture_epochs",
        "actor text,vehicle text,driver text,trip text",
        "text,text,text,text",
        "jsonb",
        f"""
      BEGIN
       IF actor<>current_setting('serving.actor',true) OR current_setting('serving.intent',true)<>'POST:/api/v1/routes/journeys' THEN RAISE EXCEPTION 'road_epoch_capture_scope'; END IF;
       INSERT INTO {s}.road_epochs(kind,subject,revision) VALUES('users',actor,0),('vehicles',vehicle,0),('drivers',driver,0),('trips',trip,0) ON CONFLICT DO NOTHING;
       PERFORM 1 FROM {s}.road_epochs e WHERE (e.kind,e.subject) IN (('users',actor),('vehicles',vehicle),('drivers',driver),('trips',trip)) ORDER BY e.kind,e.subject FOR SHARE;
       RETURN {s}.road_epoch_snapshot(actor,vehicle,driver,trip);
      END
    """,
        language="plpgsql",
        volatile=True,
    )
    fn(
        "road_bump_epoch",
        "",
        "",
        "trigger",
        f"""
      DECLARE key text;changed boolean:=false;prior text;
      BEGIN
       IF TG_TABLE_NAME='telemetry' THEN
        IF EXISTS(SELECT FROM {s}.telemetry t WHERE t.vehicle_id=NEW.vehicle_id AND t.id<>NEW.id AND t.recorded_at>NEW.recorded_at) THEN RETURN NEW; END IF;
        SELECT driver_id INTO prior FROM {s}.telemetry t WHERE t.vehicle_id=NEW.vehicle_id AND t.id<>NEW.id ORDER BY recorded_at DESC,id DESC LIMIT 1;
        IF prior IS DISTINCT FROM NEW.driver_id THEN
         INSERT INTO {s}.road_epochs(kind,subject,revision) VALUES('vehicles',NEW.vehicle_id,1) ON CONFLICT(kind,subject) DO UPDATE SET revision=road_epochs.revision+1;
        END IF;
        IF NEW.driver_id IS NOT NULL THEN
         SELECT vehicle_id INTO prior FROM {s}.telemetry t WHERE t.driver_id=NEW.driver_id AND t.id<>NEW.id ORDER BY recorded_at DESC,id DESC LIMIT 1;
         IF prior IS DISTINCT FROM NEW.vehicle_id THEN
          INSERT INTO {s}.road_epochs(kind,subject,revision) VALUES('drivers',NEW.driver_id,1) ON CONFLICT(kind,subject) DO UPDATE SET revision=road_epochs.revision+1;
         END IF;
        END IF;
        RETURN NEW;
       END IF;
       FOREACH key IN ARRAY TG_ARGV LOOP
        IF to_jsonb(OLD)->key IS DISTINCT FROM to_jsonb(NEW)->key THEN changed:=true; END IF;
       END LOOP;
       IF changed THEN INSERT INTO {s}.road_epochs(kind,subject,revision) VALUES(TG_TABLE_NAME,NEW.id,1) ON CONFLICT(kind,subject) DO UPDATE SET revision=road_epochs.revision+1; END IF;
       RETURN NEW;
      END
    """,
        language="plpgsql",
        volatile=True,
    )
    for table, fields in {
        "users": [
            "role",
            "fleet_id",
            "driver_id",
            "is_active",
            "deleted_at",
            "access_mode",
        ],
        "vehicles": ["fleet_id", "routing_profile", "is_active", "deleted_at"],
        "drivers": ["fleet_id", "deleted_at"],
        "trips": ["driver_id", "vehicle_id", "dest_lat", "dest_lng", "ended_at"],
    }.items():
        args = ",".join(repr(f) for f in fields)
        c.execute(
            text(
                f"CREATE TRIGGER road_epoch_change AFTER UPDATE ON {s}.{table} FOR EACH ROW EXECUTE FUNCTION {s}.road_bump_epoch({args})"
            )
        )
    c.execute(
        text(
            f"CREATE TRIGGER road_assignment_epoch AFTER INSERT OR UPDATE ON {s}.telemetry FOR EACH ROW EXECUTE FUNCTION {s}.road_bump_epoch()"
        )
    )
    fn(
        "road_current",
        "j jsonb",
        "jsonb",
        "boolean",
        f"""
      SELECT EXISTS(SELECT FROM {s}.users u JOIN {s}.vehicles v ON v.id=j->>'vehicle_id'
       JOIN {s}.drivers d ON d.id=j->>'driver_id' JOIN {s}.road_positions p ON p.vehicle_id=v.id
       JOIN {s}.road_active a ON a.actor_id=u.id AND a.vehicle_id=v.id AND a.context=j->'binding'->>'context'
       WHERE u.id=j->>'actor_id' AND u.is_active AND u.deleted_at IS NULL AND v.is_active AND v.deleted_at IS NULL AND d.deleted_at IS NULL
       AND u.role IN ('driver','fleet_operator','trickee_admin') AND u.role=j->'binding'->'scope'->>'actor_role'
       AND u.fleet_id IS NOT DISTINCT FROM j->'binding'->'scope'->>'actor_fleet'
       AND u.driver_id IS NOT DISTINCT FROM j->'binding'->'scope'->>'actor_driver'
       AND (u.role='trickee_admin' OR (u.role='fleet_operator' AND u.fleet_id=v.fleet_id) OR (u.role='driver' AND u.driver_id=d.id))
       AND v.fleet_id=j->>'fleet_id' AND d.fleet_id=v.fleet_id AND p.driver_id=d.id AND a.generation=j->>'id'
       AND v.safety_hold_reason IS NULL AND v.safety_revision=(j->'binding'->'scope'->>'safety_revision')::integer
       AND v.routing_profile=j->'binding'->'scope'->>'profile'
       AND {s}.road_epoch_snapshot(u.id,v.id,d.id,coalesce(j->'binding'->>'trip_id',''))=j->'binding'->'scope'->'epochs'
       AND j->>'state'<>'superseded' AND (j->>'expires_at')::timestamp>timezone('UTC',statement_timestamp())
       AND (SELECT t.vehicle_id FROM {s}.telemetry t WHERE t.driver_id=d.id ORDER BY t.recorded_at DESC,t.id DESC LIMIT 1)=v.id
       AND (SELECT count(DISTINCT t.vehicle_id) FROM {s}.telemetry t WHERE t.driver_id=d.id AND t.recorded_at=(SELECT max(n.recorded_at) FROM {s}.telemetry n WHERE n.driver_id=d.id))=1
       AND (SELECT t.driver_id FROM {s}.telemetry t WHERE t.vehicle_id=v.id ORDER BY t.recorded_at DESC,t.id DESC LIMIT 1)=d.id
       AND (j->'binding'->>'trip_id' IS NULL OR EXISTS(SELECT FROM {s}.trips t WHERE t.id=j->'binding'->>'trip_id' AND t.vehicle_id=v.id AND t.driver_id=d.id AND t.ended_at IS NULL
         AND t.dest_lat=(j->'binding'->'trip_destination'->>0)::double precision AND t.dest_lng=(j->'binding'->'trip_destination'->>1)::double precision)))
    """,
    )
    fn(
        "road_admission",
        "fleet text,vehicle text",
        "text,text",
        "TABLE(total bigint,tenant bigint,vehicle_active bigint)",
        f"""
      BEGIN
       IF NOT EXISTS(SELECT FROM {s}.users u WHERE u.id=current_setting('serving.actor',true) AND u.is_active AND u.deleted_at IS NULL AND u.role IN ('driver','fleet_operator','trickee_admin')
         AND coalesce(u.access_mode,'full')<>'read_only' AND (u.role='trickee_admin' OR u.fleet_id=fleet)) THEN RAISE EXCEPTION 'road_scope_unavailable'; END IF;
       PERFORM pg_advisory_xact_lock(hashtextextended('{schema}:road-admission',0));
       RETURN QUERY SELECT count(*) FILTER(WHERE j.state IN ('pending','leased')),count(*) FILTER(WHERE j.fleet_id=fleet AND j.state IN ('pending','leased')),count(*) FILTER(WHERE j.vehicle_id=vehicle AND EXISTS(SELECT FROM {s}.road_active a WHERE a.generation=j.id))
        FROM {s}.road_journeys j WHERE j.state IN ('pending','leased','ready') AND j.expires_at>timezone('UTC',statement_timestamp());
      END
    """,
        language="plpgsql",
        volatile=True,
    )
    fn(
        "road_match_candidates",
        "vehicle text,driver text",
        "text,text",
        "SETOF jsonb",
        f"""
      SELECT to_jsonb(j) FROM {s}.road_journeys j JOIN {s}.road_active a ON a.generation=j.id
      WHERE j.vehicle_id=vehicle AND j.driver_id=driver AND j.state='ready' AND {s}.road_current(to_jsonb(j))
       AND current_setting('serving.intent',true)='POST:/api/v1/routes/position'
       AND {s}.road_subject(current_setting('serving.actor',true),vehicle,driver,j.fleet_id)
      ORDER BY j.id LIMIT 8
    """,
    )
    fn(
        "road_match_apply",
        "job text,expected_revision integer,identity text,sequence bigint,p_state jsonb,p_distance jsonb,p_leg integer,p_reason text",
        "text,integer,text,bigint,jsonb,jsonb,integer,text",
        "boolean",
        f"""
      DECLARE j {s}.road_journeys%ROWTYPE;
      BEGIN
       SELECT * INTO j FROM {s}.road_journeys WHERE id=job FOR UPDATE;
       IF NOT FOUND OR j.revision<>expected_revision OR NOT {s}.road_current(to_jsonb(j)) OR current_setting('serving.intent',true)<>'POST:/api/v1/routes/position'
        OR NOT {s}.road_subject(current_setting('serving.actor',true),j.vehicle_id,j.driver_id,j.fleet_id)
        OR NOT EXISTS(SELECT FROM {s}.road_positions p WHERE p.vehicle_id=j.vehicle_id AND p.identity=$3 AND p.sequence=$4)
        OR p_leg NOT BETWEEN j.leg AND j.leg+1 OR p_leg>=jsonb_array_length(j.routes::jsonb)
        OR octet_length(p_state::text)>65536 OR octet_length(p_distance::text)>16384 THEN RETURN false; END IF;
       UPDATE {s}.road_journeys SET match_state=p_state,distance=nullif(p_distance,'null'::jsonb),leg=p_leg,reason=p_reason,revision=revision+1 WHERE id=j.id;
       RETURN true;
      END
    """,
        language="plpgsql",
        volatile=True,
    )
    fn(
        "road_claim",
        "lease text",
        "text",
        "jsonb",
        f"""
      DECLARE selected_slot integer;j {s}.road_journeys%ROWTYPE;stamp timestamp:=timezone('UTC',clock_timestamp());
      BEGIN
       IF length(lease) NOT BETWEEN 1 AND 36 THEN RETURN NULL; END IF;
       PERFORM pg_advisory_xact_lock(hashtextextended('{schema}:road-claim',0));
       SELECT w.slot INTO selected_slot FROM {s}.road_worker_slots w WHERE w.until IS NULL OR w.until<=stamp ORDER BY w.slot LIMIT 1 FOR UPDATE;
       IF selected_slot IS NULL THEN RETURN NULL; END IF;
       UPDATE {s}.road_journeys SET state='failed',reason='queue_deadline',distance=NULL,revision=revision+1 WHERE state IN ('pending','leased') AND (expires_at<=stamp OR created_at<=stamp-interval '2 minutes' OR (attempts>=3 AND lease_until<=stamp));
       SELECT q.* INTO j FROM {s}.road_journeys q JOIN {s}.road_tenants t ON t.fleet_id=q.fleet_id
        WHERE q.state IN ('pending','leased') AND q.expires_at>stamp AND q.created_at>stamp-interval '2 minutes' AND q.attempts<3
        AND (q.lease_until IS NULL OR q.lease_until<=stamp) AND {s}.road_current(to_jsonb(q))
        ORDER BY t.served_at,q.created_at,q.id LIMIT 1 FOR UPDATE OF q SKIP LOCKED;
       IF NOT FOUND THEN RETURN NULL; END IF;
       UPDATE {s}.road_journeys SET state='leased',lease_token=lease,lease_until=stamp+interval '30 seconds',attempts=attempts+1 WHERE id=j.id RETURNING * INTO j;
       UPDATE {s}.road_worker_slots SET token=$1,until=j.lease_until,journey_id=j.id WHERE road_worker_slots.slot=selected_slot;
       UPDATE {s}.road_tenants SET served_at=stamp WHERE fleet_id=j.fleet_id;
       RETURN jsonb_build_object('id',j.id,'binding',j.binding,'binding_hash',j.binding_hash,'attempts',j.attempts);
      END
    """,
        language="plpgsql",
        volatile=True,
    )
    fn(
        "road_complete",
        "job text,lease text,p_routes jsonb,p_reason text",
        "text,text,jsonb,text",
        "boolean",
        f"""
      DECLARE j {s}.road_journeys%ROWTYPE;stamp timestamp:=timezone('UTC',clock_timestamp());i integer;r jsonb;origin jsonb;destination jsonb;
      BEGIN
       SELECT * INTO j FROM {s}.road_journeys WHERE id=job FOR UPDATE;
       IF NOT FOUND OR j.state<>'leased' OR j.lease_token IS DISTINCT FROM lease OR j.lease_until IS NULL OR j.lease_until<=stamp OR NOT {s}.road_current(to_jsonb(j)) THEN
        UPDATE {s}.road_worker_slots SET token=NULL,until=NULL,journey_id=NULL WHERE journey_id=job AND token=lease;
        RETURN false;
       END IF;
       -- Stabilize real actor, vehicle and active generation until the CAS commits.
       PERFORM 1 FROM {s}.users WHERE id=j.actor_id FOR SHARE;
       PERFORM 1 FROM {s}.vehicles WHERE id=j.vehicle_id FOR SHARE;
       PERFORM 1 FROM {s}.road_active WHERE actor_id=j.actor_id AND vehicle_id=j.vehicle_id AND context=j.binding->>'context' FOR SHARE;
       PERFORM 1 FROM {s}.road_epochs e WHERE (e.kind,e.subject) IN (('users',j.actor_id),('vehicles',j.vehicle_id),('drivers',j.driver_id),('trips',coalesce(j.binding->>'trip_id',''))) ORDER BY e.kind,e.subject FOR SHARE;
       IF NOT {s}.road_current(to_jsonb(j)) THEN RETURN false; END IF;
       IF octet_length(p_routes::text)>16777216 OR jsonb_typeof(p_routes)<>'array' OR jsonb_array_length(p_routes)>2 OR (p_reason IS NOT NULL AND p_reason !~ '^[a-z_]{{1,80}}$') THEN RETURN false; END IF;
       IF p_reason IS NULL THEN
        IF jsonb_array_length(p_routes)<>jsonb_array_length(j.binding::jsonb->'waypoints') THEN RETURN false; END IF;
        FOR i IN 0..jsonb_array_length(p_routes)-1 LOOP
         r:=p_routes->i;origin:=CASE WHEN i=0 THEN j.binding::jsonb->'origin' ELSE j.binding::jsonb->'waypoints'->(i-1) END;destination:=j.binding::jsonb->'waypoints'->i;
         IF r->'dataset' IS DISTINCT FROM j.binding::jsonb->'dataset' OR r->>'profile' IS DISTINCT FROM j.binding->'scope'->>'profile'
          OR r->>'profile_sha256' IS DISTINCT FROM j.binding->>'profile_sha256'
          OR (r->'origin'->>'lon')::numeric IS DISTINCT FROM (origin->>'lng')::numeric OR (r->'origin'->>'lat')::numeric IS DISTINCT FROM (origin->>'lat')::numeric
          OR (r->'destination'->>'lon')::numeric IS DISTINCT FROM (destination->>'lng')::numeric OR (r->'destination'->>'lat')::numeric IS DISTINCT FROM (destination->>'lat')::numeric
          OR jsonb_array_length(r->'pieces') NOT BETWEEN 1 AND 20000 OR jsonb_array_length(r->'step_lengths') NOT BETWEEN 1 AND 4096
          OR (r->>'length_m')::numeric<=0 OR (r->>'calculated_at')::timestamptz>clock_timestamp() THEN RETURN false; END IF;
        END LOOP;
       END IF;
       UPDATE {s}.road_journeys SET state=CASE WHEN p_reason IS NULL THEN 'ready' ELSE 'failed' END,reason=coalesce($4,'fix_continuity_pending'),
        routes=CASE WHEN p_reason IS NULL THEN $3 ELSE '[]'::jsonb END,leg_lengths=CASE WHEN p_reason IS NULL THEN (SELECT jsonb_agg(piece.value->'length_m') FROM jsonb_array_elements(p_routes) AS piece(value)) ELSE '[]'::jsonb END,prepared_at=stamp,distance=NULL,match_state='{{}}'::jsonb,revision=revision+1 WHERE id=j.id AND lease_token=lease;
       UPDATE {s}.road_worker_slots SET token=NULL,until=NULL,journey_id=NULL WHERE road_worker_slots.token=$2 AND journey_id=j.id;
       RETURN true;
      END
    """,
        language="plpgsql",
        volatile=True,
    )
    fn(
        "road_guard",
        "",
        "",
        "trigger",
        f"""
      DECLARE before jsonb:=CASE WHEN TG_OP='UPDATE' THEN to_jsonb(OLD) ELSE '{{}}'::jsonb END;after jsonb:=to_jsonb(NEW);key text;
      BEGIN
       IF pg_has_role(session_user,current_user,'USAGE') THEN RETURN NEW; END IF;
       IF has_function_privilege(session_user,'{s}.road_claim(text)','EXECUTE') THEN RETURN NEW; END IF;
       IF TG_TABLE_NAME='road_journeys' THEN
        IF TG_OP='INSERT' THEN
         IF NEW.state<>'pending' OR (NEW.routes::jsonb<>'[]'::jsonb OR NEW.leg_lengths::jsonb<>'[]'::jsonb) OR coalesce(NEW.distance::jsonb,'null'::jsonb)<>'null'::jsonb OR NEW.match_state::jsonb<>'{{}}'::jsonb OR NEW.attempts<>0 OR NEW.lease_token IS NOT NULL OR NEW.lease_until IS NOT NULL OR NEW.prepared_at IS NOT NULL OR NEW.leg<>0 OR NEW.revision<>0 THEN RAISE EXCEPTION 'road_worker_owned_fields'; END IF;
        ELSE
         FOREACH key IN ARRAY ARRAY['id','actor_id','vehicle_id','driver_id','fleet_id','binding','binding_hash','created_at','expires_at','routes','leg_lengths','attempts','lease_token','lease_until','prepared_at'] LOOP
          IF before->key IS DISTINCT FROM after->key THEN RAISE EXCEPTION 'road_immutable_binding'; END IF;
         END LOOP;
         IF NEW.state IS DISTINCT FROM OLD.state AND NEW.state<>'superseded' THEN RAISE EXCEPTION 'road_worker_owned_state'; END IF;
         IF NEW.revision<>OLD.revision+1 THEN RAISE EXCEPTION 'road_revision_required'; END IF;
         IF NEW.state='superseded' AND coalesce(NEW.distance::jsonb,'null'::jsonb)<>'null'::jsonb THEN RAISE EXCEPTION 'road_withdrawal_required'; END IF;
         IF NEW.state<>'superseded' AND (before->'distance' IS DISTINCT FROM after->'distance' OR before->'match_state' IS DISTINCT FROM after->'match_state') AND current_setting('serving.intent',true)<>'POST:/api/v1/routes/position' THEN RAISE EXCEPTION 'road_match_purpose_required'; END IF;
         IF NEW.leg IS DISTINCT FROM OLD.leg AND (NEW.leg<>OLD.leg+1 OR current_setting('serving.intent',true)<>'POST:/api/v1/routes/position') THEN RAISE EXCEPTION 'road_leg_transition_required'; END IF;
        END IF;
       ELSIF TG_TABLE_NAME='road_positions' THEN
        IF TG_OP='UPDATE' THEN
         IF NEW.vehicle_id<>OLD.vehicle_id OR NEW.watermark_sequence<OLD.watermark_sequence OR NEW.revision<>OLD.revision+1
          OR (OLD.watermark_captured_at IS NOT NULL AND (NEW.watermark_captured_at IS NULL OR NEW.watermark_captured_at<OLD.watermark_captured_at)) THEN RAISE EXCEPTION 'road_monotonic_fix_required'; END IF;
         IF NEW.usable THEN
          IF NEW.watermark_sequence<=OLD.watermark_sequence OR (OLD.watermark_captured_at IS NOT NULL AND NEW.captured_at<=OLD.watermark_captured_at) THEN RAISE EXCEPTION 'road_monotonic_fix_required'; END IF;
         ELSIF (after-ARRAY['driver_id','fleet_id','usable','revision','watermark_sequence','watermark_captured_at']) IS DISTINCT FROM (before-ARRAY['driver_id','fleet_id','usable','revision','watermark_sequence','watermark_captured_at']) THEN RAISE EXCEPTION 'road_negative_fix_only'; END IF;
        END IF;
        IF NEW.usable AND (NEW.identity IS NULL OR NEW.sequence IS NULL OR NEW.captured_at IS NULL OR NEW.lat IS NULL OR NEW.lng IS NULL OR NEW.accuracy_m IS NULL
         OR NEW.accuracy_m<=0 OR NEW.accuracy_m>20 OR NEW.sequence<>NEW.watermark_sequence OR NEW.watermark_captured_at IS DISTINCT FROM NEW.captured_at) THEN RAISE EXCEPTION 'road_usable_fix_required'; END IF;
       ELSIF TG_TABLE_NAME='road_active' THEN
        IF NOT EXISTS(SELECT FROM {s}.road_journeys j WHERE j.id=NEW.generation AND j.actor_id=NEW.actor_id AND j.vehicle_id=NEW.vehicle_id AND j.driver_id=NEW.driver_id AND j.fleet_id=NEW.fleet_id AND j.binding->>'context'=NEW.context) THEN RAISE EXCEPTION 'road_generation_scope_required'; END IF;
       ELSIF TG_TABLE_NAME='road_tenants' THEN
        IF TG_OP<>'INSERT' OR NEW.served_at<>'1970-01-01'::timestamp THEN RAISE EXCEPTION 'road_worker_owned_fairness'; END IF;
       END IF;
       RETURN NEW;
      END
    """,
        language="plpgsql",
        volatile=True,
    )
    for table in TABLES:
        c.execute(
            text(f"ALTER TABLE {s}.{identifier(table)} ENABLE ROW LEVEL SECURITY")
        )
        c.execute(
            text(
                f"CREATE TRIGGER road_owned_fields BEFORE INSERT OR UPDATE ON {s}.{identifier(table)} FOR EACH ROW EXECUTE FUNCTION {s}.road_guard()"
            )
        )


def install_api(c, login, schema):
    s, r = identifier(schema), identifier(login)
    # Install on existing migration heads too; no historical migration replay.
    c.execute(text(f"""CREATE OR REPLACE FUNCTION {s}.road_current_snapshot(p_generation text)
      RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $snapshot$
      SELECT jsonb_build_object(
       'scope',jsonb_build_object('actor_role',u.role,'actor_fleet',u.fleet_id,'actor_driver',u.driver_id,
         'fleet_id',v.fleet_id,'driver_fleet',d.fleet_id,'safety_revision',v.safety_revision,'profile',v.routing_profile,
         'epochs',{s}.road_epoch_snapshot(u.id,v.id,d.id,coalesce(j.binding->>'trip_id',''))),
       'fault',v.safety_hold_reason,
       'position',CASE WHEN p.vehicle_id IS NOT NULL THEN jsonb_build_object('driver_id',p.driver_id,'usable',p.usable) END,
       'active_generation',a.generation,
       'trip_valid',j.binding->>'trip_id' IS NULL OR EXISTS(SELECT FROM {s}.trips t
         WHERE t.id=j.binding->>'trip_id' AND t.vehicle_id=j.vehicle_id AND t.driver_id=j.driver_id AND t.ended_at IS NULL
          AND t.dest_lat=(j.binding->'trip_destination'->>0)::double precision AND t.dest_lng=(j.binding->'trip_destination'->>1)::double precision),
       'binding_current',{s}.road_current(jsonb_build_object('id',j.id,'actor_id',j.actor_id,'vehicle_id',j.vehicle_id,
         'driver_id',j.driver_id,'fleet_id',j.fleet_id,'state',j.state,'expires_at',j.expires_at,'binding',j.binding)))
      FROM {s}.road_journeys j JOIN {s}.users u ON u.id=j.actor_id
      JOIN {s}.vehicles v ON v.id=j.vehicle_id JOIN {s}.drivers d ON d.id=j.driver_id
      LEFT JOIN {s}.road_positions p ON p.vehicle_id=v.id
      LEFT JOIN {s}.road_active a ON a.actor_id=u.id AND a.vehicle_id=v.id AND a.context=j.binding->>'context'
      WHERE j.id=p_generation AND j.actor_id=current_setting('serving.actor',true)
       AND {s}.road_subject(j.actor_id,j.vehicle_id,j.driver_id,j.fleet_id)
      $snapshot$"""))
    c.execute(text(f"REVOKE ALL ON FUNCTION {s}.road_current_snapshot(text) FROM PUBLIC"))
    for other in c.exec_driver_sql(f"SELECT DISTINCT r.rolname FROM pg_proc p,LATERAL aclexplode(p.proacl) a JOIN pg_roles r ON r.oid=a.grantee WHERE p.oid='{s}.road_current_snapshot(text)'::regprocedure AND a.grantee<>p.proowner AND r.rolname<>'{login}'").scalars():
        c.execute(text(f"REVOKE ALL ON FUNCTION {s}.road_current_snapshot(text) FROM {identifier(other)}"))
    c.execute(
        text(
            f"GRANT EXECUTE ON FUNCTION {s}.road_capture_subject(text,text,text) TO {r}"
        )
    )
    c.execute(
        text(
            f"GRANT EXECUTE ON FUNCTION {s}.road_capture_epochs(text,text,text,text) TO {r}"
        )
    )
    c.execute(text(f"GRANT EXECUTE ON FUNCTION {s}.road_admission(text,text) TO {r}"))
    c.execute(
        text(f"GRANT EXECUTE ON FUNCTION {s}.road_epochs(text,text,text,text) TO {r}")
    )
    c.execute(
        text(f"GRANT EXECUTE ON FUNCTION {s}.road_subject(text,text,text,text) TO {r}")
    )
    c.execute(
        text(f"GRANT EXECUTE ON FUNCTION {s}.road_match_candidates(text,text) TO {r}")
    )
    c.execute(text(f"GRANT EXECUTE ON FUNCTION {s}.road_current_snapshot(text) TO {r}"))
    c.execute(
        text(
            f"GRANT EXECUTE ON FUNCTION {s}.road_match_apply(text,integer,text,bigint,jsonb,jsonb,integer,text) TO {r}"
        )
    )
    # No worker functions or slot/other-actor journey rows are granted to API.
    for tab in API_TABLES:
        actor = f"{s}.serving_actor()"
        pred = f"({actor}->>'role') IN ('driver','fleet_operator','trickee_admin') AND ({actor}->>'id') IS NOT NULL"
        if tab in {"road_journeys", "road_active"}:
            pred += f" AND actor_id=({actor}->>'id')"
        elif tab == "road_tenants":
            pred += f" AND (({actor}->>'role')='trickee_admin' OR fleet_id=({actor}->>'fleet_id'))"
        elif tab in {"road_positions", "road_fix_claims"}:
            pred += (
                f" AND {s}.road_capture_subject(({actor}->>'id'),vehicle_id,fleet_id)"
            )
        else:
            pred += f" AND (({actor}->>'role')='trickee_admin' OR (({actor}->>'role')='fleet_operator' AND fleet_id=({actor}->>'fleet_id')) OR (({actor}->>'role')='driver' AND driver_id=({actor}->>'driver_id')))"
        if tab == "road_active":
            # Only this actor's pointer metadata is recoverable after a remap;
            # old journey/geometry rows retain their original strict scope.
            pred += (
                f" AND {s}.road_capture_subject(({actor}->>'id'),vehicle_id,fleet_id)"
            )
        if tab not in {
            "road_tenants",
            "road_positions",
            "road_fix_claims",
            "road_active",
        }:
            pred += (
                f" AND {s}.road_subject(({actor}->>'id'),vehicle_id,driver_id,fleet_id)"
            )
        for op in ("SELECT", "INSERT", "UPDATE"):
            if tab in {"road_fix_claims", "road_tenants"} and op == "UPDATE":
                continue
            policy = identifier("serving_road_" + op.lower() + "_" + login[:22])
            c.execute(text(f"DROP POLICY IF EXISTS {policy} ON {s}.{tab}"))
            intent = "current_setting('serving.intent',true)"
            purpose = (
                "'POST:/api/v1/routes/position'"
                if tab in {"road_positions", "road_fix_claims"}
                else "'POST:/api/v1/routes/journeys'"
            )
            write = f"({pred}) AND coalesce({actor}->>'access_mode','full')<>'read_only' AND {intent}={purpose}"
            if (
                tab in {"road_positions", "road_fix_claims", "road_active"}
                and op != "SELECT"
            ):
                write += f" AND {s}.road_subject(({actor}->>'id'),vehicle_id,driver_id,fleet_id)"
            if tab == "road_journeys" and op == "UPDATE":
                write = f"({pred}) AND coalesce({actor}->>'access_mode','full')<>'read_only' AND ({intent}='POST:/api/v1/routes/journeys' OR {intent}='DELETE:/api/v1/routes/journeys/'||id)"
            clause = (
                f"WITH CHECK ({write})"
                if op == "INSERT"
                else f"USING ({pred})"
                + (f" WITH CHECK ({write})" if op == "UPDATE" else "")
            )
            c.execute(
                text(f"CREATE POLICY {policy} ON {s}.{tab} FOR {op} TO {r} {clause}")
            )
            columns = set(COLUMN_SPEC[tab])
            if tab == "road_journeys" and op == "SELECT":
                columns.remove("routes")
            if op == "UPDATE":
                if tab == "road_journeys":
                    columns = {"state", "reason", "distance", "revision"}
                elif tab == "road_active":
                    columns = {"generation", "driver_id", "fleet_id"}
                elif tab == "road_positions":
                    columns.remove("vehicle_id")
            fields = ",".join(identifier(name) for name in sorted(columns))
            c.execute(text(f"GRANT {op} ({fields}) ON {s}.{tab} TO {r}"))
