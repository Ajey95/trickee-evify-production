"use client";
import {useFinance} from './FinanceWorkspace';
import {useFinanceRead} from '@/hooks/useFinanceRead';
import {amount,DataChart} from './dealer';

type Plan={comparison_routes?:{route_km:string;arrival_soc:string|null;source:string}[];status:string;source:string|null;mode:string;as_of:string;planning_soc:string|null;range_km:string|null;arrival_soc:string|null;fallback_used:boolean;reasons:string[];capacity_kwh:string;consumption_wh_per_km:string;planning_wh_per_km:string;required_battery_kwh:string;route_km:string;reserve_pct:string;energy_margin_pct:string;context:{consumption_source:string;consumption_start:string;consumption_end:string};charge:{action:string;target_soc?:string;wall_kwh?:string;estimated_cost:string|null;unit_price?:string;price_source?:string;price_basis?:string;price_checked_on?:string;station?:string}};
const sourceLabels:Record<string,string>={soc_ensemble:'SOC ensemble',soc_guarded:'Guarded SOC fallback',measured_bms:'Measured BMS SOC',seeded_inventory:'Estimated battery inventory'};
const value=(v:string|null|undefined,unit:string)=>v==null?'Needs verification':`${Number(v).toLocaleString('en-IN',{maximumFractionDigits:2})}${unit}`;
export function SocEnergyPlanning({assetId,vehicleId,routeKm=10,end:periodEnd,comparisonRoutes=[]}:{comparisonRoutes?:{name:string;km:number|string}[];assetId?:string;vehicleId?:string;routeKm?:number;end?:string}){
 const {partnerId,end,revision}=useFinance();const params=new URLSearchParams({route_km:String(routeKm),reserve_pct:'10'});const last=periodEnd||end;if(last)params.set('end',last);comparisonRoutes.slice(0,8).forEach(r=>params.append('comparison_km',String(r.km)));
 if(vehicleId)params.set('vehicle_id',vehicleId);else if(assetId&&partnerId){params.set('asset_id',assetId);params.set('partner_id',partnerId);}
 const path=vehicleId?`/fleet/energy-plan?${params}`:assetId&&partnerId?`/finance/energy-plan?${params}`:null;
 const {data,error}=useFinanceRead<Plan>(path,revision);const action=data?.charge.action;
 // Illustrative wait scenario only. Actual charger power is unknown.
 const start=Number(data?.planning_soc);
 const arrival=Number(data?.arrival_soc);
 const exampleGainPoints=1.95;
 const gain=Math.min(exampleGainPoints,95-start);
 const optional=action==='enough_for_trip' && start>arrival && gain>0 && arrival>=10 && Number(data?.route_km)>0;
 return <section className="f-card" aria-label="SOC range and charging plan"><div className="f-section-head"><h3>Range & charging outlook</h3>{data&&<span className="f-seed-label">{sourceLabels[data.source||'']||'Needs verification'}</span>}</div>
 {error?<p role="alert">{error}</p>:!data?<p role="status">Checking battery evidence…</p>:<>
 <p className="f-caption">{data.mode==='archived_replay'?'Archived replay + estimated energy budget':data.mode==='live'?'SOC forecast outlook':'Dated planning estimate'} · {data.as_of?new Date(data.as_of).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'}):'No usable reading'}</p>
 <div className="f-metrics grid gap-4 sm:grid-cols-3"><div><small className="block">Planning SOC</small><strong className="f-money">{value(data.planning_soc,'%')}</strong></div><div><small className="block">Range above 10%</small><strong className="f-money">{value(data.range_km,' km')}</strong></div><div><small className="block">Arrival without charging</small><strong className="f-money">{value(data.arrival_soc,'%')}</strong></div></div>
 <p><strong>{action==='enough_for_trip'?'Enough estimated charge. No charging stop needed.':action==='charge_before_trip'?`Arrival below 10%. Charge to ${value(data.charge.target_soc,'%')} before this trip`:action==='split_trip'?'Plan an intermediate charge or a shorter leg':'Battery evidence needs verification'}</strong></p>
 {optional&&<p className="f-caption">Optional 10-minute wait example: if charging brings you to {(start+gain).toFixed(2)}%, you’d arrive with {(arrival+gain).toFixed(2)}%. Actual charging speed varies.</p>}
 {action==='charge_before_trip'&&Number(data.charge.wall_kwh)>0&&<p className="f-caption">Charging energy {value(data.charge.wall_kwh,' kWh')} · {data.charge.estimated_cost==null?'Tariff needs verification':`Estimated budget ${amount(data.charge.estimated_cost,'INR')}`}</p>}
 {comparisonRoutes.length>0 && data.comparison_routes && <DataChart title="Arrival charge by route" xLabel="Route" unit="% · same SOC source" yDomain={[0,100]} data={data.comparison_routes.map((r,i)=>({label:comparisonRoutes[i]?.name||`${r.route_km} km`,value:r.arrival_soc==null?null:Number(r.arrival_soc)}))} />}
 <p className="f-caption">Planning only. This does not approve a route or start charging.</p>
 {data.fallback_used&&data.source&&<p className="f-caption">Fallback used. Check the battery before leaving.</p>}
 </>}
 </section>;
}
