"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from "@/fleet-release/components/ui/Table";
import { Badge } from "@/fleet-release/components/ui/Badge";
import { Card } from "@/fleet-release/components/ui/Card";
import { RoleGuard } from "@/fleet-release/components/layout/RoleGuard";
import { ScoreGauge } from "@/fleet-release/components/scorecards/ScoreGauge";
import { DriverRadarChart } from "@/fleet-release/components/charts/DriverRadarChart";
import { User, X } from "lucide-react";
import { api } from "@/lib/api";
import {useAuth} from '@/components/AuthProvider';
import {readAuthSessionVersion} from '@/lib/auth-storage';
import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import {useVisibilityPolling} from '@/fleet-release/hooks/useVisibilityPolling';
import {activityValue} from '@/fleet-release/components/intelligence/ActivityMetrics';
import { Driver } from "@/fleet-release/types";

type ScoreDriver=Driver & {demo_only?:boolean;vehicle_id?:string;driving_score?:any;personal_factor_evidence?:any};
function scoreDriver(driver: ScoreDriver):number|null {
  const seeded=driver as Driver & {demo_only?:boolean;driving_score?:{value?:number}};
  if(seeded.demo_only)return typeof seeded.driving_score?.value==='number'?seeded.driving_score.value:null;
  if([driver.avg_regen_ratio,driver.avg_throttle_variance,driver.avg_current_30m,driver.avg_speed_30m].some(v=>typeof v!=='number'||!Number.isFinite(v)))return null;
  const regen = Math.max(0, Math.min(100, Number(driver.avg_regen_ratio || 0) * 100));
  const throttle = Math.max(0, Math.min(100, 100 - Number(driver.avg_throttle_variance || 0) * 100));
  const current = Math.max(0, Math.min(100, 100 - Math.abs(Number(driver.avg_current_30m || 0)) * 4));
  const speed = Math.max(0, Math.min(100, 100 - Math.abs(Number(driver.avg_speed_30m || 0) - 25)));
  return Math.round((regen + throttle + current + speed) / 4);
}

function radarData(driver: Driver) {
  return [
    { subject: "Current", A: Math.max(0, Math.min(100, 100 - Math.abs(Number(driver.avg_current_30m || 0)) * 4)), fullMark: 100 },
    { subject: "Regen", A: Math.max(0, Math.min(100, Number(driver.avg_regen_ratio || 0) * 100)), fullMark: 100 },
    { subject: "Throttle", A: Math.max(0, Math.min(100, 100 - Number(driver.avg_throttle_variance || 0) * 100)), fullMark: 100 },
    { subject: "Speed", A: Math.max(0, Math.min(100, 100 - Math.abs(Number(driver.avg_speed_30m || 0) - 25))), fullMark: 100 },
  ];
}

