"use client";
import React, {useState} from "react";
import type {FleetDatasetVehicle} from "@/fleet-release/types/fleet-dataset";

type Slot = [number, number, number|null, number|null, number|null, number|null, number|null, (number|null)?, (number|null)?, (number|null)?];
type Pass = {date:string; time:string; km:number; wh_km:number|null; drop:number};
export type EulerDay = {route_pairs:{current:Pass;previous:Pass}[]; soh:number|null; stationary_soc_gain:number|null; packets:number; readings:number; slots:Slot[]; areas:[number,number][]};
const ids = ["ckiv000000405","ckiv000003338","ckiv000001968"];
const pretty = (n:number|null|undefined, unit="") => n == null ? "Unavailable" : n.toLocaleString("en-IN",{maximumFractionDigits:2})+unit;
const daysAgo = (date:string, days:number) => new Date(Date.parse(date+"T00:00:00Z")-days*86400000).toISOString().slice(0,10);
const clock = (minutes:number) => String(Math.floor(minutes/60)).padStart(2,"0")+":"+String(minutes%60).padStart(2,"0");
const rate = (s:Slot) => s[5]!=null && s[6]!=null && s[6]>=1 ? s[5]/s[6] : null;

export function reviewSlots(day?:EulerDay, prior?:EulerDay, offset=0) {
  return (day?.slots??[]).map(slot=>{
    const prev=prior?.slots.find(s=>s[0]===slot[0]-offset);
    const now=rate(slot), before=prev ? rate(prev) : null;
    const comparable=!!prev && Math.min(slot[2]??0,prev[2]??0)>=35 && now!=null && before!=null;
    const flag=comparable && before>0 && now-before>=0.5 && now>=before*1.25;
    return {slot,prev,now,before,comparable,flag};
  });
}

