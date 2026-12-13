import {makeSeedOrder} from './fleet-insights';
import type {User} from '@/fleet-release/types';
import type {FleetWorkspace} from './fleet-workspace';
import {readAuthSessionVersion} from '@/lib/auth-storage';
type Binding={workspace:FleetWorkspace; user:Pick<User,'id'|'role'|'fleet_id'>; version:number};
let binding:Binding|null=null;
export function installFleetWorkspace(next:Binding){binding=next;return ()=>{if(binding===next)binding=null;};}
export function activeFleetWorkspace(){return binding&&binding.version===readAuthSessionVersion()?binding.workspace:null;}
export function fleetWorkspaceRequest(endpoint:string,options:RequestInit,user:User|null|undefined){
 if(endpoint.startsWith('/routes/plan')||endpoint.startsWith('/auth/')||endpoint.startsWith('/fleet/planning/')||endpoint.startsWith('/fleet/dataset')||endpoint.startsWith('/finance/')||endpoint.startsWith('/fleet/energy-plan')||endpoint.startsWith('/soc5/vehicles/'))return null;
 if(!binding)return null;
 if(binding.version!==readAuthSessionVersion()||!user||user.id!==binding.user.id||user.role!==binding.user.role||user.fleet_id!==binding.user.fleet_id)return {success:false,data:null,status:403,error:'Fleet dataset session changed. Reload the workspace.'};
 if(options.signal?.aborted)return {success:false,data:null,status:499,error:'Request cancelled'};
 return binding.workspace.read(endpoint,options);
}
export function ownsFleetDemoResult(value:unknown,vehicle?:string|null){
 const workspace=activeFleetWorkspace();
 if(!workspace?.owns(value))return false;
 const row=value as Record<string,unknown>;
 return row.demo_only===true&&row.decision_authorized===false&&(!vehicle||!row.vehicle_id||row.vehicle_id===vehicle);
}
export function fleetDemoPoint(index=0,vehicleId?:string){const places=activeFleetWorkspace()?.places;return (vehicleId?places?.filter(p=>p.vehicle_id===vehicleId):places)?.[index];}

export function fleetDemoOrder(vehicleId?:string){const workspace=activeFleetWorkspace();return workspace?makeSeedOrder(workspace.data,vehicleId):null;}
