"""Read projections only; immutable receipts and detailed evidence stay unchanged."""
from sqlalchemy import JSON, cast, case, func, literal_column, select, true, type_coerce
from sqlalchemy.dialects.postgresql import JSONB, array
from app.models.finance import FinanceRideEarnings as Earnings


def summary_receipts(db, query, *, include_charging=True, include_places=False):
    """Do not transfer GPS samples or every trip to financial summary readers."""
    raw = Earnings.raw_payload
    if db.get_bind().dialect.name == 'postgresql':
        doc = select(cast(raw, JSONB).label('doc')).correlate(Earnings).offset(0).lateral('receipt')
        query = query.join(doc, true())
        raw = doc.c.doc
        payload = raw.op('#-')(array(['breakdown', 'activity'])).op('#-')(array(['breakdown', 'trips']))
        if not include_charging:
            for key in ('charging','expenses','cost_scope','source_quality'):
                payload = payload.op('#-')(array(['breakdown',key]))
        sample = func.jsonb_build_object('km', raw['breakdown']['trips'][0]['km'], 'moving_minutes', raw['breakdown']['trips'][0]['moving_minutes'])
        payload = payload.op('||')(func.jsonb_build_object('_planning_trip', sample))
        if include_places:
            payload=payload.op('||')(func.jsonb_build_object('_planning_origin',raw['breakdown']['trips'][0]['origin'],'_planning_destination',raw['breakdown']['trips'][-1]['destination'],'_recorded_fix',raw['breakdown']['activity']['coordinate_samples'][-1]))
    else:
        sample = func.json_object('km', func.json_extract(raw, '$.breakdown.trips[0].km'), 'moving_minutes', func.json_extract(raw, '$.breakdown.trips[0].moving_minutes'))
        removed = ['$.breakdown.activity', '$.breakdown.trips']
        if not include_charging:
            removed.extend('$.breakdown.'+key for key in ('charging','expenses','cost_scope','source_quality'))
        payload = type_coerce(func.json_set(func.json_remove(raw, *removed), '$._planning_trip', sample), JSON)
        if include_places:
            payload=type_coerce(func.json_set(payload,'$._planning_origin',func.json_extract(raw,'$.breakdown.trips[0].origin'),'$._planning_destination',func.json_extract(raw,'$.breakdown.trips[#-1].destination'),'$._recorded_fix',func.json_extract(raw,'$.breakdown.activity.coordinate_samples[#-1]')),JSON)
    return query.with_entities(*[c for c in Earnings.__table__.c if c.name != 'raw_payload'], payload.label('raw_payload'))


# The SQL keeps the exact last fix and first fix in each of the first 24 stop
# blocks. All waiting boundaries feed duration totals without transferring GPS;
# entire coordinate/state arrays remain available in the detail read.
FLEET_ACTIVITY = r"""jsonb_build_object(
 'minutes', receipt.doc#>'{breakdown,activity,minutes}',
 'coordinate_count', receipt.doc#>'{breakdown,activity,coordinate_count}',
 'source_period', receipt.doc#>'{breakdown,activity,source_period}',
 'geographic_note', receipt.doc#>'{breakdown,activity,geographic_note}',
 '_movement_count', jsonb_array_length(coalesce(receipt.doc#>'{breakdown,activity,movements}', '[]'::jsonb)),
 '_last_fix', receipt.doc#>'{breakdown,activity,coordinate_samples,-1}',
 '_waiting_intervals', case when jsonb_typeof(receipt.doc#>'{breakdown,activity,states}')='array'
   then jsonb_path_query_array(receipt.doc#>'{breakdown,activity,states}', '$[*] ? (@.state == "waiting")') else null end,
 '_stop_samples', (select coalesce(jsonb_agg(st.entry order by st.position), '[]'::jsonb) from (
   select s.position, jsonb_build_object('lat',p.value->'lat','lng',p.value->'lng',
       'observed_at',p.value->'observed_at','evidence_status','inferred','state',s.value->'state',
       'start',s.value->'start','end',s.value->'end') entry
   from jsonb_array_elements(coalesce(receipt.doc#>'{breakdown,activity,states}','[]'::jsonb)) with ordinality s(value,position)
   cross join lateral (
     select jsonb_path_query_first(coalesce(receipt.doc#>'{breakdown,activity,coordinate_samples}','[]'::jsonb),
       '$[*] ? (@.observed_at >= $start && @.observed_at <= $end)'::jsonpath,
       jsonb_build_object('start',s.value->'start','end',s.value->'end')) value offset 0
   ) p where s.value->>'state' in ('waiting','parked','stationary') order by s.position limit 24
 ) st)
)"""

FLEET_TRIPS = r"""(select coalesce(jsonb_agg(
 (t.value - 'recorded_path' - 'departure_window' - 'arrival_window' - 'source_period' - 'energy') ||
 jsonb_build_object('energy',jsonb_build_object('inputs',jsonb_build_object('regen_fraction',t.value#>'{energy,inputs,regen_fraction}')))
 order by t.position), '[]'::jsonb)
 from jsonb_array_elements(receipt.doc#>'{breakdown,trips}') with ordinality t(value,position))"""


def fleet_receipts(db, query, *, include_activity=False, window_start=None, include_history=False):
    if include_activity or db.get_bind().dialect.name != 'postgresql':
        return query
    doc = select(cast(Earnings.raw_payload, JSONB).label('doc')).correlate(Earnings).offset(0).lateral('receipt')
    query = query.join(doc, true())
    # Legacy revisions retain their original shape and behavior.
    activity = FLEET_ACTIVITY
    if include_history:
        activity = activity.replace(" 'minutes',", " '_history_intervals', receipt.doc#>'{breakdown,activity,states}',\n 'minutes',", 1)
    payload = literal_column("CASE WHEN receipt.doc#>>'{breakdown,version}'='dataset-activity-v2' THEN jsonb_set(jsonb_set(receipt.doc,'{breakdown,activity}',"+activity+"),'{breakdown,trips}',"+FLEET_TRIPS+") ELSE receipt.doc END", type_=JSONB)
    if window_start is not None:
        planning = doc.c.doc.op('#-')(array(['breakdown','activity'])).op('#-')(array(['breakdown','trips']))
        payload = case((Earnings.completed_at < window_start, planning), else_=payload)
    return query.with_entities(*[c for c in Earnings.__table__.c if c.name != 'raw_payload'], payload.label('raw_payload'))
