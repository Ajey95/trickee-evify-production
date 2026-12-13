"use client";
import {ClosingSocReport} from '@/fleet-release/components/intelligence/ClosingSocReport';
import {ActivityMetrics} from "@/fleet-release/components/intelligence/ActivityMetrics";

import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { Activity, Clock3, Gauge, RefreshCcw, TrendingUp } from "lucide-react";
import { RoleGuard } from "@/fleet-release/components/layout/RoleGuard";
import { Card, CardContent, CardHeader, CardTitle } from "@/fleet-release/components/ui/Card";
import { Button } from "@/fleet-release/components/ui/Button";
import {useAuth} from "@/components/AuthProvider";
import {readAuthSessionVersion} from "@/lib/auth-storage";
import { api } from "@/lib/api";
import { useVisibilityPolling } from "@/fleet-release/hooks/useVisibilityPolling";
import {ChargingActivityChart} from '@/fleet-release/components/intelligence/ChargingActivityChart';
import {DecisionEvidenceHistory} from '@/fleet-release/components/intelligence/DecisionEvidenceHistory';
import {WaitingTimeChart} from '@/fleet-release/components/intelligence/WaitingTimeChart';

const timeWindows = [
  { label: "24 hours", days: 1 },
  { label: "7 days", days: 7 },
  { label: "10 days", days: 10 },
  { label: "14 days", days: 14 },
  { label: "30 days", days: 30 },
];

const chartStroke = "var(--bg-border)";
const muted = "var(--text-dim)";
const teal = "var(--accent-teal)";
const green = "var(--accent-green)";
const amber = "var(--accent-amber)";
const red = "var(--accent-red)";

const dateTick=(value:string)=>new Date(value+'T12:00:00').toLocaleDateString('en-IN',{day:'numeric',month:'short'});

function formatNumber(value: unknown, fallback = "0") {
  return typeof value === "number" && Number.isFinite(value) ? value.toLocaleString() : fallback;
}

function EmptyChart({ label }: { label: string }) {
  return (
    <div className="flex h-full min-h-[260px] items-center justify-center rounded-xl border border-dashed border-bg-border bg-bg-primary/30">
      <p className="text-sm text-text-dim">{label}</p>
    </div>
  );
}

function ChartSkeleton() {
  return (
    <div className="h-[280px] animate-pulse rounded-xl border border-bg-border bg-bg-primary/40">
      <div className="h-full bg-[linear-gradient(115deg,transparent,rgba(255,255,255,0.04),transparent)]" />
    </div>
  );
}

