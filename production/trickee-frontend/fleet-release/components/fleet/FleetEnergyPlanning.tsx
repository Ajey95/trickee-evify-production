"use client";
import {useState,type ReactNode} from 'react';
import {usePathname,useRouter} from 'next/navigation';
import {useFleetWorkspace} from './FleetWorkspaceBoundary';
import {SocEnergyPlanning} from '@/components/finance/SocEnergyPlanning';
import {SocForecastCard} from '@/components/finance/SocForecast';
import {useAuth} from '@/fleet-release/components/FleetAuthBridge';
import {NextDayForecast} from '../vehicle/NextDayForecast';
import {JourneyForecast} from '../vehicle/JourneyForecast';

function VehicleForecastViews({id,start,end,children}:{id:string;start:string;end:string;children?:ReactNode}){
 const {user}=useAuth();const [active,setActive]=useState('day');const [visited,visit]=useState(['day']);const [modelOpen,openModel]=useState(false);
 const [budgetOpen,openBudget]=useState(false);const [distance,setDistance]=useState(10);
 const [opening,setOpening]=useState('');const [style,setStyle]=useState('history');
 const tabs=[['day','Next 24 hours'],['journey','Journey forecast'],['history','SOC history']];
 const activate=(key:string)=>{setActive(key);visit(previous=>previous.includes(key)?previous:[...previous,key]);};
 return <><div className="f-actions" role="tablist" aria-label="Vehicle forecast views">{tabs.map(([key,label],index)=><button
  className="f-button" type="button" role="tab" id={`forecast-tab-${key}`} key={key}
  style={active===key?{borderColor:'var(--accent-teal)',color:'var(--accent-teal)',background:'rgba(20,184,166,.08)'}:undefined}
  aria-controls={`forecast-panel-${key}`} aria-selected={active===key} tabIndex={active===key?0:-1}
  onClick={()=>activate(key)} onKeyDown={event=>{
   const next=event.key==='ArrowRight'?(index+1)%tabs.length:event.key==='ArrowLeft'?(index+tabs.length-1)%tabs.length:event.key==='Home'?0:event.key==='End'?tabs.length-1:null;
   if(next!==null){event.preventDefault();activate(tabs[next][0]);document.getElementById(`forecast-tab-${tabs[next][0]}`)?.focus();}
  }}>{label}</button>)}</div>
 <div id="forecast-panel-journey" role="tabpanel" aria-labelledby="forecast-tab-journey" hidden={active!=='journey'}>{visited.includes('journey')&&<JourneyForecast vehicleId={id} start={start} end={end} planning={{opening,style,setOpening,setStyle}}/>}</div>
 <div id="forecast-panel-day" role="tabpanel" aria-labelledby="forecast-tab-day" hidden={active!=='day'}>{visited.includes('day')&&<><label className="mb-3 block text-sm">Driving archetype (Estimated)<select className="f-input ml-3" value={style} onChange={event=>setStyle(event.target.value)}><option value="history">Retained vehicle profile</option><option value="smooth">Smooth</option><option value="mixed">Mixed</option><option value="harsh">Harsh</option></select></label><NextDayForecast key={id} vehicleId={id} start={start} end={end} sharedOpening={opening} style={style} onOpeningChange={setOpening}/></>}</div>
 <div id="forecast-panel-history" role="tabpanel" aria-labelledby="forecast-tab-history" hidden={active!=='history'}>{visited.includes('history')&&<>{children}<details className="f-card mt-4" onToggle={event=>{if(event.currentTarget.open)openBudget(true);}}><summary className="cursor-pointer">Distance-only charging budget</summary><p className="f-caption">Retains the dated work-ledger inventory and tariff references. Its starting condition is shown in its source explanation; the journey view uses your selected starting SOC.</p><label>Trip distance (km)<input className="f-input" aria-label="Trip distance (km)" type="number" min="0" max="500" value={distance} onChange={event=>setDistance(Number(event.target.value))}/></label>{budgetOpen&&<SocEnergyPlanning vehicleId={id} routeKm={distance} end={end}/>}</details></>}</div>
 <details className="f-card" onToggle={event=>{if(event.currentTarget.open)openModel(true);}}><summary className="cursor-pointer">Short-term battery prediction and model details</summary>{modelOpen&&<SocForecastCard key={id} vehicleId={id} showAnalysis={user?.role==='trickee_admin'}/>}</details>
 </>;
}

export function FleetEnergyPlanning({children}:{children?:ReactNode}){
 const workspace=useFleetWorkspace();const path=usePathname();const router=useRouter();
 const [chosen,choose]=useState('');const [km,route]=useState(10);
 if(!workspace)return null;
 const vehicles=workspace.data.vehicles;const vehiclePage=path==='/vehicle'||path.startsWith('/vehicle/');
 const pathId=path.startsWith('/vehicle/')?decodeURIComponent(path.split('/')[2]):null;
 const id=pathId?vehicles.find(v=>v.vehicle_id===pathId||v.source_vehicle===pathId)?.vehicle_id:vehicles.find(v=>v.vehicle_id===chosen)?.vehicle_id||vehicles[0]?.vehicle_id;
 if(!id)return <div role="alert"><p>Choose a vehicle in this fleet to open its forecast.</p><button className="f-button" type="button" onClick={()=>router.push('/vehicle')}>Choose vehicle</button></div>;
 const select=(next:string)=>{
  if(next===id||!vehicles.some(v=>v.vehicle_id===next))return;
  if(vehiclePage)router.push(`/vehicle/${encodeURIComponent(next)}`,{scroll:false});
  else choose(next);
 };
 return <div className="finance-product mb-6 space-y-4">
  {path==='/routes'&&<p className="f-caption">Independent battery what-if calculator: this outlook uses the vehicle and distance entered here. Route Intelligence below calculates its own battery outlook from the selected road route.</p>}
  <div className="f-actions mb-3">
   <label>{vehiclePage?'Vehicle':'Energy planning vehicle'} <select className="f-input" value={id} onChange={e=>select(e.target.value)}>{vehicles.map(v=><option key={v.vehicle_id} value={v.vehicle_id}>{v.presentation?.vehicle_name_reference?.name||v.oem||'EV'} · {v.source_vehicle||v.vehicle_code}</option>)}</select></label>
   {!vehiclePage&&<label>Trip distance (km) <input className="f-input" type="number" min={0} max={500} value={km} onChange={e=>route(Number(e.target.value))}/></label>}
  </div>
  {vehiclePage?<><h1 className="page-title">Vehicle forecasts</h1><VehicleForecastViews key={id} id={id} start={workspace.data.start} end={workspace.data.end}>{children}</VehicleForecastViews></>:<SocEnergyPlanning vehicleId={id} routeKm={km} end={workspace.data.end}/>}
 </div>;
}
