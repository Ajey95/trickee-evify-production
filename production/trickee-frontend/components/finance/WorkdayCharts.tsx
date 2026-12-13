"use client";
import { useState } from "react";
import { useFinanceRead } from "@/hooks/useFinanceRead";
import { useFinance } from "./FinanceWorkspace";
import { DataChart,Disclosure,day,type Account } from "./dealer";
import type { DayDetail } from "./DailyEarnings";

export function WorkdayCharts({data}:{data:DayDetail}) {
  const capacity=Number(data.battery_ledger.usable_kwh);
  const windows=data.trips.map((t,i) => ({label:`Trip ${i+1}`,km:Number(t.km),soc_drop:Number(t.energy.net_battery_kwh)/capacity*100,battery:Number(t.energy.net_battery_kwh)/Number(t.km)*1000,wall:Number(t.energy.wall_equivalent_kwh)/Number(t.km)*1000})).filter(t => t.km>=5 && t.soc_drop>=5);
  const instant=(time:string) => new Date(`${data.date}T${time}:00+05:30`).getTime();
  const points=data.trips.flatMap((t,i) => [{label:`Trip ${i+1} start`,time:instant(t.time),value:Number(t.starting_battery_kwh)/capacity*100},{label:`Trip ${i+1} end`,time:instant(t.time)+Number(t.energy.inputs.duration_minutes)*60000,value:Number(t.ending_battery_kwh)/capacity*100}]);
  for(const c of data.charging)points.push({label:"Charging start",time:instant(c.time),value:Number(c.starting_battery_kwh)/capacity*100},{label:"Charging end",time:instant(c.time)+c.duration_minutes*60000,value:Number(c.ending_battery_kwh)/capacity*100});
  const stops = data.charging.map(c => {
    const end = instant(c.time) + c.duration_minutes * 60000;
    const localEnd = new Date(end + 330 * 60000).toISOString();
    const nextDay = localEnd.slice(0, 10) !== data.date;
    return {
      label: `${c.time}–${localEnd.slice(11, 16)}${nextDay ? " next day" : ""} · ${c.costing.inputs.charger_type}`,
      value: c.duration_minutes,
    };
  });
  const minutes = stops.reduce((sum, stop) => sum + stop.value, 0);
  points.sort((a,b) => a.time-b.time);
  const charge = points.map(({time, label, value}) => {
    const local = new Date(time + 330 * 60000).toISOString();
    const clock = local.slice(11, 16) + (local.slice(0, 10) === data.date ? "" : " next day");
    return {time, label: clock + " · " + label, value};
  });
  return <section className="f-page"><div className="f-section-head"><h3>Energy & charging · {day(data.date)}</h3><span className="f-seed-label">Declared trip scenario</span></div>
    <div className="f-chart-grid"><DataChart title="Discharge-window efficiency" xLabel="Discharge window" unit="Wh/km · modelled" bar displayDecimals={2} data={windows} keys={[{key:"battery",name:"Net battery use"},{key:"wall",name:"Wall energy equivalent"}]} /><DataChart title="Battery through trips & charging" xLabel="Event time (IST)" unit="% · IST · declared scenario" displayDecimals={2} data={charge} /></div>
    <div className="f-section-head">
      <h3>{stops.length} charging {stops.length === 1 ? "stop" : "stops"} · {minutes} min total</h3>
      {stops.length > 0 && <span>Stop times (IST) · {stops.map(s => s.label).join(" • ")}</span>}
    </div>
    <DataChart title="Charging duration by stop" totalColumns={["value"]} xLabel="Stop time (IST) and mode" unit="minutes · estimated stop time" bar data={stops} />
    <Disclosure title="Window, mode & duration explanation"><p>{windows.length} of {data.trips.length} declared trips covered at least 5 km and used at least 5 battery percentage points. Efficiency shows energy used per kilometre. These are modelled examples, not measured OEM efficiency or verified charging modes.</p><div className="f-table-scroll"><table className="f-table"><caption>Declared qualifying discharge windows</caption><thead><tr><th>Window</th><th>Distance · km</th><th>SOC decrease · points</th><th>Battery · Wh/km</th></tr></thead><tbody>{windows.map(w => <tr key={w.label}><th scope="row">{w.label}</th><td>{w.km.toFixed(2)}</td><td>{w.soc_drop.toFixed(2)}</td><td>{w.battery.toFixed(2)}</td></tr>)}</tbody></table></div><p>Battery percentage uses {capacity} kWh usable capacity. Stop times and modes are driver-reported. End times are estimated from the reported duration.</p></Disclosure>
  </section>;
}

export function AccountWorkdayCharts({account}:{account:Account}) {
  const {partnerId,revision}=useFinance();
  const dates=account.days.filter(d => d.detail_available).map(d => d.date).sort();
  const [choice, setSelected] = useState("");
  const selected = dates.includes(choice) ? choice : dates.at(-1) || "";
  const path = selected ? `/finance/dealer/day?${new URLSearchParams({
    partner_id: partnerId, asset_id: account.asset_id, local_date: selected,
  })}` : null;
  const {data, error} = useFinanceRead<DayDetail>(path, revision);
  if (!dates.length) return <section className="f-card"><p>No declared trip receipts are available at this reporting cutoff.</p></section>;
  return <section className="f-card f-page"><label>Energy workday<select className="f-input" value={selected} onChange={e => setSelected(e.target.value)}>{dates.map(d => <option key={d} value={d}>{day(d)}</option>)}</select></label>{error ? <p role="alert" className="f-error">{error}</p> : data ? <WorkdayCharts key={path} data={data} /> : <p role="status">Loading energy charts…</p>}</section>;
}
