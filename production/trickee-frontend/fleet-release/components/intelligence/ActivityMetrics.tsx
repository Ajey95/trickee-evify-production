"use client";
import {useCallback,useEffect,useRef,useState} from 'react';
import {useAuth} from '@/fleet-release/components/FleetAuthBridge';
import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import {useVisibilityPolling} from '@/fleet-release/hooks/useVisibilityPolling';
import {fetcher} from '@/lib/api';
import {downloadEstimateCsv} from '@/lib/finance-estimate-csv';

type SourceRecord={id:string;vehicle_id:string;source?:string;source_status?:string;start?:string;end?:string;original_start?:string;original_end?:string;known_at?:string;boundary_status?:string;modelled_wall_kwh?:string|number;modelled_battery_kwh?:string|number;modelled_average_power_kw?:number};
export type ActivityMetric={value:number|null;unit:string;label:string;classification:string;source_status:string[];period:{start:string;end:string;timezone:string;as_of?:string};coverage:{selected_vehicles:number;available_vehicles:number;contributing_vehicles:number;partial:boolean;incomplete_days?:number};contributing_records:number;records:SourceRecord[];calculation_version:string;unavailable_reasons:string[];exclusions:Record<string,number>;assumptions:string[];source_coverage?:{vehicle:string;oem:string;source_field?:string;valid_observations:number;charging_observations:number;status:string;reason?:string;max_gap_seconds?:number}[];source_periods?:{vehicle_id:string;provider_period?:{start:string;end:string};reporting_at?:string;activity_revision?:string}[]};
export type MetricEvidence=Record<string,ActivityMetric>;
const labels={recorded_charging_minutes:'Recorded charging duration',modelled_charging_minutes:'Modelled charging duration',inferred_stationary_minutes:'Inferred stationary duration—purpose unknown',recorded_waiting_minutes:'Recorded waiting duration',assumed_turnaround_minutes:'Assumed turnaround time',charging_during_recorded_waiting_minutes:'Charging during recorded waiting',charging_during_inferred_stationary_minutes:'Charging during inferred stationary time',observed_charging_periods:'Observed charging periods',recorded_charging_sessions:'Application charging sessions',modelled_charging_sessions:'Modelled charging sessions'};
const outcomeLabels={time_saved_min:'Time saved',extra_orders_enabled:'Additional completed orders',low_soc_risks_avoided:'Proven avoided incidents',optimized_charging_sessions:'Confirmed optimization outcomes'};
export const activityValue=(value:unknown,unit='')=>typeof value==='number'&&Number.isFinite(value)?unit==='INR'?new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',minimumFractionDigits:2,maximumFractionDigits:2}).format(value):`${value.toLocaleString('en-IN',{maximumFractionDigits:2})}${unit?' '+unit:''}`:'Unavailable';
const clock=(value?:string)=>value?new Date(value).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'}):'Unavailable';

