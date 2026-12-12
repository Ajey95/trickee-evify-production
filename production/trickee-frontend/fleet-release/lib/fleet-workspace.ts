import {buildMapStops} from './map-stops';
import {answerFromLedger,modelledImpactRows,summarizeReportMarks} from './fleet-insights';
import type {FleetDataset} from '@/fleet-release/types/fleet-dataset';

// These projections are isolated demonstrations over the Finance ledger, never live telemetry.
type Row = Record<string, any>;
type Reply = {success: boolean; data: any; status?: number; error?: string};
const num=(x: unknown)=>Number(x??0);
const round=(x: number)=>Math.round(x*100)/100;
const mean=(xs:number[])=>xs.length?xs.reduce((a,b)=>a+b,0)/xs.length:0;
const sum=(xs:Row[],field:string)=>round(xs.reduce((a,b)=>a+num(b[field]),0));
const stamp=(date:string,time='18:00')=>`${date}T${time}:00+05:30`;
const point=(p:Row|undefined)=>p&&p.latitude!=null&&p.longitude!=null?{lat:Number(p.latitude),lng:Number(p.longitude),name:p.name||p.station_name||'Estimated area',evidence_status:p.evidence_status,observed_at:p.observed_at,geographic_meaning:p.geographic_meaning}:null;
const fail=(error:string,status=404):Reply=>({success:false,data:null,error,status});

