import type {WeekPlan} from '../types/week-plan';
export function weekPlanCsv(plan:WeekPlan):(string|number)[][] {
 const known=(n:string|number|null|undefined)=>n??'Needs verification';
 return [
  ['Seven-day vehicle plan','Estimated; not a dispatch booking or observed activity'],
  ['Vehicle',plan.vehicle.code,'Model',plan.vehicle.model,'Model evidence',plan.vehicle.model_evidence],
  ['Plan',plan.plan_id,'Version',plan.version,'Calculated at',plan.calculated_at,'Timezone',plan.timezone,'Currency',plan.currency],
  ['History start',plan.source.history_start,'History end',plan.source.history_end,'Provider evidence through',known(plan.source.evidence_through),'Inventory as of',known(plan.source.inventory_as_of)],
  ['Activity revision',known(plan.source.activity_revision),'Source digest',plan.source.digest],
  ...Object.entries(plan.assumptions).map(([key,value])=>['Assumption',key,known(value)]),
  ['Daily totals','Date','Evidence','Requested km','Allocated km','Unallocated km','Driving minutes','Opening kWh','Closing kWh','Used kWh','Added kWh','Wall kWh','Charging budget INR','Opening SOC %','Closing SOC %','Minimum SOC %','Status','Reasons'],
  ...plan.days.map(d=>['Day',d.date,'Estimated',d.requested_km,d.distance_km,d.unserved_km,d.driving_minutes,d.opening_kwh,d.closing_kwh,d.used_kwh,d.added_kwh,d.wall_kwh,known(d.charging_cost),d.opening_soc,d.closing_soc,d.minimum_soc,d.status,d.reasons.join('; ')]),
  ['Hourly values','Date','Time IST','Estimated SOC %'],
  ...plan.days.flatMap(d=>d.hours.map(h=>['Hour',d.date,h.hour,h.soc])),
  ['Activities','Date','Start IST','End IST','Activity','Evidence','Distance km','Used kWh','Added kWh','Opening kWh','Closing kWh','Start SOC %','End SOC %','Origin latitude','Origin longitude','Destination latitude','Destination longitude','Assumptions'],
  ...plan.days.flatMap(d=>d.activities.map(a=>['Activity',d.date,a.start,a.end,a.kind,a.evidence_status,a.distance_km,a.used_kwh,a.added_kwh,a.opening_kwh,a.closing_kwh,a.start_soc,a.end_soc,known(a.origin?.lat),known(a.origin?.lng),known(a.destination?.lat),known(a.destination?.lng),a.note])),
  ...plan.notes.map(note=>['Note',note]),
 ];
}
