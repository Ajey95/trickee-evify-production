"use client";
import React,{useEffect,useRef,useState} from 'react';
import 'leaflet/dist/leaflet.css';
import {MapTileNotice} from '@/components/map/MapTileNotice';
import {mountStreetTiles,type TileStatus} from '@/lib/map-tiles';
type Point={lat:number;lng:number};
type Road={points:Point[];km:number;minutes:number};
const cache=new Map<string,Promise<Road>>();
let lastRequest=0;
const valid=(p:Point)=>Number.isFinite(p.lat)&&Number.isFinite(p.lng)&&Math.abs(p.lat)<=90&&Math.abs(p.lng)<=180;
async function roadRoute(start:Point,end:Point):Promise<Road>{
 const key=[start.lng,start.lat,end.lng,end.lat].map(n=>n.toFixed(5)).join(',');
 let pending=cache.get(key);
 if(!pending){
  pending=(async()=>{
   const delay=Math.max(0,lastRequest+1100-Date.now());lastRequest=Date.now()+delay;if(delay)await new Promise(resolve=>setTimeout(resolve,delay));
   const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),15000);
   try{
    // Only synthetic trip endpoints use the public router; recorded GPS stays local.
    const url=`https://router.project-osrm.org/route/v1/driving/${start.lng},${start.lat};${end.lng},${end.lat}?overview=full&geometries=geojson&steps=false`;
    const response=await fetch(url,{signal:controller.signal,credentials:'omit',referrerPolicy:'no-referrer'});if(!response.ok)throw Error('Road routing did not respond');
    const result=await response.json();const route=result.routes?.[0];if(result.code!=='Ok'||!route?.geometry?.coordinates?.length)throw Error('No road route returned');
    const points=route.geometry.coordinates.map(([lng,lat]:number[])=>({lat,lng})).filter(valid);
    if(points.length<2)throw Error('Road geometry is incomplete');
    return {points,km:route.distance/1000,minutes:route.duration/60};
   }finally{clearTimeout(timer);}
  })();cache.set(key,pending);pending.catch(()=>cache.delete(key));if(cache.size>100)cache.delete(cache.keys().next().value!);
 }
 return pending;
}
const chargingTitle=(stop:any)=>stop.scope==='between_trips'?'Between trips':stop.scope==='trip'?'During this trip':'Day activity';
const chargingEvidence=(stop:any)=>stop.label||'Charging activity';
const chargingSoc=(stop:any)=>stop.soc_start!=null&&stop.soc_end!=null?'SOC '+stop.soc_start+'% → '+stop.soc_end+'%':'';

