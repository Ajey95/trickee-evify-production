"use client";
import {useCallback,useEffect,useRef,useState} from 'react';
import {useAuth} from '@/fleet-release/components/FleetAuthBridge';
import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import {useVisibilityPolling} from '@/fleet-release/hooks/useVisibilityPolling';
import {Card,CardContent,CardHeader,CardTitle} from '@/fleet-release/components/ui/Card';
import {Button} from '@/fleet-release/components/ui/Button';
import {readAuthSessionVersion} from '@/lib/auth-storage';
import {fetcher} from '@/lib/api';
import {downloadEstimateCsv} from '@/lib/finance-estimate-csv';
import {RecordFacts} from './ChargingActivityChart';
import type {ChargingRecord} from '@/fleet-release/types/charging-activity';

type EvidenceRow=Record<string,any>;
type HistoryGroup={id:string;table:string;label:string;evidence_type:string;available:boolean;total:number|null;offset:number;rows:EvidenceRow[];has_more:boolean};
type HistoryData={period:{start:string;end:string};groups:HistoryGroup[];missing_interval_days:number;charging_count_convention:string;outcome_limit:string;limits:string;charging_coverage:{vehicle:string;oem:string;status:string;reason?:string}[];charging_counts:{recorded_periods:number|null;estimated_sessions:number|null}};
const evidence=(value:string)=>({recorded:'Recorded',provider_recorded:'Provider recorded',inferred:'Inferred',estimated:'Estimated',unknown:'Unknown',application_action:'Application action'}[value]||'Needs verification');
const clock=(value?:string|null)=>value?new Date(value).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',hour12:false}):'Not recorded';
const human=(value?:string)=>value?value.replaceAll('_',' '):'Trigger needs verification';
function EvidenceRecord({row}:{row:EvidenceRow}){
 const charging=row.label==='OEM-observed charging period'||row.label==='Estimated charging session';
 return <article className="space-y-2 rounded border border-bg-border bg-bg-card p-3 text-xs break-words" aria-label={`${row.label} ${row.vehicle}`}>
  <p className="font-semibold">{row.label} <span className="ml-1 rounded border border-bg-border px-1.5 py-0.5 font-normal">{evidence(row.evidence_type)}</span></p>
  {charging?<RecordFacts record={row as ChargingRecord}/>:<>
   <p>{row.vehicle} · {row.oem?.toUpperCase()}</p><p>{row.lifecycle&&row.evidence_type==='estimated'?`No application event time recorded. Planning date: ${row.planning_date||'Not recorded'}`:`Start: ${clock(row.timestamp)} IST${row.end?` · End: ${clock(row.end)} IST`:''}`}</p>
   {row.duration_minutes!=null&&<p>Duration / allowance: {row.duration_minutes} min</p>}
   {row.distance_km!=null&&<p>Segment distance: {Number(row.distance_km).toLocaleString('en-IN',{maximumFractionDigits:2})} km</p>}
   {row.estimated_payout!=null&&<p>Estimated payout: ₹{row.estimated_payout} · Not a payment record</p>}
   {row.message&&<p className="whitespace-pre-wrap">{row.message}</p>}
   {row.trigger&&<p>Trigger: {row.evidence_type==='estimated'?({driver_risk:'Source-data quality review',low_soc_parked:'Low estimated battery inventory',charging_opportunity:'Charging plan review'}[row.trigger as string]||human(row.trigger)):human(row.trigger)}</p>}
   {row.event_label&&<p>{row.event_label}</p>}
   {row.lifecycle&&<dl className="grid grid-cols-1 gap-1 sm:grid-cols-2" aria-label="Message event evidence">{Object.entries(row.lifecycle).map(([state,event])=><div key={state}><dt className="capitalize">{human(state)}</dt><dd>{event?`${clock((event as {at:string}).at)} IST · Event recorded`:'No event record'}</dd></div>)}</dl>}
  </>}
  <p>{row.note}</p>
  <details><summary className="cursor-pointer">Evidence source</summary><p>{row.source_field}</p>{row.original_start&&<p>Original window: {clock(row.original_start)} to {clock(row.original_end)} IST</p>}{row.source_records?.map((r:any)=><p key={r.id}>{r.source} · {clock(r.original_start||r.start)} to {clock(r.original_end||r.end)} IST {r.wait_type?`· Reported reason: ${human(r.wait_type)}`:''}</p>)}{row.ignition_source_ids?.length>0&&<p>Ignition evidence: {row.ignition_source_ids.join(', ')}</p>}{row.charging_source_ids?.length>0&&<p>Intersecting OEM charging periods: {row.charging_source_ids.join(', ')}</p>}{row.source_reference&&<p>Reference: {row.source_reference}</p>}{row.source_value!=null&&<p>Source value (reason unverified): {String(row.source_value)}</p>}{row.activity_revision&&<p>Activity revision: {row.activity_revision}</p>}{row.source_period&&<p>Provider period: {row.source_period.start||'Unknown'} to {row.source_period.end||'Unknown'}</p>}{row.session_boundaries_confirmed===false&&<p>Physical boundaries remain unconfirmed.</p>}{row.lifecycle&&Object.values(row.lifecycle).filter(Boolean).map((event:any)=><p key={event.event_id+event.source}>{event.source} · {event.event_id}</p>)}</details>
 </article>;
}

