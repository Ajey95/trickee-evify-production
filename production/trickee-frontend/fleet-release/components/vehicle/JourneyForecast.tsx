"use client";
import {useEffect,useState} from 'react';
import type {BatteryActivity} from '@/lib/battery-activity';
import {fetcher} from '@/lib/api';
import {downloadEstimateCsv} from '@/lib/finance-estimate-csv';
import {useAuth} from '../FleetAuthBridge';
import {MapPicker,type PickedPoint} from '../intelligence/MapPicker';
import {BatteryCurve,batteryTime,type BatteryPoint} from './BatteryCurve';

type InputValue={value:number;evidence:string;basis:string;observed_at?:string|null};
type Context={vehicle:{id:string;label:string};inputs:Record<string,InputValue>;locations:PickedPoint[];source:Record<string,unknown>;behaviour:{style:string;basis:string;attribution:string}};
type Road={route_id:string;name?:string;distance_km:number;duration_min:number;geometry:{type:string;coordinates:number[][]}|null;evidence:string;basis:string};
export type JourneyResult={version:string;calculated_at:string;evidence_status:string;vehicle:{id:string;label:string};source:Record<string,unknown>;inputs:Record<string,InputValue>;behaviour:{selected_style:string;relative_energy_factor:string;basis:string;attribution:string;method:string};model:{applied:boolean;status:string;reason:string;model_version?:string;issued_at?:string;target_at?:string};route:Road;routes:Road[];opening_soc:number;departure_soc:number;departure_at:string;arrival_at:string;arrival_soc:number;range_km:number;remaining_range_km:number;reserve_pct:number;energy_plan:{required_battery_kwh:string;journey_energy_kwh:string;capacity_kwh:string;consumption_wh_per_km:string;planning_wh_per_km:string;formula:string};points:BatteryPoint[];activities?:BatteryActivity[];charging:{applied:boolean;minutes:number;battery_kwh:number;wall_kwh:number;action:string};status:string;method:string};
export type JourneyPlanning={opening:string;style:string;setOpening:(value:string)=>void;setStyle:(value:string)=>void};
const labels:Record<string,string>={provider_recorded:'Provider recorded',estimated:'Estimated',calculated:'Calculated',user_entered:'User-entered'};
const metric=(value:number,unit:string)=>`${value.toLocaleString('en-IN',{minimumFractionDigits:1,maximumFractionDigits:2})}${unit}`;

export function journeyCsv(data:JourneyResult):(string|number)[][]{
 return [['Vehicle',data.vehicle.label],['Vehicle ID',data.vehicle.id],['Calculation',data.version],['Calculation as of',data.calculated_at],['Evidence','Estimated'],
 ['Route evidence',data.route.evidence],['Route basis',data.route.basis],['Distance km',data.route.distance_km],['Road travel minutes',data.route.duration_min],
 ['Departure ISO',data.departure_at],['Arrival ISO',data.arrival_at],['Starting SOC %',data.opening_soc],['Departure SOC %',data.departure_soc],
 ['Arrival SOC %',data.arrival_soc],['Range above reserve km',data.range_km],['Remaining range at arrival km',data.remaining_range_km],['Reserve %',data.reserve_pct],
 ['Required battery kWh',data.energy_plan.journey_energy_kwh],['Charging wall kWh',data.charging.wall_kwh],['Charging minutes',data.charging.minutes],['Charging included',String(data.charging.applied)],
 ['Style',data.behaviour.selected_style],['Relative style factor',data.behaviour.relative_energy_factor],['Model applied',String(data.model.applied)],['Model method',data.model.reason],
 ['Provider evidence cutoff',String(data.source.evidence_through||'See original source period')],
 ['Input','Value','Evidence','Original observation time','Basis'],...Object.entries(data.inputs).map(([key,input])=>[key,input.value,input.evidence,input.observed_at||'',input.basis]),
 ['Time ISO','SOC %'],...data.points.map(p=>[new Date(p.time).toISOString(),p.soc??''])];
}