export function ActivityMetrics({metrics,title='Activity evidence',scopeLabel}:{metrics?:MetricEvidence;title?:string;scopeLabel?:string}){
 const entries=Object.entries(labels);const first=metrics?.recorded_charging_minutes;
 const csv=()=>{if(!metrics)return;downloadEstimateCsv([
  ['Metric','Value','Unit','Classification','Source status','Period start','Period end','Timezone','Available vehicles','Selected vehicles','Contributing records','Calculation version','Unavailable reason','Exclusions','Assumptions'],
  ...Object.entries({...labels,...outcomeLabels}).map(([key,label])=>{const m=metrics[key];return [label,m?.value??'',m?.unit||'',m?.classification||'unavailable',m?.source_status?.join('; ')||'',m?.period.start||'',m?.period.end||'',m?.period.timezone||'Asia/Kolkata',m?.coverage.available_vehicles??'',m?.coverage.selected_vehicles??'',m?.contributing_records??'',m?.calculation_version||'',m?m.unavailable_reasons?.join('; ')||'':'Unavailable',JSON.stringify(m?.exclusions||{}),m?.assumptions?.join('; ')||''];}),
  ['Source record','Vehicle','Source','Status','Clipped start','Clipped end','Original start','Original end','Known at'],
  ...Object.values(metrics).flatMap(m=>(m.records||[]).map(r=>[r.id,r.vehicle_id,r.source||'',r.source_status||'',r.start||'',r.end||'',r.original_start||'',r.original_end||'',r.known_at||'']))
 ],'trickee-activity-evidence.csv');};
 return <section id="activity-evidence" aria-label={title} className="rounded-xl border border-bg-border bg-bg-card p-4 sm:p-5 space-y-4">
  <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-semibold">{title}</h2><button className="rounded border border-bg-border px-3 py-2 text-sm" type="button" disabled={!metrics} onClick={csv}>Download activity CSV</button></div>
  <p className="text-sm font-medium">{scopeLabel}</p><p className="text-sm text-text-dim">{first?`${first.period.start} to ${first.period.end} · Asia/Kolkata · ${first.coverage.selected_vehicles} selected vehicles`:'Evidence is unavailable for this response.'}</p>
  <p className="text-xs text-text-dim">Duration is not time saved. Stationary purpose is unknown. Modelled charging does not establish a station visit, payment or followed recommendation.</p>
  <div className="grid min-w-0 gap-3 sm:grid-cols-2 xl:grid-cols-3">{entries.map(([key,label])=>{const m=metrics?.[key];return <article key={key} className="min-w-0 rounded-lg border border-bg-border p-3" aria-label={label}>
   <p className="text-sm">{label}</p><p className="my-2 text-xl font-semibold tabular-nums">{activityValue(m?.value,m?.unit==='count'?'':m?.unit||'min')}</p>
   <p className="text-xs capitalize text-text-dim">{m?.classification||'Unavailable'}{m?.coverage.partial?' · Partial coverage':''}</p>{m&&m.source_status.length>0&&<p className="mt-1 text-xs capitalize text-text-dim">{m.source_status.map(s=>s.replaceAll('_',' ')).join(' / ')}</p>}
   <details className="mt-3 text-xs"><summary className="cursor-pointer">How calculated</summary><div className="mt-2 max-h-80 space-y-2 overflow-auto break-words" tabIndex={0}>
    {(!m||m.value===null)&&<p>Unavailable: {m?.unavailable_reasons?.join(' ')||'No qualifying evidence returned.'}</p>}
    {m&&<><p>{m.period.start} to {m.period.end} IST · {m.coverage.available_vehicles}/{m.coverage.selected_vehicles} vehicles have source coverage; {m.coverage.contributing_vehicles} contribute intervals. {m.contributing_records} source records before interval union. {m.coverage.incomplete_days?`${m.coverage.incomplete_days} source days have incomplete coverage.`:''}</p><p>Source status: {m.source_status.map(s=>s.replaceAll('_',' ')).join(', ')||'Unavailable'}</p>
    {m.source_coverage?.map(source=><p key={source.vehicle}>{source.vehicle} · {source.oem} · {source.source_field||'Unsupported field'}: {source.status.replaceAll('_',' ')}. {source.valid_observations} valid observations; {source.charging_observations} charging readings. {source.reason} {source.max_gap_seconds?`Maximum observation gap: ${source.max_gap_seconds} s.`:''}</p>)}{m.assumptions.map(a=><p key={a}>{a}</p>)}{Object.entries(m.exclusions).map(([why,n])=><p key={why}>Excluded: {why} ({n})</p>)}<p>Calculation: {m.calculation_version}. {m.period.as_of?`Knowledge cutoff: ${clock(m.period.as_of)} IST`:'Historical source dates below are not fresh vehicle evidence.'}</p>
    {m.source_periods?.map(source=><p key={source.vehicle_id}>Provider evidence: {source.provider_period?.start||'Unavailable'} to {source.provider_period?.end||'Unavailable'}. Reporting as of: {source.reporting_at||'Unavailable'}. Revision: {source.activity_revision||'Unavailable'}.</p>)}
    {m.records.map((r,i)=><div className="rounded border border-bg-border p-2" key={`${r.source}:${r.id}:${i}`}><p>{r.source_status?.replaceAll('_',' ')} · {r.source}</p><p>{clock(r.start)} to {clock(r.end)} IST</p><p>Original: {clock(r.original_start)} to {clock(r.original_end)} IST</p><p>Reference: {r.id} · Vehicle: {r.vehicle_id}</p>{r.modelled_average_power_kw!=null&&<p>Modelled wall energy: {r.modelled_wall_kwh} kWh · battery energy: {r.modelled_battery_kwh??'Unavailable'} kWh · average power: {r.modelled_average_power_kw} kW. Charging losses are included only in the existing energy ledger.</p>}{r.boundary_status&&<p>Boundary: {r.boundary_status}</p>}</div>)}{m.contributing_records>m.records.length&&<p>First {m.records.length} source references shown. Use Activity and Decision History for paged interval details.</p>}</>}
   </div></details></article>;})}</div>
  <details className="text-sm"><summary className="cursor-pointer">Outcome evidence</summary><p className="my-2 text-text-dim">These benefits require separately recorded interventions, a counterfactual and evaluated outcomes.</p><dl>{Object.entries(outcomeLabels).map(([key,label])=><div className="flex flex-wrap justify-between gap-2 border-b border-bg-border py-2" key={key}><dt>{label}</dt><dd>{activityValue(metrics?.[key]?.value)}</dd></div>)}</dl></details>
 </section>;
}