export function DecisionEvidenceHistory({vehicleId,refreshToken=0,period,days}:{vehicleId?:string;refreshToken?:number;period?:{start:string;end:string};days?:number}){
 const auth=useAuth();const workspace=activeFleetWorkspace();
 const enabled=auth.status==='authenticated'&&!auth.reauthorizing&&['fleet_operator','trickee_admin'].includes(auth.user?.role||'')&&Boolean(vehicleId)&&(!workspace||Boolean(workspace.data.vehicles.some(v=>v.vehicle_id===vehicleId)));
 const today=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata'}).format(new Date());const end=period?.end||workspace?.data.end||today;const first=period?.start||workspace?.data.start||new Date(Date.parse(today+'T12:00:00Z')-6*86400000).toISOString().slice(0,10);const lookback=days?new Date(Date.parse(end+'T12:00:00Z')-(days-1)*86400000).toISOString().slice(0,10):first;const start=first>lookback?first:lookback;const endpoint=workspace?'/fleet/dataset/decision-history':'/intelligence/history/evidence';
 const scope=JSON.stringify([readAuthSessionVersion(),start,end,endpoint,auth.user?.id,auth.user?.role,auth.user?.fleet_id,workspace?.fingerprint,vehicleId]);
 const current=useRef(scope);current.current=scope;const sequence=useRef(0);
 const [loaded,setLoaded]=useState<{scope:string;data:HistoryData|null;error:string}|null>(null);
 const [paging,setPaging]=useState('');
 const data=enabled&&loaded?.scope===scope?loaded.data:null;
 const error=enabled&&loaded?.scope===scope?loaded.error:'';
 const query=useCallback(()=>new URLSearchParams({start,end,vehicle_id:vehicleId!}),[start,end,vehicleId]);
 const load=useCallback(async(signal?:AbortSignal)=>{
  if(!enabled)return;const ticket=++sequence.current;const requested=scope;
  try{
   const result=await fetcher<HistoryData>(endpoint+'?'+query(),{signal,cacheTtlMs:0,cache:'no-store',timeoutMs:120000});
   if(!signal?.aborted&&requested===current.current&&ticket===sequence.current)setLoaded({scope:requested,data:result.success?result.data:null,error:result.success?'':result.error||'History evidence could not load'});
  }catch{if(!signal?.aborted&&requested===current.current&&ticket===sequence.current)setLoaded({scope:requested,data:null,error:'History evidence could not load'});}
 },[enabled,scope,query,endpoint]);
 useEffect(()=>{const controller=new AbortController();void load(controller.signal);return()=>controller.abort();},[load,refreshToken]);
 useVisibilityPolling(()=>load(),{enabled});
 const more=async(group:HistoryGroup)=>{
  if(paging||!data)return;const requested=scope,ticket=sequence.current;setPaging(group.id);
  const params=query();params.set('group',group.id);params.set('offset',String(group.offset+group.rows.length));
  try{const result=await fetcher<HistoryData>(endpoint+'?'+params,{cacheTtlMs:0,cache:'no-store',timeoutMs:120000});
   if(requested!==current.current||ticket!==sequence.current)return;
   if(!result.success){setLoaded({scope:requested,data:null,error:result.error||'More history evidence could not load'});return;}
   const next=result.data.groups.find(g=>g.id===group.id);
   if(next)setLoaded(previous=>previous?.scope===requested&&previous.data?{...previous,data:{...previous.data,groups:previous.data.groups.map(g=>g.id===group.id?{...next,offset:0,rows:[...g.rows,...next.rows]}:g)}}:previous);
  }catch{if(requested===current.current&&ticket===sequence.current)setLoaded({scope:requested,data:null,error:'More history evidence could not load'});}
  finally{if(requested===current.current)setPaging('');}
 };
 const csv=()=>{if(!data)return;downloadEstimateCsv([
 ['Group','Vehicle','OEM','Activity','Evidence','Start (UTC)','End (UTC)','Minutes','Segment distance (km)','Source','Source reference','Planning date (not event time)'],
 ...data.groups.flatMap(group=>group.rows.map(row=>[group.label,row.vehicle||'',row.oem||'',row.label||'',row.evidence_type||'',row.timestamp||'',row.end||row.last_observation||'',row.duration_minutes??row.observed_span_minutes??'',row.distance_km??'',row.source_field||'',row.source_reference||row.id||'',row.planning_date||'']))
 ],'trickee-visible-activity-history.csv');};
 return <Card><section aria-label="Activity and Decision History"><CardHeader><CardTitle>Activity and Decision History</CardTitle></CardHeader><CardContent className="space-y-4">
  <p className="text-xs text-text-dim">Selected vehicle · {start} to {end} · Asia/Kolkata. Activity evidence, work assumptions and application events are separate.</p>
  {!enabled?<p role="status">Select an assigned vehicle to inspect history.</p>:error?<p role="alert">{error} · No example rows have been substituted.</p>:!data?<p role="status">Loading history evidence…</p>:<>
   <button type="button" className="rounded border border-bg-border px-3 py-2 text-sm" onClick={csv}>Download visible activity CSV</button><p className="text-xs text-text-dim">Start/end use source timestamps, clipped to the selected dates. Original windows are in Sources; clipped edges are not confirmed stop boundaries. Estimated rows remain planning assumptions. The CSV includes the rows loaded below; use More to include further rows. {data.outcome_limit}</p><p className="text-xs text-text-dim">Charging period starts: {data.charging_counts.recorded_periods??'Unavailable'} · Estimated sessions: {data.charging_counts.estimated_sessions??'Unavailable'}. Counts remain separate.</p>
   <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">{[['waits','Waits'],['orders','Movement and orders'],['charging','Charging'],['nudges','Nudges']].map(([table,title])=><section key={table} aria-label={`${title} evidence`} className="space-y-3 rounded-lg border border-bg-border p-3">
    <h3 className="font-semibold">{title}</h3>{data.groups.filter(group=>group.table===table).map(group=><details key={group.id} open={group.evidence_type!=='estimated'} className="rounded border border-bg-border p-2" aria-label={group.label}>
     <summary className="cursor-pointer text-sm">{group.label} · {group.total??'Unavailable'} <span className="text-xs text-text-dim">{evidence(group.evidence_type)}</span></summary>
     {!group.available?<p className="p-2 text-xs">Source data unavailable for this vehicle and period. No replacement records were created.</p>:!group.rows.length?<p className="p-2 text-xs">No matching {group.label.toLowerCase()} records for the selected vehicle and dates.</p>:<><div className="mt-2 max-h-[360px] space-y-2 overflow-y-auto" aria-label={`${group.label} records`}>{group.rows.map(row=><EvidenceRecord key={row.id} row={row}/>)}</div>{group.has_more&&<Button type="button" size="sm" variant="outline" isLoading={paging===group.id} disabled={Boolean(paging)} onClick={()=>void more(group)}>More {group.label.toLowerCase()}</Button>}</>}
    </details>)}
   </section>)}</div>
   <details className="text-xs text-text-dim"><summary className="cursor-pointer">History coverage and limits</summary><p>{data.limits}</p><p>{data.charging_count_convention} Charging record counts include carry-in periods; the graph counts only starts.</p><p>Days without full activity/gap-interval evidence: {data.missing_interval_days}. Recording gaps remain separate from stationary activity.</p>{data.charging_coverage.map(v=><p key={v.vehicle}>{v.vehicle} · {v.oem.toUpperCase()}: {human(v.status)}. {v.reason}</p>)}</details>
  </>}
 </CardContent></section></Card>;
}
