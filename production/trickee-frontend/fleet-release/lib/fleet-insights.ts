type Row=Record<string,any>;
const n=(x:unknown)=>Number.isFinite(Number(x))?Number(x):0;
const r=(x:number)=>Math.round(x*100)/100;
const total=(rows:Row[],key:string)=>r(rows.reduce((sum,row)=>sum+n(row[key]),0));
const money=(x:unknown)=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2}).format(n(x));
export function latestSeedTrip(vehicle:Row){return [...(vehicle?.days||[])].reverse().find((day:Row)=>day.trips?.length)?.trips.at(-1);}
export function makeSeedOrder(data:Row,vehicleId?:string){
 const vehicle=data.vehicles.find((v:Row)=>!vehicleId||v.vehicle_id===vehicleId);const trip=latestSeedTrip(vehicle);
 if(!trip||![trip.origin?.latitude,trip.origin?.longitude,trip.destination?.latitude,trip.destination?.longitude,trip.km].every(x=>x!=null&&Number.isFinite(Number(x))))return null;
 return {orderId:String(trip.reference),waitMinutes:'3',distanceKm:String(trip.km),requiredRangeKm:String(r(n(trip.km)*1.2)),pickupLat:String(trip.origin?.latitude),pickupLng:String(trip.origin?.longitude),dropLat:String(trip.destination?.latitude),dropLng:String(trip.destination?.longitude)};
}
export function answerFromLedger(data:Row,vehicle:Row,question:string,kind='assistant'){
 const q=question.toLowerCase();const source=vehicle.dataset_quality;const days=source.days||[];const trips=days.flatMap((d:Row)=>d.trips||[]);const latest=latestSeedTrip(source);
 const soc=r(n(vehicle.latest?.soc));const range=r(n(vehicle.latest_dynamic_range_km));const period=`${data.start} to ${data.end}`;
 const battery=`${vehicle.vehicle_code} has an estimated ${soc}% closing charge and about ${range} km above the 15% reserve.`;
 let answer='';let follow_up='';let facts:Row[]=[];
 if(kind==='fleet'||(/which vehicles?|fleet|how many/.test(q)&&/charg|battery|risk/.test(q))){
  const low=data.vehicles.filter((v:Row)=>v.presentation?.estimated_soc!=null&&Number.isFinite(Number(v.presentation.estimated_soc))&&Number(v.presentation.estimated_soc)<25);answer=`${data.vehicles.length} vehicles are in this Finance period. ${low.length} have a closing battery estimate below 25%${low.length?`: ${low.map((v:Row)=>v.source_vehicle).join(', ')}`:'.'} Review their next trip distance before planning a top-up.`;
  facts=[{label:'Selected period',value:period},{label:'Operating earnings',value:money(data.totals.operating_net)},{label:'Charging purchases',value:money(data.totals.charging_cash)}];
 }else if(kind==='notification'){
  answer=`Draft for ${vehicle.vehicle_code}: your estimated closing charge is ${soc}%. Check the next trip against the ${range} km reserve range and plan a top-up if needed. This draft has not been sent.`;
 }else if(kind==='battery'||(/battery|reach|range|soc|charg|\bdrive\b/.test(q)&&!/payout|earn|income|revenue|money|cost|profit|spend|spent|purchase/.test(q))){
  const distance=question.match(/(\d+(?:\.\d+)?)\s*(?:km|kilomet)/i);const km=distance?Number(distance[1]):null;
  answer=battery+' '+(km===null?'What is the destination or trip distance? I need that to compare the next stop with this estimate.':km<=range?`The ${km} km trip fits this dated planning estimate, leaving about ${r(range-km)} km above reserve.`:`The ${km} km trip exceeds that reserve range by about ${r(km-range)} km. Plan a charging stop or a shorter leg.`);
  follow_up=km===null?'Enter a distance, for example “Can I drive 10 km?”':'Use Range & charging outlook to compare the trip with the current SOC source.';
  facts=[{label:'Battery estimate',value:`${soc}%`},{label:'Range above reserve',value:`${range} km`},{label:'Inventory date',value:data.end}];
 }else if(kind==='route'||/route|journey|traffic/.test(q)){
  answer=latest?`The latest work example is ${latest.route}: ${latest.km} km in ${latest.moving_minutes} minutes. It used ${r(n(latest.starting_battery_kwh)-n(latest.ending_battery_kwh))} kWh. ${battery} Compare the destination in Route Intel; the trip map shows a qualified coordinate samples for source-linked or estimated endpoints.`:'Select a vehicle with a completed work example to compare a route.';
 }else if(/payout|earn|income|revenue|money|cost|profit|spend|spent|purchase/.test(q)){
  answer=`For ${vehicle.vehicle_code}, ${period}: payout ${money(source.totals.payout)}, operating earnings ${money(source.totals.operating_net)}, and charging purchases ${money(source.totals.charging_cash)}. Charging cash and consumed battery cost are separate ledger measures.`;
 }else if(kind==='profile'||kind==='coaching'||/style|driver|brak|coaching|efficien/.test(q)){
  answer=`${vehicle.vehicle_code} uses the ${vehicle.latest_driver?.style_label||'Normal'} assumed driving profile. Keep acceleration gradual, allow braking distance and compare energy per kilometre across similar work trips. Its ${trips.length} work examples cover ${source.totals.aligned_km} km in ${period}.`;
 }else if(/trip|deliver|work|distance/.test(q)){
  answer=`${vehicle.vehicle_code} completed ${trips.length} estimated work trips covering ${source.totals.aligned_km} km in ${period}.${latest?` The latest example is ${latest.route}, ${latest.km} km.`:''}`;
 }else{
  answer='I can help with this fleet’s battery range, charging needs, trip history, driving profile and Finance costs. Which vehicle or metric would you like to examine?';
  follow_up='Try “Which vehicles need charging?”, “Can I drive 10 km?” or “What was my payout?”';
 }
 return {answer,message:answer,summary:answer,recommendation:answer,facts,follow_up,evidence_label:'Finance ledger and labelled planning estimates'};
}
export function summarizeReportMarks(days:Row[],charges:Row[]){
 const dates=[...new Set(days.map(d=>d.date))].sort();
 const daily_activity=dates.map(date=>({time:date,trips:days.filter(d=>d.date===date).reduce((sum,d)=>sum+n(d.trip_count),0),charging_sessions:charges.filter(c=>c.created_at.slice(0,10)===date).length,charging_cash:total(charges.filter(c=>c.created_at.slice(0,10)===date),'cost')}));
 const bins=new Map<number,Row[]>();const energy=new Map<number,number>();
 for(const trip of days.flatMap(d=>d.trips||[])){
  const minutes=n(trip.moving_minutes);if(minutes<=0)continue;
  const speed=n(trip.km)/minutes*60;const power=Math.max(0,n(trip.starting_battery_kwh)-n(trip.ending_battery_kwh))/(minutes/60);const band=Math.min(29,Math.floor(speed/5));
  bins.set(band,[...(bins.get(band)||[]),{speed,power}]);
  const energyBand=Math.min(19,Math.floor(Math.max(0,n(trip.starting_battery_kwh)-n(trip.ending_battery_kwh))/.1));energy.set(energyBand,(energy.get(energyBand)||0)+1);
 }
 const speed_energy=[...bins].sort(([a],[b])=>a-b).map(([band,rows])=>({speed:r(rows.reduce((s,t)=>s+t.speed,0)/rows.length),energy_kw:r(rows.reduce((s,t)=>s+t.power,0)/rows.length),samples:rows.length,band:`${band*5}–${(band+1)*5} km/h`,min_power:r(Math.min(...rows.map(t=>t.power))),max_power:r(Math.max(...rows.map(t=>t.power)))}));
 const energy_distribution=[...energy].sort(([a],[b])=>a-b).map(([band,trips])=>({band:band===19?'≥1.9':`${(band*.1).toFixed(1)}–${((band+1)*.1).toFixed(1)}`,trips}));
 return {daily_activity,speed_energy,energy_distribution,charging_decisions:daily_activity.map(day=>({name:day.time,value:day.charging_sessions,count:day.charging_sessions,cost:day.charging_cash}))};
}
export function modelledImpactRows(vehicles:Row[],days:Row[],comparisonKmh=18){
 const pace=Number.isFinite(comparisonKmh)&&comparisonKmh>=1&&comparisonKmh<=60?comparisonKmh:18;
 const baseline=60/pace;
 const rows=vehicles.flatMap(v=>{
  const day=days.find(d=>d.vehicle_id===v.id);if(!day)return [];
  const trips=day.trips||[];const charges=day.charges||[];const travel=total(trips,'moving_minutes');const km=total(trips,'km');const saved=r(Math.max(0,km*baseline-travel));
  const reserveTopups=charges.filter((c:Row)=>n(c.starting_battery_kwh)/Math.max(.01,n(day.battery_ledger?.usable_kwh))<.25&&n(c.ending_battery_kwh)/Math.max(.01,n(day.battery_ledger?.usable_kwh))>=.25).length;
  return [{driver_id:v.id,driver_code:v.vehicle_code,driver_name:v.latest_driver.full_name,headline:trips.length?`${trips.length} work trips · ${r(km)} km · ${r(travel)} moving minutes`:'Scheduled rest day in the work ledger',confidence:'low',metrics:{operating_value_inr:n(day.operating_net),time_saved_min:saved,travel_minutes:r(travel),distance_km:r(km),delivered_orders:n(day.trip_count),charge_value_captured_inr:n(day.charging_cash),optimized_charging_sessions:charges.length,acknowledged_nudges:0,planning_prompts:charges.length,telemetry_rows:1,wait_minutes:n(day.trip_count)*3,charge_minutes_captured:total(charges,'duration_minutes'),extra_orders_enabled:trips.length?Math.floor(saved/(travel/trips.length+3)):0,low_soc_risks_avoided:reserveTopups}}];
 });
 return {rows,basis:`Modelled time opportunity compares Finance trip durations with an editable ${pace} km/h stop-start comparison pace. Extra-trip capacity uses that opportunity and a 3-minute turnaround. Reserve top-ups count seed charges crossing 25%; these are planning scenarios, not measured time savings or proven avoided incidents.`};
}
