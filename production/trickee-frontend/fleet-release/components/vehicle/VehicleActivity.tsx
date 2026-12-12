"use client";
import {useEffect,useState} from 'react';
import {fetcher} from '@/lib/api';
import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import {ActivityEvidence} from '@/components/activity/ActivityEvidence';
import type {ActivityDay,SourcePeriod} from '@/types/activity';
type Reply={day:ActivityDay;source_quality:Record<string,number>;provider_period:SourcePeriod;activity_revision:string;reporting_at:string};
export function VehicleActivity({vehicleId}:{vehicleId:string}){
 const workspace=activeFleetWorkspace();const [day,setDay]=useState(workspace?.data.end||'');const [data,setData]=useState<Reply|null>(null);const [error,setError]=useState('');
 useEffect(()=>{if(!day)return;const controller=new AbortController();fetcher<Reply>(`/fleet/dataset/activity/${encodeURIComponent(vehicleId)}?report_date=${day}`,{signal:controller.signal,cache:'no-store',cacheTtlMs:0}).then(result=>{if(controller.signal.aborted)return;if(result.success){setData(result.data);setError('');}else{setData(null);setError(result.error||'Activity needs verification');}});return()=>controller.abort();},[vehicleId,day]);
 if(!workspace)return null;
 return <section className="space-y-3"><label className="text-xs text-text-dim">Activity date<input aria-label="Vehicle activity date" type="date" className="ml-3 rounded border border-bg-border bg-bg-card p-2 text-text-primary" value={day} min={workspace.data.start} max={workspace.data.end} onChange={e=>setDay(e.target.value)}/></label>{error?<p role="alert">{error}</p>:data?<ActivityEvidence data={{...data.day,source_quality:data.source_quality,source_period:data.provider_period,activity_revision:data.activity_revision,reporting_at:data.reporting_at}}/>:<p className="text-sm text-text-dim">Loading vehicle activity…</p>}</section>;
}
