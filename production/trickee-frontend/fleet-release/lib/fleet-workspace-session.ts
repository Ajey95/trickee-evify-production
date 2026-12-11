import type {User} from '@/fleet-release/types';
import type {FleetWorkspace} from './fleet-workspace';
import {readAuthSessionVersion} from '@/lib/auth-storage';
type Binding={workspace:FleetWorkspace; user:Pick<User,'id'|'role'|'fleet_id'>; version:number};
let binding:Binding|null=null;
export function installFleetWorkspace(next:Binding){binding=next;return ()=>{if(binding===next)binding=null;};}
export function activeFleetWorkspace(){return binding&&binding.version===readAuthSessionVersion()?binding.workspace:null;}
export function fleetWorkspaceRequest(endpoint:string,options:RequestInit,user:User|null|undefined){
 if(endpoint.startsWith('/auth/')||endpoint.startsWith('/fleet/dataset')||endpoint.startsWith('/finance/')||endpoint.startsWith('/fleet/energy-plan'))return null;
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
export function fleetDemoPoint(index=0){return activeFleetWorkspace()?.places[index];}

export function fleetDemoOrder(){
 const workspace=activeFleetWorkspace();const v=workspace?.data.vehicles[0];
 const day=v?.days.at(-1);const trip=day?.trips[0] as Record<string,any>|undefined;
 if(!trip)return null;
 return {orderId:String(trip.reference),waitMinutes:'3',distanceKm:String(trip.km),requiredRangeKm:String(Number(trip.km)*1.2),pickupLat:String(trip.origin?.latitude),pickupLng:String(trip.origin?.longitude),dropLat:String(trip.destination?.latitude),dropLng:String(trip.destination?.longitude)};
}