export default function ReportsPage() {
  const [days, setDays] = useState(7);
  const workspace=activeFleetWorkspace();const [vehicleId,setVehicleId]=useState('');
  const selectedVehicle=workspace?.data.vehicles.some(v=>v.vehicle_id===vehicleId)?vehicleId:undefined;
  const [tripView,setTripView]=useState<"energy"|"speed">("energy");
  const auth=useAuth();const accountScope=JSON.stringify([auth.status,auth.user?.id,auth.user?.role,auth.user?.fleet_id,readAuthSessionVersion(),workspace?.fingerprint,days,selectedVehicle]);const currentAccount=useRef(accountScope);currentAccount.current=accountScope;
  const [snapshot,setSnapshot]=useState<{scope:string;data:any}|null>(null);const reportData=snapshot?.scope===accountScope?snapshot.data:null;
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastSync, setLastSync] = useState<Date | null>(null);
  const requestVersion=useRef(0);
  const retireRequests=useCallback(()=>{requestVersion.current++;},[]);

  const load = useCallback(async (showLoading = false) => {
    const request=++requestVersion.current;
    if (showLoading) setIsLoading(true);
    const result = await api.intelligence.reportCharts(days,selectedVehicle);
    if(accountScope!==currentAccount.current)return;
    if(request!==requestVersion.current)return;
    if (result.success) {
      if(accountScope!==currentAccount.current)return;setSnapshot({scope:accountScope,data:result.data});
      setLastSync(new Date());
      setError("");
    } else {
      setError(result.error || "Unable to load report charts");
    }
    setIsLoading(false);
  }, [days,accountScope,selectedVehicle]);

  useEffect(() => {
    load(true);
    return retireRequests;
  }, [load,retireRequests]);

  useVisibilityPolling(() => load(false), { intervalMs: 30_000 });

  const summary = reportData?.summary || {};
  const telemetrySeries = reportData?.telemetry_series || [];
  const rangeAccuracy = reportData?.range_accuracy || [];
  const speedEnergy = reportData?.speed_energy || [];
  const energyDistribution=reportData?.energy_distribution||[];
  const waitCounts = reportData?.wait_type_counts || [];
  const chargingDecisions = reportData?.charging_decisions || [];
  const dailyActivity=reportData?.daily_activity||[];
  const closingSeries=reportData?.closing_battery?.daily||[];

  const hasAnyData = useMemo(
    () => closingSeries.length || telemetrySeries.length || rangeAccuracy.length || speedEnergy.length || waitCounts.length || chargingDecisions.length,
    [closingSeries.length, telemetrySeries.length, rangeAccuracy.length, speedEnergy.length, waitCounts.length, chargingDecisions.length]
  );

  return (
    <RoleGuard allowedRoles={["trickee_admin", "fleet_operator"]}>
      <div className="space-y-8 pb-12">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="page-title mb-1">{activeFleetWorkspace()?"Fleet activity reports":"Live Report Charts"}</h1>
            <p className="max-w-3xl text-text-dim">
              Daily Finance-ledger trends and grouped trip comparisons. Each chart uses the selected period; estimated inputs remain separate from measured telemetry.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            {workspace&&<label className="text-sm">Vehicle<select aria-label="Report vehicle" className="ml-2 max-w-full rounded-lg border border-bg-border bg-bg-card p-2" value={selectedVehicle||''} onChange={e=>setVehicleId(e.target.value)}><option value="">All selected vehicles</option>{workspace.data.vehicles.map(v=><option key={v.vehicle_id} value={v.vehicle_id}>{v.source_vehicle} · {v.presentation?.vehicle_name_reference?.name||v.oem}</option>)}</select></label>}
            <select
              aria-label="Report period"
              value={days}
              onChange={(event) => setDays(Number(event.target.value))}
              className="h-10 min-w-[160px] rounded-lg border border-bg-border bg-bg-card px-3 text-sm text-text-primary outline-none transition-colors focus:border-accent-teal"
            >
              {timeWindows.map((window) => (
                <option key={window.days} value={window.days}>
                  Last {window.label}
                </option>
              ))}
            </select>
            <Button variant="outline" size="sm" className="gap-2" onClick={() => load(true)} disabled={isLoading}>
              <RefreshCcw className={`h-4 w-4 ${isLoading ? "animate-spin" : ""}`} />
              Refresh
            </Button>
          </div>
        </div>

        {error && (
          <Card className="border-accent-red/30 bg-accent-red/5">
            <p className="text-sm text-accent-red">{error}</p>
          </Card>
        )}

        <ClosingSocReport data={reportData?.closing_battery} vehicleId={selectedVehicle} loading={isLoading}/>
        <div className="grid grid-cols-2 gap-4">
          {[
            [activeFleetWorkspace()?"Vehicle-days":"Telemetry Rows", formatNumber(summary.telemetry_rows), Activity],
            [activeFleetWorkspace()?"Daily ledger summaries":"Prediction Rows", formatNumber(summary.prediction_rows), TrendingUp],
          ].map(([label, value, Icon]) => (
            <Card key={String(label)} className="p-4">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="text-xl font-semibold text-text-primary">{String(value)}</p>
                  <p className="mt-1 text-[10px] uppercase tracking-wider text-text-dim">{String(label)}</p>
                </div>
                <Icon className="h-5 w-5 text-accent-teal" />
              </div>
            </Card>
          ))}
        </div>

        {!hasAnyData && !isLoading && (
          <Card className="border-dashed">
            <p className="text-sm text-text-dim">
              No chartable records were found for this time window. Select a wider range or ingest fresh telemetry.
            </p>
          </Card>
        )}

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Gauge className="h-4 w-4 text-accent-teal" />
                Power Trend
              </CardTitle>
            </CardHeader>
            <CardContent className="h-[300px]">
              {isLoading ? <ChartSkeleton /> : telemetrySeries.length ? (
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={telemetrySeries}>
                    <CartesianGrid stroke={chartStroke} strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="time" stroke={muted} tick={{ fontSize: 11 }} tickFormatter={dateTick} minTickGap={28} interval="preserveStartEnd" />

                    <YAxis yAxisId="right" orientation="right" stroke={teal} tick={{ fontSize: 11 }} />
                    <Tooltip contentStyle={{ background: "var(--bg-card)", color: "var(--text-primary)", border: "1px solid var(--bg-border)", borderRadius: 10 }} />
                    <Legend />

                    <Line yAxisId="right" type="monotone" dataKey="energy_kw" name={activeFleetWorkspace()?"Modelled power kW":"Energy kW"} stroke={amber} dot={false} strokeWidth={2} />
                  </ComposedChart>
                </ResponsiveContainer>
              ) : <EmptyChart label="No telemetry series for this window." />}
            </CardContent>
          </Card>

          {!workspace&&<Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <TrendingUp className="h-4 w-4 text-accent-teal" />
                {activeFleetWorkspace() ? 'Battery Inventory Trend' : 'Prediction Accuracy'}
              </CardTitle>
            </CardHeader>
            <CardContent className="h-[300px]">
              {isLoading ? <ChartSkeleton /> : rangeAccuracy.length ? (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={rangeAccuracy}>
                    <CartesianGrid stroke={chartStroke} strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="time" stroke={muted} tick={{ fontSize: 11 }} tickFormatter={dateTick} minTickGap={28} interval="preserveStartEnd" />
                    <YAxis stroke={muted} tick={{ fontSize: 11 }} domain={[0, 100]} />
                    <Tooltip contentStyle={{ background: "var(--bg-card)", color: "var(--text-primary)", border: "1px solid var(--bg-border)", borderRadius: 10 }} />
                    <Legend />
                    <Area type="monotone" dataKey="actual_soc" name={activeFleetWorkspace()?"Estimated closing SOC":"Current SOC"} stroke={muted} fill={muted} fillOpacity={0.08} strokeWidth={2} />
                    {!activeFleetWorkspace()&&<Area type="monotone" dataKey="predicted_soc" name={activeFleetWorkspace()?"Inventory replay SOC":"Predicted SOC"} stroke={teal} fill={teal} fillOpacity={0.15} strokeWidth={2.5} />}
                    <Line type="monotone" dataKey="true_next_soc" name={activeFleetWorkspace()?"Next inventory estimate":"Observed Next SOC"} stroke={green} dot={false} strokeWidth={2} />
                  </AreaChart>
                </ResponsiveContainer>
              ) : <EmptyChart label="No prediction records for this window." />}
            </CardContent>
          </Card>}

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Activity className="h-4 w-4 text-accent-teal" />
                {tripView === 'energy' ? 'Trip Energy Distribution' : 'Speed Versus Power'}
              </CardTitle>
            </CardHeader>
            <div className="flex flex-wrap gap-2 px-6 pb-3"><button type="button" aria-pressed={tripView==='energy'} onClick={()=>setTripView('energy')} className="rounded-lg border border-bg-border px-3 py-1 text-xs">Trip energy</button><button type="button" aria-pressed={tripView==='speed'} onClick={()=>setTripView('speed')} className="rounded-lg border border-bg-border px-3 py-1 text-xs">Speed & power</button></div>
            <CardContent className="h-[300px]">
              {isLoading ? <ChartSkeleton /> : tripView==='energy'&&energyDistribution.length ? (
                <ResponsiveContainer width="100%" height="100%"><BarChart data={energyDistribution} margin={{top:10,right:14,bottom:22,left:0}}><CartesianGrid stroke={chartStroke} vertical={false}/><XAxis dataKey="band" tick={{fontSize:11,fill:muted}} minTickGap={14} label={{value:'Battery energy per trip (kWh)',position:'insideBottom',offset:-15,fill:muted,fontSize:11}}/><YAxis allowDecimals={false} tick={{fontSize:11,fill:muted}} width={42}/><Tooltip contentStyle={{background:'var(--bg-card)',color:'var(--text-primary)',border:'1px solid var(--bg-border)',borderRadius:10}}/><Bar dataKey="trips" name="Trips" fill={teal} radius={[4,4,0,0]} maxBarSize={52}/></BarChart></ResponsiveContainer>
              ) : speedEnergy.length ? (
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart margin={{top:12,right:18,bottom:22,left:8}}>
                    <CartesianGrid stroke={chartStroke} strokeDasharray="3 3" />
                    <XAxis dataKey="speed" type="number" name="Speed" tickCount={6} label={{value:"Average speed (km/h)",position:"insideBottom",offset:-15,fill:muted,fontSize:11}} stroke={muted} tick={{ fontSize: 11 }} />
                    <YAxis dataKey="energy_kw" type="number" name="Energy" unit=" kW" stroke={muted} tick={{ fontSize: 11 }} />
                    <Tooltip cursor={{ strokeDasharray: "3 3" }} contentStyle={{ background: "var(--bg-card)", color: "var(--text-primary)", border: "1px solid var(--bg-border)", borderRadius: 10 }} />
                    <ZAxis dataKey="samples" range={[35,220]} name="Trips" />
                    <Scatter name="Trip speed band" data={speedEnergy} fill={teal}>
                      {speedEnergy.map((entry: any, index: number) => (
                        <Cell key={`${entry.speed}-${index}`} fill={entry.soc < 20 ? red : entry.speed > 45 ? amber : teal} />
                      ))}
                    </Scatter>
                  </ScatterChart>
                </ResponsiveContainer>
              ) : <EmptyChart label="No speed-energy records for this window." />}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Clock3 className="h-4 w-4 text-accent-teal" />
                {dailyActivity.length?"Daily work allocations and estimated charging sessions":"Saved stationary classifications by type"}
              </CardTitle>
            </CardHeader>
            <CardContent className="h-[300px]">
              {isLoading ? <ChartSkeleton /> : waitCounts.length || chargingDecisions.length ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dailyActivity.length?dailyActivity:waitCounts} margin={{top:12,right:14,left:0,bottom:8}}>
                    <CartesianGrid stroke={chartStroke} strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey={dailyActivity.length?"time":"name"} stroke={muted} tick={{fontSize:11}} minTickGap={28} interval="preserveStartEnd" tickFormatter={dailyActivity.length?dateTick:undefined} height={34} />
                    <YAxis stroke={muted} tick={{ fontSize: 11 }} allowDecimals={false} />
                    <Tooltip contentStyle={{ background: "var(--bg-card)", color: "var(--text-primary)", border: "1px solid var(--bg-border)", borderRadius: 10 }} />
                    <Legend wrapperStyle={{fontSize:11,paddingTop:8}} />
                    <Bar dataKey={dailyActivity.length?"trips":"value"} name={dailyActivity.length?(workspace?"Estimated work allocations":"Saved completed trips"):"Activity / classification spans"} fill={teal} radius={[4,4,0,0]} maxBarSize={32}/>
                    {dailyActivity.length>0&&<Bar dataKey="charging_sessions" name="Estimated charging sessions" fill={amber} radius={[4,4,0,0]} maxBarSize={32}/>}
                  </BarChart>
                </ResponsiveContainer>
              ) : <EmptyChart label="No activity entries for this window." />}
            </CardContent>
            <div className="flex flex-wrap gap-3 px-6 pb-5 text-xs text-text-dim">{waitCounts.map((row:any)=><span key={row.name}>{row.name}: {formatNumber(row.value)}</span>)}<span>Charging purchases: ₹{formatNumber(summary.charging_cash)}</span></div>
          </Card>
        </div>

        <details className="rounded-xl border border-bg-border p-4"><summary className="cursor-pointer">Charging, stationary and waiting evidence</summary><div className="mt-4">{isLoading?<p role="status">Loading activity evidence…</p>:<ActivityMetrics metrics={reportData?.metric_evidence} title="Report activity evidence"/>}</div></details>
        <ChargingActivityChart report={reportData} loading={isLoading}/>
        <WaitingTimeChart key={accountScope} data={reportData?.waiting_time} period={reportData?.period} loading={isLoading}/>
        {workspace&&reportData?.period&&<DecisionEvidenceHistory vehicleId={selectedVehicle} period={reportData?.period}/>}
        <p className="text-xs text-text-dim">
          {lastSync ? `Last refreshed ${lastSync.toLocaleTimeString()}` : "Waiting for first refresh"}
        </p>
      </div>
    </RoleGuard>
  );
}
