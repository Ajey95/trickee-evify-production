import {observedSoc,reportedTimestamp} from './observed-telemetry';

export type ReviewPriority={level?:string;basis?:string;evidence_status?:string;soc_evidence_status?:string;as_of?:string|null;source?:string;planning_soc?:string|null;critical_below_pct?:string;high_below_pct?:string};
export type PositionPoint={vehicle_id:string;driver_id:string;driver_code:string;lat:number;lng:number;soc?:number|null;recorded_at?:string|null;location_evidence?:string;location_observed_at?:string|null;location_estimated_for?:string|null;soc_as_of?:string|null;soc_evidence_status?:string;demo_only?:boolean;risk_level?:string|null;review_priority?:ReviewPriority};
const priorities=['critical','high','medium','low','unknown'] as const;
export function mapReview(point:Pick<PositionPoint,'risk_level'|'review_priority'>){
 const value=point.review_priority?.level||point.risk_level;
 const raw=typeof value==='string'?value.trim().toLowerCase():'unknown';
 const level=priorities.find(value=>value===raw)||'unknown';
 return {level,label:level==='unknown'?'Needs verification':level.charAt(0).toUpperCase()+level.slice(1),rank:priorities.indexOf(level),evidence:point.review_priority?.evidence_status==='estimated'?'Estimated':'Calculated',basis:point.review_priority?.basis||'Existing risk indicator; its method and evidence need verification.'};
}
export function mapSoc(point:PositionPoint){
 const at=point.soc_as_of!==undefined?point.soc_as_of:point.demo_only?undefined:point.recorded_at;
 const value=observedSoc({soc:point.soc,recorded_at:at});
 const label=point.soc_evidence_status==='estimated'||(!point.soc_evidence_status&&point.demo_only)?'Estimated SOC':point.soc_evidence_status==='calculated'?'Calculated SOC':point.soc_evidence_status==='provider_recorded'?'Provider recorded SOC':'Recorded SOC';
 return {value,label};
}
export function positionEvidence(point:PositionPoint){
 const at=reportedTimestamp(point.location_observed_at??point.recorded_at);
 if(point.location_evidence==='estimated')return {label:'Estimated position',at:null,estimateFor:point.location_estimated_for};
 return {label:point.location_evidence==='provider_recorded'?'Provider recorded position':point.location_evidence==='driver_reported'?'Driver reported position':at!==null?'Recorded position':'Position source needs verification',at,estimateFor:null};
}
