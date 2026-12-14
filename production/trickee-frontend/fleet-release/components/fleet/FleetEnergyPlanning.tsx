"use client";
import {useState} from 'react';
import {usePathname,useRouter} from 'next/navigation';
import {useFleetWorkspace} from './FleetWorkspaceBoundary';
import {SocEnergyPlanning} from '@/components/finance/SocEnergyPlanning';
import {SocForecastCard} from '@/components/finance/SocForecast';
import {useAuth} from '@/fleet-release/components/FleetAuthBridge';
import {NextDayForecast} from '../vehicle/NextDayForecast';

export function FleetEnergyPlanning(){
 const workspace=useFleetWorkspace();const path=usePathname();const router=useRouter();const {user}=useAuth();
 const [chosen,choose]=useState('');const [km,route]=useState(10);
 if(!workspace)return null;
 const vehicles=workspace.data.vehicles;const vehiclePage=path==='/vehicle'||path.startsWith('/vehicle/');
 const id=path.startsWith('/vehicle/')?decodeURIComponent(path.split('/')[2]):vehicles.find(v=>v.vehicle_id===chosen)?.vehicle_id||vehicles[0]?.vehicle_id;
 if(!id)return null;
 const select=(next:string)=>{
  if(next===id||!vehicles.some(v=>v.vehicle_id===next))return;
  if(vehiclePage)router.push(`/vehicle/${encodeURIComponent(next)}`,{scroll:false});
  else choose(next);
 };
 return <div className="finance-product mb-6 space-y-4">
  {path==='/routes'&&<p className="f-caption">Independent battery what-if calculator: this outlook uses the vehicle and distance entered here. Route Intelligence below calculates its own battery outlook from the selected road route.</p>}
  <div className="f-actions mb-3">
   <label>Energy planning vehicle <select className="f-input" value={id} onChange={e=>select(e.target.value)}>{vehicles.map(v=><option key={v.vehicle_id} value={v.vehicle_id}>{v.source_vehicle||v.vehicle_code} · {v.oem}</option>)}</select></label>
   <label>Trip distance (km) <input className="f-input" type="number" min={0} max={500} value={km} onChange={e=>route(Number(e.target.value))}/></label>
  </div>
  {vehiclePage&&<><SocForecastCard key={id} vehicleId={id} showAnalysis={user?.role==='trickee_admin'}/><p className="f-caption">The five-minute model outlook uses recorded battery observations at the displayed time. The trip budget below uses dated estimated inventory; it has a separate starting battery level.</p></>}
  {vehiclePage&&<NextDayForecast key={id} vehicleId={id} start={workspace.data.start} end={workspace.data.end}/>}
  <SocEnergyPlanning vehicleId={id} routeKm={km} end={workspace.data.end}/>
 </div>;
}
