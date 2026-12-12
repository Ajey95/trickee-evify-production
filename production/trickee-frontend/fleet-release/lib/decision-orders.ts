import {buildDriverContext,parseOrderInput} from './operational-inputs.mjs';
import type {Driver,Vehicle} from '@/fleet-release/types';

export const MAX_SELECTED_ORDERS=10;
export const orderFields=[['orderId','Order ID','text',undefined,undefined],['waitMinutes','Preparation time (minutes)','number',0,180],['distanceKm','Delivery distance (km)','number',0.01,200],['requiredRangeKm','Required range (km)','number',0.01,500],['pickupLat','Pickup latitude','number',-90,90],['pickupLng','Pickup longitude','number',-180,180],['dropLat','Drop-off latitude','number',-90,90],['dropLng','Drop-off longitude','number',-180,180]] as const;
export type OrderInput=Record<(typeof orderFields)[number][0],string>;
export type OrderEntry={key:string;input:OrderInput;selected:boolean};
export const emptyOrderInput=():OrderInput=>({orderId:'',waitMinutes:'',distanceKm:'',requiredRangeKm:'',pickupLat:'',pickupLng:'',dropLat:'',dropLng:''});

export function parseSelectedOrders(entries:OrderEntry[]){
 const selected=entries.filter(entry=>entry.selected);
 if(!selected.length)throw new Error('Select at least one order to evaluate.');
 if(selected.length>MAX_SELECTED_ORDERS)throw new Error(`Select at most ${MAX_SELECTED_ORDERS} orders per evaluation.`);
 const seen=new Set<string>();
 return selected.map(entry=>{
  const payload=parseOrderInput(entry.input);
  if(seen.has(payload.order_id))throw new Error(`Order ID ${payload.order_id} is repeated. Use a unique ID for each order.`);
  seen.add(payload.order_id);return {...entry,payload};
 });
}

export function decisionContext(drivers:Driver[],vehicles:Vehicle[],fleetLive:any,liveMap:any,driverId:string){
 const driver=drivers.find(row=>row.id===driverId);
 if(!driver)throw new Error('Select a driver before evaluating orders.');
 const vehicleFor=(id:string)=>vehicles.find(row=>((row.latest_telemetry??row.latest)?.driver_id??row.latest_driver?.id)===id);
 const liveFor=(id:string)=>fleetLive?.drivers?.find((row:any)=>row.driver_id===id);
 const pointFor=(id:string)=>liveMap?.vehicle_points?.find((row:any)=>row.driver_id===id);
 const vehicle=vehicleFor(driverId);const latest=vehicle?.latest_telemetry??vehicle?.latest;
 const driverPayload=buildDriverContext(driver,vehicle,liveFor(driverId),pointFor(driverId));
 if(!driverPayload||!latest||!Number.isFinite(latest.speed))throw new Error('The selected driver needs an assigned vehicle with battery, GPS, speed and range evidence.');
 return {driverPayload,vehicleId:vehicle!.id,driverId,latest,stopDuration:liveFor(driverId)?.wait?.current_stop_duration_min,
  availableDrivers:drivers.map(row=>buildDriverContext(row,vehicleFor(row.id),liveFor(row.id),pointFor(row.id))).filter(Boolean)};
}
export type DecisionContext=ReturnType<typeof decisionContext>;
export function orderDecisionSteps(api:any,context:DecisionContext,payload:any,dataset:boolean){
 const {driverPayload,latest}=context;
 const identity=dataset?{vehicle_id:context.vehicleId,driver_id:context.driverId}:{};
 const waitPayload={...identity,driver_location:driverPayload.current_location,restaurant_location:payload.pickup_location,prep_min:payload.restaurant_wait_min,current_speed_kmph:latest.speed,ignition_on:latest.ignition_on,charge_plug:latest.charge_plug,current_stop_duration_min:context.stopDuration};
 const assignmentPayload={...identity,available_drivers:context.availableDrivers,order:payload};
 const chargingPayload={...identity,driver:driverPayload,order:payload};
 return [
  {id:'wait',label:'Wait Decision',payload:waitPayload,run:()=>api.intelligence.waitTime(waitPayload)},
  {id:'order',label:'Order Assignment',payload:assignmentPayload,run:()=>api.intelligence.assignOrder(assignmentPayload)},
  {id:'charging',label:'Charging Decision',payload:chargingPayload,run:()=>api.intelligence.chargingDecision(chargingPayload)},
 ];
}