function JourneyForm({context,vehicleId,start,end,planning}:{context:Context;vehicleId:string;start:string;end:string;planning:JourneyPlanning}){
 const [origin,setOrigin]=useState(context.locations[0]);const [destination,setDestination]=useState(context.locations[1]);
 const [departure,setDeparture]=useState('');const [reserve,setReserve]=useState('15');const [power,setPower]=useState('2.2');const [charging,setCharging]=useState(false);const [routeId,setRouteId]=useState('');
 const params=new URLSearchParams({vehicle_id:vehicleId,history_start:start,history_end:end,origin_lat:String(origin.lat),origin_lng:String(origin.lng),destination_lat:String(destination.lat),destination_lng:String(destination.lng),reserve_pct:reserve,charger_kw:power,style:planning.style,include_charging:String(charging)});
 if(planning.opening!=='')params.set('opening_soc',planning.opening);
 if(departure){const at=new Date(departure+'+05:30');if(Number.isFinite(at.valueOf()))params.set('departure_at',at.toISOString());}
 if(routeId)params.set('selected_route_id',routeId);
 const key=params.toString();const [submitted,submit]=useState({key,sequence:0});
 const [record,setRecord]=useState<{key:string;data:JourneyResult|null;error:string}|null>(null);const visible=record?.key===key?record:null;const data=visible?.data;
 useEffect(()=>{const controller=new AbortController();fetcher<JourneyResult>(`/fleet/planning/journey/preview?${submitted.key}`,{signal:controller.signal,cache:'no-store',cacheTtlMs:0,timeoutMs:30_000}).then(result=>{if(!controller.signal.aborted)setRecord({key:submitted.key,data:result.success?result.data:null,error:result.success?'':result.error||'Check the journey inputs and try again.'});});return()=>controller.abort();},[submitted]);
 const run=()=>submit(previous=>({key,sequence:previous.sequence+1}));
 const roads=(data?.routes||[]).flatMap(route=>route.geometry?[{route_id:route.route_id,geometry:route.geometry}]:[]);
 return <div className="space-y-4" aria-label="Journey forecast workspace">
 <form className="f-card" onSubmit={event=>{event.preventDefault();run();}}><h2>Plan arrival charge and range</h2><p className="f-caption">Dataset inputs first. Missing planning inputs use labelled estimates; enter today’s SOC for a current starting condition.</p>
 <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4 mt-4">
 <label>Starting SOC (%)<input aria-label="Journey starting SOC" className="f-input w-full" type="number" min="0" max="100" step="0.01" placeholder={String(context.inputs.opening_soc.value)} value={planning.opening} onChange={event=>planning.setOpening(event.target.value)}/></label>
 <label>Driving style<select aria-label="Journey driving style" className="f-input w-full" value={planning.style} onChange={event=>planning.setStyle(event.target.value)}><option value="history">Vehicle history · {context.behaviour.style} (Estimated)</option><option value="smooth">Smooth · planning assumption</option><option value="mixed">Mixed · planning assumption</option><option value="harsh">Harsh · planning assumption</option></select></label>
 <label>Departure/start time (IST)<input aria-label="Journey departure time" className="f-input w-full" type="datetime-local" value={departure} onChange={event=>setDeparture(event.target.value)}/></label>
 <label>Reserve (%)<input aria-label="Journey reserve" className="f-input w-full" required type="number" min="5" max="50" step="1" value={reserve} onChange={event=>setReserve(event.target.value)}/></label>
 <label>Charger power (kW)<input aria-label="Journey charger power" className="f-input w-full" required type="number" min="0.2" max="150" step="0.1" value={power} onChange={event=>setPower(event.target.value)}/></label>
 <label className="flex items-center gap-2"><input type="checkbox" checked={charging} onChange={event=>setCharging(event.target.checked)}/>Include required charging before driving</label>
 <button className="f-button self-end" type="submit">Calculate journey</button>
 </div><p className="f-caption mt-3">Starting source: {labels[context.inputs.opening_soc.evidence]||'Estimated'} · {metric(context.inputs.opening_soc.value,'%')}{context.inputs.opening_soc.observed_at?` · ${batteryTime(context.inputs.opening_soc.observed_at)} IST`:''}. {context.behaviour.attribution}</p></form>
 {visible?.error?<p role="alert">{visible.error}</p>:!data?<p role="status">{submitted.key===key?'Calculating arrival charge and range…':'Inputs changed. Calculate the journey to update the results.'}</p>:null}
 {data&&<div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Journey forecast summary">
 {[['Expected arrival SOC',metric(data.arrival_soc,'%')],['Range above reserve',metric(data.range_km,' km')],['Journey distance / travel time',`${metric(data.route.distance_km,' km')} · ${metric(data.route.duration_min,' min')}`],['Charging needed',`${metric(data.charging.wall_kwh,' kWh')} · ${data.charging.minutes} min`]].map(([label,value])=><section className="f-card min-w-0" key={label}><p className="f-caption">{label}</p><p className="text-2xl font-semibold tabular-nums">{value}</p><p className="f-caption">Estimated</p></section>)}
 </div>}
 <div className="grid gap-4 2xl:grid-cols-2"><section className="f-card min-w-0">{data?<><div className="f-section-head"><h2>{data.status==='within_planning_budget'?'Within the planned battery budget':data.status==='intermediate_charge_required'?'Intermediate charging needed':'Charge before this journey'}</h2><span className="f-seed-label">Estimated</span></div>
 <p>Departure {batteryTime(data.departure_at)} IST · Arrival {batteryTime(data.arrival_at)} IST · Range above reserve at arrival {metric(data.remaining_range_km,' km')}.</p>
 {data.charging.applied&&<p className="f-caption">The graph includes {data.charging.minutes} minutes of charging before driving. Departure and arrival include that delay; charger access is assumed.</p>}
 <p className="f-caption">{data.route.evidence==='estimated'?'Estimated route distance and time; road geometry is awaiting confirmation.':'Road-network distance; travel time and battery use are estimates without live traffic.'} {data.model.applied?'Trained model assists the qualified short-term portion; vehicle history covers later travel.':'Vehicle-history energy estimate.'}</p>
 <BatteryCurve points={data.points} start={data.points[0].time} end={data.points.at(-1)!.time} forecast reserve={data.reserve_pct} activities={data.activities} label="Journey SOC and arrival forecast"/>
 <button className="f-button" type="button" onClick={()=>downloadEstimateCsv(journeyCsv(data),`trickee-journey-${vehicleId}.csv`)}>Download journey CSV</button>
 </>:<p className="f-caption">The journey graph will appear after calculation.</p>}</section>
 <section className="f-card min-w-0"><h2>Start, destination and road route</h2><p className="f-caption">Initial markers are estimated planning locations, not the vehicle’s current GPS. Change them to the journey you want to evaluate.</p><MapPicker origin={origin} destination={destination} onOriginChange={point=>{setOrigin(point);setRouteId('');}} onDestinationChange={point=>{setDestination(point);setRouteId('');}} vehicleId={vehicleId} presets={context.locations} roadRoutes={roads} selectedRouteId={data?.route.route_id} actionLabel="Calculate journey" compact/></section>
 </div>
 {data&&<>
 {data.routes.length>1&&<div className="f-actions" role="group" aria-label="Journey road alternatives">{data.routes.map((route,index)=><button className="f-button" type="button" key={route.route_id} aria-pressed={data.route.route_id===route.route_id} onClick={()=>{setRouteId(route.route_id);const query=new URLSearchParams(key);query.set('selected_route_id',route.route_id);submit(previous=>({key:query.toString(),sequence:previous.sequence+1}));}}>Road option {index+1} · {metric(route.distance_km,' km')}</button>)}</div>}
 <details className="f-card"><summary className="cursor-pointer">Calculation, driving style and sources</summary><p className="f-caption mt-3">{data.method}</p><p className="f-caption">{data.behaviour.method} Relative style factor: {data.behaviour.relative_energy_factor}.</p><p className="f-caption">{data.model.reason} {data.model.model_version?`Model: ${data.model.model_version}.`:''}</p><p className="f-caption">{data.energy_plan.formula}</p><p className="f-caption">Provider evidence through {String(data.source.evidence_through||'the original retained source period')}. Calculation as of {batteryTime(data.calculated_at)} IST.</p>
 <div className="f-table-scroll" role="region" aria-label="Journey calculation inputs" tabIndex={0}><table className="f-table"><thead><tr><th>Input</th><th>Value</th><th>Evidence</th><th>Source</th></tr></thead><tbody>{Object.entries(data.inputs).map(([name,input])=><tr key={name}><td>{name.replaceAll('_',' ')}</td><td>{input.value.toFixed(2)}</td><td>{labels[input.evidence]||'Estimated'}</td><td>{input.basis}{input.observed_at?` · ${batteryTime(input.observed_at)} IST`:''}</td></tr>)}</tbody></table></div></details>
 </>}
 </div>;
}

