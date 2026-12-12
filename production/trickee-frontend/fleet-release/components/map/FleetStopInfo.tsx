"use client";
import {useState} from 'react';
import {stopLabel,stopLines,type MapStop,type StopSummary} from '@/fleet-release/lib/map-stops';

export function FleetStopInfo({events,summary}:{events:MapStop[];summary:StopSummary}){
 const [kind,setKind]=useState('all');const matches=events.filter(e=>kind==='all'||e.state===kind);const visible=matches.slice(0,80);
 return <section className="rounded-xl border border-bg-border bg-bg-card p-4" aria-label="Fleet stop information">
  <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-base font-semibold">Stop information</h2><label className="text-sm">Stop type <select aria-label="Stop type" className="ml-2 rounded border border-bg-border bg-bg-card p-2 text-text-primary" value={kind} onChange={e=>setKind(e.target.value)}><option value="all">All stops</option><option value="waiting">Waiting</option><option value="parked">Parked</option><option value="stationary">Stationary</option></select></label></div>
  <p className="mt-2 text-xs text-text-dim">Retained historical intervals in the selected Fleet period, up to 24 per vehicle/day. Types and boundaries are inferred. Coordinates do not establish a place name or a confirmed visit.</p>
  <div className="my-3 flex flex-wrap gap-4 text-sm"><span>Waiting: {summary.waiting}</span><span>Parked: {summary.parked}</span><span>Stationary: {summary.stationary}</span><span>Without recorded location: {summary.unlocated}</span></div>
  <p className="mb-2 text-xs text-text-dim">Showing {visible.length} of {matches.length} retained intervals. The map shows the latest 80 located stops; intervals without coordinates remain in this list.</p>
  <div className="max-h-[420px] space-y-2 overflow-y-auto" tabIndex={0} role="region" aria-label="Retained stop list">{visible.map(stop=><details key={stop.id} className="rounded-lg border border-bg-border p-3"><summary className="cursor-pointer text-sm"><strong>{stopLabel(stop.state)}</strong> · {stop.vehicle_code} · {stop.duration_minutes==null?'Duration needs verification':`${stop.duration_minutes.toLocaleString('en-IN',{maximumFractionDigits:2})} min`} · {stop.date}</summary><div className="mt-2 space-y-1 text-xs text-text-dim">{stopLines(stop).map((line,i)=><p key={i}>{line}</p>)}</div></details>)}{!visible.length&&<p className="text-sm text-text-dim">No retained intervals match this stop type and vehicle selection.</p>}</div>
 </section>;
}
