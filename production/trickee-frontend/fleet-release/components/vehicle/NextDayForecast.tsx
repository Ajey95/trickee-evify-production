"use client";
import {useEffect,useState} from 'react';
import {fetcher} from '@/lib/api';
import {BatteryCurve,batteryTime,type BatteryPoint} from './BatteryCurve';

export type DayForecast={issued_at:string;target_at:string;points:BatteryPoint[];reserve_pct:number;minimum_soc:number;closing_soc:number;opening_basis:{type:string;observed_at:string|null;age_seconds:number|null;needs_current_reading:boolean};reasons:string[];method:string;activities:{kind:string;start:string;end:string;used_kwh:string;added_kwh:string}[];source:Record<string,unknown>;assumptions?:Record<string,string|number|null>;charging_breaks?:{enabled:boolean;meal_max_minutes:number;later_gap_max_minutes:number;target_soc:number;basis:string}};
const labels:Record<string,string>={driving:'Driving',charging:'Charging',parked:'Parking',waiting:'Waiting',break:'Rest break',inspection:'Vehicle check',work_stop:'Work stop'};
export function NextDayForecast({vehicleId,start,end}:{vehicleId:string;start:string;end:string}){
 const [opening,setOpening]=useState('');const [charger,setCharger]=useState('2.2');const [reserve,setReserve]=useState('15');
 const [breakCharging,setBreakCharging]=useState(true);
 const [applied,apply]=useState({opening:'',charger:'2.2',reserve:'15',breakCharging:true});
 const key=JSON.stringify([vehicleId,start,end,applied]);const [record,setRecord]=useState<{key:string;data:DayForecast|null;error:string}|null>(null);
 const visible=record?.key===key?record:null;
 useEffect(()=>{const controller=new AbortController();const query=new URLSearchParams({vehicle_id:vehicleId,history_start:start,history_end:end,charger_kw:applied.charger,reserve_pct:applied.reserve,charge_during_breaks:String(applied.breakCharging)});if(applied.opening!=='')query.set('opening_soc',applied.opening);
  fetcher<DayForecast>(`/fleet/planning/day/preview?${query}`,{signal:controller.signal,cache:'no-store',cacheTtlMs:0,timeoutMs:60_000}).then(result=>{if(!controller.signal.aborted)setRecord({key,data:result.success?result.data:null,error:result.success?'':result.error||'Check the starting SOC and work-history inputs.'});});return()=>controller.abort();
 },[vehicleId,start,end,applied,key]);
 const data=visible?.data;
 return <section className="f-card" aria-label="Next 24 hours battery forecast"><h3>Next 24 hours</h3><p className="f-caption">Battery forecast from this vehicle’s work history, planned driving, waiting, parking and available charging power.</p>
 <form className="f-actions" onSubmit={event=>{event.preventDefault();apply({opening,charger,reserve,breakCharging});}}><label>Starting SOC (%)<input aria-label="Forecast starting SOC" className="f-input" type="number" min="0" max="100" step="0.01" placeholder="Latest source value" value={opening} onChange={e=>setOpening(e.target.value)}/></label><label>Charger power (kW)<input aria-label="Forecast charger power" className="f-input" type="number" min="0.2" max="150" step="0.1" required value={charger} onChange={e=>setCharger(e.target.value)}/></label><label>Reserve (%)<input aria-label="Forecast reserve" className="f-input" type="number" min="5" max="50" step="1" required value={reserve} onChange={e=>setReserve(e.target.value)}/></label><label className="inline-flex items-center gap-2"><input type="checkbox" checked={breakCharging} onChange={e=>setBreakCharging(e.target.checked)}/>Charge during work breaks</label><button className="f-button" type="submit">Update forecast</button></form>
 {visible?.error?<p role="alert">{visible.error}</p>:!data?<p role="status">Calculating the next 24 hours…</p>:<>
 <p className="f-caption">{batteryTime(data.issued_at)}–{batteryTime(data.target_at)} IST</p>
 {data.charging_breaks?.enabled&&<p className="f-caption">Charging breaks planned: up to {data.charging_breaks.meal_max_minutes} min during the meal break and {data.charging_breaks.later_gap_max_minutes} min in a later work gap, toward {data.charging_breaks.target_soc}% SOC. Requires plugging in and charger access.</p>}
 {data.opening_basis.needs_current_reading&&<p className="text-sm text-accent-amber">The opening SOC comes from dated history{data.opening_basis.observed_at?` (${batteryTime(data.opening_basis.observed_at)} IST)`:''}. Enter a current SOC above to update today’s starting condition.</p>}
 <div className="f-chart-legend"><span><i style={{background:'var(--accent-teal)'}}/>SOC forecast</span><span><i style={{background:'var(--accent-amber)'}}/>Reserve</span></div>
 <BatteryCurve key={key} points={data.points} start={Date.parse(data.issued_at)} end={Date.parse(data.target_at)} forecast reserve={data.reserve_pct}/>
 <div className="f-facts"><div><strong>{data.minimum_soc.toFixed(1)}%</strong><p>Lowest SOC</p></div><div><strong>{data.closing_soc.toFixed(1)}%</strong><p>SOC after 24 hours</p></div></div>
 {data.reasons.map(reason=><p className="f-caption" key={reason}>{reason}</p>)}
 <details><summary className="cursor-pointer text-sm text-accent-teal">Forecast activity and calculation</summary><p className="f-caption mt-3">{data.method}</p><p className="f-caption">{String(data.source.forecast_distance_basis||'Own vehicle work history')}. History through {String(data.source.evidence_through||end)}; {Number(data.source.partial_history_days||0)} source days have partial coverage.</p><p className="f-caption">Planning capacity: {String(data.assumptions?.capacity_kwh??'Needs verification')} kWh · Consumption: {String(data.assumptions?.planning_wh_per_km??'Needs verification')} Wh/km · Charger power: {String(data.assumptions?.charger_kw??'Needs verification')} kW.</p><div className="f-table-scroll" role="region" tabIndex={0} aria-label="Forecast activity timeline"><table className="f-table"><thead><tr><th>Activity</th><th>Start (IST)</th><th>End (IST)</th><th>Energy used</th><th>Energy added</th></tr></thead><tbody>{data.activities.map((a,i)=><tr key={i}><td>{labels[a.kind]||'Planned activity'}</td><td>{batteryTime(a.start)}</td><td>{batteryTime(a.end)}</td><td>{Number(a.used_kwh).toFixed(3)} kWh</td><td>{Number(a.added_kwh).toFixed(3)} kWh</td></tr>)}</tbody></table></div></details>
 </>}
 </section>;
}
