"""Owner-privileged PostgreSQL projections for programme consent. Only aggregate facts cross this boundary."""

JOIN_SCOPE = "t.partner_id=s.partner_id AND t.asset_id=s.asset_id AND t.beneficiary_id=s.beneficiary_id AND t.driver_id=s.driver_id"

MONTHLY_SQL = f"""WITH sc AS (SELECT * FROM planner_scope() WHERE current_setting('planner.purpose',true)='programme_summary'),
legs AS (SELECT t.id,t.created_at,t.payload,t.avoided,CASE WHEN t.reversal_of IS NULL THEN 1 ELSE -1 END sign
    FROM sc s JOIN programme_entries t ON {JOIN_SCOPE} LEFT JOIN programme_legacy_postings b ON b.entry_id=t.id WHERE t.kind IN ('trip','trip_reversal')
    AND t.day>=p_month AND t.day<p_month+interval '1 month' AND coalesce(b.posted_at,t.created_at)<=p_at),
grouped AS (SELECT
    encode(sha256(convert_to('['||coalesce(string_agg(to_json(id)::text,',' ORDER BY created_at,id),'')||']','UTF8')),'hex') evidence_digest,
    coalesce(sum(sign) FILTER (WHERE counted AND eligible),0) eligible,
    coalesce(sum(sign) FILTER (WHERE counted AND NOT eligible),0) missing,
    coalesce(sum(sign*(c->>'known_km')::numeric) FILTER (WHERE counted),0)::text km,
    coalesce(sum(sign*(c->>'fuel_kg_co2')::numeric) FILTER (WHERE counted AND eligible),0)::text fuel,
    coalesce(sum(sign*(c->>'grid_kg_co2')::numeric) FILTER (WHERE counted AND eligible),0)::text grid,
    coalesce(sum(avoided) FILTER (WHERE counted AND eligible),0)::text avoided,
    coalesce(sum(sign) FILTER (WHERE counted AND good),0) good,
    coalesce(sum(sign*(m->>'moving_seconds')::numeric) FILTER (WHERE counted AND good),0) moving,
    coalesce(sum(sign*(m->>'braking_events')::int) FILTER (WHERE counted AND good),0) braking,
    coalesce(sum(sign*(m->>'acceleration_events')::int) FILTER (WHERE counted AND good),0) accel
    FROM (SELECT legs.*,payload->'carbon' c,payload->'safety' m,
      coalesce((payload->>'counted')::boolean,false) counted,
      coalesce(payload->'carbon'->>'state'='available',false) eligible,
      coalesce(payload->'safety'->>'state'='available',false) good FROM legs) x),
coverage AS (SELECT count(DISTINCT w.job_id) FILTER (WHERE w.cleared_at IS NULL OR w.cleared_at>p_at) pending,
     max(w.cleared_at) FILTER (WHERE w.cleared_at<=p_at) source_through
    FROM sc s JOIN programme_trips t ON {JOIN_SCOPE} JOIN programme_pending_windows w ON w.job_id=t.job_id
    WHERE w.known_from<=p_at AND w.accounting_at>=((p_month::timestamp AT TIME ZONE s.timezone) AT TIME ZONE 'UTC')
      AND w.accounting_at<(((p_month+interval '1 month') AT TIME ZONE s.timezone) AT TIME ZONE 'UTC'))
SELECT row_to_json(x) FROM (SELECT grouped.*,coverage.*,(p_at>=(SELECT started_at FROM programme_tracking_start WHERE id=1)) tracked FROM grouped,coverage,sc WHERE extract(day FROM p_month)=1) x"""

QUEUE_SQL = f"""SELECT row_to_json(x) FROM (SELECT count(*) FILTER (WHERE t.pending) pending,max(t.source_through) through
   FROM planner_scope() s JOIN programme_trips t ON {JOIN_SCOPE} WHERE current_setting('planner.purpose',true)='programme_summary') x"""

