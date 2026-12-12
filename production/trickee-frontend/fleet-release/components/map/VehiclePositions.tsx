"use client";
import {useState} from 'react';
import {Badge} from '@/fleet-release/components/ui/Badge';
import {mapReview,mapSoc,positionEvidence,type PositionPoint} from '@/fleet-release/lib/map-vehicle-status';

const clock=(at:number|string)=>Number.isFinite(new Date(at).getTime())?new Date(at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'}):'Needs verification';
export function VehiclePositions({points}:{points:PositionPoint[]}){
 const [filter,setFilter]=useState('all');
 const rows=points.filter(point=>filter==='all'||mapReview(point).level===filter).sort((a,b)=>mapReview(a).rank-mapReview(b).rank||a.driver_code.localeCompare(b.driver_code));
 return <section aria-label="Vehicle positions" className="space-y-3">
  <label className="flex items-center justify-between gap-2 text-sm">Review priority<select aria-label="Vehicle review priority" className="rounded border border-bg-border bg-bg-card p-2 text-text-primary" value={filter} onChange={e=>setFilter(e.target.value)}>{['all','critical','high','medium','low','unknown'].map(value=><option key={value} value={value}>{value==='all'?'All priorities':mapReview({risk_level:value}).label}</option>)}</select></label>
  <p className="text-xs text-text-dim">Dated review priorities. Current vehicle condition needs confirmation.</p>
  <div className="max-h-[420px] space-y-3 overflow-y-auto" role="region" aria-label="Vehicle position list" tabIndex={0}>{rows.map(point=>{
   const review=mapReview(point);const battery=mapSoc(point);const location=positionEvidence(point);
   return <article key={`${point.driver_id}-${point.vehicle_id}`} aria-label={`${point.driver_code} position`} className="space-y-2 rounded-lg border border-bg-border bg-bg-primary/40 p-3">
    <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-sm font-semibold text-text-primary">{point.driver_code}</p><Badge aria-label={`${review.label} review priority`} variant={review.level==='critical'?'error':review.level==='high'||review.level==='medium'?'warning':review.level==='low'?'info':'outline'}>{review.label}</Badge></div>
    <p className="text-xs text-text-dim">{location.label} · <span className="font-mono">{point.lat.toFixed(4)}, {point.lng.toFixed(4)}</span></p>
    <p className="text-xs text-text-dim">{location.at!==null?`Position recorded: ${clock(location.at)} IST`:location.estimateFor?`Location estimate for ${location.estimateFor}`:'Position date needs verification'}</p>
    <p className="text-sm text-text-primary">{battery.value?`${battery.label}: ${battery.value.value.toFixed(1)}%`:'SOC needs verification'}</p>
    {battery.value&&<p className="text-xs text-text-dim">Battery value as of {clock(battery.value.recordedAt)} IST</p>}
    <details className="text-xs text-text-dim"><summary className="cursor-pointer">{point.review_priority?`${review.evidence} review priority`:'Risk indicator details'}</summary><p className="mt-2">{review.basis}</p>{point.review_priority?.as_of&&<p>Priority as of {clock(point.review_priority.as_of)} IST.</p>}{point.review_priority?.critical_below_pct&&<p>Critical: below {point.review_priority.critical_below_pct}% reserve. High: from reserve to below {point.review_priority.high_below_pct}%. Other source-data flags: Medium. These are planning rules, not a fault diagnosis or driving clearance.</p>}</details>
   </article>;
  })}</div>
  <p className="text-xs text-text-dim">Showing {rows.length} of {points.length} vehicles in this selection.</p>
  {!rows.length&&<p className="text-sm text-text-dim">No vehicles match this review priority.</p>}
 </section>;
}