export function JourneyForecast({vehicleId,start,end,planning}:{vehicleId:string;start:string;end:string;planning:JourneyPlanning}){
 const auth=useAuth();const allowed=auth.status==='authenticated'&&!auth.reauthorizing;const scope=JSON.stringify([vehicleId,start,end,auth.status,auth.reauthorizing,auth.user?.id,auth.user?.role,auth.user?.fleet_id]);
 const [record,setRecord]=useState<{scope:string;data:Context|null;error:string}|null>(null);
 const visible=allowed&&record?.scope===scope?record:null;
 useEffect(()=>{if(!allowed)return;const controller=new AbortController();const query=new URLSearchParams({vehicle_id:vehicleId,start,end});fetcher<Context>(`/fleet/planning/journey/context?${query}`,{signal:controller.signal,cache:'no-store',cacheTtlMs:0,timeoutMs:30_000}).then(result=>{if(!controller.signal.aborted)setRecord({scope,data:result.success?result.data:null,error:result.success?'':result.error||'Journey inputs could not be loaded. Retry this vehicle.'});});return()=>controller.abort();},[allowed,vehicleId,start,end,scope]);
 return visible?.error?<p role="alert">{visible.error}</p>:visible?.data?<JourneyForm key={scope} context={visible.data} vehicleId={vehicleId} start={start} end={end} planning={planning}/>:<p role="status">Loading vehicle planning inputs…</p>;
}