export function createFleetWorkspace(dataset: FleetDataset, fingerprint: string) {
  const data=dataset as unknown as Row;
  const evidenceActivity=data.vehicles.some((v:Row)=>v.activity_version==='dataset-activity-v2');
  const owned=new WeakSet<object>();
  const resolved=new Set<string>();
  const allDays:Row[]=[];const trips:Row[]=[];const traces=new Map<string,Row>();
  const history:Record<string,Row[]>={waits:[],orders:[],charging:[],nudges:[],behavior:[]};
  const vehicles:Row[]=[];const drivers:Row[]=[];const alerts:Row[]=[];
  const ok=(value:any):Reply=>{if(value&&typeof value==='object')owned.add(value);return {success:true,data:value};};
  const demo=(value:Row):Row=>({...value,demo_only:true,workspace_fingerprint:fingerprint,decision_authorized:false,provenance:'declared_scenario'});
  const backendRead=(endpoint:string,options:RequestInit={})=>import('@/lib/api').then(({fetcher})=>fetcher<Row>(endpoint,{...options,cacheTtlMs:0,cache:'no-store'})).then(reply=>reply.success?ok(demo(reply.data)):reply);
  for(const v of data.vehicles as Row[]){
    const days=v.days as Row[];const last=days.at(-1);const presentation=v.presentation||{};
    const capacity=num(last?.battery_ledger?.usable_kwh)||8.4;
    const rows:Row[]=[];
    for(const d of days){
      allDays.push({...d,vehicle_id:v.vehicle_id});
      const ledger=d.battery_ledger||{};
      const soc=ledger.closing_kwh==null?num(presentation.estimated_soc):num(ledger.closing_kwh)/capacity*100;
      const moving=(d.trips||[]).reduce((n:number,t:Row)=>n+num(t.moving_minutes),0);
      const energy=num(ledger.net_consumed_kwh);
      const speed=d.calculated?.average_speed_kmh??(moving?num(d.aligned_km)/moving*60:0);
      const power=d.calculated?.modelled_power_kw??(moving?energy/(moving/60):0);
      // Declared 72 V / 30 C / 95% SOH illustration inputs are not provider measurements.
      rows.push(demo({id:`seed-${v.vehicle_id}-${d.date}`,vehicle_id:v.vehicle_id,driver_id:v.vehicle_id,recorded_at:stamp(d.date),soc:round(soc),battery_voltage:72,current:round(power*1000/72),speed:round(speed),temp_max:30,soh:95,charge_plug:false,ignition_on:false,regen_status:false,throttle_status:false,temp_rise_rate:0,power_density:round(power/capacity),r_internal_mohm:80,...point(presentation.location),location_evidence:presentation.location?.evidence_status,location_observed_at:presentation.location_observed_at,location_estimated_for:presentation.location_date,status_tag:'Calculated inventory; hardware inputs are assumed where evidence is missing'}));
      for(const t of d.trips||[]){
        const start=num(t.starting_battery_kwh)/capacity*100;const end=num(t.ending_battery_kwh)/capacity*100;
        const trip=demo({...t,date:d.date,ended_at:t.ended_at||new Date(Date.parse(stamp(d.date,t.time))+num(t.moving_minutes)*60000).toISOString(),id:t.reference,driver_id:v.vehicle_id,vehicle_id:v.vehicle_id,started_at:t.started_at||stamp(d.date,t.time),completed_at:t.ended_at||new Date(Date.parse(stamp(d.date,t.time))+num(t.moving_minutes)*60000).toISOString(),origin: t.origin?.name||t.route,destination:t.destination?.name||t.route,origin_label:t.origin?.name,dest_label:t.destination?.name,route_taken:t.route,recommended_route:t.route,nudge_followed:evidenceActivity?null:true,followed_nudge:evidenceActivity?null:true,distance_km:num(t.km),kwh_used:round(Math.max(0,num(t.starting_battery_kwh)-num(t.ending_battery_kwh))),soc_start:round(start),soc_end:round(end),energy_cost:num(t.energy_cost),payout:num(t.payout),operating_net:num(t.operating_net),route_name:t.route});
        trips.push(trip);
        traces.set(trip.id,demo({trip,path:[{...point(t.origin),soc:start,speed:num(t.km)/Math.max(1,num(t.moving_minutes))*60,recorded_at:trip.started_at},{...point(t.destination),soc:end,speed:0,recorded_at:trip.completed_at}],distance_km:trip.distance_km,source:'Estimated areas; not a measured road trace'}));
        history.orders.push(demo({id:`order-${trip.id}`,driver_id:v.vehicle_id,vehicle_id:v.vehicle_id,order_id:trip.id,assigned_driver_id:v.vehicle_id,created_at:trip.started_at,recommendation:'Estimated work trip',decision:'seeded',estimated_value_inr:trip.payout}));
        history.waits.push(demo({id:`wait-${trip.id}`,driver_id:v.vehicle_id,vehicle_id:v.vehicle_id,created_at:trip.started_at,wait_type:'between_trips',wait_minutes:num(t.turnaround_minutes??3),duration_min:num(t.turnaround_minutes??3),recommendation:'Assumed turnaround from the shared work ledger'}));
      }
      for(const c of d.charges||[]){history.charging.push(demo({...c,id:c.reference||`${v.vehicle_id}-${d.date}-${c.time}`,driver_id:v.vehicle_id,vehicle_id:v.vehicle_id,created_at:stamp(d.date,c.time),action:'charge_during_wait',decision:'illustrated_charge',recommendation:c.source,charge_minutes:num(c.duration_minutes),expected_energy_kwh:num(c.kwh),estimated_cost_inr:num(c.cost),cost:num(c.cost),location:point(c.location)}));}
    }
    const latest=rows.at(-1);
    const workKm=days.reduce((n,d)=>n+num(d.aligned_km),0);
    const energyPerKm=workKm?sum(days.map(d=>d.battery_ledger||{}),'net_consumed_kwh')/workKm:.06;
    const reserveRange=presentation.energy_plan?.range_km!=null?Number(presentation.energy_plan.range_km):round(capacity*Math.max(0,num(latest?.soc)-15)/100/Math.max(.001,energyPerKm));
    const profile=demo({id:v.vehicle_id,driver_id:v.vehicle_id,fleet_id:'dataset-fleet-demo',driver_code:v.source_vehicle,full_name:`${String(v.oem).toUpperCase()} · ${v.source_vehicle}`,style_label:presentation.style,personal_factor:1,avg_regen_ratio:mean(days.flatMap(d=>(d.trips||[]).map((t:Row)=>num(t.energy?.inputs?.regen_fraction)||.1))),avg_throttle_variance:presentation.style==='Smooth'?.12:presentation.style==='Harsh'?.4:.25,avg_current_30m:latest?.current||0,avg_speed_30m:latest?.speed||0,current_vehicle:v.vehicle_id,trips_this_week:days.reduce((n,d)=>n+num(d.trip_count),0),kwh_used_this_week:sum(days.map(d=>d.battery_ledger||{}),'net_consumed_kwh'),trickee_points:num(presentation.driving_score?.value),efficiency_rank:drivers.length+1,range:{estimated_range_km:reserveRange},driving_score:presentation.driving_score,archetype:{label:presentation.style,display_name:`${presentation.style}`},latest_soc:latest?.soc,latest_seen_at:latest?.recorded_at,risk_level:presentation.review_priority?.level||'unknown',review_priority:presentation.review_priority,vehicle_id:v.vehicle_id});
    drivers.push(profile);
    vehicles.push(demo({id:v.vehicle_id,fleet_id:'dataset-fleet-demo',vehicle_code:v.source_vehicle,make:v.oem,model:presentation.vehicle_name_reference?.name||'',vehicle_name_reference:presentation.vehicle_name_reference,battery_capacity_kwh:capacity,max_range_km:capacity/Math.max(.001,energyPerKm),latest_dynamic_range_km:reserveRange,is_active:true,latest,latest_telemetry:latest,latest_driver:profile,dataset_quality:v,telemetry:rows}));
    const notice=demo({id:`seed-notice-${v.vehicle_id}`,vehicle_id:v.vehicle_id,driver_id:v.vehicle_id,vehicle_code:v.source_vehicle,driver_name:profile.full_name,alert_type:latest?.soc<25?'low_soc_parked':v.issues.length?'driver_risk':'charging_opportunity',message:`${v.source_vehicle}: ${v.issues.length?v.issues.join(', '):`battery inventory ${round(latest?.soc||0)}%; review the next charging allowance and ${presentation.maintenance?.status||'scheduled maintenance'}`}`,soc_at_alert:latest?.soc||0,is_resolved:false,created_at:latest?.recorded_at||stamp(data.end),nearest_charger:'Assumed charging area',charger_distance_m:0});alerts.push(notice);
    history.behavior.push(profile);history.nudges.push(demo({id:`nudge-${v.vehicle_id}`,driver_id:v.vehicle_id,vehicle_id:v.vehicle_id,created_at:latest?.recorded_at,message:notice.message,nudge_type:notice.alert_type,alert_type:notice.alert_type,evidence_type:"estimated",recommendation_kind:"example",acknowledgement_evidence:"unavailable",acknowledged:false}));
  }
  const placeMap=new Map<string,{label:string;lat:number;lng:number}>();
  for(const trip of trips)for(const p of traces.get(trip.id)?.path||[])if(Number.isFinite(p.lat)&&Number.isFinite(p.lng))placeMap.set(`${p.lat},${p.lng}`,{label:String(p.name||'Estimated area'),lat:p.lat,lng:p.lng});
  const places=[...placeMap.values()];
  const byId=(id:string)=>vehicles.find(v=>v.id===id||v.vehicle_code===id);
  const assertId=(id:string|null)=>!id||!!byId(id);
  function route(body:Row){
    const vehicle=byId(body.vehicle_id||body.driver_id||body.driver?.vehicle_id||body.driver?.driver_id)||vehicles[0];if(!vehicle)return fail('No dataset vehicle is selected');
    const daily=vehicle.dataset_quality.days as Row[];
    const candidates=(daily.flatMap(d=>d.trips||[]) as Row[]).slice(-3).reverse();
    const soc=body.soc_start??body.current_soc??vehicle.latest?.soc??0;
    if(!Number.isFinite(soc)||soc<0||soc>100)return fail("Enter a planning SOC between 0 and 100",422);
    const routes=candidates.map((t,i)=>{const km=num(t.km);const use=Math.max(0,num(t.starting_battery_kwh)-num(t.ending_battery_kwh));const required=use/vehicle.battery_capacity_kwh*100;const finish=soc-required;return {rank:i+1,route_id:t.reference,route:t.reference,name:t.route,route_name:t.route,distance_km:km,avg_speed_kmh:km/Math.max(1,num(t.moving_minutes))*60,duration_min:num(t.moving_minutes),personalized_eta_min:num(t.moving_minutes),google_eta_min:num(t.moving_minutes),ev_kwh_used:round(use),soc_end_pct:round(finish),soc_required_pct:round(required),range_remaining_km:round(Math.max(0,finish-15)/100*vehicle.battery_capacity_kwh/.06),composite_score:round(Math.max(0,finish)),is_ev_optimal:false,is_feasible:null,demo_feasible:finish>=15,feasibility_reason:'Calculated battery budget; source quality remains separate',origin:body.origin,destination:body.destination};});
    return ok(demo({vehicle_id:vehicle.id,driver_id:vehicle.id,ranked_routes:routes,best_informational_route:routes[0],recommended_route:routes[0],route_status:'demo_preview',route_source:'Estimated work allocations',all_routes_infeasible:false,nudge:{message:'Estimated plan: retain a 15% battery reserve; use the shared charging allowance.',desired_arrival:'Estimated workday',recommended_departure:'Scenario start',buffer_min:3,traffic_decay_ratio:1,alert_level:'info'},recommended_reroute:routes[1]||routes[0],message:`Estimated route comparison from ${data.start}–${data.end}. User coordinates are planning inputs; these illustrated trip distances are not a routing-engine result.`}));
  }
  const histories=(key:string)=>history[key]||[];
  function charts(days:number,vehicleId?:string){
    const selected=vehicles.filter(v=>!vehicleId||v.id===vehicleId);
    const end=Date.parse(data.end+'T00:00:00Z');const first=new Date(end-(Math.max(1,days)-1)*86400000).toISOString().slice(0,10);
    const window=allDays.filter(d=>(!vehicleId||d.vehicle_id===vehicleId)&&d.date>=first&&d.date<=data.end);const dates=[...new Set(window.map(d=>d.date))].sort();
    const series=dates.map(date=>{const ds=window.filter(d=>d.date===date);const soc=ds.map(d=>num(d.battery_ledger?.closing_kwh)/Math.max(.01,num(d.battery_ledger?.usable_kwh))*100);const minutes=ds.reduce((n,d)=>n+(d.trips||[]).reduce((m:number,t:Row)=>m+num(t.moving_minutes),0),0);return {time:date,avg_soc:round(mean(soc)),avg_speed:minutes?round(sum(ds,'aligned_km')/minutes*60):0,energy_kw:round(sum(ds.map(d=>d.battery_ledger||{}),'net_consumed_kwh')/Math.max(.01,minutes/60)),payout:sum(ds,'payout'),operating_net:sum(ds,'operating_net'),charging_cash:sum(ds,'charging_cash')};});
    return demo({summary:{telemetry_rows:window.length,prediction_rows:series.length,avg_soc:round(mean(series.map(r=>r.avg_soc))),avg_speed:round(mean(series.map(r=>r.avg_speed))),low_soc_events:selected.filter(v=>v.latest?.soc<25).length,payout:sum(window,'payout'),operating_net:sum(window,'operating_net'),charging_cash:sum(window,'charging_cash')},telemetry_series:series,range_accuracy:series.map((r,i)=>({time:r.time,actual_soc:r.avg_soc,predicted_soc:r.avg_soc,true_next_soc:series[i+1]?.avg_soc??null})),wait_type_counts:[{name:'Demo trip turnaround',value:window.reduce((n,d)=>n+num(d.trip_count),0)}],period:{start:first,end:data.end},source:'Demo ledger, not model accuracy or measured power',...summarizeReportMarks(window,history.charging.filter(c=>(!vehicleId||c.vehicle_id===vehicleId)&&c.created_at.slice(0,10)>=first&&c.created_at.slice(0,10)<=data.end))});
  }
  function impact(date:string,pace=18){
    const ds=allDays.filter(d=>d.date===date);const projection=modelledImpactRows(vehicles,ds,pace);const work=projection.rows;
    const fields=['operating_value_inr','time_saved_min','delivered_orders','charge_value_captured_inr','optimized_charging_sessions','acknowledged_nudges','planning_prompts','travel_minutes','distance_km','wait_minutes','charge_minutes_captured','extra_orders_enabled','low_soc_risks_avoided'] as const;
    return demo({generated_at:stamp(date),period:{date,start:stamp(date,'00:00'),end:stamp(date,'23:59')},headline:'Finance work ledger and modelled planning opportunities',comparison_basis:projection.basis,summary:{...Object.fromEntries(fields.map(k=>[k,round(work.reduce((n,r)=>n+num(r.metrics[k]),0))])),confidence:'low',active_vehicles:work.filter(r=>r.metrics.delivered_orders>0).length},driver_reports:work,tool_evidence:[{tool:'Shared activity ledger',records:ds.length,source:'declared_scenario'}]});
  }
  function read(endpoint:string,options:RequestInit={}):Reply|Promise<Reply>{
    const url=new URL(endpoint,'https://dataset.invalid');const path=decodeURIComponent(url.pathname);const method=(options.method||'GET').toUpperCase();let body:Row={};
    try{body=typeof options.body==='string'?JSON.parse(options.body):{};}catch{return fail('Invalid simulation input',422);}
    for(const id of [body.vehicle_id,body.driver_id,body.driver?.vehicle_id,body.driver?.driver_id,url.searchParams.get('driver_id')])if(!assertId(id))return fail('Selection is outside the Finance dataset');
    if(path==='/vehicles'||path==='/vehicles/me')return ok(vehicles);
    if(path==='/drivers')return ok(drivers);
    const vm=path.match(/^\/vehicles\/([^/]+)(\/telemetry)?$/);
    if(vm){const v=byId(vm[1]);return v?ok(vm[2]?[...v.telemetry].reverse().slice(0,num(url.searchParams.get('limit'))||20):v):fail('Vehicle is outside the Finance dataset');}
    const dm=path.match(/^\/drivers\/([^/]+)(?:\/(trips|profile|coaching|profile\/update))?(?:\/([^/]+)\/trace)?$/);
    if(dm){const v=byId(dm[1]);if(!v)return fail('Driver is outside the Finance dataset');if(dm[3]){const t=trips.find(t=>t.id===dm[3]&&t.driver_id===v.id);if(!t)return fail('Trip is outside the selected vehicle');if(t.activity_version==='dataset-activity-v2')return backendRead(`/fleet/dataset/activity/${encodeURIComponent(v.id)}?report_date=${t.date}&trip_id=${encodeURIComponent(t.id)}`,options);return ok(traces.get(t.id));}if(dm[2]==='trips')return ok(trips.filter(t=>t.driver_id===v.id).reverse().slice(0,num(url.searchParams.get('limit'))||50));if(dm[2]==='coaching'||dm[2]==='profile/update')return ok(demo({...answerFromLedger(data,v,'','coaching'),profile:v.latest_driver}));return ok(v.latest_driver);}
    if(path==='/intelligence/fleet/live')return ok(demo({drivers:drivers.map(d=>({...d,archetype:d.archetype})),summary:{total_drivers:drivers.length,active_drivers:drivers.length,battery_risk_drivers:drivers.filter(d=>d.latest_soc<25).length,inefficient_drivers:drivers.filter(d=>d.style_label==='Harsh').length,stuck_or_waiting_drivers:0,charging_opportunities:history.charging.length},risk_lists:{battery_risk:drivers.filter(d=>d.latest_soc<25)}}));
    if(path==='/intelligence/live-map'){const id=url.searchParams.get('driver_id');const vs=vehicles.filter(v=>!id||v.id===id);const points=vs.map(v=>({...v.latest,recorded_at:v.latest.location_observed_at||null,soc:v.dataset_quality.presentation?.review_priority?.planning_soc==null?null:Number(v.dataset_quality.presentation.review_priority.planning_soc),soc_as_of:v.dataset_quality.presentation?.review_priority?.as_of||null,soc_evidence_status:v.dataset_quality.presentation?.review_priority?.soc_evidence_status,driver_code:v.vehicle_code,risk_level:v.latest_driver.risk_level,review_priority:v.latest_driver.review_priority})).filter(p=>Number.isFinite(p.lat)&&Number.isFinite(p.lng));return ok(demo({generated_at:stamp(data.end),vehicle_points:points,low_soc_zones:points.filter(p=>p.soc<25).map(p=>({center:{lat:p.lat,lng:p.lng},sample_count:1,latest_seen_at:p.recorded_at})),...(evidenceActivity?buildMapStops(data.vehicles,id):{frequent_stop_zones:points.map(p=>({center:{lat:p.lat,lng:p.lng},sample_count:1,latest_seen_at:p.recorded_at}))}),fleet_period:{start:data.start,end:data.end},charger_points:[]}));}
    const hm=path.match(/^\/intelligence\/history\/(waits|order-assignments|charging-decisions|nudges|driver-behavior)$/);if(hm)return ok(histories(({waits:'waits','order-assignments':'orders','charging-decisions':'charging',nudges:'nudges','driver-behavior':'behavior'} as Row)[hm[1]]).slice(-(num(url.searchParams.get('limit'))||100)).reverse());
    if(path==='/intelligence/reports/charts'){const id=url.searchParams.get('vehicle_id');if(id&&!byId(id))return fail('Vehicle is outside this fleet');return evidenceActivity?backendRead(`/fleet/dataset/charts?start=${data.start}&end=${data.end}&days=${num(url.searchParams.get('days'))||7}${id?'&vehicle_id='+encodeURIComponent(id):''}`,options):ok(charts(num(url.searchParams.get('days'))||7,id||undefined));}
    if(path==='/intelligence/reports/daily-impact')return evidenceActivity?backendRead(`/fleet/dataset/impact?report_date=${url.searchParams.get('report_date')||data.end}&comparison_kmh=${num(url.searchParams.get('comparison_kmh'))||18}`,options):ok(impact(url.searchParams.get('report_date')||data.end,num(url.searchParams.get('comparison_kmh'))||18));
    if(path==='/intelligence/reports/weekly')return ok(demo({report:{narrative:`Shared activity ledger: ${vehicles.length} vehicles, ${data.start}–${data.end}. Payout INR ${data.totals.payout}; operating earnings INR ${data.totals.operating_net}; charging cash INR ${data.totals.charging_cash}. Distances and money reconcile with Finance; no live performance claim.`},summary:charts(7).summary,coverage:{vehicles:vehicles.length},vehicle_ids:vehicles.map(v=>v.id)}));
    if(path==='/alerts')return ok(alerts.map(a=>({...a,is_resolved:resolved.has(a.id)})).filter(a=>url.searchParams.get('unresolved_only')!=='true'||!a.is_resolved));
    const am=path.match(/^\/alerts\/([^/]+)\/resolve$/);if(am&&method==='POST'){if(!alerts.some(a=>a.id===am[1]))return fail('Alert is outside the dataset');resolved.add(am[1]);return ok(demo({status:'demo_resolved',message:'Alert dismissed for this session'}));}
    if(path.match(/^\/predictions\/[^/]+\/status$/))return ok(demo({vehicle_id:path.split('/')[2],mode:'unavailable',source:null,can_authorize:false,range_lower_km:null,estimated_soc_pct:null,reason_codes:['demo_workspace_no_operational_authority']}));
    if(path==='/routes/explain'){const plan=route(body);return plan.success?ok({...plan.data,...answerFromLedger(data,byId(body.vehicle_id||body.driver_id)||vehicles[0],'','route')}):plan;}
    if(path==='/routes/score'||path==='/routes/reroute')return route(body);
    if(path==='/routes/journeys')return ok(demo({generation:`demo-${body.vehicle_id}`,vehicle_id:body.vehicle_id,driver_id:body.driver_id,state:'ready',distance_evidence:null,reason:'Estimated route comparison'}));
    if(path.startsWith('/routes/journeys/'))return ok(demo({generation:path.split('/').at(-1),state:method==='DELETE'?'superseded':'ready',distance_evidence:null,reason:'Estimated comparison; historical road distance is not established'}));
    const v=byId(body.vehicle_id||body.driver_id||body.driver?.vehicle_id||body.driver?.driver_id)||vehicles[0];
    if(!v)return fail('No selected Finance vehicle');
    const common=demo({vehicle_id:v.id,driver_id:v.id,confidence:'demo',fallback_used:false});
    if(path==='/intelligence/wait-time'){const mins=num(body.wait_minutes??body.duration_min??body.wait_duration_min??body.restaurant_wait_min??body.prep_min??3);return ok({...common,wait_type:'assumed_wait',message:`Assumed pickup preparation ${mins} min from the entered scenario`,estimated_wait_min:mins,estimated_wait_minutes:mins,wait_minutes:mins,useful_wait_minutes:mins,recommendation:`Assumed turnaround ${mins} minutes; Uses the selected work assumptions.`,charge_during_wait:mins>=10});}
    if(path==='/intelligence/orders/assign')return ok({...common,order_id:body.order_id||'Demo order',assigned_driver_id:v.id,assigned_vehicle_id:v.id,decision:'demo_review',strategy:'demo_finance_ledger',assignment_score:num(v.latest_driver.driving_score?.value),recommendation:'Calculated assignment comparison; dispatch requires separate approval.',reason:'Selected Finance vehicle and battery inventory',candidate_drivers:drivers,ranked_drivers:drivers.map((d,i)=>({...d,rank:i+1,score:100-i}))});
    if(path==='/intelligence/charging/decision'){
      const requested=body.vehicle_id||body.driver?.vehicle_id;
      if(requested&&!byId(requested))return fail('Vehicle is outside this fleet');
      const distance=Number(body.order?.distance_km??body.order?.required_range_km??body.order?.route_distance_km??10);
      const query=new URLSearchParams({vehicle_id:v.id,route_km:String(Number.isFinite(distance)?Math.min(500,Math.max(0,distance)):10),end:data.end});
      return import('@/lib/api').then(({fetcher})=>fetcher<Row>(`/fleet/energy-plan?${query}`,{cacheTtlMs:0,cache:'no-store',signal:options.signal})).then(response=>{
        if(!response.success)return response;
        const p=response.data;const labels:Row={soc_ensemble:'SOC ensemble',soc_guarded:'Guarded SOC fallback',measured_bms:'Measured BMS SOC',seeded_inventory:'Estimated battery inventory'};
        const recommendation=p.charge.action==='enough_for_trip'?'Enough estimated charge for this trip':p.charge.action==='charge_before_trip'?`Charge to ${p.charge.target_soc}% before this trip`:p.charge.action==='split_trip'?'Plan an intermediate charge or a shorter leg':'Battery evidence needs verification';
        const sessions=history.charging.filter(c=>c.vehicle_id===v.id&&num(c.charge_minutes)>0);const wallKwh=sessions.reduce((n,c)=>n+num(c.expected_energy_kwh),0);const minutes=sessions.reduce((n,c)=>n+num(c.charge_minutes),0);const needed=num(p.charge.wall_kwh??p.charge.battery_kwh);const duration=wallKwh>0?round(needed/wallKwh*minutes):0;const seedRate=wallKwh>0?sessions.reduce((n,c)=>n+num(c.cost),0)/wallKwh:0;
        return ok({...common,chosen_option:p.charge.action,decision:'demo_charge_preview',action:p.charge.action,recommendation,message:`${recommendation}. Source: ${labels[p.source]||'Unavailable'}; ${p.as_of||'no usable reading'}. ${p.mode==='archived_replay'?'Archived replay. ':''}Planning only; no charging command.`,energy_gain_kwh:p.charge.battery_kwh??null,estimated_cost_inr:p.charge.estimated_cost??round(needed*seedRate),charge_minutes:duration,optimal_charge_minutes:duration,energy_plan:p,fallback_used:p.fallback_used});
      });
    }
    if(['/assistant/message','/battery/insight','/chargers/recommend','/fleet/summary','/notifications/personalize','/intelligence/context'].includes(path)){
      const kind=({'/battery/insight':'battery','/fleet/summary':'fleet','/notifications/personalize':'notification','/chargers/recommend':'charger'} as Row)[path]||'assistant';
      const answer=answerFromLedger(data,v,String(body.message||body.question||''),kind);
      const seen=new Set<string>();const chargers=history.charging.filter(c=>c.location).slice().reverse().filter(c=>{const key=`${c.location.lat},${c.location.lng}`;if(seen.has(key))return false;seen.add(key);return true;}).slice(0,3).map(c=>({name:c.location.name||'Finance charging stop',location:c.location,price_per_kwh:round(c.cost/Math.max(.01,num(c.kwh))),last_purchase:c.created_at.slice(0,10)}));
      if(kind==='charger'){answer.answer=answer.message=answer.recommendation=`The work ledger includes ${chargers.length} charging allowances. Geographic meaning is unconfirmed, so these are estimated work locations rather than verified station visits. Confirm the area before searching for nearby chargers.`;}
      return ok({...common,...answer,chargers:kind==='charger'?chargers:undefined,tools_used:['Finance work ledger'],tool_evidence:[{source:'declared_scenario'}]});
    }
    return fail('This endpoint is outside the Finance dataset workspace; no legacy request was made',403);
  }
  return {data:dataset,fingerprint,read,places,owns:(value:unknown)=>!!value&&typeof value==='object'&&owned.has(value as object)};
}
export type FleetWorkspace = ReturnType<typeof createFleetWorkspace>;
