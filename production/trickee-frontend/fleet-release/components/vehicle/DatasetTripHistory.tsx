"use client";
import {useEffect,useState,useCallback} from 'react';
import dynamic from 'next/dynamic';
import {fetcher} from '@/lib/api';
import {downloadEstimateCsv} from '@/lib/finance-estimate-csv';
import {useAuth} from '../FleetAuthBridge';
import {BatteryCurve,batteryTime} from './BatteryCurve';
import type {TripActivity} from './TripActivityHistory';
import {TripHistoryTable} from '../driver/TripHistoryTable';

const TripRouteMap=dynamic(()=>import('../map/TripRouteMap').then(m=>m.TripRouteMap),{ssr:false});

type Reply={revision:string;date:string;vehicle:{id:string;code:string;model:string};trips:any[];traces:Record<string,any>;charging_stops:any[];station_candidates?:any[];history:TripActivity;total_distance_km:number;qualified_points:number;unmapped_trips:number;source:Record<string,unknown>;daily_distance?:{km:string;basis:string;partial_coverage:boolean}|null;method:string};
export function datasetTripCsv(data:Reply):(string|number)[][]{
 return [['Vehicle',data.vehicle.code,'IST date',data.date,'Revision',data.revision],['Provider cutoff',String(data.source.evidence_cutoff||'Needs verification')],['Trip','Start ISO','End ISO','Origin latitude','Origin longitude','Destination latitude','Destination longitude','Distance km','Distance basis','Minutes','Start SOC %','End SOC %','Boundary evidence'],...data.trips.map(t=>[t.id,t.started_at,t.ended_at,t.origin?.lat??'',t.origin?.lng??'',t.destination?.lat??'',t.destination?.lng??'',t.distance_km,t.distance_basis,t.moving_minutes,t.soc_start??'',t.soc_end??'','Inferred']),['Charging','Start ISO','End ISO','Minutes','Evidence','Latitude','Longitude','Trip ID','Scope','First SOC %','Last SOC %','Station visit'],...data.charging_stops.map(c=>[c.id,c.start,c.end,c.duration_minutes,c.evidence_status,c.location?.lat??'',c.location?.lng??'',c.trip_id??'',c.scope??'',c.soc_start??'',c.soc_end??'','Unconfirmed']),['Method',data.method]];
}
export function DatasetTripHistory({vehicleId,day}:{vehicleId:string;day:string}){
 const {status,user,reauthorizing}=useAuth();const authorized=status==='authenticated'&&!reauthorizing&&['fleet_operator','trickee_admin'].includes(user?.role||'');
 const key=JSON.stringify([user?.id,user?.fleet_id,user?.role,vehicleId,day,authorized]);
 const [record,setRecord]=useState<{key:string;data:Reply|null;error:string}|null>(null);const [revision,refresh]=useState(0);const [selected,setSelected]=useState<any>(null);const [scope,setScope]=useState<'day'|'trip'>('day');const [showCharging,setShowCharging]=useState(false);
 const data=record?.key===key?record.data:null;const error=record?.key===key?record.error:'';
 useEffect(()=>{if(!authorized||!vehicleId||!day)return;const controller=new AbortController();setRecord(null);setSelected(null);setShowCharging(false);
  fetcher<Reply>(`/fleet/dataset/trip-replay/${encodeURIComponent(vehicleId)}?report_date=${encodeURIComponent(day)}`,{signal:controller.signal,cache:'no-store',cacheTtlMs:0,timeoutMs:60000}).then(result=>{if(!controller.signal.aborted)setRecord({key,data:result.success?result.data:null,error:result.success?'':result.error||'Trip history could not load.'});});
  return()=>controller.abort();
 },[authorized,vehicleId,day,key,revision]);
 const select=useCallback((trip:any)=>setSelected(trip),[]);
 if(!authorized)return null;
 if(!data)return <div className="rounded-xl border border-bg-border p-5"><p role={error?'alert':'status'}>{error||'Loading dataset trips and routes…'}</p>{error&&<button className="f-button" onClick={()=>refresh(n=>n+1)}>Retry trips</button>}</div>;
 const history=data.history;const active=scope==='trip'&&selected;const start=active?new Date(selected.started_at).getTime():history.start_time,end=active?new Date(selected.ended_at).getTime():history.end_time;
 const points=history.points.filter(p=>p.time>=start&&p.time<=end);const activities=history.intervals.filter(i=>new Date(i.start).getTime()<end&&new Date(i.end).getTime()>start);
 return <section className="space-y-4" aria-label="Dataset trip history">
  <div className="finance-product rounded-xl border border-bg-border p-4">
   <div className="f-section-head"><h3>Trip and day activity</h3><button className="f-button" onClick={()=>downloadEstimateCsv(datasetTripCsv(data),`trickee-dataset-trips-${data.vehicle.code}-${day}.csv`)}>Download trip CSV</button></div>
   <div className="f-facts">{[['Movement trips',String(data.trips.length)],['Segment distance',`${data.total_distance_km.toFixed(2)} km`],['Location samples',String(data.qualified_points)],['Charging periods',String(data.charging_stops.length)]].map(([label,value])=><div key={label}><strong>{value}</strong><p>{label}</p></div>)}</div>
   <div className="f-actions my-3" role="group" aria-label="Trip chart window"><button className="f-button" aria-pressed={scope==='day'} onClick={()=>setScope('day')}>Full day</button><button className="f-button" disabled={!selected} aria-pressed={scope==='trip'} onClick={()=>setScope('trip')}>Selected trip</button></div>
   <p className="f-caption">{data.vehicle.code} · {day} · {batteryTime(start)}–{batteryTime(end)} IST</p>
   {points.length?<BatteryCurve key={`${key}:${scope}:${selected?.id||''}`} points={points} activities={activities} start={start} end={end} connectReadings label="Trip and day SOC activity"/>:<p className="py-5 text-sm">No source SOC readings in this window. Route and movement evidence remain below.</p>}
   <details className="mt-3 text-sm"><summary className="cursor-pointer text-accent-teal">Sources and trip calculation</summary><p>{data.method}</p><p>SOC uses original dataset values; connecting lines interpolate between samples. Unknown intervals are retained in source details. No forecast values or new locations fill history.</p>{data.daily_distance&&<p>Daily qualified distance: {Number(data.daily_distance.km).toFixed(2)} km. Movement segment total: {data.total_distance_km.toFixed(2)} km. Difference outside these trip windows: {(Number(data.daily_distance.km)-data.total_distance_km).toFixed(2)} km. {data.daily_distance.basis}</p>}<p>Evidence cutoff: {String(data.source.evidence_cutoff)}. {data.unmapped_trips} trips have insufficient location samples. Revision: {data.revision}.</p></details>
  </div>
  <div className="rounded-xl border border-bg-border p-4">
   <button className="f-button" aria-expanded={showCharging} disabled={!data.charging_stops.length} onClick={()=>setShowCharging(value=>!value)}>Full-day charging locations ({data.charging_stops.length})</button>
   {showCharging&&<TripRouteMap trip={null} trace={{dataset_movement:true,day_charging:true,charging_stops:data.charging_stops,nearby_stations:data.station_candidates,method:data.method}}/>}
  </div>
  {!data.trips.length?<p className="rounded-xl border border-bg-border p-5">No supported movement trips for this date. Select another day to inspect its dataset activity.</p>:<TripHistoryTable key={key} trips={data.trips} traceByTrip={data.traces} onSelectedTrip={select}/>}
 </section>;
}