export function PeriodActivityMetrics({start,end,vehicleId,requireVehicle=false}:{start?:string;end?:string;vehicleId?:string;requireVehicle?:boolean}){
 const auth=useAuth();const workspace=activeFleetWorkspace();const enabled=auth.status==='authenticated'&&!auth.reauthorizing&&!!workspace&&!!start&&!!end&&(!requireVehicle||!!vehicleId);
 const scope=JSON.stringify([auth.user?.id,auth.user?.role,auth.user?.fleet_id,workspace?.fingerprint,start,end,vehicleId]);const current=useRef(scope);current.current=scope;const sequence=useRef(0);
 const [loaded,setLoaded]=useState<{scope:string;metrics?:MetricEvidence;error?:string}|null>(null);const [refresh,setRefresh]=useState(0);
 const load=useCallback(async(signal?:AbortSignal)=>{if(!enabled)return;const query=new URLSearchParams({start:start!,end:end!});if(vehicleId)query.set('vehicle_id',vehicleId);const requested=scope;const ticket=++sequence.current;
  try{const result=await fetcher<{metric_evidence:MetricEvidence}>('/fleet/dataset/metrics?'+query,{signal,cacheTtlMs:0,timeoutMs:120000});if(!signal?.aborted&&current.current===requested&&ticket===sequence.current)setLoaded({scope:requested,metrics:result.success?result.data.metric_evidence:undefined,error:result.success?undefined:result.error||'Activity evidence could not load.'});}
  catch{if(!signal?.aborted&&current.current===requested&&ticket===sequence.current)setLoaded({scope:requested,error:'Activity evidence could not load.'});}
 },[enabled,start,end,vehicleId,scope]);
 useVisibilityPolling(()=>load(),{enabled,intervalMs:30000});
 useEffect(()=>{const c=new AbortController();void load(c.signal);return()=>c.abort();},[load,refresh]);
 if(!enabled)return null;const data=loaded?.scope===scope?loaded:null;
 if(!data)return <p role="status">Loading activity evidence…</p>;
 if(data.error)return <div role="alert">{data.error} <button type="button" className="underline" onClick={()=>setRefresh(n=>n+1)}>Retry activity evidence</button></div>;
 const vehicle=workspace?.data.vehicles.find(v=>v.vehicle_id===vehicleId);
 return <ActivityMetrics metrics={data.metrics} scopeLabel={vehicle?`${vehicle.source_vehicle} · ${vehicle.oem}`:'All selected fleet vehicles'}/>;
}