export function TripRouteMap({trace,trip,large=false}:{trace:any;trip:any;large?:boolean}){
 const container=useRef<HTMLDivElement>(null);const map=useRef<import('leaflet').Map|null>(null);const [retry,setRetry]=useState(0);const [state,setState]=useState({loading:true,error:'',source:'',nodes:0,km:0,minutes:0});
 const [tiles,setTiles]=useState<TileStatus>('loading');
 const basemap=useRef<ReturnType<typeof mountStreetTiles>|null>(null);
 useEffect(()=>{
  let retired=false;const activity=trace?.activity_version==='dataset-activity-v2';const points:Point[]=(trace?.path||[]).filter((p:any)=>p.lat!=null&&p.lng!=null).map((p:any)=>({lat:Number(p.lat),lng:Number(p.lng)})).filter(valid);
  setTiles('loading');
  setState({loading:true,error:'',source:'',nodes:0,km:0,minutes:0});
  async function draw(){
   const stops=(trace?.charging_stops||[]).filter((stop:any)=>stop.location&&valid(stop.location));
   const bounds=[...points,...stops.map((stop:any)=>stop.location)];
   if(!container.current||(trace?.dataset_movement?!bounds.length:points.length<(activity?1:2))){setState(s=>({...s,loading:false,error:'No qualified location for this activity.'}));return;}
   const L=await import('leaflet');if(retired||!container.current)return;
   const instance=L.map(container.current,{zoomControl:true,preferCanvas:true,scrollWheelZoom:false});map.current=instance;
   const marker=(p:Point,color:string,label:string)=>L.circleMarker([p.lat,p.lng],{radius:7,color:'#fff',weight:2,fillColor:color,fillOpacity:1}).bindTooltip(label).addTo(instance);
   if(points.length){marker(points[0],'#0d9488',activity?'First source sample / assumed departure area':'Start');marker(points.at(-1)!,'#e11d48',activity?'Last source sample / assumed arrival area':'Finish');}
   instance.fitBounds(bounds.map(p=>[p.lat,p.lng] as [number,number]),{padding:[40,40],maxZoom:15});
   basemap.current=mountStreetTiles(L,instance,setTiles);
   if(trace?.dataset_movement){
    const clock=(at:string)=>new Date(at).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit'});
    for(const stop of stops){
     const content=document.createElement('div');const title=document.createElement('strong');title.textContent=chargingTitle(stop);content.append(title);
     const info=document.createElement('p');info.textContent=`${clock(stop.start)}–${clock(stop.end)} IST · ${stop.duration_minutes.toFixed(1)} min`;content.append(info);
     const detail=document.createElement('p');detail.textContent=[chargingEvidence(stop),chargingSoc(stop)].filter(Boolean).join(' · ');content.append(detail);
     const note=document.createElement('p');note.textContent='Station identity and complete session boundaries are unconfirmed.';content.append(note);
     const color=stop.evidence_status==='inferred'?'#a16207':'#15803d';
     L.marker([stop.location.lat,stop.location.lng],{icon:L.divIcon({className:'',html:'<span style="display:block;background:'+color+';color:white;border:2px solid white;border-radius:50%;width:28px;height:28px;text-align:center;line-height:24px;font-size:18px">⚡</span>',iconSize:[28,28],iconAnchor:[14,14]})}).bindTooltip(chargingEvidence(stop)).bindPopup(content).addTo(instance);
    }
    for(const station of trace.nearby_stations||[]){
     const content=document.createElement('div');const title=document.createElement('strong');title.textContent=station.name;content.append(title);
     const note=document.createElement('p');note.textContent='Nearby public listing. No visit established; coordinate geography needs confirmation.';content.append(note);
     if(station.source_url?.startsWith('https://')){const link=document.createElement('a');link.href=station.source_url;link.target='_blank';link.rel='noopener noreferrer';link.textContent='Station source';content.append(link);}
     L.circleMarker([station.lat,station.lng],{radius:6,color:'#a78bfa',fillOpacity:.7}).bindTooltip(title.cloneNode(true) as HTMLElement).bindPopup(content).addTo(instance);
    }
    if(points.length>=2)L.polyline(points.map(p=>[p.lat,p.lng] as [number,number]),{color:'#22d3ee',weight:4,opacity:.95}).addTo(instance);
    setState({loading:false,error:'',source:trace.day_charging?'Charging locations':'Trip route',nodes:trace.day_charging?stops.length:points.length,km:0,minutes:0});return;
   }
   if(activity){
    const recorded=trace.source==='provider_coordinate_samples';
    for(const p of points)L.circleMarker([p.lat,p.lng],{radius:3,color:recorded?'#0891b2':'#a16207',weight:1,fillOpacity:recorded?.65:0}).addTo(instance);
    setState({loading:false,error:'',source:recorded?'Provider-recorded coordinate samples':'Estimated location pattern',nodes:points.length,km:0,minutes:0});return;
   }
   const recorded=trace?.source==='telemetry'&&!trip?.demo_only;
   try{
    const route=recorded?{points,km:Number(trip.distance_km)||0,minutes:0}:trip?.demo_only?await roadRoute(points[0],points.at(-1)!):null;
    if(retired)return;
    if(!route){setState(s=>({...s,loading:false,source:'Recorded endpoints',nodes:points.length}));return;}
    L.polyline(route.points.map(p=>[p.lat,p.lng] as [number,number]),{color:'#0891b2',weight:5,opacity:.95}).addTo(instance);
    instance.fitBounds(route.points.map(p=>[p.lat,p.lng] as [number,number]),{padding:[30,30],maxZoom:15});
    setState({loading:false,error:'',source:recorded?'Recorded GPS track':'Road-following estimate · OSRM',nodes:route.points.length,km:route.km,minutes:route.minutes});
   }catch{if(!retired)setState(s=>({...s,loading:false,error:'Road routing could not load. The trip endpoints remain visible; retry to draw the road route.'}));}
  }
  draw().catch(()=>{if(!retired)setState(s=>({...s,loading:false,error:'The interactive map could not load. Retry the map.'}));});
  return()=>{retired=true;basemap.current?.dispose();basemap.current=null;try{map.current?.remove();}catch{/* A partially created renderer may not own a complete layer list. */}map.current=null;};
 },[trace,trip,retry]);
 return <div className="space-y-2" data-testid="trip-route-map" data-route-nodes={state.nodes}>
  <div className="flex flex-wrap items-center justify-between gap-2 text-xs"><span className="font-medium text-text-primary">{state.loading?'Loading trip map…':state.source}</span><button type="button" className="rounded border border-bg-border px-3 py-1" onClick={()=>setRetry(n=>n+1)}>Reload trip map</button></div>
  <MapTileNotice status={tiles} onRetry={()=>basemap.current?.retry()}>Trip points and charging pins remain available.</MapTileNotice>
  <div style={{height:large?520:320}}><div ref={container} className="street-map-surface isolate z-0 h-full w-full rounded-xl border border-bg-border" aria-label="Interactive trip route map"/></div>
  {state.error?<p role="alert" className="text-xs text-accent-amber">{state.error}</p>:!state.loading&&<p className="text-xs text-text-dim">{state.source} · {state.nodes} {trace?.day_charging?'charging pins':'map points'}{state.km?` · ${state.km.toFixed(1)} km road estimate`:''}{state.minutes?` · ${Math.round(state.minutes)} min routing estimate`:''}. {trip&&('Distance '+Number(trip.distance_km||0).toFixed(1)+' km.')} {trace?.dataset_movement?'Green pins mark observed or reported charging. Amber marks inferred charging. Purple marks public listings.':trace?.activity_version==='dataset-activity-v2'?'Samples retain source timestamps and recording gaps. No line or routing result is presented as the historical driven road path; geographic meaning is unconfirmed.':trip?.demo_only?'The road shape is an estimate connecting assumed endpoints.':'Recorded coordinates are preserved.'}</p>}
  {trace?.dataset_movement&&<><details className="text-xs text-text-dim"><summary className="cursor-pointer">Route sources and calculation</summary><p>{trace.method}</p><p>{trace.gaps?.length||0} connections exceed the source cadence limit. Lines connect observations for display; the intervening road and activity are unconfirmed.</p></details><div className="grid gap-2 sm:grid-cols-2" aria-label="Charging activity details">{(trace.charging_stops||[]).map((stop:any)=><details className="rounded border border-bg-border p-3 text-sm" key={stop.id}><summary className="cursor-pointer">⚡ {new Date(stop.start).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit'})} · {stop.duration_minutes.toFixed(1)} min</summary><p>{chargingTitle(stop)} · {chargingEvidence(stop)}</p>{chargingSoc(stop)&&<p>{chargingSoc(stop)}</p>}<p>{stop.location?`${stop.location.lat.toFixed(5)}, ${stop.location.lng.toFixed(5)}`:'No contemporaneous source location'}</p><p>{stop.note}</p></details>)}</div></>}
 </div>;
}
