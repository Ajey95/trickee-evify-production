"use client";
import {useEffect,useRef,useState} from 'react';
import {Bar,BarChart,CartesianGrid,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts';
import {Card,CardContent,CardHeader,CardTitle} from '@/fleet-release/components/ui/Card';
import {Button} from '@/fleet-release/components/ui/Button';
import {useAuth} from '@/fleet-release/components/FleetAuthBridge';
import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import {fetcher} from '@/lib/api';
import type {ChargingActivity,ChargingDay,ChargingRecord} from '@/fleet-release/types/charging-activity';

type Report={workspace_fingerprint?:string;period?:{start:string;end:string};charging_activity?:ChargingActivity;charging_decisions?:{name:string;value:number}[]};
const count=(value:number|null|undefined)=>value==null?'Unavailable':value.toLocaleString('en-IN');
const clock=(at?:string|null)=>at?new Date(at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'}):'Not recorded';
const minutes=(value:number|string|null|undefined)=>value==null?'Needs verification':`${Number(value).toLocaleString('en-IN',{maximumFractionDigits:2})} min`;
const coverageLabel=(value:string)=>({charging_observed:'Charging observed',no_charging_observed:'No charging observed in available records',no_valid_observations:'No usable observations in this range',unavailable:'Charging data unavailable'}[value]||'Needs verification');
const boundaryLabel=(value?:string)=>({non_charging_status:'Adjacent non-charging status',excessive_gap:'Observation gap exceeded the limit',unplaced_clock_gap:'Untimed source gap',unknown_or_conflicting_status:'Unknown or conflicting observation',source_edge_or_cutoff:'Source edge or evidence cutoff'}[value||'']||'Not established');

export function RecordFacts({record,compact=false}:{record:ChargingRecord;compact?:boolean}){
 const observed=record.evidence_type==='provider_recorded';
 return <article className="space-y-1 rounded-lg border border-bg-border p-3 text-xs" aria-label={`${observed?'Recorded period':'Estimated session'} ${record.vehicle}`}>
  <p className="font-semibold">{record.vehicle} · {record.oem.toUpperCase()}</p>
  <p>{observed?'Provider recorded status period':'Estimated ledger session'}</p>
  <p>Source: {record.source_field} = {observed?record.source_values?.map(v=>String(v)).join(', '):record.source_value}</p>
  {observed?<>
   <p>First charging observation: {clock(record.first_observation)} IST</p><p>Last charging observation: {clock(record.last_observation)} IST</p>
   <p>Observed span: {minutes(record.observed_span_seconds==null?null:record.observed_span_seconds/60)} · {count(record.sample_count)} unique samples{!compact&&record.raw_sample_count!=null?` (${count(record.raw_sample_count)} source rows)`:''}</p>
   <p>Largest internal gap: {record.max_internal_gap_seconds==null?'Single observation':`${record.max_internal_gap_seconds} s`} · Limit {record.max_gap_seconds} s</p>
   <p>Physical session boundaries unconfirmed. {record.boundary_status==='status_changes_bracketed'?'Status changes are bracketed by non-charging observations.':'Observed boundaries are incomplete.'}</p>
   {!compact&&<><p>Before: {boundaryLabel(record.start_boundary?.reason)}{record.start_boundary?.gap_seconds!=null?` · ${record.start_boundary.gap_seconds} s`:''}</p><p>After: {boundaryLabel(record.end_boundary?.reason)}{record.end_boundary?.gap_seconds!=null?` · ${record.end_boundary.gap_seconds} s`:''}</p><p>Counted once on {record.count_date} IST{record.counted_in_range===false?' · Starts outside the selected range; not counted again.':''}</p></>}
  </>:<>
   <p>Estimated start: {clock(record.estimated_start)} IST</p><p>Estimated end: {clock(record.estimated_end)} IST</p>
   <p>Estimated span: {minutes(record.estimated_duration_minutes)}</p><p>Charging observations, sample count and gaps: not recorded for this estimate. Boundaries are assumed.</p>
  </>}
  {!compact&&<details><summary className="cursor-pointer">Source reference</summary><p>{record.source_file||'Existing modelled charging ledger'} {record.source_reference||''}</p>{record.source_sha256&&<p className="break-all">SHA-256: {record.source_sha256}</p>}{record.source_row_ranges&&<p>Original row ordinals: {record.source_row_ranges.map(([a,b])=>a===b?String(a):`${a}–${b}`).join(', ')}</p>}{record.source_clock&&<p>Observation clock: {record.source_clock}</p>}</details>}
 </article>;
}

export function ChargingActivityChart({report,loading=false,className='',lockedVehicleId}:{report?:Report|null;loading?:boolean;className?:string;lockedVehicleId?:string}){
 const auth=useAuth();const workspace=activeFleetWorkspace();
 const permitted=auth.status==='authenticated'&&!auth.reauthorizing&&Boolean(workspace)&&['fleet_operator','trickee_admin'].includes(auth.user?.role||'');
 const accepted=permitted&&report?.workspace_fingerprint===workspace?.fingerprint;
 const [choice,setVehicle]=useState('');const vehicle=lockedVehicleId??choice;const [focusDate,setFocusDate]=useState('');const [visibleRows,setVisibleRows]=useState(20);
 const details=useRef<HTMLDetailsElement>(null);
 const period=accepted?report?.period:undefined;
 const scope=JSON.stringify([auth.user?.id,auth.user?.role,auth.user?.fleet_id,workspace?.fingerprint,period,vehicle]);
 const [filtered,setFiltered]=useState<{scope:string;data:ChargingActivity|null;error:string}|null>(null);
 const validVehicle=!vehicle||workspace?.data.vehicles.some(v=>v.vehicle_id===vehicle);
 useEffect(()=>{
  if(lockedVehicleId!==undefined||!accepted||!vehicle||!validVehicle||!period)return;
  const controller=new AbortController();
  const query=new URLSearchParams({start:period.start,end:period.end,vehicle_id:vehicle});
  fetcher<ChargingActivity>('/fleet/dataset/charging-activity?'+query,{signal:controller.signal,cacheTtlMs:0,cache:'no-store'})
   .then(result=>{if(!controller.signal.aborted)setFiltered({scope,data:result.success?result.data:null,error:result.success?'':result.error||'Charging evidence could not load'});}).catch(()=>{if(!controller.signal.aborted)setFiltered({scope,data:null,error:'Charging evidence could not load'});});
  return()=>controller.abort();
 },[accepted,vehicle,validVehicle,period,scope,report,lockedVehicleId]);
 const data=accepted&&validVehicle?(lockedVehicleId!==undefined?report?.charging_activity:vehicle?(filtered?.scope===scope?filtered.data:null):report?.charging_activity):null;
 const error=vehicle&&filtered?.scope===scope?filtered.error:'';
 // Older ledger readers can still display their explicitly estimated series without inventing observations.
 const series:ChargingDay[]=data?.series||(accepted&&(!vehicle||lockedVehicleId!==undefined)?(report?.charging_decisions||[]).map(row=>({date:row.name,recorded_periods:null,estimated_sessions:row.value})):[]);
 const records=data?[...data.recorded_periods,...data.estimated_sessions]:[];
 const focused=data?.series.find(day=>day.date===focusDate);
 const focusedIds=new Set([...(focused?.recorded_ids||[]),...(focused?.continuing_ids||[]),...(focused?.estimated_ids||[])]);
 const shown=records.filter(r=>!focusDate||focusedIds.has(r.id));
 const chooseDate=(row:ChargingDay)=>{setFocusDate(row.date);if(details.current)details.current.open=true;};
 return <Card className={className}><section aria-label="Charging Activity">
  <CardHeader><CardTitle>Charging Activity</CardTitle></CardHeader>
  <CardContent className="space-y-4">
   {accepted&&lockedVehicleId===undefined&&<label className="block text-xs text-text-dim">Charging vehicle<select aria-label="Charging vehicle" value={vehicle} onChange={event=>setVehicle(event.target.value)} className="mt-1 h-10 w-full rounded border border-bg-border bg-bg-primary px-2 text-text-primary"><option value="">All fleet vehicles</option>{workspace?.data.vehicles.map(v=><option key={v.vehicle_id} value={v.vehicle_id}>{v.source_vehicle||v.vehicle_code} · {v.oem.toUpperCase()}</option>)}</select></label>}
   <ul aria-label="Charging activity legend" className="flex flex-wrap gap-4 text-xs"><li><span className="mr-2 inline-block h-3 w-3 bg-accent-teal"/>Recorded charging periods</li><li><span className="mr-2 inline-block h-3 w-3 border-2 border-dashed border-accent-amber"/>Estimated charging sessions</li></ul>
   {loading||(!data&&Boolean(vehicle)&&!error&&accepted&&lockedVehicleId===undefined)?<p role="status">Loading charging activity…</p>:error?<p role="alert">{error}</p>:<>
    {data&&<><dl className="grid grid-cols-2 gap-3 text-sm"><div><dt className="text-xs text-text-dim">Observed period starts</dt><dd className="font-semibold">{count(data.totals.recorded_periods)}</dd></div><div><dt className="text-xs text-text-dim">Estimated ledger sessions</dt><dd className="font-semibold">{count(data.totals.estimated_sessions)}</dd></div></dl><p className="text-xs text-text-dim">{data.period.start} to {data.period.end} · Asia/Kolkata · Recorded coverage: {data.totals.recorded_available_vehicles}/{data.totals.selected_vehicles} vehicles. Counts remain separate.</p></>}
    {series.length?<div role="group" aria-label="Recorded and estimated charging counts" className="h-[280px]"><ResponsiveContainer width="100%" height="100%"><BarChart data={series} barSize={24} barGap={6} margin={{top:12,right:12,left:0,bottom:10}}>
     <CartesianGrid stroke="var(--bg-border)" vertical={false}/><XAxis dataKey="date" tick={{fill:'var(--text-dim)',fontSize:11}} minTickGap={24} tickFormatter={value=>new Date(value+'T12:00:00+05:30').toLocaleDateString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short'})}/><YAxis allowDecimals={false} width={40} tick={{fill:'var(--text-dim)',fontSize:11}}/>
     <Tooltip cursor={false} content={({active,payload})=>{
      const day=payload?.[0]?.payload as ChargingDay|undefined;if(!active||!day)return null;
      const ids=[...(day.recorded_ids||[]),...(day.continuing_ids||[]),...(day.estimated_ids||[])];const preview=ids.slice(0,2).map(id=>records.find(r=>r.id===id)).filter((r):r is ChargingRecord=>Boolean(r));
      return <div className="max-w-[310px] space-y-2 rounded-lg border border-bg-border bg-bg-card p-3 text-xs text-text-primary"><p>{day.date} IST</p><p>Recorded charging periods: {count(day.recorded_periods)}</p><p>Estimated charging sessions: {count(day.estimated_sessions)}</p><p>Recorded coverage: {day.recorded_available_vehicles??0}/{day.selected_vehicles??data?.totals.selected_vehicles??0} vehicles</p>{preview.map(r=><RecordFacts key={r.id} record={r} compact/>)}{ids.length>2&&<p>Showing 2 of {ids.length} records. Tap a bar or use the record list for all details.</p>}</div>;
     }}/>
     <Bar dataKey="recorded_periods" name="Recorded charging periods" fill="var(--accent-teal)" maxBarSize={24} isAnimationActive={false} onClick={(entry:any)=>entry?.payload&&chooseDate(entry.payload)}/>
     <Bar dataKey="estimated_sessions" name="Estimated charging sessions" fill="var(--accent-amber)" fillOpacity={0.35} stroke="var(--accent-amber)" strokeDasharray="3 2" maxBarSize={24} isAnimationActive={false} onClick={(entry:any)=>entry?.payload&&chooseDate(entry.payload)}/>
    </BarChart></ResponsiveContainer></div>:<p role="status">Charging evidence needs verification.</p>}
    <p className="text-xs text-text-dim">Recorded series means observed charging-status periods, not complete physical sessions. Unavailable dates stay blank; zero means no new period starts were observed in the available records.</p>
    {data?<details ref={details} className="space-y-3 text-xs text-text-dim"><summary className="cursor-pointer">Charging records & sources</summary>
     <p>{data.count_convention}</p><p>{data.limitation}</p>
     <div className="max-h-[230px] space-y-2 overflow-y-auto" aria-label="Charging evidence coverage">{data.vehicles.map(v=><div key={v.vehicle_id} className="rounded border border-bg-border p-2"><strong>{v.vehicle} · {v.oem.toUpperCase()}</strong><p>{coverageLabel(v.status)}. {v.reason}</p><p>{v.source_field||'Source field needs verification'} · {v.source_clock||'Clock mapping unavailable'}</p><p>{count(v.valid_observations)} valid status observations · {count(v.charging_observations)} charging observations in range.</p>{v.max_gap_seconds!=null&&<p>Median source cadence: {v.median_cadence_seconds??'unknown'} s · Maximum grouping gap: {v.max_gap_seconds} s.</p>}<p>Original evidence cutoff: {clock(v.evidence_cutoff)} IST.</p>{v.status==='no_charging_observed'&&<p>No positive readings in the available records does not prove the vehicle never charged.</p>}</div>)}</div>
     <label className="block">Record date<select aria-label="Charging record date" value={focusDate} onChange={e=>setFocusDate(e.target.value)} className="ml-2 rounded border border-bg-border bg-bg-primary p-2 text-text-primary"><option value="">All selected dates</option>{data.series.map(day=><option key={day.date} value={day.date}>{day.date}</option>)}</select></label>
     <div className="overflow-x-auto"><table className="w-full text-left"><caption className="text-left">Daily counts · unknown recorded values are not zero</caption><thead><tr><th>Date (IST)</th><th>Recorded periods</th><th>Estimated sessions</th></tr></thead><tbody>{data.series.map(day=><tr key={day.date}><td>{day.date}</td><td>{count(day.recorded_periods)}</td><td>{count(day.estimated_sessions)}</td></tr>)}</tbody></table></div>
     <p>{shown.length} record details match this date filter. Continuing periods outside the start-date count are marked individually.</p>
     <div className="max-h-[450px] space-y-3 overflow-y-auto" aria-label="Charging record list">{shown.slice(0,visibleRows).map(r=><RecordFacts key={r.id} record={r}/>)}</div>
     {shown.length>visibleRows&&<Button type="button" size="sm" variant="outline" onClick={()=>setVisibleRows(n=>n+20)}>Show 20 more charging records</Button>}
     <details><summary className="cursor-pointer">Grouping method</summary>{data.vehicles.filter(v=>v.gap_rule).slice(0,1).map(v=><p key={v.vehicle_id}>{v.gap_rule}</p>)}<p>Conflicting or missing status observations split periods. Source-file hashes and row ordinals identify the retained evidence; no routing, purchase or recommendation event is inferred.</p></details>
    </details>:<p className="text-xs text-text-dim">The older report only supplies estimated ledger counts. Recorded source mapping and detailed observations are unavailable.</p>}
   </>}
  </CardContent>
 </section></Card>;
}
