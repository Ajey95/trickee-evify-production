"use client";
import React, { useEffect, useMemo, useState } from 'react';
import {useFleetWorkspace} from './FleetWorkspaceBoundary';
import { api } from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle } from '@/fleet-release/components/ui/Card';
import type { FleetDataset, FleetDatasetVehicle } from '@/fleet-release/types/fleet-dataset';

const number = (value: string | number | null | undefined) => value == null ? 'Needs verification' : Number(value).toLocaleString('en-IN', {maximumFractionDigits: 2});
const currency = (value: string | null | undefined) => value == null ? 'Needs verification' : `₹${number(value)}`;
const inputClass = 'rounded-lg border border-bg-border bg-bg-primary px-3 py-2 text-sm text-text-primary';

function exportRows(data: FleetDataset, vehicles: FleetDatasetVehicle[]) {
  const rows: unknown[][] = [['source_vehicle','oem','start','end','source_as_of','observed_km','distance_status','estimated_km','aligned_km','estimated_payout_inr','estimated_operating_net_inr','assumed_charging_cash_inr','estimated_cash_surplus_inr','evidence']];
  for (const v of vehicles) rows.push([v.source_vehicle,v.oem,data.start,data.end,v.source_as_of,v.observed_km,v.distance_status,v.totals.estimated_km,v.totals.aligned_km,v.totals.payout,v.totals.operating_net,v.totals.charging_cash,v.totals.work_cash_surplus,data.evidence]);
  const quote = (value: unknown) => `"${String(value ?? '').replace(/^[=+@\-]/, "'$&").replaceAll('"','""')}"`;
  const url = URL.createObjectURL(new Blob(['\ufeff'+rows.map(row=>row.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
  const a=document.createElement('a'); a.href=url; a.download=`fleet-dataset-${data.start}-${data.end}.csv`; a.click(); URL.revokeObjectURL(url);
}

export function FleetDatasetPanel({onDataset}: {onDataset?: (data: FleetDataset | null) => void}) {
  const workspace=useFleetWorkspace();
  const shared=workspace?.data;
  const [start,setStart]=useState(shared?.start||'2026-10-26'); const [end,setEnd]=useState(shared?.end||'2026-12-06');
  const [window,setWindow]=useState({start,end}); const [data,setData]=useState<FleetDataset|null>(null);
  const [error,setError]=useState(''); const [loading,setLoading]=useState(true);
  const [expanded,setExpanded]=useState<string|null>(null);
  const [oem,setOem]=useState(''); const [search,setSearch]=useState('');
  useEffect(()=>{
    if (shared) {setData(shared);onDataset?.(shared);setLoading(false);return;}
    let active=true;
    api.fleet.dataset(window.start,window.end).then(result=>{
      if(!active)return;
      if(result.success){setData(result.data);onDataset?.(result.data);setError('');}else{setData(null);onDataset?.(null);setError(result.error||'Dataset unavailable');}
      setLoading(false);
    }).catch(()=>{if(active){setData(null);onDataset?.(null);setError('Dataset unavailable. Retry the selected period.');setLoading(false);}});
    return ()=>{active=false;};
  },[window,onDataset,shared]);
  const vehicles=useMemo(()=>(data?.vehicles||[]).filter(v=>(!oem||v.oem===oem)&&(!search||`${v.source_vehicle} ${v.vehicle_code}`.toLowerCase().includes(search.toLowerCase()))),[data,oem,search]);
  const manufacturers=[...new Set((data?.vehicles||[]).map(v=>v.oem))].sort();
  return <Card>
    <CardHeader><CardTitle>Dataset activity and work estimates</CardTitle><p className="mt-2 text-sm text-text-dim">Shared with the finance calculations. Historical provider readings stay separate from current fleet supervision.</p></CardHeader>
    <CardContent className="space-y-5">
      <form className="flex flex-wrap items-end gap-3" onSubmit={e=>{e.preventDefault();if(workspace){workspace.setWindow(start,end);return;}setData(null);onDataset?.(null);setLoading(true);setError('');setWindow({start,end});}}>
        <label className="text-xs text-text-dim">From<input aria-label="Dataset start date" className={`mt-1 block ${inputClass}`} type="date" required value={start} max={end} onChange={e=>setStart(e.target.value)}/></label>
        <label className="text-xs text-text-dim">To<input aria-label="Dataset end date" className={`mt-1 block ${inputClass}`} type="date" required value={end} min={start} onChange={e=>setEnd(e.target.value)}/></label>
        <button className={inputClass} type="submit" disabled={loading}>Apply period</button>
        {data&&<button className={inputClass} type="button" onClick={()=>exportRows(data,vehicles)}>Export visible vehicles</button>}
      </form>
      {loading&&<p role="status" className="text-sm text-text-dim">Loading shared dataset…</p>}
      {error&&<p role="alert" className="text-sm text-accent-red">{error}</p>}
      {data&&<>
        <p className="rounded-lg border border-bg-border p-3 text-xs text-text-dim">{data.evidence} Period: {data.start} – {data.end}. Estimated work fill provider gaps; observed distance retains its provider quality and coverage.</p>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[
            ['Linked vehicles',String(data.vehicles.length)],['Qualified dataset km',number(data.totals.observed_km)],['Explicit estimated km',number(data.totals.estimated_km)],['Aligned work km',number(data.totals.aligned_km)],
            ['Estimated payout',currency(data.totals.payout)],['Estimated operating earnings',currency(data.totals.operating_net)],['Assumed charging purchases',currency(data.totals.charging_cash)],['Estimated cash surplus',currency(data.totals.work_cash_surplus)],
          ].map(([label,value])=><div key={label} className="rounded-lg border border-bg-border p-3"><p className="text-lg font-semibold text-text-primary">{value}</p><p className="text-xs text-text-dim">{label}</p></div>)}
        </div>
        <p className="text-xs text-text-dim">Above totals cover the complete selected fleet period. {data.eligible_vehicles}/{data.vehicles.length} vehicles have qualified distance. Operating earnings deduct consumed battery cost; cash surplus deducts charging purchases. Neither is verified income.</p>
        <div className="flex flex-wrap gap-3">
          <select aria-label="Filter dataset by manufacturer" className={inputClass} value={oem} onChange={e=>setOem(e.target.value)}><option value="">All manufacturers</option>{manufacturers.map(m=><option key={m} value={m}>{m}</option>)}</select>
          <input className={inputClass} aria-label="Search dataset vehicles" placeholder="Search source vehicle" value={search} onChange={e=>setSearch(e.target.value)}/>
        </div>
        <div className="flex flex-wrap gap-2">{manufacturers.map(m=><button key={m} type="button" onClick={()=>setOem(m)} className={inputClass}>{m} · {data.vehicles.filter(v=>v.oem===m).length}</button>)}</div>
        {!vehicles.length&&<p className="text-sm text-text-dim">No linked dataset vehicles match this selection.</p>}
        {vehicles.map(v=><details key={v.vehicle_id} onToggle={e=>{if(e.target===e.currentTarget)setExpanded(e.currentTarget.open?v.vehicle_id:null);}} className="rounded-lg border border-bg-border p-4">
          <summary className="cursor-pointer text-sm text-text-primary"><strong>{v.source_vehicle}</strong> · {v.oem} · Aligned work {number(v.totals.aligned_km)} km · Estimated payout {currency(v.totals.payout)}</summary>
          {expanded===v.vehicle_id&&<div className="mt-4 space-y-3 text-xs text-text-dim">
            <a href={`/vehicle/${encodeURIComponent(v.vehicle_id)}`} className="text-accent-teal underline">Open existing vehicle dashboard</a>
            <p>Source as of: {v.source_as_of||'Not dated'} · Distance: {v.distance_status.replaceAll('_',' ')}. {v.distance_reason}</p>
            <p>Estimated km: {number(v.totals.estimated_km)} · Aligned km: {number(v.totals.aligned_km)} · Estimated operating earnings: {currency(v.totals.operating_net)} · Assumed charging purchases: {currency(v.totals.charging_cash)}</p>
            <p>Quality flags: {v.issues.length?v.issues.join(', '):'No flags recorded in this selection'}</p>
            <details><summary className="cursor-pointer">Provider signal coverage and daily observations</summary><div className="mt-2 grid gap-2 sm:grid-cols-2">{Object.entries(v.fields).map(([field,s])=><p key={field}>{field}: {s.observed}/{s.total} eligible samples · {s.states.join(', ')} · mean {number(s.mean)} {s.unit}</p>)}</div><div className="mt-3 max-h-60 overflow-auto">{v.history_days.map(d=><p key={d.date}>{d.date}: {number(d.distance_km)} qualified km · samples {number(d.sample_count)}</p>)}</div></details>
            <details><summary className="cursor-pointer">Aligned daily work, trips and costs ({v.days.length} days)</summary><div className="mt-3 max-h-96 space-y-3 overflow-auto">{v.days.map(d=><details key={d.date} className="border-t border-bg-border pt-2"><summary className="cursor-pointer">{d.date} · {number(d.aligned_km)} km · {d.trip_count??'Unknown'} estimated work trips · payout {currency(d.payout)}</summary><p className="my-2">Observed {number(d.observed_km)} km + estimated {number(d.estimated_km)} km. Operating earnings {currency(d.operating_net)}; charging cash {currency(d.charging_cash)}; cash surplus {currency(d.work_cash_surplus)}.</p>{d.trips.map((t,i)=><p key={i}>{t.time} · {t.route} · Estimated · {number(t.km)} km · payout {currency(t.payout)} · battery cost {currency(t.energy_cost)}</p>)}{d.charges.map((c,i)=><p key={i}>Estimated charge {c.time}: {number(c.kwh)} kWh · {currency(c.cost)} · {c.source}</p>)}{d.expenses.map((e,i)=><p key={i}>Assumed {e.category}: {currency(e.amount)}</p>)}</details>)}</div></details>
          </div>}
        </details>)}
      </>}
    </CardContent>
  </Card>;
}

