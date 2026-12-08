"""Narrow fault-only capability, usable with the same CBC models on both heads."""
from sqlalchemy import text
from scripts.provision_planner import identifier


def install(c, login, schema):
    s, role = identifier(schema), identifier(login)
    def function(name,args,signature,body,grant=False):
        c.execute(text(f"CREATE OR REPLACE FUNCTION {s}.{name}({args}) RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $fault$ {body} $fault$"))
        c.execute(text(f"REVOKE ALL ON FUNCTION {s}.{name}({signature}) FROM PUBLIC"))
        others=c.execute(text("""SELECT DISTINCT r.rolname FROM pg_proc p,LATERAL aclexplode(p.proacl) a JOIN pg_roles r ON r.oid=a.grantee
          WHERE p.oid=to_regprocedure(:name) AND a.grantee<>p.proowner"""),{"name":f"{s}.{name}({signature})"}).scalars().all()
        for other in others:
            c.execute(text(f"REVOKE ALL ON FUNCTION {s}.{name}({signature}) FROM {identifier(other)}"))
        if grant:
            c.execute(text(f"GRANT EXECUTE ON FUNCTION {s}.{name}({signature}) TO {role}"))
    # Reconciliation and continuous capture share this exact implementation.
    # It cannot be called directly by the API role. Insertion wins the same
    # observation-key claim before touching the vehicle, matching ingest locks.
    function("serving_bridge_apply_fault","event text","text",f"""
      DECLARE m jsonb; latched timestamp; observed timestamp; frame timestamp; v record; legacy record;
       claimed text; known boolean:=false; fault boolean; heat double precision; hot_limit double precision;
       lookback double precision; skew double precision; samples bigint; eligible bigint; matching boolean;
      BEGIN
       IF (SELECT version_num FROM {s}.alembic_version)<>'0026_programme_statement_clock' THEN RETURN false; END IF;
       SELECT e.metadata INTO m FROM {s}.security_events e WHERE e.id=event AND e.event_type='bridge_vehicle_fault_v1';
       IF m IS NULL OR m->>'version'<>'1' THEN RETURN false; END IF;
       SELECT * INTO v FROM {s}.vehicles WHERE id=m->>'vehicle_id';
       IF NOT FOUND THEN RETURN false; END IF;
       observed:=(m->>'observed_at')::timestamp; frame:=(m->>'frame_at')::timestamp;
       fault:=(m->>'fault_active')::boolean; heat:=(m->>'hot_temperature_c')::double precision;
       hot_limit:=(m->>'hot_limit')::double precision; lookback:=(m->>'lookback')::double precision; skew:=(m->>'skew')::double precision;
       latched:=timezone('UTC',clock_timestamp());
       INSERT INTO {s}.vehicle_safety_fault_events(vehicle_id,observation_key,observed_at,latched_at,reason)
        VALUES(v.id,m->>'observation_key',observed,latched,m->>'reason') ON CONFLICT DO NOTHING RETURNING observation_key INTO claimed;
       IF claimed IS NULL THEN RETURN true; END IF;
       -- Preserve accepted clearance chronology for an identical old stored
       -- frame. Compare the v2 identity's exact signals and BMS/source time.
       IF observed IS NOT NULL AND frame IS NOT NULL AND v.safety_reviewed_at IS NOT NULL THEN
        SELECT EXISTS(SELECT FROM {s}.telemetry t WHERE t.vehicle_id=v.id AND t.recorded_at=frame
          AND t.recorded_at<v.safety_reviewed_at AND t.created_at<v.safety_reviewed_at
          AND coalesce(nullif(t.input_quality->>'bms_observed_at','')::timestamp,t.recorded_at)=observed
          AND coalesce(t.input_quality->>'bms_fault_active','false')=CASE WHEN fault THEN 'true' ELSE 'false' END
          AND (CASE WHEN t.temp_max>=hot_limit THEN t.temp_max ELSE NULL END) IS NOT DISTINCT FROM heat) INTO known;
       END IF;
       IF observed IS NOT NULL AND NOT known THEN
        SELECT * INTO legacy FROM {s}.vehicle_safety_fault_events f WHERE f.vehicle_id=v.id
         AND f.observation_key='timestamp:'||to_char(observed,'YYYY-MM-DD"T"HH24:MI:SS.US') AND f.reason=m->>'reason';
        IF FOUND THEN
         WITH bounded AS (SELECT t.temp_max,t.input_quality FROM {s}.telemetry t WHERE t.vehicle_id=v.id
          AND ((v.safety_hold_reason IS NOT NULL AND (v.safety_reviewed_at IS NULL OR v.safety_reviewed_at<legacy.latched_at))
           OR (v.safety_hold_reason IS NULL AND v.safety_hold_at=legacy.latched_at AND v.safety_reviewed_at>legacy.latched_at
            AND t.recorded_at<v.safety_reviewed_at AND t.created_at<v.safety_reviewed_at))
          AND (t.recorded_at BETWEEN observed-make_interval(secs=>skew) AND observed+make_interval(secs=>lookback)
           OR t.recorded_at BETWEEN legacy.latched_at-make_interval(secs=>lookback) AND legacy.latched_at+make_interval(secs=>skew))
          AND t.created_at<=legacy.latched_at+make_interval(secs=>lookback)
          AND coalesce(nullif(t.input_quality->>'bms_observed_at','')::timestamp,t.recorded_at)=observed
          ORDER BY t.recorded_at LIMIT 65), signals AS (
           SELECT coalesce(input_quality->>'bms_fault_active','false')='true' active,
            CASE WHEN temp_max>=hot_limit THEN temp_max ELSE NULL END hot FROM bounded)
         SELECT count(*),count(*) FILTER(WHERE (fault AND active) OR (NOT fault AND NOT active AND hot IS NOT NULL)),
          bool_and(active=fault AND hot IS NOT DISTINCT FROM heat) FILTER(WHERE (fault AND active) OR (NOT fault AND NOT active AND hot IS NOT NULL))
          INTO samples,eligible,matching FROM signals;
         known:=samples<=64 AND eligible>0 AND coalesce(matching,false);
        END IF;
       END IF;
       IF NOT known THEN
        UPDATE {s}.vehicles SET safety_hold_reason=m->>'reason',safety_hold_at=CASE WHEN safety_hold_at IS NULL OR safety_hold_at<latched THEN latched ELSE safety_hold_at END,safety_revision=safety_revision+1
         WHERE id=v.id;
       END IF;
       RETURN true;
      END
    """)
    function("serving_bridge_fault", "code text,key text,observed timestamp,frame timestamp,fault boolean,heat double precision,hot_limit double precision,lookback double precision,skew double precision",
             "text,text,timestamp without time zone,timestamp without time zone,boolean,double precision,double precision,double precision,double precision",f"""
      DECLARE u jsonb; v record; head text; event_id text; reason text;
      BEGIN
       u:={s}.serving_actor();
       IF u IS NULL OR u->>'role' NOT IN ('trickee_admin','fleet_operator') OR coalesce(u->>'access_mode','full')='read_only'
        OR coalesce(current_setting('serving.intent',true),'') NOT IN ('POST:/api/v1/telemetry/evify','POST:/api/v1/telemetry/evify/bulk') THEN RETURN false; END IF;
       IF key !~ '^[a-f0-9]{{64}}$' OR length(code) NOT BETWEEN 1 AND 80 OR fault IS NULL OR (NOT fault AND heat IS NULL)
        OR hot_limit IS NULL OR hot_limit NOT BETWEEN 40 AND 80 OR lookback IS NULL OR lookback<=0 OR lookback>600
        OR skew IS NULL OR skew NOT BETWEEN 0 AND 10 OR (heat IS NOT NULL AND (heat<hot_limit OR heat>150 OR heat='NaN'::double precision)) THEN RETURN false; END IF;
       SELECT * INTO v FROM {s}.vehicles WHERE vehicle_code=code AND deleted_at IS NULL;
       IF NOT FOUND OR (u->>'role'<>'trickee_admin' AND v.fleet_id IS DISTINCT FROM u->>'fleet_id') THEN RETURN false; END IF;
       SELECT version_num INTO head FROM {s}.alembic_version;
       IF head NOT IN ('0018_finance_charging_costs','0026_programme_statement_clock') THEN RETURN false; END IF;
       reason:=CASE WHEN fault THEN 'reported_battery_fault' ELSE 'hot_battery' END;
       event_id:=substr(encode(sha256(convert_to(v.id||':'||key,'UTF8')),'hex'),1,32);
       INSERT INTO {s}.security_events(id,user_id,event_type,metadata,created_at)
        VALUES(event_id,u->>'id','bridge_vehicle_fault_v1',jsonb_build_object('version',1,'vehicle_id',v.id,'observation_key',key,
         'observed_at',observed,'frame_at',frame,'reason',reason,'fault_active',fault,'hot_temperature_c',heat,
         'hot_limit',hot_limit,'lookback',lookback,'skew',skew),timezone('UTC',clock_timestamp())) ON CONFLICT DO NOTHING;
       IF head='0026_programme_statement_clock' THEN RETURN {s}.serving_bridge_apply_fault(event_id); END IF;
       RETURN true;
      END
    """,grant=True)
