"""Explicit ordinary-serving policies. All privileged relation names are qualified."""
from sqlalchemy import text
from scripts.provision_planner import identifier
from scripts.provision_serving import SUBJECTS, ROAD_HEADS

MUTABLE = {"users", "access_requests", "refresh_sessions", "device_push_tokens", "fleets", "vehicles", "drivers", "alerts", "trips", "wait_events", "mobile_trip_sessions", "mobile_charging_sessions", "mobile_wait_events", "mobile_issue_events", "finance_partners", "finance_partner_memberships", "finance_assets", "finance_assessments", "finance_insurance_plans", "finance_earnings_outbox", "finance_rate_cards", "finance_charging_tariffs", "predictions", "order_assignment_decisions", "charging_decision_records", "notification_personalization_logs", "notification_dispatch_windows"}


def install(c, login, schema_name, tables, allowed):
    MUTABLE.add("finance_report_subscriptions")
    s, role = identifier(schema_name), identifier(login)
    head=c.scalar(text(f"SELECT version_num FROM {s}.alembic_version"))
    ready = f"NOT EXISTS(SELECT FROM {s}.security_events e JOIN {s}.vehicles v ON v.id=e.metadata->>'vehicle_id' WHERE e.event_type='bridge_vehicle_fault_v1' AND NOT EXISTS(SELECT FROM {s}.vehicle_safety_fault_events f WHERE f.vehicle_id=v.id AND f.observation_key=e.metadata->>'observation_key'))" if "vehicle_safety_fault_events" in tables else "true"
    run = lambda sql: c.execute(text(sql))
    def function(name, args, signature, returns, body, *, language="sql", volatile=False):
        full = f"{s}.{name}"
        run(f"CREATE OR REPLACE FUNCTION {full}({args}) RETURNS {returns} LANGUAGE {language} SECURITY DEFINER {'VOLATILE' if volatile else 'STABLE'} SET search_path=pg_catalog,pg_temp AS $serving$ {body} $serving$")
        run(f"REVOKE ALL ON FUNCTION {full}({signature}) FROM PUBLIC")
        # Unexpected default EXECUTE is not silently preserved on our routines.
        for other in c.exec_driver_sql(f"SELECT DISTINCT r.rolname FROM pg_proc p,LATERAL aclexplode(p.proacl) a JOIN pg_roles r ON r.oid=a.grantee WHERE p.oid='{full}({signature})'::regprocedure AND a.grantee<>p.proowner AND r.rolname<>'{login}'").scalars():
            run(f"REVOKE ALL ON FUNCTION {full}({signature}) FROM {identifier(other)}")
        run(f"GRANT EXECUTE ON FUNCTION {full}({signature}) TO {role}")
    function("serving_actor", "", "", "jsonb", f"SELECT to_jsonb(u) FROM {s}.users u WHERE u.id=nullif(current_setting('serving.actor',true),'') AND u.is_active AND u.deleted_at IS NULL AND coalesce(current_setting('serving.intent',true),'')<>''")
    from scripts.road_acl import schema_predicate, COLUMN_SPEC
    road_shape = schema_predicate(schema_name) if head in ROAD_HEADS else "true"
    function("serving_runtime_state", "", "", "jsonb", f"""SELECT jsonb_build_object('database',current_database(),'schema','{schema_name}','login',session_user,
      'head',(SELECT version_num FROM {s}.alembic_version),'acl_head','{head}','bridge_faults_ready',({ready}),'restricted',({road_shape}) AND EXISTS(SELECT FROM pg_roles r WHERE r.rolname=session_user
       AND NOT (r.rolsuper OR r.rolbypassrls OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication)
       AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=r.oid)
       AND NOT has_schema_privilege(r.oid,'{schema_name}','CREATE') AND NOT has_database_privilege(r.oid,current_database(),'CREATE')
       AND NOT EXISTS(SELECT FROM pg_class x WHERE x.relnamespace='{s}'::regnamespace AND x.relowner=r.oid)))""")
    actor = f"{s}.serving_actor()"
    function("serving_asset", "p text,a text", "text,text", "boolean", f"""
      SELECT EXISTS(SELECT FROM {s}.finance_assets x JOIN {s}.finance_partners p ON p.id=x.partner_id
       WHERE x.id=a AND x.partner_id=$1 AND x.data_tag='finance' AND p.is_active
       AND (coalesce(current_setting('serving.partner',true),'')='' OR x.partner_id=current_setting('serving.partner',true))
       AND (coalesce(current_setting('serving.asset',true),'')='' OR x.id=current_setting('serving.asset',true)) AND (
        ({actor}->>'role')='trickee_admin' OR
        (({actor}->>'role')='finance_partner' AND EXISTS(SELECT FROM {s}.finance_partner_memberships m WHERE m.partner_id=p.id AND m.user_id=({actor}->>'id') AND m.is_active)) OR
        (({actor}->>'role')='driver' AND ((x.enrollment_active AND x.operational_driver_id=({actor}->>'driver_id')) OR
         EXISTS(SELECT FROM {s}.finance_charging_costs z WHERE z.asset_id=x.id AND z.partner_id=x.partner_id AND z.user_id=({actor}->>'id')) OR
         EXISTS(SELECT FROM {s}.finance_earnings_outbox j JOIN {s}.mobile_trip_sessions t ON t.id=j.origin_id WHERE j.asset_id=x.id AND j.partner_id=x.partner_id AND j.origin='mobile_session' AND t.user_id=({actor}->>'id'))))))
      """ if "finance_assets" in tables else "SELECT false")
    # Definer resolution prevents recursive RLS dependencies (users → assets →
    # membership → users). It returns booleans only, never raw source rows.
    finance_asset = f"{s}.serving_asset(r->>'partner_id',CASE WHEN tab='finance_assets' THEN r->>'id' ELSE r->>'asset_id' END)"
    finance = f"""
      IF tab='finance_report_subscriptions' THEN RETURN role_name='finance_partner' AND r->>'user_id'=u->>'id' AND EXISTS(SELECT FROM {s}.finance_partner_memberships m JOIN {s}.finance_partners p ON p.id=m.partner_id WHERE m.partner_id=r->>'partner_id' AND m.user_id=u->>'id' AND m.is_active AND p.is_active) AND (NOT writing OR op='PUT:/api/v1/finance/reports/subscription'); END IF;
      IF tab='finance_partner_memberships' THEN RETURN NOT writing AND role_name='finance_partner' AND r->>'user_id'=u->>'id'; END IF;
      IF tab='finance_partners' THEN RETURN NOT writing AND ((role_name='finance_partner' AND EXISTS(SELECT FROM {s}.finance_partner_memberships m WHERE m.partner_id=r->>'id' AND m.user_id=u->>'id' AND m.is_active)) OR EXISTS(SELECT FROM {s}.finance_assets a WHERE a.partner_id=r->>'id' AND {s}.serving_asset(a.partner_id,a.id))); END IF;
      IF tab IN ('finance_rate_cards','finance_charging_tariffs') AND r->>'asset_id' IS NULL THEN RETURN NOT writing AND ((role_name='finance_partner' AND EXISTS(SELECT FROM {s}.finance_partner_memberships m WHERE m.partner_id=r->>'partner_id' AND m.user_id=u->>'id' AND m.is_active)) OR EXISTS(SELECT FROM {s}.finance_assets a WHERE a.partner_id=r->>'partner_id' AND {s}.serving_asset(a.partner_id,a.id))); END IF;
      IF tab='finance_ingest_batches' THEN RETURN NOT writing AND role_name='finance_partner' AND coalesce(r->>'source','')<>'finance-report-payload' AND EXISTS(SELECT FROM {s}.finance_partner_memberships m WHERE m.partner_id=r->>'partner_id' AND m.user_id=u->>'id' AND m.is_active); END IF;
      IF NOT {finance_asset} THEN RETURN false; END IF;
      IF role_name='driver' THEN
        IF writing AND NOT EXISTS(SELECT FROM {s}.finance_assets own WHERE own.id=r->>'asset_id' AND own.partner_id=r->>'partner_id' AND own.enrollment_active AND own.operational_driver_id=u->>'driver_id') THEN RETURN false; END IF;
        IF tab='finance_assets' THEN RETURN NOT writing; END IF;
        IF tab='finance_daily_metrics' THEN RETURN NOT writing AND EXISTS(SELECT FROM {s}.finance_assets own WHERE own.id=r->>'asset_id' AND own.partner_id=r->>'partner_id' AND own.enrollment_active AND own.operational_driver_id=u->>'driver_id' AND own.mapping->'oem_history'->>'simulated_driver_id'=u->>'driver_id'); END IF;
        IF tab='finance_charging_costs' THEN RETURN r->>'user_id'=u->>'id' AND EXISTS(SELECT FROM {s}.mobile_charging_sessions t WHERE t.id=r->>'session_id' AND t.user_id=u->>'id' AND t.driver_id=r->>'driver_id'); END IF;
        IF r ? 'user_id' THEN RETURN r->>'user_id'=u->>'id'; END IF;
        IF r ? 'owner_key' THEN RETURN (NOT writing AND r->>'owner_key' IN (u->>'driver_id','asset')) OR (writing AND r->>'owner_key'=u->>'driver_id' AND r->>'created_by'=u->>'id'); END IF;
        IF tab='finance_trip_statements' THEN RETURN r->>'driver_id'=u->>'driver_id' AND (NOT writing OR r->>'created_by'=u->>'id') AND EXISTS(SELECT FROM {s}.finance_earnings_outbox j JOIN {s}.mobile_trip_sessions t ON t.id=j.origin_id WHERE j.id=r->>'job_id' AND j.origin='mobile_session' AND t.user_id=u->>'id'); END IF;
        IF tab='finance_earnings_outbox' THEN RETURN r->>'origin'='mobile_session' AND EXISTS(SELECT FROM {s}.mobile_trip_sessions t WHERE t.id=r->>'origin_id' AND t.user_id=u->>'id'); END IF;
        IF tab='finance_ride_earnings' THEN RETURN NOT writing AND EXISTS(SELECT FROM {s}.finance_earnings_outbox j JOIN {s}.mobile_trip_sessions t ON t.id=j.origin_id WHERE j.resolved_earnings_id=r->>'id' AND j.origin='mobile_session' AND t.user_id=u->>'id'); END IF;
        RETURN NOT writing AND tab IN ('finance_rate_cards','finance_charging_tariffs');
      END IF;
      RETURN role_name='finance_partner' AND (NOT writing OR (tab='finance_assessments' AND op LIKE 'GET:/api/v1/finance/%'));
      """ if "finance_assets" in tables else "RETURN false;"
    function("serving_row", "tab text,r jsonb,writing boolean", "text,jsonb,boolean", "boolean", f"""
      DECLARE u jsonb; role_name text; op text; lookup text; value text;
      BEGIN
       u:={actor}; role_name:=u->>'role'; op:=coalesce(current_setting('serving.intent',true),'');
       lookup:=coalesce(current_setting('serving.lookup',true),''); value:=coalesce(current_setting('serving.value',true),'');
       IF tab='users' AND lookup IN ('id','email','google_sub','firebase_uid','supabase_user_id') THEN
         RETURN CASE WHEN lookup='email' THEN lower(r->>'email')=lower(value) OR (coalesce(current_setting('serving.subject',true),'')<>'' AND r->>(CASE current_setting('serving.provider',true) WHEN 'google' THEN 'google_sub' WHEN 'firebase' THEN 'firebase_uid' ELSE 'supabase_user_id' END)=current_setting('serving.subject',true)) ELSE r->>lookup=value END;
       END IF;
       IF tab='users' AND lookup='refresh' THEN RETURN EXISTS(SELECT FROM {s}.refresh_sessions x WHERE x.token_hash=value AND x.user_id=r->>'id'); END IF;
       IF tab='access_requests' AND lookup IN ('email','google_sub','firebase_uid','supabase_user_id','access_request') THEN RETURN lower(r->>'email')=lower(value) AND (NOT writing OR coalesce(r->>'status','pending')='pending'); END IF;
       IF tab='refresh_sessions' AND lookup='refresh' THEN RETURN r->>'token_hash'=value OR (writing AND EXISTS(SELECT FROM {s}.refresh_sessions x WHERE x.token_hash=value AND x.user_id=r->>'user_id' AND x.revoked_at IS NULL AND x.rotated_at IS NULL AND x.expires_at>timezone('UTC',statement_timestamp()))); END IF;
       IF tab='refresh_sessions' AND lookup='email' AND current_setting('serving.provider',true)='google' THEN RETURN EXISTS(SELECT FROM {s}.users x WHERE x.id=r->>'user_id' AND lower(x.email)=lower(value) AND x.google_sub=current_setting('serving.subject',true) AND x.is_active AND x.deleted_at IS NULL); END IF;
       IF tab='security_events' AND lookup<>'' THEN RETURN writing; END IF;
       IF u IS NULL THEN RETURN false; END IF;
       IF writing AND tab<>'security_events' AND u->>'access_mode'='read_only' THEN RETURN false; END IF;
       IF tab LIKE 'finance_%' AND coalesce(current_setting('serving.partner',true),'')<>'' AND coalesce(CASE WHEN tab='finance_partners' THEN r->>'id' ELSE r->>'partner_id' END,'')<>current_setting('serving.partner',true) THEN RETURN false; END IF;
       IF tab LIKE 'finance_%' AND coalesce(current_setting('serving.asset',true),'')<>'' AND (tab='finance_assets' OR r ? 'asset_id') AND NOT (tab='finance_rate_cards' AND r->>'asset_id' IS NULL) AND coalesce(CASE WHEN tab='finance_assets' THEN r->>'id' ELSE r->>'asset_id' END,'')<>current_setting('serving.asset',true) THEN RETURN false; END IF;
       IF role_name='trickee_admin' THEN RETURN NOT writing OR op LIKE '%:/api/v1/admin/%' OR tab NOT IN ('users','finance_partners','finance_partner_memberships','finance_assets','finance_rate_cards','finance_charging_tariffs','finance_insurance_plans','finance_insurance_decisions'); END IF;
       IF tab='users' THEN RETURN r->>'id'=u->>'id' AND NOT writing; END IF;
       IF tab LIKE 'finance_%' THEN {finance} END IF;
       IF tab IN ('refresh_sessions','device_push_tokens','security_events','assistant_messages','ai_interaction_logs','tool_call_logs') THEN RETURN r->>'user_id'=u->>'id'; END IF;
       IF tab='fleets' THEN RETURN NOT writing AND r->>'id'=u->>'fleet_id'; END IF;
       IF tab='drivers' THEN RETURN (role_name='driver' AND NOT writing AND r->>'id'=u->>'driver_id') OR (role_name='fleet_operator' AND r->>'fleet_id'=u->>'fleet_id'); END IF;
       IF tab='vehicles' THEN RETURN (role_name='fleet_operator' AND r->>'fleet_id'=u->>'fleet_id') OR (NOT writing AND EXISTS(SELECT FROM {s}.telemetry t WHERE t.vehicle_id=r->>'id' AND t.driver_id=u->>'driver_id' AND NOT EXISTS(SELECT FROM {s}.telemetry n WHERE n.vehicle_id=t.vehicle_id AND n.recorded_at>t.recorded_at))); END IF;
       IF r ? 'user_id' AND r->>'user_id' IS NOT NULL THEN RETURN r->>'user_id'=u->>'id' AND (NOT (r ? 'driver_id') OR r->>'driver_id'=u->>'driver_id'); END IF;
       IF role_name='driver' THEN RETURN r->>'driver_id'=u->>'driver_id' AND (NOT writing OR tab IN ('nudge_events','charging_decision_records','notification_dispatch_windows','driver_behavior_snapshots','driver_profile_snapshots','driver_coaching_events')); END IF;
       IF role_name='fleet_operator' THEN RETURN (r->>'fleet_id'=u->>'fleet_id') OR EXISTS(SELECT FROM {s}.vehicles v WHERE v.id=r->>'vehicle_id' AND v.fleet_id=u->>'fleet_id') OR (NOT (r ? 'vehicle_id') AND EXISTS(SELECT FROM {s}.drivers d WHERE d.id=r->>'driver_id' AND d.fleet_id=u->>'fleet_id')); END IF;
       RETURN false;
      END
    """, language="plpgsql")
    function("serving_guard", "", "", "trigger", f"""
      DECLARE u jsonb; oldrow jsonb; newrow jsonb; key text; changed boolean; fixed boolean;
      BEGIN
       IF EXISTS(SELECT FROM pg_class x WHERE x.oid=TG_RELID AND pg_has_role(session_user,x.relowner,'USAGE')) THEN RETURN NEW; END IF;
       u:={actor}; newrow:=to_jsonb(NEW); oldrow:=CASE WHEN TG_OP='UPDATE' THEN to_jsonb(OLD) ELSE '{{}}'::jsonb END;
       IF TG_TABLE_NAME='vehicles' AND ((TG_OP='INSERT' AND newrow->>'routing_profile' IS NOT NULL)
         OR (TG_OP='UPDATE' AND oldrow->'routing_profile' IS DISTINCT FROM newrow->'routing_profile')) THEN RAISE EXCEPTION 'Release-owned vehicle class'; END IF;
       IF TG_TABLE_NAME='vehicles' AND TG_OP='UPDATE' AND (
          oldrow->'safety_hold_reason' IS DISTINCT FROM newrow->'safety_hold_reason' OR oldrow->'safety_hold_at' IS DISTINCT FROM newrow->'safety_hold_at' OR
          oldrow->'safety_reviewed_at' IS DISTINCT FROM newrow->'safety_reviewed_at' OR oldrow->'safety_revision' IS DISTINCT FROM newrow->'safety_revision') THEN
        IF NOT coalesce((current_setting('serving.intent',true) IN ('POST:/api/v1/telemetry/evify','POST:/api/v1/telemetry/evify/bulk')
          AND newrow->>'safety_hold_reason' IN ('reported_battery_fault','hot_battery') AND (newrow->>'safety_revision')::integer=(oldrow->>'safety_revision')::integer+1
          AND oldrow->'safety_reviewed_at' IS NOT DISTINCT FROM newrow->'safety_reviewed_at'
          AND (oldrow->>'safety_hold_at' IS NULL OR (newrow->>'safety_hold_at')::timestamp >= (oldrow->>'safety_hold_at')::timestamp)) OR
          (u->>'role'='trickee_admin' AND coalesce(u->>'access_mode','full')<>'read_only' AND current_setting('serving.intent',true)='POST:/api/v1/predictions/'||(newrow->>'id')||'/safety-hold/clear'),false)
        THEN RAISE EXCEPTION 'Named safety transition required'; END IF;
       END IF;
       IF TG_TABLE_NAME='access_requests' AND NOT coalesce((u->>'role'='trickee_admin' AND coalesce(u->>'access_mode','full')<>'read_only' AND current_setting('serving.intent',true) LIKE '%:/api/v1/admin/%'),false) THEN
        IF NEW.status<>'pending' OR NEW.reviewed_by_user_id IS NOT NULL OR NEW.reviewed_at IS NOT NULL OR NEW.review_note IS NOT NULL THEN RAISE EXCEPTION 'Private access approval required'; END IF;
        IF ((TG_OP='INSERT' AND newrow->>'supabase_user_id' IS NOT NULL) OR (TG_OP='UPDATE' AND oldrow->'supabase_user_id' IS DISTINCT FROM newrow->'supabase_user_id')) AND NOT coalesce((current_setting('serving.provider',true)='supabase' AND lower(NEW.email)=lower(current_setting('serving.value',true)) AND NEW.supabase_user_id=current_setting('serving.subject',true)),false) THEN RAISE EXCEPTION 'Verified provider binding required'; END IF;
       END IF;
       IF TG_TABLE_NAME='users' THEN
        IF TG_OP='UPDATE' AND OLD.id IS DISTINCT FROM NEW.id THEN RAISE EXCEPTION 'Immutable actor identity'; END IF;
        fixed:=current_setting('serving.provider',true)='google' AND NEW.auth_provider='google' AND lower(NEW.email)=lower(current_setting('serving.value',true)) AND NEW.google_sub=current_setting('serving.subject',true)
          AND NEW.role='trickee_admin' AND NEW.driver_id IS NULL AND NEW.fleet_id IS NULL AND (
           (lower(NEW.email)='ajaybhargavajaswanthreddy@trickee.co.in' AND NEW.access_mode='full' AND newrow->'capabilities'='[]'::jsonb) OR
           (lower(NEW.email)='jshah862@gmail.com' AND NEW.access_mode='read_only' AND newrow->'capabilities'='["mock_sos"]'::jsonb));
        IF fixed AND ((TG_OP='INSERT' AND NEW.is_active AND NEW.deleted_at IS NULL AND NEW.password_hash IS NULL) OR
          (TG_OP='UPDATE' AND OLD.is_active AND OLD.deleted_at IS NULL AND NEW.is_active=OLD.is_active AND NEW.deleted_at IS NOT DISTINCT FROM OLD.deleted_at AND NEW.password_hash IS NOT DISTINCT FROM OLD.password_hash)) THEN RETURN NEW; END IF;
        IF u->>'role'='trickee_admin' AND u->>'access_mode'<>'read_only' AND current_setting('serving.intent',true) LIKE '%:/api/v1/admin/%' THEN RETURN NEW; END IF;
        IF TG_OP='INSERT' THEN RAISE EXCEPTION 'User creation requires a named private approval'; END IF;
        FOREACH key IN ARRAY ARRAY['id','email','role','access_mode','capabilities','fleet_id','driver_id','is_active','deleted_at','password_hash'] LOOP
         IF oldrow->key IS DISTINCT FROM newrow->key THEN RAISE EXCEPTION 'Protected identity column'; END IF;
        END LOOP;
        IF (oldrow->'google_sub' IS DISTINCT FROM newrow->'google_sub' OR oldrow->'firebase_uid' IS DISTINCT FROM newrow->'firebase_uid' OR oldrow->'supabase_user_id' IS DISTINCT FROM newrow->'supabase_user_id' OR oldrow->'auth_provider' IS DISTINCT FROM newrow->'auth_provider') AND NOT (
          current_setting('serving.provider',true) IN ('google','firebase','supabase') AND NEW.auth_provider=current_setting('serving.provider',true) AND lower(NEW.email)=lower(current_setting('serving.value',true)) AND coalesce(newrow->>(CASE NEW.auth_provider WHEN 'google' THEN 'google_sub' WHEN 'firebase' THEN 'firebase_uid' ELSE 'supabase_user_id' END),'')=current_setting('serving.subject',true)) THEN RAISE EXCEPTION 'Verified provider transition required'; END IF;
       ELSIF TG_OP='UPDATE' THEN
        FOREACH key IN ARRAY TG_ARGV LOOP
         IF key='assigned_driver_id' AND oldrow->>'assigned_driver_id' IS NULL AND current_setting('serving.intent',true)='POST:/api/v1/intelligence/orders/assign'
          AND u->>'role' IN ('trickee_admin','fleet_operator') AND coalesce(u->>'access_mode','full')<>'read_only'
          AND EXISTS(SELECT FROM {s}.drivers d WHERE d.id=newrow->>'assigned_driver_id' AND d.deleted_at IS NULL AND (u->>'role'='trickee_admin' OR d.fleet_id=u->>'fleet_id')) THEN CONTINUE; END IF;
         IF key='fleet_id' AND u->>'role'='trickee_admin' AND coalesce(u->>'access_mode','full')<>'read_only' AND (current_setting('serving.intent',true) LIKE '%:/api/v1/vehicles/%' OR current_setting('serving.intent',true) LIKE '%:/api/v1/drivers/%') THEN CONTINUE; END IF;
         IF oldrow->key IS DISTINCT FROM newrow->key THEN RAISE EXCEPTION 'Immutable serving subject column'; END IF;
        END LOOP;
       END IF;
       RETURN NEW;
      END
    """, language="plpgsql", volatile=True)
    # Trigger functions have no callable runtime API.
    run(f"REVOKE ALL ON FUNCTION {s}.serving_guard() FROM {role}")
    function("serving_signup_options", "", "", "jsonb", f"SELECT coalesce(jsonb_agg(x),'[]'::jsonb) FROM (SELECT v.id,v.vehicle_code,v.fleet_id,f.name fleet_name FROM {s}.vehicles v JOIN {s}.fleets f ON f.id=v.fleet_id WHERE v.deleted_at IS NULL ORDER BY v.vehicle_code LIMIT 500) x")
    if head=="0028_finance_reports":
        function('serving_report_deliveries','p text','text','jsonb',f"""
          SELECT coalesce(jsonb_agg(x),'[]'::jsonb) FROM (
            SELECT r.period_key period,r.status,r.attempts,
              to_char(r.first_attempt_at,'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') first_attempt_at,
              CASE WHEN r.status='retry' THEN to_char(r.retry_after,'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') END retry_after
            FROM {s}.finance_report_deliveries r JOIN {s}.finance_partners ptn ON ptn.id=r.partner_id
            WHERE r.partner_id=p AND r.user_id=({actor}->>'id') AND ptn.is_active
              AND ({actor}->>'role')='finance_partner'
              AND EXISTS(SELECT FROM {s}.finance_partner_memberships m WHERE m.partner_id=p AND m.user_id=r.user_id AND m.is_active)
            ORDER BY r.first_attempt_at DESC LIMIT 30
          ) x
        """)
        function("serving_replay_state","p text","text","jsonb",f"""
          SELECT b.summary FROM {s}.finance_ingest_batches b JOIN {s}.finance_partners ptn ON ptn.id=b.partner_id
          WHERE b.partner_id=p AND b.source='oem-history-replay' AND ptn.is_active
          AND (coalesce(current_setting('serving.partner',true),'')='' OR p=current_setting('serving.partner',true))
          AND (({actor}->>'role')='trickee_admin' OR
            (({actor}->>'role')='finance_partner' AND EXISTS(SELECT FROM {s}.finance_partner_memberships m WHERE m.partner_id=p AND m.user_id=({actor}->>'id') AND m.is_active)) OR
            (({actor}->>'role')='driver' AND EXISTS(SELECT FROM {s}.finance_assets a WHERE a.partner_id=p AND a.enrollment_active AND a.operational_driver_id=({actor}->>'driver_id') AND a.mapping->'oem_history'->>'simulated_driver_id'=({actor}->>'driver_id'))))
          ORDER BY (b.summary->>'sequence')::integer DESC LIMIT 1
        """)
    function("serving_push_scopes", "ids text[],driver text,fleet text,vehicle text", "text[],text,text,text", "TABLE(id varchar,role varchar,fleet_id varchar,driver_id varchar)", f"""
      SELECT u.id,u.role,u.fleet_id,u.driver_id FROM {s}.users u
      WHERE cardinality(ids) BETWEEN 1 AND 1000 AND u.id=ANY(ids) AND u.is_active AND u.deleted_at IS NULL
      AND u.role IN ('trickee_admin','fleet_operator','driver')
      AND EXISTS(SELECT FROM {s}.drivers d WHERE d.id=driver AND d.fleet_id=fleet AND d.deleted_at IS NULL)
      AND (vehicle='' OR EXISTS(SELECT FROM {s}.vehicles v WHERE v.id=vehicle AND v.fleet_id=fleet AND v.is_active AND v.deleted_at IS NULL))
      AND (u.role='trickee_admin' OR (u.role='fleet_operator' AND u.fleet_id=fleet) OR (u.role='driver' AND u.driver_id=driver))
    """)
    function('serving_fault_updates','codes text[]','text[]','jsonb',f"""
      SELECT coalesce(jsonb_agg(x),'[]'::jsonb) FROM (
       SELECT 1 version,v.id vehicle_id,t.driver_id,v.fleet_id,v.safety_revision,
        CASE WHEN v.safety_hold_reason IS NOT NULL THEN 'battery_fault_requires_review' ELSE 'current_status_required' END reason,
        (SELECT to_char(f.observed_at,'YYYY-MM-DD"T"HH24:MI:SS.US')||'Z' FROM {s}.vehicle_safety_fault_events f WHERE f.vehicle_id=v.id ORDER BY f.latched_at DESC LIMIT 1) source_observed_at,
        to_char(CASE WHEN v.safety_hold_reason IS NOT NULL THEN v.safety_hold_at ELSE v.safety_reviewed_at END,'YYYY-MM-DD"T"HH24:MI:SS.US')||'Z' accepted_at,
        jsonb_build_object('accepted_at','server_utc','published_at','server_utc','source_observed_at','reported_bms_unverified','source_uncertainty_ms',NULL) time_provenance,
        'snapshot_replay' delivery_kind,true invalidate
       FROM {s}.vehicles v CROSS JOIN LATERAL (SELECT z.driver_id FROM {s}.telemetry z WHERE z.vehicle_id=v.id ORDER BY z.recorded_at DESC,z.id DESC LIMIT 1) t
       WHERE (codes IS NULL OR cardinality(codes) BETWEEN 1 AND 1000 AND v.vehicle_code=ANY(codes)) AND v.is_active AND v.deleted_at IS NULL AND v.safety_revision>0 AND t.driver_id IS NOT NULL
       AND EXISTS(SELECT FROM {s}.drivers d WHERE d.id=t.driver_id AND d.fleet_id=v.fleet_id AND d.deleted_at IS NULL)
       AND (({actor}->>'role')='trickee_admin' OR (({actor}->>'role')='fleet_operator' AND v.fleet_id=({actor}->>'fleet_id')) OR (({actor}->>'role')='driver' AND t.driver_id=({actor}->>'driver_id')))
       ORDER BY v.id LIMIT 1000) x
    """ if head in {'0026_programme_statement_clock','0027_road_authority','0028_finance_reports'} else "SELECT '[]'::jsonb")
    if "finance_assets" in tables:
        function("serving_trip_events", "partner text,asset text,trip text", "text,text,text", 'TABLE(id varchar,event_key varchar,event_at timestamp,revision integer,received_at timestamp,"values" jsonb)', f"""
          WITH target AS (SELECT t.started_at,t.ended_at FROM {s}.mobile_trip_sessions t JOIN {s}.finance_assets a ON a.id=asset AND a.partner_id=partner
           WHERE t.id=trip AND t.user_id=({actor}->>'id') AND ({actor}->>'role')='driver'
           AND t.driver_id=({actor}->>'driver_id') AND t.vehicle_id=a.operational_vehicle_id AND a.operational_driver_id=t.driver_id
           AND t.status='completed' AND t.ended_at>t.started_at AND t.ended_at<=timezone('UTC',statement_timestamp()) AND t.ended_at-t.started_at<=interval '24 hours'
           AND {s}.serving_asset(a.partner_id,a.id)
           AND EXISTS(SELECT FROM {s}.finance_earnings_outbox j WHERE j.partner_id=partner AND j.asset_id=asset AND j.origin='mobile_session' AND j.origin_id=t.id)),
          keys AS (SELECT DISTINCT e.event_key FROM {s}.finance_telemetry_events e CROSS JOIN target t
           WHERE e.partner_id=partner AND e.asset_id=asset AND e.data_tag='finance' AND e.event_at BETWEEN t.started_at-interval '10 minutes' AND t.ended_at+interval '10 minutes' LIMIT 30001),
          latest AS (SELECT DISTINCT ON(e.event_key) e.id,e.event_key,e.event_at,e.revision,e.received_at,e."values" FROM {s}.finance_telemetry_events e JOIN keys k ON k.event_key=e.event_key
           WHERE e.partner_id=partner AND e.asset_id=asset AND e.data_tag='finance'
           ORDER BY e.event_key,e.revision DESC,e.received_at DESC,e.id DESC)
          SELECT l.id,l.event_key,l.event_at,l.revision,l.received_at,jsonb_build_object('odometer_km',l."values"->'odometer_km','current',l."values"->'current','battery_voltage',l."values"->'battery_voltage','charge_plug',l."values"->'charge_plug')
          FROM latest l CROSS JOIN target t WHERE (SELECT count(*) FROM keys)<=30000 AND l.event_at BETWEEN t.started_at-interval '10 minutes' AND t.ended_at+interval '10 minutes'
          UNION ALL SELECT NULL::varchar,NULL::varchar,NULL::timestamp,0,NULL::timestamp,NULL::jsonb WHERE (SELECT count(*) FROM keys)>30000
        """)
    run(f"GRANT USAGE ON SCHEMA {s} TO {role}")
    run(f"GRANT CONNECT ON DATABASE {identifier(c.engine.url.database)} TO {role}")
    from scripts.road_acl import API_TABLES, install_api
    if head in ROAD_HEADS: install_api(c,login,schema_name)
    for tab in sorted(allowed-API_TABLES):
        relation = f"{s}.{identifier(tab)}"
        run(f"ALTER TABLE {relation} ENABLE ROW LEVEL SECURITY")
        ops = ["SELECT", "INSERT"] + (["UPDATE"] if tab in MUTABLE else [])
        if tab=="vehicles" and head in ROAD_HEADS:
            fields=','.join(identifier(name) for name in sorted(COLUMN_SPEC[tab]))
            run(f"GRANT SELECT ({fields}),INSERT ({fields}) ON {relation} TO {role}")
        else:
            run(f"GRANT SELECT,INSERT ON {relation} TO {role}")
        if "UPDATE" in ops:
            columns = " (superseded)" if tab == "finance_assessments" else " (revoked_at,rotated_at,replaced_by_session_id)" if tab == "refresh_sessions" else ""
            if tab=="vehicles" and head in ROAD_HEADS:
                columns=" ("+','.join(identifier(name) for name in sorted(set(COLUMN_SPEC[tab])-{'routing_profile'}))+")"
            run(f"GRANT UPDATE{columns} ON {relation} TO {role}")
        for op in ops:
            pname = identifier("serving_" + op.lower() + "_" + login[:28])
            run(f"DROP POLICY IF EXISTS {pname} ON {relation}")
            # An initplan reads current actor authority once per statement, never across statements.
            read = f"{s}.serving_row('{tab}',to_jsonb({identifier(tab)}),false)"
            if tab=='telemetry':
                read=f"""EXISTS(SELECT FROM jsonb_to_record((SELECT {actor})) AS u(role text,driver_id text,fleet_id text)
                  WHERE u.role='trickee_admin' OR (u.role='driver' AND telemetry.driver_id=u.driver_id)
                   OR (u.role='fleet_operator' AND telemetry.vehicle_id IN
                     (SELECT v.id FROM {s}.vehicles v WHERE v.fleet_id=((SELECT {actor})->>'fleet_id'))))"""
            write = f"{s}.serving_row('{tab}',to_jsonb({identifier(tab)}),true)"
            clause = f"WITH CHECK ({write})" if op == "INSERT" else f"USING ({read})" + (f" WITH CHECK ({write})" if op == "UPDATE" else "")
            run(f"CREATE POLICY {pname} ON {relation} FOR {op} TO {role} {clause}")
        subjects = sorted(SUBJECTS & tables[tab])
        if tab in {"users", "access_requests"} or subjects:
            run(f"DROP TRIGGER IF EXISTS serving_protected_subject ON {relation}")
            args = ",".join("'" + x + "'" for x in subjects)
            run(f"CREATE TRIGGER serving_protected_subject BEFORE INSERT OR UPDATE ON {relation} FOR EACH ROW EXECUTE FUNCTION {s}.serving_guard({args})")
    # No broad sequence grants: only serial/identity defaults on allowed tables.
    for seq in c.exec_driver_sql(f"""SELECT DISTINCT ns.nspname,s.relname FROM pg_class s JOIN pg_namespace ns ON ns.oid=s.relnamespace
      JOIN pg_depend d ON d.objid=s.oid JOIN pg_class t ON t.oid=d.refobjid
      WHERE s.relkind='S' AND ns.nspname='{schema_name}' AND t.relname IN ({','.join(repr(t) for t in sorted(allowed))})"""):
        run(f"GRANT USAGE ON SEQUENCE {identifier(seq[0])}.{identifier(seq[1])} TO {role}")

    from scripts.serving_bridge_fault_acl import install as install_faults
    install_faults(c,login,schema_name)
