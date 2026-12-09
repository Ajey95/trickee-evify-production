import type {Data, Value} from "./model";

export type BarPoint = {label:string;value:number|null};
export function quantity(value:Value|undefined):number|null {
  if(value===null||value===undefined||(typeof value==="string"&&!value.trim())||typeof value==="boolean"||typeof value==="object")return null;
  const number=Number(value);
  return Number.isFinite(number)?number:null;
}
export function formatted(value:Value|undefined,unit=""):string {
  const number=quantity(value);
  return number===null?"Unavailable":`${number.toLocaleString(undefined,{minimumFractionDigits:/^[A-Z]{3}$/.test(unit)||unit.startsWith("kg ")?2:0,maximumFractionDigits:2})}${unit?` ${unit}`:""}`;
}
export function records(value:Value|undefined):Data[] {
  return Array.isArray(value)?value.filter((v):v is Data=>v!==null&&typeof v==="object"&&!Array.isArray(v)):[];
}
export function points(value:Value|undefined,key:string):BarPoint[] {
  return records(value).map(row=>({label:String(row.day??row.due??"Date unavailable"),value:quantity(row[key])}));
}
export const stateLabels:Record<string,string> = {
  available:"Estimate available", insufficient_data:"More evidence needed", unknown:"Unknown",
  infeasible:"Target exceeds supported work capacity", negative_margin:"Work contribution is not positive",
  sufficient:"Declared capacity can cover the target", insufficient:"Declared work capacity is insufficient",
  no_extra_km:"No additional work target", pending:"Evidence pending", partial:"Partial evidence",
  historical_coverage_unknown:"Historical coverage is not established",
};
export const inputActions:Record<string,string> = {
  payment_unentered:"Enter cumulative payment evidence for each obligation.",
  refresh_cash_snapshot:"Review and refresh the cash close after these corrections.",
  no_work_distance:"Review covered all-work kilometres, including unpaid work travel.",
  post_snapshot_cash_incomplete:"Complete workday cash records after the cash close.",
  projected_settlement_unknown:"Confirm when expected payouts will be received.",
  historical_deadline_no_settlement_proof:"Add payment proof for the historical due date.",
  earlier_obligation_payment_unknown:"Confirm earlier obligation payments before allocating remaining cash.",
  no_goal:"Add a dated goal and cash close.",
};
