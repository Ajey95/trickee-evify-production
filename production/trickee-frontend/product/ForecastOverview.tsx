import React, {useState} from "react";
import type {Data} from "./model";
import {Facts, useUI} from "./ui";
import {formatted, inputActions, points, records, stateLabels} from "./presentation";

export function ForecastOverview({data,currency}:{data:Data;currency:string}) {
  const {Section,Text,Button,Bars}=useUI();
  const [explain,show]=useState(false);
  const calibration=(data.calibration||{}) as Data;
  const reasons=[...new Set([...(Array.isArray(data.reasons)?data.reasons:[]),...(Array.isArray(calibration.reasons)?calibration.reasons:[])].map(String))];
  return <>
    <Section title="Your remaining work target">
      <Text>{stateLabels[String(data.state)]||"Review the estimate's evidence"}</Text>
      <Text>Funding gap: {formatted(data.remaining_gap,currency)}</Text>
      <Text>Additional work: {formatted(data.required_km,"km")}</Text>
      <Text>Work not allocated within supported dates/capacity: {formatted(data.unallocated_km,"km")}</Text>
      <Text>Capacity: {stateLabels[String(data.capacity)]||"Not established"}</Text>
      <Text>Earliest shortage: {data.first_shortage?String(data.first_shortage):"No dated shortage established"}</Text>
      <Text>Based on {formatted(calibration.covered_days)} covered calibration days. Missing income/cost records are not zero.</Text>
    </Section>
    {reasons.length>0&&<Section title="Inputs to review">{reasons.map(reason=><Text key={reason}>{inputActions[reason]||"Review incomplete or inconsistent workday, income and cost evidence. Details are in calculation evidence."}</Text>)}</Section>}
    <Section title="Due dates and EMI coverage">
      <Text>Green means declared base/downside scenarios cover the obligation and buffer. It is not a guarantee against missed EMI.</Text>
      {records(data.obligations).length?records(data.obligations).map((row,i)=><Section key={String(row.id??i)} title={`${String(row.kind||"Obligation").replace(/_/g," ")} · ${row.due}`}>
        <Text>Outstanding: {formatted(row.outstanding,currency)} · Earmarked: {formatted(row.earmarked,currency)}</Text>
        <Text>Base funds by due date: {formatted(row.base_available,currency)} · Downside: {formatted(row.downside_available,currency)}</Text>
        <Text>Coverage: {row.colour?String(row.colour):"Not classified"}. Unverified settlement or payment evidence keeps coverage unknown.</Text>
      </Section>):<Text>No dated obligations are available. Review the goal and cash-close editor.</Text>}
    </Section>
    {Bars?<><Bars title="Daily required work" unit="km" points={points(data.daily,"required_km")}/><Bars title="Weekly required work" unit="km" points={points(data.weekly,"required_km")}/><Bars title="Funds available by each EMI due date · base" unit={currency} points={points(data.obligations,"base_available")}/><Bars title="Funds available by each EMI due date · downside" unit={currency} points={points(data.obligations,"downside_available")}/></>:<Section title="Daily work plan">{records(data.daily).map(row=><Text key={String(row.day)}>{String(row.day)}: {formatted(row.required_km,"km")}</Text>)}</Section>}
    <Text>Declared days off and workday limits stay in the goal editor. Do not increase driving hours to override a vehicle hold or an infeasible target.</Text>
    <Button label={explain?"Hide calculation evidence":"Show calculation evidence"} onPress={()=>show(v=>!v)}/>
    {explain&&<Facts data={data}/>}
  </>;
}
