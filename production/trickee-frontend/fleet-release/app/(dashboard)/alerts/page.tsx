"use client";

import React, {useCallback, useEffect, useRef, useState} from "react";
import {Badge} from "@/fleet-release/components/ui/Badge";
import {Card} from "@/fleet-release/components/ui/Card";
import {Button} from "@/fleet-release/components/ui/Button";
import {Bell, CheckCircle2} from "lucide-react";
import type {Alert} from "@/fleet-release/types";
import {api} from "@/lib/api";
import {reportedSoh, sohLabel} from "@/fleet-release/components/fleet/FleetBatteryHealth";
import {activeFleetWorkspace} from "@/fleet-release/lib/fleet-workspace-session";
import {RoleGuard} from "@/fleet-release/components/layout/RoleGuard";

const time = (value?:string|null) => value && Number.isFinite(Date.parse(value))
  ? new Intl.DateTimeFormat("en-IN", {timeZone:"Asia/Kolkata",day:"2-digit",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit",second:"2-digit",hour12:false}).format(new Date(value))+" IST"
  : "Time unavailable";
const words=(value:string)=>value.replaceAll("_"," ");
const evidence=(value?:string)=>({provider_recorded:"Provider recorded",calculated:"Calculated",estimated:"Estimated",unavailable:"Needs verification"}[value||""]||"Application record");
const chargingIssue=(row:Alert)=>["charging_issue","charging_fault"].includes(row.alert_type);
const priorityOf=(row:Alert)=>chargingIssue(row)?"critical":row.severity||(["driver_risk","low_soc_parked"].includes(row.alert_type)?"high":row.alert_type==="reroute"?"review":"unspecified");
const priorityLabel=(row:Alert)=>priorityOf(row)==="critical"?"Immediate vehicle check":priorityOf(row)==="high"?(row.evidence_type?"High — source review":"High — application alert"):priorityOf(row)==="review"?"Review":"Priority not supplied";
const labels:Record<string,string>={flagged_checks:"Flagged source checks",affected_source_days:"Affected source days",affected_metrics:"Affected calculations",soc_pct:"Observed SOC (%)",review_below_pct:"Review below (%)",covered_minutes:"Qualified interval minutes",coverage_pct:"Calendar coverage (%)",selected_days:"Selected calendar days",source_days:"Days with source records",estimated_soc_pct:"Estimated closing SOC (%)",closing_kwh:"Estimated closing energy (kWh)",capacity_kwh:"Planning capacity (kWh)",delta_km:"Distance counter change (km)",maximum_kmh:"Maximum permitted interval speed (km/h)",seconds:"Interval duration (seconds)"};
const value=(input:unknown):string=>input==null?"Needs verification":Array.isArray(input)?input.map(String).map(words).join(", "):typeof input==="number"?input.toLocaleString("en-IN",{maximumFractionDigits:2}):String(input);
function NearestCharger({context}:{context:Alert["nearest_charger_context"]}){
  if(!context)return null;
  const station=context.station;
  const url=station?.source_url?.startsWith("https://openchargemap.org/site/poi/details/")?station.source_url:undefined;
  return <section aria-label="Nearest charger candidate" className="space-y-2 rounded-xl border border-bg-border bg-bg-primary/40 p-3 text-sm">
    <h4 className="font-semibold">Nearest charger candidate</h4>
    {station?<><p className="font-semibold">{station.name||"Station name needs verification"}</p><p>{context.distance_m==null?"Distance needs verification":`${(context.distance_m/1000).toLocaleString("en-IN",{minimumFractionDigits:2,maximumFractionDigits:2})} km straight-line from this vehicle’s recorded position`}</p><p>{station.address||"Address needs verification"}</p>{station.operator&&<p>Operator: {station.operator}</p>}{url&&<a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center underline">View station source</a>}</>:<p>Needs verification. {context.reason}</p>}
    {context.position&&<p>Position observed: {time(context.position.observed_at)} · geographic meaning {context.position.geographic_meaning||"unconfirmed"}.</p>}
    {station&&<p className="text-text-dim">A published location candidate; geographic match, road access, connector compatibility and current availability need checking.</p>}
    <details><summary className="min-h-8 cursor-pointer text-text-dim">Charger search & source details</summary><div className="space-y-2 pt-2 text-text-dim"><p>{context.note||context.reason}</p><p>Search radius: {context.radius_m/1000} km.</p>{context.catalog&&<p>{context.catalog.source} · published {context.catalog.published_at||"date needs verification"} · checked {context.catalog.checked_on||"date needs verification"}.</p>}{station?.connections?.length?<p>Published connectors: {station.connections.map(c=>`${c.type}${c.power_kw==null?"":` (${c.power_kw} kW)`}`).join(", ")}. Confirm suitability for this vehicle.</p>:null}{station?.published_status&&<p>Published status: {station.published_status}; current availability is unknown.</p>}</div></details>
  </section>;
}
const fieldClass="min-h-11 w-full rounded-lg border border-bg-border bg-bg-card px-3 py-2 text-sm text-text-primary";

export default function AlertsPage(){
  const workspace=activeFleetWorkspace();
  const [alerts,setAlerts]=useState<Alert[]>([]),[error,setError]=useState(""),[loading,setLoading]=useState(true);
  const [vehicle,setVehicle]=useState(""),[kind,setKind]=useState(""),[priority,setPriority]=useState(""),[includeDismissed,setIncludeDismissed]=useState(false),[visible,setVisible]=useState(50);
  const [dismissedExamples,setDismissedExamples]=useState<Set<string>>(new Set());
  const pending=useRef(new Set<string>()),[resolving,setResolving]=useState(new Set<string>());
  const generation=useRef(0);
  const load=useCallback(async()=>{
    const own=++generation.current;setLoading(true);setError("");
    try{const reply=await api.alerts.list();if(own!==generation.current)return;
      if(reply.success)setAlerts(reply.data);else{setAlerts([]);setError(reply.error||"Unable to load alerts");}
    }catch{if(own===generation.current){setAlerts([]);setError("Unable to load alerts. Please retry.");}}
    finally{if(own===generation.current)setLoading(false);}
  },[]);
  useEffect(()=>{const lifecycle=generation;void load();return()=>{lifecycle.current++;};},[load,workspace]);
  const resolve=async(id:string)=>{
    if(pending.current.has(id))return;
    const own=generation.current;pending.current.add(id);setResolving(new Set(pending.current));setError("");
    try{const reply=await api.alerts.resolve(id);if(own!==generation.current)return;
      if(reply.success)setAlerts(rows=>rows.map(row=>row.id===id?{...row,is_resolved:true}:row));
      else setError(reply.error||"Unable to update this review. Please retry.");
    }catch{if(own===generation.current)setError("Unable to update this review. Please retry.");}
    finally{pending.current.delete(id);setResolving(new Set(pending.current));}
  };
  const selected=alerts.filter(row=>(!vehicle||row.vehicle_id===vehicle)&&(!kind||(row.evidence_type||"application")===kind)&&(!priority||priorityOf(row)===priority)&&(includeDismissed||!row.is_resolved));
  const vehicles=[...new Map(alerts.map(row=>[row.vehicle_id||row.vehicle_code,row])).values()];
  const exampleVehicle=workspace?.data.vehicles.find(v=>v.vehicle_id===vehicle)||(!vehicle?workspace?.data.vehicles[0]:undefined);
  const exampleKey=exampleVehicle?`${workspace?.fingerprint}:${exampleVehicle.vehicle_id}`:"";
  const exampleCharger=alerts.find(row=>row.vehicle_id===exampleVehicle?.vehicle_id)?.nearest_charger_context;
  const criticalCount=selected.filter(row=>priorityOf(row)==="critical").length;
  const reviewCount=selected.filter(row=>priorityOf(row)==="high").length;
  const filter=(setter:(v:string)=>void)=>(event:React.ChangeEvent<HTMLSelectElement>)=>{setter(event.target.value);setVisible(50);};
  return <RoleGuard allowedRoles={["trickee_admin","fleet_operator","driver"]}>
    <div className="space-y-5 pb-12">
      <header className="flex flex-wrap items-start justify-between gap-3"><div><h1 className="page-title">Alerts & reviews</h1><p className="mt-2 max-w-3xl text-sm text-text-dim">Dated observations, source checks and planning estimates. Source times are preserved; these records do not establish current vehicle condition or a message sent to a driver.</p></div><Button variant="outline" onClick={()=>void load()} disabled={loading||resolving.size>0}>Refresh alerts</Button></header>
      <section aria-label="Alert filters" className="grid gap-3 sm:grid-cols-3">
        <label className="text-xs text-text-dim">Vehicle<select aria-label="Alert vehicle" className={fieldClass} value={vehicle} onChange={filter(setVehicle)}><option value="">All vehicles</option>{vehicles.map(row=><option key={row.vehicle_id||row.vehicle_code} value={row.vehicle_id||row.vehicle_code}>{row.vehicle_code} · {row.oem?.toUpperCase()||"Vehicle"}</option>)}</select></label>
        <label className="text-xs text-text-dim">Evidence<select aria-label="Alert evidence" className={fieldClass} value={kind} onChange={filter(setKind)}><option value="">All evidence</option>{[...new Set(alerts.map(row=>row.evidence_type||"application"))].sort().map(key=><option key={key} value={key}>{evidence(key)}</option>)}</select></label>
        <label className="text-xs text-text-dim">Review priority<select aria-label="Alert priority" className={fieldClass} value={priority} onChange={filter(setPriority)}><option value="">All priorities</option>{[...new Set(alerts.map(priorityOf))].sort().map(key=><option key={key} value={key}>{key==="critical"?"Immediate vehicle check":key==="high"?"High":key==="review"?"Review":"Priority not supplied"}</option>)}</select></label>
      </section>
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm"><p role="status">{selected.length} matching alerts · {criticalCount} immediate checks · {reviewCount} high-priority reviews</p><label className="flex min-h-11 items-center gap-2"><input type="checkbox" checked={includeDismissed} onChange={event=>setIncludeDismissed(event.target.checked)}/>Include dismissed / resolved</label></div>
      {workspace&&<p className="text-xs text-text-dim">The fleet date range above applies to every review. Dismissals apply only to this workspace session and do not resolve an underlying fault.</p>}
      {exampleVehicle&&!dismissedExamples.has(exampleKey)&&<aside aria-label="Charging issue example" className="space-y-3 rounded-xl border-2 border-accent-red bg-accent-red/10 p-4 text-sm">
        <p className="font-bold text-accent-red">Example scenario · not a reported fault</p>
        <h2 className="text-lg font-bold text-accent-red">Charging issue — please check the vehicle immediately</h2>
        <p className="font-semibold">{exampleVehicle.source_vehicle} · {exampleVehicle.oem.toUpperCase()}</p>
        <p>Illustrated issue: charging stopped unexpectedly and the connection needs inspection. Check the vehicle and charging connection with the operator before continuing the charging plan.</p>
        <p className="text-text-dim">This example follows the selected vehicle. It is separate from the recorded alert count, has no fault-event timestamp, and sends no notification.</p>
        <NearestCharger context={exampleCharger}/>{!exampleCharger&&<p className="text-text-dim">{loading?"Loading vehicle-specific charger context…":"Nearest charger needs verification: no qualified charger context was supplied for this vehicle."}</p>}
        <Button variant="outline" onClick={()=>setDismissedExamples(previous=>new Set(previous).add(exampleKey))}>Dismiss example</Button>
      </aside>}
      {error&&<div role="alert" className="rounded-xl border border-accent-red/40 p-4 text-accent-red">{error}<Button className="ml-3" onClick={()=>void load()} disabled={loading||resolving.size>0}>Retry alerts</Button></div>}
      {loading&&<p role="status">Loading alert evidence…</p>}
      <section aria-label="Vehicle alerts" className="space-y-4">
        {selected.slice(0,visible).map(row=>{
          const session=row.resolution_kind==="session_dismissal";
          const sourceTime=row.source_time||(!session?row.created_at:null);
          const sourceVehicle=workspace?.data.vehicles.find(v=>v.vehicle_id===row.vehicle_id);
          const sohObservedAt=reportedSoh(sourceVehicle)?.observed_at;
          const sohReadingTime=sohObservedAt && Number.isFinite(Date.parse(sohObservedAt)) ? sohObservedAt : null;
          return <article key={row.id} aria-label={`${row.vehicle_code} ${row.title||words(row.alert_type)}`} className="min-w-0">
            <Card className={`space-y-4 overflow-hidden ${row.is_resolved?"opacity-70":""} ${chargingIssue(row)?"border-2 border-accent-red bg-accent-red/10":""}`}>
              <div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0"><div className="mb-2 flex flex-wrap gap-2"><Badge variant={["high","critical"].includes(priorityOf(row))?"error":"info"}>{evidence(row.evidence_type)}</Badge>{<span className={["high","critical"].includes(priorityOf(row))?"text-sm text-accent-red":"text-sm text-text-dim"}>{priorityLabel(row)}</span>}</div><h2 className="break-words font-bold text-text-primary">{row.vehicle_code||"Vehicle"} {row.oem&&`· ${row.oem.toUpperCase()}`}</h2><h3 className="mt-1 text-base font-semibold">{chargingIssue(row)?"Charging issue — please check the vehicle immediately":row.title||words(row.alert_type)}</h3>{row.driver_name&&<p className="text-sm text-text-dim">Driver: {row.driver_name}</p>}</div><Bell className="size-5 shrink-0 text-accent-teal"/></div>
              <p className="text-sm leading-relaxed">{row.message}</p>
              <p className="text-sm text-text-dim">{sourceTime?`${row.time_basis==="source_window"?"First flagged source time":row.source_time?"Source time":"Application alert created"}: ${time(sourceTime)}`:row.time_basis==="planning_day"?`Planning date: ${row.planning_date} · no event time recorded`:row.selection_period?`Source review period: ${row.selection_period.start}–${row.selection_period.end} · event time unavailable`:"Event time unavailable"}</p>
              {row.last_observation&&row.last_observation!==sourceTime&&<p className="text-sm text-text-dim">Last flagged source time: {time(row.last_observation)}</p>}
              {row.vehicle_id && <div className="text-sm">
                <p>Latest provider SOH in selected period <strong>{sohLabel(sourceVehicle)}</strong></p>
                <p className="text-text-dim">SOH reading time {sohReadingTime
                  ? <time dateTime={sohReadingTime}>{time(sohReadingTime)}</time>
                  : "unavailable"}</p>
              </div>}
              {row.suggested_action&&<div className="rounded-xl border border-accent-teal/25 bg-accent-teal/5 p-3 text-sm"><strong>Suggested next action</strong><p className="mt-1">{row.suggested_action}</p></div>}
              {row.nearest_charger_context&&["low_soc","battery_plan","charging_issue","charging_fault"].includes(row.alert_type)&&<NearestCharger context={row.nearest_charger_context}/>}
              <details className="min-w-0 rounded-xl border border-bg-border p-3"><summary className="min-h-8 cursor-pointer text-sm font-semibold">Values, reason & sources</summary><div className="mt-3 space-y-3 break-words text-sm [overflow-wrap:anywhere]">
                {row.reason&&<p><strong>Why this appears:</strong> {row.reason}</p>}
                <dl className="grid gap-2 sm:grid-cols-2">{Object.entries(row.metrics||{}).map(([key,item])=><div key={key}><dt className="text-xs text-text-dim">{labels[key]||words(key)}</dt><dd>{value(item)}</dd></div>)}{!row.metrics&&<div><dt>SOC at alert</dt><dd>{row.soc_at_alert==null?"Needs verification":`${row.soc_at_alert.toFixed(2)}%`}</dd></div>}</dl>
                {(row.calculation_examples||[]).map((example,index)=><div key={index} className="border-t border-bg-border pt-2"><p>Source check example: {time(example.start)} – {time(example.end)}</p><dl>{Object.entries(example.values).map(([key,item])=><div key={key}><dt className="inline text-text-dim">{labels[key]||words(key)}: </dt><dd className="inline">{value(item)} </dd></div>)}</dl></div>)}
                {row.source_field&&<p>Source field: {row.source_field}{row.source_value!=null?` · value ${value(row.source_value)}`:""}{row.source_clock?` · clock ${row.source_clock}`:""}</p>}
                {row.source_period&&<p>Original provider period: {row.source_period.start||"Start unavailable"} – {row.source_period.end||"End unavailable"}</p>}
                {row.evidence_cutoff&&<p>Original evidence cutoff: {time(row.evidence_cutoff)}</p>}
                {row.known_at&&<p>Evidence processed: {time(row.known_at)}. This is not a new vehicle observation.</p>}
                {row.activity_revision&&<p>Source revision: {row.activity_revision}</p>}
                {row.notification_status&&<p>{row.notification_status}. This alert does not establish delivery, acknowledgement or action.</p>}
                {row.limitations?.map(note=><p key={note}>{note}</p>)}
                {row.nearest_charger&&<p>Stored charger reference: {row.nearest_charger}{row.charger_distance_m!=null?` · ${row.charger_distance_m} m`:""}. Confirm access and current availability.</p>}
              </div></details>
              <div className="flex justify-end">{row.is_resolved?<p className="flex items-center gap-2 text-sm text-accent-green"><CheckCircle2 className="size-4"/>{session?"Dismissed for this session":"Resolved"}</p>:<Button variant="secondary" size="sm" className="min-h-11" onClick={()=>void resolve(row.id)} isLoading={resolving.has(row.id)}>{session?"Dismiss review for this session":"Mark as Resolved"}</Button>}</div>
            </Card>
          </article>;
        })}
      </section>
      {!loading&&!error&&selected.length===0&&<p className="rounded-xl border border-bg-border p-6 text-sm text-text-dim">No alerts match these filters. This does not confirm a fault-free vehicle or complete source coverage.</p>}
      {selected.length>visible&&<Button variant="outline" onClick={()=>setVisible(n=>n+50)}>Show 50 more alerts ({selected.length-visible} remaining)</Button>}
    </div>
  </RoleGuard>;
}
