import React,{useState} from "react";
import type {Data} from "./model";
import {Facts,useUI} from "./ui";
import {formatted,quantity,stateLabels} from "./presentation";

export function ProgrammeOverview({data,kind}:{data:Data;kind:"safety"|"insurance"|"maintenance"|"carbon"}) {
  const {Section,Text,Button,Bars}=useUI();const [evidence,show]=useState(false);
  const carbonValue=(key:string)=>quantity(data.eligible_trips)===0?null:data[key];
  return <>
    <Text>{stateLabels[String(data.state)]||String(data.state||"Unknown").replace(/_/g," ")}</Text>
    {kind==="safety"&&<>
      <Text>Qualified trips: {formatted(data.eligible_trips)} · Moving exposure: {formatted(data.moving_seconds,"seconds")}</Text>
      <Text>Measured braking events: {formatted(data.braking_events)} · Acceleration events: {formatted(data.acceleration_events)}</Text>
      <Text>Sparse OEM history cannot qualify as high-frequency mobile driving evidence. Measured speed alone is not an overspeeding judgement.</Text>
    </>}
    {kind==="insurance"&&<>
      <Text>Proposed premium: {formatted(data.proposed_premium,String(data.currency||""))}. Final insurer approval remains separate.</Text>
      <Text>Eligible pairs: {formatted(data.eligible_pairs)} · Exposure: {formatted(data.exposure_seconds,"seconds")} · Distinct days: {formatted(data.distinct_days)}</Text>
      <Text>{data.provenance&&String(data.provenance).includes("demo")?"This recommendation uses demonstration assumptions.":"Only a configured policy and qualified driving evidence can support a recommendation."}</Text>
    </>}
    {kind==="maintenance"&&<>
      <Text>{String(data.service_action||"Review service history and source observations")}</Text>
      <Text>{data.provenance?"Service intervals are generic demonstration settings, not OEM-approved limits.":"No qualified service policy is configured."}</Text>
      <Text>Recording service or acknowledging a notification cannot clear an operational safety hold. Kilometre-based service due dates require a trustworthy odometer.</Text>
    </>}
    {kind==="carbon"&&<>
      <Text>Signed avoided emissions: {formatted(carbonValue("avoided_kg_co2"),"kg CO₂")}</Text>
      <Text>Coverage: {data.coverage_basis==="as_known_at_cutoff"?"As known at the requested cutoff":data.coverage_basis==="posting_history_only"?"Posting history only; earlier coverage is unknown":"Unknown"}. Pending trips: {formatted(data.pending_trips)}.</Text>
      <Text>Eligible trips: {formatted(data.eligible_trips)} · Pending/missing trips: {formatted(data.missing_trips)}</Text>
      <Text>Fuel baseline: {formatted(carbonValue("fuel_kg_co2"),"kg CO₂")} · EV grid: {formatted(carbonValue("grid_kg_co2"),"kg CO₂")}</Text>
      {Bars&&<Bars title="Carbon comparison components" unit="kg CO₂" points={[{label:"Fuel baseline",value:quantity(carbonValue("fuel_kg_co2"))},{label:"EV grid emissions",value:quantity(carbonValue("grid_kg_co2"))},{label:"Signed difference",value:quantity(carbonValue("avoided_kg_co2"))}]}/>}
      <Text>This is an emissions comparison using versioned pilot assumptions, not carbon capture, issued credits or earned cash. Negative differences remain negative.</Text>
    </>}
    <Button label={evidence?"Hide programme evidence":"Show programme evidence"} onPress={()=>show(v=>!v)}/>
    {evidence&&<Section title="Source and calculation evidence"><Facts data={data}/></Section>}
  </>;
}