export default function ScorecardsPage() {
  const auth=useAuth();const workspace=activeFleetWorkspace();
  const scope=JSON.stringify([auth.status,auth.user?.id,auth.user?.role,auth.user?.fleet_id,readAuthSessionVersion(),workspace?.fingerprint]);
  const current=useRef(scope);current.current=scope;const sequence=useRef(0);
  const [snapshot,setSnapshot]=useState<{scope:string;drivers:ScoreDriver[];error?:string}|null>(null);
  const [selection,setSelection]=useState<{scope:string;id:string|null}|null>(null);
  const enabled=auth.status==='authenticated';
  const load=useCallback(async(signal?:AbortSignal)=>{if(!enabled)return;const ticket=++sequence.current;const result=await api.drivers.list();if(signal?.aborted||current.current!==scope||ticket!==sequence.current)return;
   setSnapshot({scope,drivers:result.success?result.data:[],error:result.success?undefined:result.error||'Unable to load drivers.'});
  },[scope,enabled]);
  useEffect(()=>{const c=new AbortController();void load(c.signal);return()=>c.abort();},[load]);
  useVisibilityPolling(()=>load(),{enabled,intervalMs:30000});
  const loaded=enabled&&snapshot?.scope===scope?snapshot:null;
  const drivers=loaded?.drivers;const error=loaded?.error;
  const rankedDrivers=useMemo(()=>[...(drivers||[])].sort((a,b)=>(scoreDriver(b)??-1)-(scoreDriver(a)??-1)),[drivers]);
  const requested=typeof window==='undefined'?null:new URLSearchParams(window.location.search);
  const linked=rankedDrivers.find(d=>d.id===requested?.get('driver')||d.vehicle_id===requested?.get('vehicle')||d.current_vehicle===requested?.get('vehicle'));
  const linkedRequest=requested?.has('driver')||requested?.has('vehicle');
  const selectedDriver=selection?.scope===scope?rankedDrivers.find(d=>d.id===selection.id):linkedRequest?linked:rankedDrivers[0];
  const setSelectedDriver=(driver:ScoreDriver|null)=>setSelection({scope,id:driver?.id||null});
  const pace=selectedDriver?.personal_factor_evidence;
  const format=(value:unknown,digits=2,suffix='')=>typeof value==='number'&&Number.isFinite(value)?value.toFixed(digits)+suffix:'Unavailable';

  return (
    <RoleGuard allowedRoles={["trickee_admin", "fleet_operator"]}>
      <div className="space-y-8 pb-12">
        <div>
          <h1 className="page-title mb-1">Driver Scorecards</h1>
          <p className="text-text-dim">Fleet-wide rankings with score inputs and source details. Personal factor is a travel-time comparison; it is not a safety rating.</p>
        </div>

        {error && <Card className="border-accent-red/30 bg-accent-red/5"><p className="text-sm text-accent-red">{error}</p></Card>}

        {!loaded&&<p role="status">Loading scorecards…</p>}
        {loaded&&linkedRequest&&!linked&&selection?.scope!==scope&&<p role="status">No scorecard matches this link in your current fleet. Select an available profile below.</p>}
        {workspace&&<p className="text-sm text-text-dim">Vehicle profiles use estimated work and exposure inputs where provider evidence is absent. They do not establish a human driver’s identity. Personal factors use matching movement time and distance, not a fixed value.</p>}
        <div className="flex flex-col lg:flex-row gap-8">
          <div className="min-w-0 flex-1 space-y-6">
            <Card className="p-0 overflow-hidden">
              <Table containerClassName="max-h-[65vh] overscroll-contain" containerProps={{role:"region","aria-label":"Scrollable driver scorecards",tabIndex:0}}>
                <TableHeader className="bg-bg-card">
                  <TableRow>
                    <TableHead className="w-12">#</TableHead>
                    <TableHead>Driver</TableHead>
                    <TableHead>Style</TableHead>
                    <TableHead>Avg Current</TableHead>
                    <TableHead>Avg Speed</TableHead>
                    <TableHead>Regen</TableHead>
                    <TableHead>Throttle Var</TableHead>
                    <TableHead>Efficiency Score</TableHead>
                    <TableHead>Personal Factor</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {rankedDrivers.map((driver, i) => (
                    <TableRow key={driver.id} className="cursor-pointer group" onClick={() => setSelectedDriver(driver)}>
                      <TableCell className="text-text-dim font-mono">{i + 1}</TableCell>
                      <TableCell>
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-bg-border flex items-center justify-center text-[10px] font-bold">
                            {driver.full_name.split(" ").map((name) => name[0]).join("")}
                          </div>
                          <div>
                            <button type="button" className="text-left font-bold text-text-primary underline group-hover:text-accent-teal" aria-pressed={selectedDriver?.id===driver.id} onClick={()=>setSelectedDriver(driver)}>{driver.full_name}</button>
                            <p className="text-[10px] text-text-dim">{driver.driver_code}</p>
                          </div>
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant={/^(harsh|aggressive)$/i.test(driver.style_label)?"error":/^(efficient|smooth)$/i.test(driver.style_label)?"success":"info"}>
                          {driver.style_label}
                        </Badge>
                      </TableCell>
                      <TableCell className="font-mono">{format(driver.avg_current_30m,2," A")}</TableCell>
                      <TableCell className="font-mono">{format(driver.avg_speed_30m,2," km/h")}</TableCell>
                      <TableCell className="font-mono">{typeof driver.avg_regen_ratio==='number'?format(driver.avg_regen_ratio*100,0,"%"):"Unavailable"}</TableCell>
                      <TableCell className="font-mono">{format(driver.avg_throttle_variance,3)}</TableCell>
                      <TableCell>{scoreDriver(driver)===null?<span>Not scored</span>:<ScoreGauge score={scoreDriver(driver)!} />}</TableCell>
                      <TableCell><span className="font-mono">{format(driver.personal_factor,3,"×")}</span><p className="text-xs text-text-dim">{driver.demo_only?"Estimated vehicle pace":"Stored calibration"}</p></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              {!rankedDrivers.length && <div className="p-6 text-sm text-text-dim">No drivers available.</div>}
            </Card>
          </div>

          {selectedDriver && (
            <div className="min-w-0 w-full lg:w-[360px] lg:shrink-0 animate-in slide-in-from-right-8 duration-500">
              <Card className="sticky top-24 lg:max-h-[calc(100dvh-7rem)] lg:overflow-y-auto border-accent-teal/30 bg-accent-teal/[0.02]" role="region" aria-label="Selected scorecard details" tabIndex={0}>
                <div className="flex justify-between items-start mb-6">
                  <div className="flex items-center gap-4">
                    <div className="w-12 h-12 rounded-2xl bg-bg-primary border border-bg-border flex items-center justify-center">
                      <User className="w-6 h-6 text-accent-teal" />
                    </div>
                    <div>
                      <h3 className="break-words text-xl font-bold text-text-primary">{selectedDriver.full_name}</h3>
                      <p className="text-xs text-text-dim">{selectedDriver.driver_code} | {selectedDriver.style_label} Style</p>
                    </div>
                  </div>
                  <button type="button" aria-label="Close scorecard details" onClick={() => setSelectedDriver(null)} className="p-1.5 hover:bg-bg-border/50 rounded-full transition-colors">
                    <X className="w-5 h-5 text-text-dim" />
                  </button>
                </div>

                <div className="space-y-8">
                  <div><p className="text-xs text-text-dim">{selectedDriver.demo_only?"Estimated profile illustration: current, regeneration and throttle inputs include assumptions. The smoothness score below uses its separate braking and acceleration method.":"Profile comparison from stored driver averages; missing signals do not establish driving quality."}</p><div className="h-[250px] w-full">
                    <DriverRadarChart data={radarData(selectedDriver)} />
                  </div></div>

                  <div className="grid grid-cols-2 gap-4">
                    <div className="p-3 rounded-xl bg-bg-primary/50 border border-bg-border/30">
                      <p className="kpi-label">Personal Factor</p>
                      <p className="font-mono font-bold">{format(selectedDriver.personal_factor,3,"×")}</p>
                    </div>
                    <div className="p-3 rounded-xl bg-bg-primary/50 border border-bg-border/30">
                      <p className="kpi-label">Score</p>
                      <p className="font-mono font-bold">{activityValue(scoreDriver(selectedDriver))}</p>
                    </div>
                  </div>
                  <details className="text-sm"><summary className="cursor-pointer">Personal factor calculation</summary>{pace?<div className="mt-2 space-y-2"><p>{pace.classification} · {pace.start} to {pace.end}</p><p>{pace.formula}</p>{pace.clamped&&<p>Bounded display: {format(pace.unbounded_value,3,"x")} before the 0.6-1.8 limit.</p>}<p>{pace.moving_minutes} moving minutes over {pace.distance_km} km · {pace.contributing_records} matching intervals / allocations.</p><p>{pace.meaning}</p><p>{pace.source}</p>{pace.source_period?.end&&<p>Provider evidence through {pace.source_period.end}; the selected period is not a freshness claim.</p>}<p>{pace.reason}</p><p>{pace.limitation}</p></div>:<p className="mt-2">Stored travel-time calibration from eligible completed trip outcomes. A value of 1.20× means 20% longer than the route reference. It changes only with qualifying trip outcomes; it is not varied artificially on refresh. Historical calibration evidence is not returned by this endpoint.</p>}</details>
                  {selectedDriver.driving_score&&<details className="text-sm"><summary className="cursor-pointer">Smoothness score calculation</summary><div className="mt-2 space-y-2"><p>Estimated exposure inputs · {selectedDriver.driving_score.method}</p>{selectedDriver.driving_score.components?.map((c:any)=><p key={c.label}>{c.label}: {c.events} events · {c.per_hour}/hour · penalty {c.penalty}</p>)}<p>{selectedDriver.driving_score.reason}</p><p>{selectedDriver.driving_score.limitations}</p></div></details>}
                </div>
              </Card>
            </div>
          )}
        </div>
      </div>
    </RoleGuard>
  );
}
