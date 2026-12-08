"use client";

import React, { useCallback, useEffect, useState } from "react";
import { FleetKpiBar } from "@/components/fleet/FleetKpiBar";
import { VehicleCarousel } from "@/components/fleet/VehicleCarousel";
import { RoleGuard } from "@/components/layout/RoleGuard";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Spinner } from "@/components/ui/Spinner";
import { Vehicle } from "@/types";
import { api } from "@/lib/api";
import { useVisibilityPolling } from "@/hooks/useVisibilityPolling";
import { BatteryWarning, MapPin, Sparkles, UsersRound } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { useAuth } from '@/components/AuthProvider';
import { readAuthSessionVersion } from '@/lib/auth-storage';
import { observedSoc } from '@/lib/observed-telemetry';

export default function FleetPage() {
  const { user, status, reauthorizing } = useAuth();
  const enabled = status === 'authenticated' && !reauthorizing && ['fleet_operator', 'trickee_admin'].includes(user?.role || '');
  const scope = JSON.stringify([status, reauthorizing, user?.id, user?.role, user?.fleet_id, readAuthSessionVersion()]);
  const current = React.useRef(scope); current.current = scope;
  const alive = React.useRef(false), sequence = React.useRef(0);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const [loadedScope, setLoadedScope] = useState('');
  const visible = enabled && loadedScope === scope;
  const [vehicleRows, setVehicles] = useState<Vehicle[]>([]);
  const vehicles = visible ? vehicleRows : [];
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [receivedAt, setLastSync] = useState<Date | null>(null);
  const lastSync = visible ? receivedAt : null;
  const [fleetRows, setFleetLive] = useState<any | null>(null);
  const fleetLive = visible ? fleetRows : null;
  const [mapRows, setLiveMap] = useState<any | null>(null);
  const liveMap = visible ? mapRows : null;
  const [weekly, setWeeklyReport] = useState<{ scope: string; data: any } | null>(null);
  const weeklyReport = enabled && weekly?.scope === scope ? weekly.data : null;
  const [behaviorRows, setBehaviorHistory] = useState<any[]>([]);
  const behaviorHistory = visible ? behaviorRows : [];

  const loadFleetState = useCallback(async (showLoading = false) => {
    if (!enabled) return;
    const requested = scope, request = ++sequence.current;
    if (showLoading) setIsLoading(true);
    const [result, fleetLiveResult, liveMapResult, behaviorHistoryResult] = await Promise.all([
      api.vehicles.list(),
      api.intelligence.fleetLive(),
      api.intelligence.liveMap(),
      api.intelligence.driverBehaviorHistory(100),
    ]);
    if (!alive.current || requested !== current.current || request !== sequence.current) return;
    if (result.success) {
      setVehicles(result.data.map((vehicle) => ({ ...vehicle, latest_telemetry: vehicle.latest_telemetry || vehicle.latest })));
      setLastSync(new Date());
      setError("");
    } else {
      setVehicles([]); setLastSync(null);
      setError(result.error || "Unable to load vehicles");
    }
    setFleetLive(fleetLiveResult.success ? fleetLiveResult.data : null);
    setLiveMap(liveMapResult.success ? liveMapResult.data : null);
    setBehaviorHistory(behaviorHistoryResult.success ? behaviorHistoryResult.data : []);
    setLoadedScope(requested);
    setIsLoading(false);
  }, [scope, enabled]);

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    async function loadInitial() {
      await loadFleetState(true);
      if (!active || scope !== current.current) return;
      const reportResult = await api.intelligence.weeklyReport();
      if (active && scope === current.current) setWeeklyReport({ scope, data: reportResult.success ? reportResult.data : null });
    }
    loadInitial();
    return () => {
      active = false;
    };
  }, [loadFleetState, scope, enabled]);

  useVisibilityPolling(() => loadFleetState(false), { intervalMs: 30_000, enabled });

  return (
    <RoleGuard allowedRoles={["trickee_admin", "fleet_operator"]}>
      <div className="space-y-8">
        <div className="flex justify-between items-end">
          <div>
            <h1 className="page-title mb-1">Fleet Overview</h1>
            <p className="text-text-dim">Dated fleet snapshots and reported observations. Open a vehicle for current supervision; these records do not grant driving permission.</p>
          </div>
          <div className="text-right">
            <p className="text-[10px] text-text-dim uppercase tracking-widest mb-1">Last Sync</p>
            <p className="text-sm font-mono text-accent-teal">{lastSync ? lastSync.toLocaleTimeString() : "Loading"}</p>
          </div>
        </div>

        {visible && !error && <FleetKpiBar vehicles={vehicles} />}

        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <Card className="xl:col-span-2">
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <UsersRound className="w-4 h-4 text-accent-teal" />
                Driver Archetype Mix
              </CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-2 md:grid-cols-4 gap-3">
              {Object.entries(
                (fleetLive?.drivers || []).reduce((acc: Record<string, number>, row: any) => {
                  const label = row.archetype?.display_name || row.archetype?.label || "Unknown";
                  acc[label] = (acc[label] || 0) + 1;
                  return acc;
                }, {})
              ).map(([label, count]) => (
                <div key={label} className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                  <p className="text-lg font-bold text-text-primary">{String(count)}</p>
                  <p className="text-xs text-text-dim">{label}</p>
                </div>
              ))}
              {!fleetLive?.drivers?.length && <p className="text-sm text-text-dim">Archetypes appear after live profiles load.</p>}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Personalization Coverage</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {[
                ["Drivers profiled", fleetLive?.summary?.total_drivers || 0],
                ["Live telemetry", fleetLive?.summary?.active_drivers || 0],
                ["History snapshots", behaviorHistory.length],
              ].map(([label, value]) => (
                <div key={label} className="flex items-center justify-between rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                  <p className="text-xs text-text-dim">{label}</p>
                  <p className="text-sm font-bold text-text-primary">{String(value)}</p>
                </div>
              ))}
              <p className="text-xs text-text-dim leading-relaxed">
                Archetypes are driver-level signals used for dispatch, charging, and coaching. Fleet operators see the mix, not a manager profile.
              </p>
            </CardContent>
          </Card>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <Card className="xl:col-span-2">
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <BatteryWarning className="w-4 h-4 text-accent-teal" />
                Recorded fleet risk flags
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-5">
                {[
                  ["Active", fleetLive?.summary?.active_drivers ?? 'Unavailable'],
                  ["Recorded risk flags", fleetLive?.summary?.battery_risk_drivers ?? 'Unavailable'],
                  ["Inefficient", fleetLive?.summary?.inefficient_drivers ?? 'Unavailable'],
                  ["Waiting", fleetLive?.summary?.stuck_or_waiting_drivers ?? 'Unavailable'],
                  ["Charge context", fleetLive?.summary?.charging_opportunities ?? 'Unavailable'],
                ].map(([label, value]) => (
                  <div key={label} className="p-3 rounded-lg border border-bg-border bg-bg-primary/40">
                    <p className="text-lg font-bold text-text-primary">{value}</p>
                    <p className="text-[10px] uppercase tracking-wider text-text-dim">{label}</p>
                  </div>
                ))}
              </div>
              <div className="space-y-3">
                {(fleetLive?.risk_lists?.battery_risk || []).slice(0, 4).map((row: any) => {
                  const soc = observedSoc({ soc: row.latest_soc, recorded_at: row.latest_seen_at });
                  return (
                  <div key={row.driver_id} className="flex items-center justify-between gap-4 p-3 rounded-lg border border-bg-border bg-bg-primary/30">
                    <div>
                      <p className="text-sm font-semibold text-text-primary">{row.driver_code} - {row.driver_name}</p>
                      <div className="flex flex-wrap items-center gap-2 mt-1">
                        <Badge variant="info">{row.archetype?.display_name || "Unknown"}</Badge>
                        <p className="text-xs text-text-dim">Open the vehicle for current supervised guidance.</p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="text-sm font-mono text-text-primary">{soc ? `${soc.value.toFixed(1)}% reported SOC` : 'SOC unavailable'}</p>
                      {soc && <p className="text-[10px] text-text-dim">Recorded {new Date(soc.recordedAt).toLocaleString()}</p>}
                      <p className="text-[10px] uppercase tracking-wider text-text-dim">Recorded heuristic: {row.risk_level || "unknown"}</p>
                    </div>
                  </div>
                ); })}
                {!fleetLive?.risk_lists?.battery_risk?.length && (
                  <p className="text-sm text-text-dim">No risk records available in this snapshot. Check current vehicle guidance individually.</p>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <MapPin className="w-4 h-4 text-accent-teal" />
                Recorded map signals
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="p-3 rounded-lg border border-bg-border bg-bg-primary/40">
                  <p className="text-lg font-bold text-text-primary">{liveMap?.vehicle_points?.length || 0}</p>
                  <p className="text-[10px] uppercase tracking-wider text-text-dim">Vehicles</p>
                </div>
                <div className="p-3 rounded-lg border border-bg-border bg-bg-primary/40">
                  <p className="text-lg font-bold text-text-primary">{liveMap?.low_soc_zones?.length || 0}</p>
                  <p className="text-[10px] uppercase tracking-wider text-text-dim">Low SOC</p>
                </div>
                <div className="p-3 rounded-lg border border-bg-border bg-bg-primary/40">
                  <p className="text-lg font-bold text-text-primary">{liveMap?.charger_points?.length || 0}</p>
                  <p className="text-[10px] uppercase tracking-wider text-text-dim">Chargers</p>
                </div>
              </div>
              {(liveMap?.vehicle_points || []).slice(0, 3).map((point: any) => {
                const soc = observedSoc(point);
                return (
                <div key={`${point.driver_id}-${point.vehicle_id}`} className="text-xs text-text-dim font-mono">
                  {point.driver_code}: {Number(point.lat).toFixed(4)}, {Number(point.lng).toFixed(4)} - {soc ? `${soc.value.toFixed(1)}% reported SOC` : 'SOC unavailable'}
                </div>
              ); })}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-accent-teal" />
              Weekly xyz Live Report
            </CardTitle>
          </CardHeader>
          <CardContent>
            {weeklyReport?.report?.narrative ? (
              <div className="text-sm text-text-primary leading-relaxed space-y-2 [&>ul]:list-disc [&>ul]:pl-5 [&>p]:mb-2">
                <ReactMarkdown>
                  {weeklyReport.report.narrative}
                </ReactMarkdown>
              </div>
            ) : (
              <p className="text-sm text-text-primary leading-relaxed">
                Weekly report will appear after live telemetry metrics load.
              </p>
            )}
          </CardContent>
        </Card>

        {isLoading && (
          <div className="py-24 flex justify-center">
            <Spinner size="lg" />
          </div>
        )}

        {visible && !isLoading && error && (
          <Card className="border-accent-red/30 bg-accent-red/5">
            <p className="text-sm text-accent-red">{error}</p>
          </Card>
        )}

        {visible && !isLoading && !error && (
          <VehicleCarousel vehicles={vehicles} />
        )}
      </div>
    </RoleGuard>
  );
}
