export type MapStop={id:string;vehicle_id?:string;vehicle_code?:string;date?:string;state?:string;start?:string|null;end?:string|null;duration_minutes?:number|null;observed_at?:string|null;center?:{lat:number;lng:number}|null;evidence_status?:string};
export type StopSummary={total:number;waiting:number;parked:number;stationary:number;located:number;unlocated:number};
type Source={vehicle_id:string;source_vehicle:string;days:{date:string;stop_samples?:{lat:number|null;lng:number|null;state?:string;start?:string|null;end?:string|null;observed_at?:string|null;duration_minutes?:number|null}[]}[]};
export const stopLabel=(state?:string)=>({waiting:'Waiting',parked:'Parked',stationary:'Stationary'}[state||'']||'Stop');
const clock=(at?:string|null)=>at&&Number.isFinite(Date.parse(at))?new Date(at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}):'Needs verification';
export function stopLines(stop:Partial<MapStop>){return [stop.vehicle_code||'Vehicle needs verification',`${stopLabel(stop.state)} · ${stop.duration_minutes==null?'Duration needs verification':`${stop.duration_minutes.toLocaleString('en-IN',{maximumFractionDigits:2})} min`}`,`Start: ${clock(stop.start)} IST`,`End: ${clock(stop.end)} IST`,stop.center?`Position: ${stop.center.lat.toFixed(5)}, ${stop.center.lng.toFixed(5)}`:'Location not recorded',`Position observed: ${clock(stop.observed_at)}`,stop.evidence_status==='inferred'?'Inferred from provider observations; stop purpose is not confirmed.':'Stop evidence needs verification.'];}
export function buildMapStops(sources:Source[],vehicleId?:string|null){
 const events:MapStop[]=[];const summary:StopSummary={total:0,waiting:0,parked:0,stationary:0,located:0,unlocated:0};
 for(const v of sources){if(vehicleId&&v.vehicle_id!==vehicleId)continue;
  for(const day of v.days)for(const [index,p] of (day.stop_samples||[]).entries()){
   if(!['waiting','parked','stationary'].includes(p.state||''))continue;
   const located=typeof p.lat==='number'&&typeof p.lng==='number'&&Number.isFinite(p.lat)&&Number.isFinite(p.lng)&&Math.abs(p.lat)<=90&&Math.abs(p.lng)<=180;
   events.push({id:`stop:${v.vehicle_id}:${day.date}:${p.start||index}:${p.state}`,vehicle_id:v.vehicle_id,vehicle_code:v.source_vehicle,date:day.date,state:p.state,start:p.start,end:p.end,duration_minutes:p.duration_minutes??null,observed_at:p.observed_at,center:located?{lat:p.lat as number,lng:p.lng as number}:null,evidence_status:'inferred'});
   summary.total++;summary[p.state as 'waiting'|'parked'|'stationary']++;summary[located?'located':'unlocated']++;
  }
 }
 events.sort((a,b)=>(b.end||b.start||b.date||'').localeCompare(a.end||a.start||a.date||'')||a.id.localeCompare(b.id));
 return {stop_events:events,stop_summary:summary,frequent_stop_zones:events.filter(e=>e.center).slice(0,80).map(e=>({...e,center:e.center!,sample_count:1,latest_seen_at:e.observed_at||undefined}))};
}
