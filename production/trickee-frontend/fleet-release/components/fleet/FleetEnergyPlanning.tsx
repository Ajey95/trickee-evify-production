"use client";
import {useState} from 'react';
import {usePathname} from 'next/navigation';
import {useFleetWorkspace} from './FleetWorkspaceBoundary';
import {SocEnergyPlanning} from '@/components/finance/SocEnergyPlanning';
export function FleetEnergyPlanning(){const workspace=useFleetWorkspace();const path=usePathname();const [chosen,choose]=useState('');const [km,route]=useState(10);if(!workspace)return null;const vehicles=workspace.data.vehicles;const id=path.startsWith('/vehicle/')?path.split('/')[2]:chosen||vehicles[0]?.vehicle_id;if(!id)return null;return <div className="finance-product mb-6"><div className="f-actions mb-3"><label>Energy planning vehicle <select className="f-input" value={id} onChange={e=>choose(e.target.value)}>{vehicles.map(v=><option key={v.vehicle_id} value={v.vehicle_id}>{v.vehicle_code}</option>)}</select></label><label>Trip distance (km) <input className="f-input" type="number" min={0} max={500} value={km} onChange={e=>route(Number(e.target.value))}/></label></div><SocEnergyPlanning vehicleId={id} routeKm={km} end={workspace.data.end}/></div>}
