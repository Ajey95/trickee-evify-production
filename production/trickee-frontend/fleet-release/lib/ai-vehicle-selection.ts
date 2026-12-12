import type {Driver,Vehicle} from '@/fleet-release/types';

export function assignedVehicleDriver(vehicle:Vehicle|undefined,drivers:Driver[]){
 if(!vehicle)return undefined;
 const assigned=drivers.filter(driver=>driver.current_vehicle===vehicle.id);
 if(assigned.length)return assigned.length===1?assigned[0]:undefined;
 return drivers.find(driver=>driver.id===vehicle.latest_driver?.id&&!driver.current_vehicle);
}
export function vehicleChoiceLabel(vehicle:Vehicle){
 if(vehicle.vehicle_name_reference?.name?.trim())return `${vehicle.vehicle_code} — ${vehicle.vehicle_name_reference.name.trim()}`;
 const make=vehicle.make?.toLowerCase()==='jsa'?'JSA':vehicle.make?.replace(/^\w/,letter=>letter.toUpperCase());
 const model=vehicle.model?.trim();
 const name=model&&!['dataset-linked vehicle','historical dataset shell','unknown'].includes(model.toLowerCase())?model:make;
 const fullName=make&&name&&!name.toLowerCase().startsWith(make.toLowerCase())?`${make} ${name}`:name;
 return `${vehicle.vehicle_code} — ${fullName||'Vehicle name needs verification'}`;
}