export function EulerComparison({vehicles}:{vehicles:FleetDatasetVehicle[]}) {
  const group=ids.flatMap(id=>vehicles.filter(v=>v.source_vehicle===id && v.oem.toLowerCase()==="euler"));
  const dates=Array.from(new Set(group.flatMap(v=>Object.keys(v.euler_comparison??{})))).sort().reverse();
  const [interval,setIntervalDays]=useState(7);
  const [chosen,setChosen]=useState("");
  const date=dates.includes(chosen)?chosen:dates[0];
  if(!group.length)return null;
  const prior=date?daysAgo(date,interval):"";
  const offset=interval===0?12:0;
  return <section className="space-y-4 rounded-xl border border-bg-border bg-bg-card p-5" aria-label="Euler fleet comparison">
    <h2 className="text-xl font-bold">Euler fleet comparison</h2>
    {!date ? <p>Verified Euler source records are unavailable for this selection.</p> : <>
    <label>Observation date (IST) <select className="rounded border border-bg-border bg-bg-primary p-2" value={date} onChange={e=>setChosen(e.target.value)}>{dates.map(d=><option key={d}>{d}</option>)}</select></label>
    <label className="ml-3">Baseline <select value={interval} className="rounded border border-bg-border bg-bg-primary p-2" onChange={e=>setIntervalDays(Number(e.target.value))}><option value={7}>Previous week</option><option value={1}>Previous day</option><option value={0}>Earlier today (10 hours)</option></select></label>
    <p className="text-sm text-text-dim">Compared with {prior}. Open a time window to see both readings.</p>
    <div className="grid gap-4 xl:grid-cols-3">{group.map(vehicle=>{
      const days=vehicle.euler_comparison??{}, day=days[date], previous=days[prior];
      const slots=reviewSlots(day,previous,offset), flags=slots.filter(s=>s.flag);
      const daily=(d:string)=>vehicle.history_days.find(h=>h.date===d)?.distance_km;
      const observed=vehicle.days.find(d=>d.date===date);
      return <article key={vehicle.vehicle_id+date} className="min-w-0 rounded-lg border border-bg-border p-4">
        <h3 className="font-bold">{vehicle.source_vehicle}</h3><p>{vehicle.source_vehicle===ids[2]?"Passenger":"Cargo"} · DCO</p>
        <p className="mt-3">Daily distance <strong>{pretty(daily(date)," km")}</strong> · Prior {interval?pretty(daily(prior)," km"):"Same day"}</p>
        <p>Received packets {pretty(day?.packets)} · Distinct vehicle readings {pretty(day?.readings)}</p>
        {interval!==0 && daily(date)!=null && daily(prior)!=null && <details><summary className="cursor-pointer">Distance change {pretty(daily(date)!-daily(prior)!," km")}</summary>
          <p>{date}: {pretty(daily(date)," km")} from {pretty(day?.packets)} packets. {prior}: {pretty(daily(prior)," km")} from {pretty(previous?.packets)} packets.</p></details>}
        <p>Inferred movements {pretty(observed?.movement_count)}</p>
        <p>Earlier SOH {pretty(previous?.soh,"%")} ({prior})</p>
        <p>Repeat stop areas {day?.areas.map(([id,min])=>"Area "+id+" · "+pretty(min," min")).join(", ") || "No qualifying stop observed"}</p>
        <p>Matched moving intervals: {pretty(day?.slots.reduce((sum,s)=>sum+(s[4]??0),0)," min")} · Covered {pretty(day?.slots.reduce((sum,s)=>sum+(s[2]??0),0)," min")}</p>
        <p>Last reported battery SOH {pretty(day?.soh,"%")}</p>
        <p>Stationary SOC increases {pretty(day?.stationary_soc_gain," pp")} · Plug status unverified</p>
        <details className="my-2"><summary className="cursor-pointer">Monthly usage and daily coverage</summary>
          {Array.from(new Set(vehicle.history_days.map(h=>h.date.slice(0,7)))).sort().map(month=>{
            const rows=vehicle.history_days.filter(h=>h.date.startsWith(month)&&h.distance_km!=null);
            return <p key={month}>{month}: {pretty(rows.length?rows.reduce((n,h)=>n+h.distance_km!,0):null," km")} across {rows.length} days with distance.</p>;
          })}
        </details>
        <details className="my-2"><summary className="cursor-pointer">Repeated GPS paths ({day?.route_pairs?.length??0})</summary>
          <p>Same-direction traces of 1–1.25 km with five ordered fixes within 50 m of the earlier pass. Traffic, grade and load are unverified.</p>
          <div className="max-h-48 overflow-auto">{day?.route_pairs?.map(({current,previous},i)=><details key={i}><summary className="cursor-pointer">{current.time.slice(11,16)} IST · change {pretty(current.drop-previous.drop," pp/km")}</summary>
            {[previous,current].map(pass=><p key={pass.time}>{pass.date} {pass.time.slice(11,16)} · {pretty(pass.km," km")} · {pretty(pass.drop," pp/km")} · Throughput {pretty(pass.wh_km," Wh/km")}</p>)}</details>)}</div>
        </details>
        {!!slots.length && <div aria-label="Clickable daily drain chart" className="my-3 flex h-16 items-end gap-px">{slots.map(({slot,now,flag})=>
          <button key={slot[0]} type="button" title={clock(slot[0]*50)+" IST: "+pretty(now," pp/km")} aria-label={"Open "+clock(slot[0]*50)+" comparison for "+vehicle.source_vehicle}
            className={"min-w-1 flex-1 rounded-t "+(flag?"bg-accent-amber":now==null?"bg-bg-border":"bg-accent-teal")} style={{height:now==null?5:Math.max(8,Math.min(60,now*10))}}
            onClick={()=>{const el=document.getElementById(vehicle.vehicle_id+"-slot-"+slot[0]) as HTMLDetailsElement|null;if(el){el.open=true;el.querySelector("summary")?.focus();}}}/>)}</div>}
        <p className="my-2 font-semibold">{flags.length} drain review flags</p>
        <div className="max-h-64 overflow-auto">{[...slots].sort((a,b)=>Number(b.flag)-Number(a.flag)).map(({slot,prev,now,before,flag,comparable})=>
          <details id={vehicle.vehicle_id+"-slot-"+slot[0]} key={slot[0]} className="border-t border-bg-border py-2 text-sm"><summary className={flag?"cursor-pointer font-semibold text-accent-amber":"cursor-pointer"}>
            {clock(slot[0]*50)} · {flag?"Higher drain":comparable?"Compared":"Insufficient evidence"}</summary>
            <table className="w-full text-left"><thead><tr><th>Measure</th><th>{date} {clock(slot[0]*50)}</th><th>{prior} {prev?clock(prev[0]*50):""}</th></tr></thead><tbody>
            {([["Coverage (min)",slot[2],prev?.[2]],["Distance (km)",slot[3],prev?.[3]],["Moving (min)",slot[4],prev?.[4]],["SOC drop (pp/km)",now,before],["Stationary SOC rise (pp)",slot[7],prev?.[7]],["Electrical throughput (Wh/km)",slot[8]!=null&&slot[9]!=null&&slot[9]>=1?slot[8]/slot[9]:null,prev?.[8]!=null&&prev[9]!=null&&prev[9]>=1?prev[8]/prev[9]:null]] as const).map(([name,a,b])=><tr key={name}><th>{name}</th><td>{pretty(a)}</td><td>{pretty(b)}</td></tr>)}</tbody></table>
            {comparable && <p>Change {pretty(now!-before!," pp/km")}</p>}
          </details>)}</div>
        {!slots.length&&<p>No observed windows for this date.</p>}
      </article>;
    })}</div>
    <details><summary className="cursor-pointer">How to interpret flags and stops</summary>
    <p>Each 50-minute window uses distinct provider timestamps. Intervals over two minutes and invalid odometer changes are excluded. A comparison requires 35 covered minutes and one kilometre with movement and valid battery readings in each window. The pilot flags a rise of at least 0.5 percentage points per kilometre and 25% above a positive baseline.</p>
    <p>Stop areas group recurring stationary GPS readings rounded to three decimals. The numbers are local to each vehicle. Traffic, slope, payload, charging mode and the purpose of a stop require independent confirmation. Electrical throughput includes both current directions. Stationary SOC increases are candidates for charging review. A flag requests review.</p></details>
    </>}
  </section>;
}
