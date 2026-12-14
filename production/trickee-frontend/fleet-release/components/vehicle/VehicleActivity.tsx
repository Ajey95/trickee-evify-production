"use client";
import {useEffect,useState} from 'react';
import {fetcher} from '@/lib/api';
import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import {ActivityEvidence} from '@/components/activity/ActivityEvidence';
import {HourlyBatteryChart,type HourlyBattery} from './HourlyBatteryChart';
import {SocHistoryChart,type SocHistory} from './SocHistoryChart';
import type {ActivityDay,SourcePeriod} from '@/types/activity';
type Reply={day:ActivityDay;hourly_battery?:HourlyBattery;soc_history?:SocHistory;source_quality:Record<string,number>;provider_period:SourcePeriod;activity_revision:string;reporting_at:string};
export function VehicleActivity({vehicleId}:{vehicleId:string}){
 const workspace=activeFleetWorkspace();const [day,setDay]=useState(workspace?.data.end||'');const key=JSON.stringify([vehicleId,day]);const [record,setRecord]=useState<{key:string;data:Reply|null;error:string}|null>(null);
 // Retain evidence during a same-day refresh, but never show it under another day.
 const visible=record?.key===key?record:null;const data=visible?.data;const error=visible?.error;
 useEffect(()=>{if(!day)return;const controller=new AbortController();fetcher<Reply>(`/fleet/dataset/activity/${encodeURIComponent(vehicleId)}?report_date=${day}`,{signal:controller.signal,cache:'no-store',cacheTtlMs:0,timeoutMs:60_000}).then(result=>{if(controller.signal.aborted)return;setRecord({key,data:result.success?result.data:null,error:result.success?'':result.error||'Activity needs verification'});});return()=>controller.abort();},[vehicleId,day,key]);
 if(!workspace)return null;
 return <section className="space-y-3"><label className="text-xs text-text-dim">Activity date<input aria-label="Vehicle activity date" type="date" className="ml-3 rounded border border-bg-border bg-bg-card p-2 text-text-primary" value={day} min={workspace.data.start} max={workspace.data.end} onChange={e=>setDay(e.target.value)}/></label>{error?<p role="alert">{error}</p>:data?<>{data.soc_history&&<SocHistoryChart key={key} data={data.soc_history}/>}<details><summary className="cursor-pointer text-sm text-accent-teal">Battery inventory and energy calculation</summary>{data.hourly_battery&&<HourlyBatteryChart key={key} data={data.hourly_battery}/>}</details><ActivityEvidence data={{...data.day,source_quality:data.source_quality,source_period:data.provider_period,activity_revision:data.activity_revision,reporting_at:data.reporting_at}}/></>:<p className="text-sm text-text-dim">Loading vehicle activity…</p>}</section>;
}
