"use client";
import {useCallback,useEffect,useRef,useState} from 'react';
import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import {useAuth} from '@/fleet-release/components/FleetAuthBridge';
import {RoleGuard} from '@/fleet-release/components/layout/RoleGuard';
import {useVisibilityPolling} from '@/fleet-release/hooks/useVisibilityPolling';
import {ActivityMetrics,activityValue,type MetricEvidence} from '@/fleet-release/components/intelligence/ActivityMetrics';
import {ImpactEvidenceSummary,type RecommendationEvidence} from '@/fleet-release/components/intelligence/ImpactEvidenceSummary';
import {api} from '@/lib/api';
import {readAuthSessionVersion} from '@/lib/auth-storage';

type ImpactRow={driver_id:string;driver_code:string;driver_name:string;headline:string;metrics:Record<string,number|null>;metric_evidence?:MetricEvidence;recommendation_evidence?:RecommendationEvidence};
type Report={period:{start:string;end:string};summary:Record<string,number|null>;partial_totals?:Record<string,{known_subtotal:number|null;available_vehicles:number;selected_vehicles:number;missing_vehicles:number}>;headline:string;comparison_basis?:string;metric_evidence?:MetricEvidence;recommendation_evidence?:RecommendationEvidence;driver_reports:ImpactRow[]};
export default function DailyImpactPage(){
 const auth=useAuth();const workspace=activeFleetWorkspace();const dataset=workspace?.data;
 const [reportDate,setDate]=useState(()=>dataset?.end||new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata'}).format(new Date()));
 const [selected,setSelected]=useState('');const [refresh,setRefresh]=useState(0);
 const scope=JSON.stringify([readAuthSessionVersion(),auth.status,auth.user?.id,auth.user?.role,auth.user?.fleet_id,workspace?.fingerprint,reportDate]);
 const current=useRef(scope);current.current=scope;const sequence=useRef(0);
 const [loaded,setLoaded]=useState<{scope:string;report?:Report;error?:string}|null>(null);
 const enabled=auth.status==='authenticated'&&!auth.reauthorizing;
 const load=useCallback(async(signal?:AbortSignal)=>{if(!enabled)return;const ticket=++sequence.current;const requested=scope;
  const result=await api.intelligence.dailyImpact(reportDate);if(signal?.aborted||requested!==current.current||ticket!==sequence.current)return;
  setLoaded({scope:requested,report:result.success?result.data:undefined,error:result.success?undefined:result.error||'Daily evidence could not load.'});
 },[enabled,scope,reportDate]);
 useEffect(()=>{const c=new AbortController();void load(c.signal);return()=>c.abort();},[load,refresh]);useVisibilityPolling(()=>load(),{enabled,intervalMs:30000});
 useEffect(()=>{if(dataset&&(reportDate<dataset.start||reportDate>dataset.end))setDate(dataset.end);},[dataset,reportDate]);
 const result=enabled&&loaded?.scope===scope?loaded:null;const report=result?.report;const selectedRow=report?.driver_reports.find(r=>r.driver_id===selected);
 const values=selectedRow?.metrics||report?.summary||{};const visibleRows=selectedRow?[selectedRow]:report?.driver_reports||[];const evidence=selectedRow?.metric_evidence||report?.metric_evidence;
 const rowLabel=(row:ImpactRow)=>{const vehicle=dataset?.vehicles.find(v=>v.vehicle_id===row.driver_id);return dataset?`${row.driver_code} · ${vehicle?.presentation?.vehicle_name_reference?.name||vehicle?.oem||'Vehicle'}`:`${row.driver_code} · ${row.driver_name}`;};
 const maximum=Math.max(1,...visibleRows.map(r=>typeof r.metrics.operating_contribution_inr==='number'?r.metrics.operating_contribution_inr:0));
 return <RoleGuard allowedRoles={['trickee_admin','fleet_operator','driver']}><div className="space-y-6 pb-12">
  <div className="flex flex-wrap items-end justify-between gap-3"><div><h1 className="page-title">Daily Impact</h1><p className="text-text-dim">Activity durations and work planning, with evidence kept separate from outcomes.</p></div><div className="flex flex-wrap gap-2"><label className="text-sm">Workday<input aria-label="Impact workday" type="date" className="ml-2 rounded border border-bg-border bg-bg-card p-2" min={dataset?.start} max={dataset?.end} value={reportDate} onChange={e=>setDate(e.target.value)}/></label><button type="button" className="rounded border border-bg-border px-3 py-2" onClick={()=>setRefresh(n=>n+1)}>Refresh</button></div></div>
  {!result?<p role="status">Loading daily activity evidence…</p>:result.error?<p role="alert">{result.error}</p>:report&&<>
   <p className="text-lg font-semibold">{report.headline}</p><p className="text-sm text-text-dim">{report.comparison_basis}</p>
   <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{[
    [dataset?'Estimated operating contribution':'Saved completed trips',dataset?activityValue(values.operating_contribution_inr,'INR'):activityValue(values.completed_trips),'operating_contribution_inr'],
    [dataset?'Assumed charging purchases':'Acknowledgements recorded',dataset?activityValue(values.charging_purchases_inr,'INR'):activityValue(values.acknowledged_nudges),'charging_purchases_inr'],
    [dataset?'Estimated work allocations':'Customer orders delivered',activityValue(dataset?values.estimated_work_allocations:values.delivered_orders),'estimated_work_allocations'],
    ['Work distance',activityValue(values.distance_km,'km'),'distance_km']
   ].map(([label,value,key])=>{const partial=!selectedRow?report.partial_totals?.[key]:undefined;return <article className="rounded-xl border border-bg-border bg-bg-card p-4" key={label}><h2 className="text-sm text-text-dim">{label}</h2><p className="mt-2 text-xl font-semibold">{value}</p>{partial&&partial.missing_vehicles>0&&<p className="mt-2 text-xs text-text-dim">Known subtotal: {activityValue(partial.known_subtotal,key.includes('inr')?'INR':key==='distance_km'?'km':'')} · {partial.available_vehicles}/{partial.selected_vehicles} vehicles. Full total needs the missing entries.</p>}</article>;})}</div>
   <label className="block text-sm">Activity scope<select aria-label="Impact vehicle or driver" className="ml-3 max-w-full rounded border border-bg-border bg-bg-card p-2" value={selectedRow?.driver_id||''} onChange={e=>setSelected(e.target.value)}><option value="">All selected vehicles</option>{report.driver_reports.map(r=><option key={r.driver_id} value={r.driver_id}>{rowLabel(r)}</option>)}</select></label>
   {selectedRow&&<p>{selectedRow.headline}</p>}
   <ImpactEvidenceSummary metrics={evidence} recommendations={selectedRow?selectedRow.recommendation_evidence:report.recommendation_evidence} scopeLabel={selectedRow?.driver_code||"All selected fleet vehicles"}/>
   <ActivityMetrics metrics={evidence} scopeLabel={selectedRow?.driver_code||"All selected fleet vehicles"}/>
   {dataset&&<section aria-label="Operating contribution comparison" className="rounded-xl border border-bg-border p-4"><h2 className="font-semibold">Estimated operating contribution by vehicle</h2><p className="my-2 text-xs text-text-dim">Existing work-ledger amounts in the current selection; these are not measured savings or verified bank funds.</p><div className="max-h-96 space-y-3 overflow-auto" tabIndex={0}>{visibleRows.map(row=>{const value=row.metrics.operating_contribution_inr;return <div key={row.driver_id}><div className="flex flex-wrap justify-between gap-2 text-sm"><button className="underline" onClick={()=>setSelected(row.driver_id)}>{row.driver_code}</button><span>{activityValue(value,'INR')}</span></div>{typeof value==='number'&&value>0&&<div className="mt-1 h-1.5 bg-bg-border"><div className="h-1.5 bg-accent-teal" style={{width:`${value/maximum*100}%`}}/></div>}</div>;})}</div></section>}
   <details className="rounded-xl border border-bg-border p-4"><summary className="cursor-pointer">Source record coverage</summary><p className="my-2 text-xs text-text-dim">Contributing input records in this selection, not completed outcomes.</p>{['recorded_charging_minutes','modelled_charging_minutes','inferred_stationary_minutes','recorded_waiting_minutes'].map(key=>{const m=evidence?.[key];return <p className="py-1 text-sm" key={key}>{m?.label||key.replaceAll('_',' ')}: {activityValue(m?.contributing_records)} · {m?.classification||'Unavailable'}</p>;})}</details>
   <details className="rounded-xl border border-bg-border p-4"><summary className="cursor-pointer">Vehicle / driver daily breakdown</summary><div className="mt-3 max-h-96 overflow-auto" role="region" aria-label="Daily vehicle breakdown" tabIndex={0}><table className="w-full text-left text-sm"><thead className="sticky top-0 bg-bg-card"><tr><th>Vehicle / driver</th><th>Activity</th><th>Distance (km)</th><th>Evidence</th></tr></thead><tbody>{visibleRows.map(r=><tr className="border-b border-bg-border" key={r.driver_id}><td className="p-2"><button type="button" className="underline" onClick={()=>setSelected(r.driver_id)}>{r.driver_code}</button></td><td className="p-2">{r.headline}</td><td className="p-2">{activityValue(r.metrics.distance_km)}</td><td className="p-2">{dataset?r.metrics.estimated_work_allocations==null?'Work ledger unavailable; see source coverage':'Estimated work; stationary evidence varies':'Application records; verification varies'}</td></tr>)}</tbody></table></div></details>
  </>}
 </div></RoleGuard>;
}
