"use client";
import {useFinance} from './FinanceWorkspace';
import {useFinanceRead} from '@/hooks/useFinanceRead';
import {amount,day,Disclosure,DataChart} from './dealer';

type Plan={comparison_routes?:{route_km:string;arrival_soc:string|null;source:string}[];status:string;source:string|null;mode:string;as_of:string;planning_soc:string|null;range_km:string|null;arrival_soc:string|null;fallback_used:boolean;reasons:string[];formula:string;capacity_kwh:string;consumption_wh_per_km:string;planning_wh_per_km:string;required_battery_kwh:string;route_km:string;reserve_pct:string;energy_margin_pct:string;context:{consumption_source:string;consumption_start:string;consumption_end:string};charge:{action:string;target_soc?:string;wall_kwh?:string;estimated_cost:string|null;unit_price?:string;price_source?:string;price_basis?:string;price_checked_on?:string;station?:string}};
const sourceLabels:Record<string,string>={soc_ensemble:'SOC ensemble',soc_guarded:'Guarded SOC fallback',measured_bms:'Measured BMS SOC',seeded_inventory:'Estimated battery inventory'};
const value=(v:string|null|undefined,unit:string)=>v==null?'Needs verification':`${Number(v).toLocaleString('en-IN',{maximumFractionDigits:2})}${unit}`;
export function SocEnergyPlanning({assetId,vehicleId,routeKm=10,reserve=15,end:periodEnd,comparisonRoutes=[]}:{comparisonRoutes?:{name:string;km:number|string}[];assetId?:string;vehicleId?:string;routeKm?:number;reserve?:number;end?:string}){
 const {partnerId,end,revision}=useFinance();const params=new URLSearchParams({route_km:String(routeKm),reserve_pct:String(reserve)});const last=periodEnd||end;if(last)params.set('end',last);comparisonRoutes.slice(0,8).forEach(r=>params.append('comparison_km',String(r.km)));
 if(vehicleId)params.set('vehicle_id',vehicleId);else if(assetId&&partnerId){params.set('asset_id',assetId);params.set('partner_id',partnerId);}
 const path=vehicleId?`/fleet/energy-plan?${params}`:assetId&&partnerId?`/finance/energy-plan?${params}`:null;
 const {data,error}=useFinanceRead<Plan>(path,revision);const action=data?.charge.action;
 return <section className="f-card" aria-label="SOC range and charging plan"><div className="f-section-head"><h3>Range & charging outlook</h3>{data&&<span className="f-seed-label">{sourceLabels[data.source||'']||'Source unavailable'}</span>}</div>
 {error?<p role="alert">{error}</p>:!data?<p role="status">Checking battery evidence…</p>:<>
 <p className="f-caption">{data.mode==='archived_replay'?'Archived replay + estimated energy budget':data.mode==='live'?'SOC forecast outlook':'Dated planning estimate'} · {data.as_of?new Date(data.as_of).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'}):'No usable reading'}</p>
 <div className="f-metrics"><div><small>Planning SOC</small><strong className="f-money">{value(data.planning_soc,'%')}</strong></div><div><small>Range above reserve</small><strong className="f-money">{value(data.range_km,' km')}</strong></div><div><small>Arrival charge</small><strong className="f-money">{value(data.arrival_soc,'%')}</strong></div></div>
 <p><strong>{action==='enough_for_trip'?'Enough estimated charge for this trip':action==='charge_before_trip'?`Charge to ${value(data.charge.target_soc,'%')} before this trip`:action==='split_trip'?'Plan an intermediate charge or a shorter leg':'Battery evidence needs verification'}</strong></p>
 {data.charge.wall_kwh&&<p className="f-caption">Charging energy {value(data.charge.wall_kwh,' kWh')} · {data.charge.estimated_cost==null?'Tariff needs verification':`Estimated budget ${amount(data.charge.estimated_cost,'INR')}`}</p>}
 {comparisonRoutes.length>0 && data.comparison_routes && <DataChart title="Arrival charge by route" unit="% · same SOC source" yDomain={[0,100]} data={data.comparison_routes.map((r,i)=>({label:comparisonRoutes[i]?.name||`${r.route_km} km`,value:r.arrival_soc==null?null:Number(r.arrival_soc)}))} />}
 <p className="f-caption">Planning only. This does not approve a route or start charging.</p>
 <Disclosure title="Source & calculation"><p>Source: {sourceLabels[data.source||'']||'Unavailable'}. {!data.source?'No usable source.':data.fallback_used?'Fallback used.':data.source==='soc_ensemble'?'Primary model used.':'Dated source used.'}</p>{data.reasons.map((r,i)=><p key={i}>{r}</p>)}<p>{data.formula}</p><p>Capacity {value(data.capacity_kwh,' kWh')} · Consumption {value(data.consumption_wh_per_km,' Wh/km')} · {data.energy_margin_pct}% energy margin · {data.reserve_pct}% reserve.</p><p>{data.context.consumption_source} · {day(data.context.consumption_start)}–{day(data.context.consumption_end)}.</p>{data.charge.price_basis&&<p>{data.charge.price_basis}. {data.charge.station} · {value(data.charge.unit_price,' INR/kWh')} · checked {day(data.charge.price_checked_on)}. {data.charge.price_source&&<a href={data.charge.price_source} target="_blank" rel="noopener noreferrer">Published price ↗</a>}</p>}</Disclosure>
 </>}
 </section>;
}