SERVICE_SQL = """WITH sc AS (SELECT s.*,timezone(s.timezone,statement_timestamp())::date today
    FROM planner_scope() s WHERE active_assignment AND current_setting('planner.purpose',true)='programme_summary'),
heads AS (SELECT DISTINCT ON (r.record_key) r.serviced_on,r.odometer_km,r.is_void,r.service_type,r.record_key,
    first_value(r.created_at) OVER (PARTITION BY r.record_key ORDER BY r.revision) first_at,
    first_value(r.id) OVER (PARTITION BY r.record_key ORDER BY r.revision) first_id
    FROM sc JOIN programme_services r ON r.vehicle_id=sc.vehicle_id ORDER BY r.record_key,r.revision DESC),
baseline AS (SELECT serviced_on,odometer_km FROM heads WHERE NOT is_void AND service_type IN ('routine','commissioning')
    ORDER BY serviced_on DESC,first_at DESC,first_id DESC LIMIT 1),
axes AS (SELECT sc.today,p.id policy_id,b.serviced_on+(p.settings->>'service_days')::int next_date,
    b.odometer_km+(p.settings->>'service_km')::numeric next_km,
    (SELECT max(odometer_km) FROM heads WHERE NOT is_void AND serviced_on=sc.today) current_km,b.odometer_km starting_km
    FROM sc LEFT JOIN baseline b ON true LEFT JOIN LATERAL (
      SELECT id,settings FROM programme_policies WHERE partner_id=sc.partner_id AND asset_id=sc.asset_id
      AND effective_at<=timezone('UTC',statement_timestamp()) ORDER BY effective_at DESC LIMIT 1) p ON true)
SELECT row_to_json(x) FROM (SELECT policy_id,next_date,next_km::text next_odometer_km,
    CASE WHEN today>next_date OR current_km>next_km THEN 'overdue'
         WHEN today=next_date OR current_km=next_km THEN 'due'
         WHEN next_date IS NOT NULL AND next_km IS NOT NULL AND current_km>=starting_km THEN 'current'
         ELSE 'unknown' END state FROM axes) x"""

CONDITION_SQL = """WITH sc AS (SELECT * FROM planner_scope() WHERE active_assignment AND current_setting('planner.purpose',true)='programme_summary'),
recent AS (SELECT t.recorded_at,t.temp_max,t.soh,t.input_quality FROM sc JOIN telemetry t ON t.vehicle_id=sc.vehicle_id
    ORDER BY t.recorded_at DESC LIMIT 20), latest AS (SELECT *,programme_observed_timestamp(input_quality->>'bms_observed_at') observed_at
    FROM recent ORDER BY recorded_at DESC LIMIT 1),
qualified AS (SELECT soh,observed_at FROM latest WHERE input_quality::jsonb->'version'='1'::jsonb AND input_quality->>'source'='evify'
    AND jsonb_typeof(input_quality::jsonb->'observed_fields')='array' AND (input_quality::jsonb->'observed_fields') ? 'soh'
    AND soh>0 AND soh<=100 AND observed_at BETWEEN timezone('UTC',statement_timestamp())-interval '__AGE__ seconds' AND timezone('UTC',statement_timestamp())
    AND recorded_at BETWEEN timezone('UTC',statement_timestamp())-interval '__AGE__ seconds' AND timezone('UTC',statement_timestamp()))
SELECT row_to_json(x) FROM (SELECT v.safety_hold_reason,v.safety_hold_at,v.safety_revision,
    __HOT__ hot_threshold,__AGE__ age_limit,
    CASE WHEN v.is_active AND v.deleted_at IS NULL THEN true ELSE false END active,
    (SELECT max(recorded_at) FROM recent WHERE temp_max>=__HOT__ OR input_quality->>'bms_fault_active'='true') fault_at,
    h.observed_at,h.soh observed_soh FROM sc JOIN vehicles v ON v.id=sc.vehicle_id LEFT JOIN qualified h ON true) x"""
