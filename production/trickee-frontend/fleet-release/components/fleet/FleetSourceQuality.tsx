"use client";
import React from "react";
import {useFleetWorkspace} from './FleetWorkspaceBoundary';
import type {FleetDatasetVehicle} from '@/fleet-release/types/fleet-dataset';
const words=(value:string)=>value.replaceAll('_',' ');
export function FleetSourceQuality({vehicles}:{vehicles?:FleetDatasetVehicle[]}){
 const context=useFleetWorkspace();const rows=vehicles||context?.data.vehicles;if(!rows)return null;
 return <section aria-label="Provider source quality" className="rounded-xl border border-bg-border p-4"><h2 className="font-semibold">Provider source quality</h2><p className="my-2 text-sm text-text-dim">Source observations and qualified distance retain their original dates and checks. Missing or flagged readings are separate from planning estimates.</p>
  <div className="max-h-80 overflow-auto rounded-lg border border-bg-border" tabIndex={0} aria-label="Scrollable source quality table"><table className="w-full min-w-[660px] text-left text-xs"><thead className="sticky top-0 z-10 bg-bg-card"><tr><th className="p-3">Vehicle</th><th>Qualified distance (km)</th><th>Distance status</th><th>Source checks</th></tr></thead><tbody>{rows.map(v=><tr key={v.vehicle_id} className="border-t border-bg-border"><td className="p-3">{v.source_vehicle}</td><td>{v.observed_km??'Needs verification'}</td><td>{words(v.distance_status)}</td><td className="max-w-sm p-2">{v.issues.length?<details><summary className="cursor-pointer">{v.issues.length} source checks</summary><ul className="space-y-1 py-2">{v.issues.map(rule=><li key={rule}>{words(rule)}</li>)}</ul></details>:v.distance_reason||'No source checks supplied'}</td></tr>)}</tbody></table></div>
 </section>;
}
