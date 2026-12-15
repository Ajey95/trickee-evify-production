"use client";
import {useEffect,useState} from 'react';
import {fetcher} from '@/lib/api';
import {downloadEstimateCsv} from '@/lib/finance-estimate-csv';
import {useAuth} from '../FleetAuthBridge';
import {BatteryCurve,batteryTime,type BatteryPoint,type SocReading} from './BatteryCurve';
import type {BatteryActivity} from '@/lib/battery-activity';

type Interval=BatteryActivity&{label:string;duration_minutes:number;source_count:number;source_references:string[];boundaries_confirmed:false;sources:{source:string;source_field?:string;source_values:unknown[];original_start:string;original_end:string}[]};
export type TripActivity={vehicle_id:string;vehicle:string;oem:string;trip_id:string|null;date:string;scope:'trip'|'day';start_time:number;end_time:number;points:SocReading[];curve:BatteryPoint[];intervals:Interval[];first_soc:number|null;last_soc:number|null;soc_change_pp:number|null;activity_minutes:Record<string,number>;charging_supported:boolean;recorded_charging:unknown[];inferred_charging:unknown[];soc_gaps:unknown[];source:Record<string,unknown>;exclusions:Record<string,number>;method:string;trip_window:{start:string;end:string;evidence_status:string;note:string}|null};
const evidence=(value:string)=>value==='recorded'?'Recorded':value==='inferred'?'Inferred':value==='estimated'?'Estimated':'Unknown';
const soc=(value:number|null)=>value==null?'No SOC reading':`${value.toFixed(2)}%`;
export function tripActivityCsv(data:TripActivity):(string|number)[][]{
 return [['Historical SOC and activity',data.scope],['Vehicle',data.vehicle,'OEM',data.oem,'Vehicle ID',data.vehicle_id],['Selected work allocation',data.trip_id||'No allocation selected'],['IST date',data.date,'Window start ISO',new Date(data.start_time).toISOString(),'Window end ISO',new Date(data.end_time).toISOString()],['Provider evidence cutoff',String(data.source.evidence_cutoff||'Needs verification')],['Allocation boundary evidence',data.trip_window?.evidence_status||'unknown'],['Time ISO','SOC %','Evidence','Charging evidence','Source field','Source clock'],...data.points.map(p=>[p.observed_at,p.soc??'','Recorded',p.charging||'Not established',p.source_field||'',p.source_clock||'']),['Activity','Start ISO','End ISO','Minutes','Evidence','Source count','Source references','Boundaries confirmed'],...data.intervals.map(i=>[i.label,i.start,i.end,i.duration_minutes,evidence(i.evidence_status||'unknown'),i.source_count,i.source_references.join('; '),'No']),['Method',data.method]];
}
export function TripActivityHistory({vehicleId,tripId='',day}:{vehicleId:string;tripId?:string;day:string}){
 const {status,user,reauthorizing}=useAuth();const [chosenScope,setScope]=useState<'trip'|'day'>(tripId?'trip':'day');const scope=tripId?chosenScope:'day';const [revision,refresh]=useState(0);
 const authorized=status==='authenticated'&&!reauthorizing&&['fleet_operator','trickee_admin'].includes(user?.role||'');
 const key=JSON.stringify([user?.id,user?.fleet_id,user?.role,vehicleId,tripId,day,scope,authorized]);
 const [record,setRecord]=useState<{key:string;data:TripActivity|null;error:string;loading:boolean}|null>(null);
 const visible=record?.key===key?record:null,data=visible?.data;
 useEffect(()=>{
  if(!authorized||!vehicleId||!day)return;
  const controller=new AbortController();
  setRecord(previous=>({key,data:previous?.key===key?previous.data:null,error:'',loading:true}));
  const query=new URLSearchParams({report_date:day,scope});if(tripId)query.set('trip_id',tripId);
  fetcher<TripActivity>(`/fleet/dataset/history/${encodeURIComponent(vehicleId)}?${query}`,{signal:controller.signal,cache:'no-store',cacheTtlMs:0,timeoutMs:60_000}).then(result=>{
   if(controller.signal.aborted)return;
   setRecord(previous=>({key,data:result.success?result.data:previous?.key===key?previous.data:null,error:result.success?'':result.error||'Historical activity could not be loaded.',loading:false}));
  });
  return()=>controller.abort();
 },[authorized,vehicleId,tripId,day,scope,key,revision]);
 if(!authorized)return null;
 return <section className="finance-product rounded-xl border border-bg-border p-4" aria-label="Historical trip SOC and activity">
  <div className="f-section-head"><h3>Historical SOC and activity</h3><button type="button" className="f-button" disabled={visible?.loading} onClick={()=>refresh(r=>r+1)}>Refresh history</button></div>
  <p className="f-caption">Recorded readings and evidence-supported activity. No forecast schedule or inventory curve fills historical gaps.</p>
  <div className="f-actions my-3" role="group" aria-label="Historical activity window">{tripId&&<button type="button" className="f-button" aria-pressed={scope==='trip'} onClick={()=>setScope('trip')}>Selected trip window</button>}<button type="button" className="f-button" aria-pressed={scope==='day'} onClick={()=>setScope('day')}>Full day</button></div>
  {visible?.error&&<p role="alert">{visible.error}</p>}
  {!day?<p>No usable date was supplied for this allocation.</p>:!data?<p role="status">{visible?.error?'Choose Full day or retry to inspect available history.':'Loading historical SOC and activity…'}</p>:<>
   <p className="f-caption">{data.vehicle} · {data.oem} · {batteryTime(data.start_time)}–{batteryTime(data.end_time)} IST{visible?.loading?' · Refreshing…':''}</p>
   {scope==='trip'&&<p className="f-caption">{data.trip_window?.note} Boundary timing: {evidence(data.trip_window?.evidence_status||'unknown')}.</p>}
   <div className="grid grid-cols-2 gap-3 my-4 lg:grid-cols-4">{[['First recorded SOC',soc(data.first_soc)],['Last recorded SOC',soc(data.last_soc)],['SOC net change',data.soc_change_pp==null?'Needs two readings':`${data.soc_change_pp>0?'+':''}${data.soc_change_pp.toFixed(2)} pp`],['Retained SOC readings',String(data.points.length)]].map(([label,value])=><div className="rounded-lg border border-bg-border p-3" key={label}><p className="f-caption">{label}</p><strong className="tabular-nums">{value}</strong></div>)}</div>
   {!data.points.length&&<p role="note">No qualified SOC readings in this window. Available activity evidence remains below; no battery level is invented.</p>}
   <div className="f-chart-legend"><span><i style={{background:'#4ade80'}}/>OEM-recorded charging</span><span><i style={{background:'#60a5fa'}}/>Inferred charging rise</span><span>Dashed: missing or rejected SOC intervals</span></div>
   <BatteryCurve key={key} points={data.curve} readings={data.points} activities={data.intervals} start={data.start_time} end={data.end_time} label="Historical recorded SOC and activity timeline"/>
   <div className="f-facts">{[['driving','Inferred driving'],['charging','Charging evidence'],['waiting','Stationary / reported wait'],['parked','Inferred parking'],['unknown','Activity unobserved / conflicting']].map(([kind,label])=><div key={kind}><strong>{(data.activity_minutes[kind]??0).toFixed(1)} min</strong><p>{label}</p></div>)}</div>
   <p className="f-caption">{data.charging_supported?`${data.recorded_charging.length} OEM-observed charging periods`:'OEM charging mapping unsupported'} · {data.inferred_charging.length} possible charging rises · {data.soc_gaps.length} SOC gap links. Charging does not prove a purchase or delivered energy.</p>
   <button type="button" className="f-button" onClick={()=>downloadEstimateCsv(tripActivityCsv(data),`trickee-trip-history-${data.vehicle}-${data.date}-${scope}.csv`)}>Download historical activity CSV</button>
   <details className="mt-4"><summary className="cursor-pointer text-accent-teal">Activity periods, readings and sources</summary>
    <div className="f-table-scroll mt-3" role="region" tabIndex={0} aria-label="Historical activity periods"><table className="f-table"><thead><tr><th>Activity</th><th>From (IST)</th><th>To (IST)</th><th>Minutes</th><th>Evidence</th><th>Sources</th></tr></thead><tbody>{data.intervals.map((i,index)=><tr key={index}><td>{i.label}</td><td>{batteryTime(i.start)}</td><td>{batteryTime(i.end)}</td><td>{i.duration_minutes.toFixed(2)}</td><td>{evidence(i.evidence_status||'unknown')}</td><td><details><summary>{i.source_count} source references</summary>{i.sources.map((s,j)=><p key={j}>{s.source.replaceAll('_',' ')} · {s.source_field||'Source interval'} {s.source_values?.join(', ')} · {batteryTime(s.original_start)}–{batteryTime(s.original_end)} IST</p>)}<p>Complete physical boundaries are unconfirmed.</p></details></td></tr>)}</tbody></table></div>
    <div className="f-table-scroll mt-3" role="region" tabIndex={0} aria-label="Historical SOC readings"><table className="f-table"><thead><tr><th>Observation (IST)</th><th>SOC</th><th>Charging evidence</th><th>Source</th></tr></thead><tbody>{data.points.map(p=><tr key={p.time}><td>{batteryTime(p.observed_at)}</td><td>{soc(p.soc)}</td><td>{p.charging==='recorded'?'Recorded':p.charging==='inferred'?'Inferred':'Not established'}</td><td>{p.source_field||'Provider SOC'} · {p.source_clock||'Retained observation clock'}</td></tr>)}</tbody></table></div>
    <p className="f-caption">{data.method}</p><p className="f-caption">Provider evidence cutoff: {String(data.source.evidence_cutoff||'Needs verification')}. Source readings are retained at their original timestamps.</p>
   </details>
  </>}
 </section>;
}
