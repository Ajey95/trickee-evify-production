"use client";
import {PeriodActivityMetrics} from '@/fleet-release/components/intelligence/ActivityMetrics';

import { EulerComparison } from "@/fleet-release/components/fleet/EulerComparison";
import { FleetBatteryHealth } from "@/fleet-release/components/fleet/FleetBatteryHealth";
import React, { useCallback, useEffect, useState } from "react";
import { FleetKpiBar } from "@/fleet-release/components/fleet/FleetKpiBar";
import { FleetDatasetPanel } from "@/fleet-release/components/fleet/FleetDatasetPanel";
import { VehicleCarousel } from "@/fleet-release/components/fleet/VehicleCarousel";
import { RoleGuard } from "@/fleet-release/components/layout/RoleGuard";
import { Card, CardContent, CardHeader, CardTitle } from "@/fleet-release/components/ui/Card";
import { Badge } from "@/fleet-release/components/ui/Badge";
import { Spinner } from "@/fleet-release/components/ui/Spinner";
import { Vehicle } from "@/fleet-release/types";
import { api } from "@/lib/api";
import { useVisibilityPolling } from "@/fleet-release/hooks/useVisibilityPolling";
import { BatteryWarning, MapPin, Sparkles, UsersRound } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { useAuth } from '@/fleet-release/components/FleetAuthBridge';
import { readAuthSessionVersion } from '@/lib/auth-storage';
import { fleetFromDataset } from '@/fleet-release/lib/fleet-dataset';
import type { FleetDataset } from '@/fleet-release/types/fleet-dataset';

export default function FleetPage() {
  const { user, status, reauthorizing } = useAuth();
  const enabled = status === 'authenticated' && !reauthorizing && ['fleet_operator', 'trickee_admin'].includes(user?.role || '');
  const scope = JSON.stringify([status, reauthorizing, user?.id, user?.role, user?.fleet_id, readAuthSessionVersion()]);
  const current = React.useRef(scope); current.current = scope;
  const alive = React.useRef(false), sequence = React.useRef(0);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const [loadedScope, setLoadedScope] = useState('');
  const visible = enabled && loadedScope === scope;
  const [datasetSelection, setDatasetSelection] = useState<{scope: string; data: FleetDataset | null} | null>(null);
  const selectDataset = useCallback((data: FleetDataset | null) => {
    setDatasetSelection({scope, data});
  }, [scope]);
  const datasetIds = new Set(enabled && datasetSelection?.scope === scope ? datasetSelection.data?.vehicles.map(v=>v.vehicle_id) || [] : []);
  const selectedDataset = enabled && datasetSelection?.scope === scope ? datasetSelection.data : null;
  const seeded = fleetFromDataset(selectedDataset);
  const [vehicleRows, setVehicles] = useState<Vehicle[]>([]);
  const vehicles = visible ? vehicleRows.filter(v => datasetIds.has(v.id)) : [];
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [receivedAt, setLastSync] = useState<Date | null>(null);
  const lastSync = visible ? receivedAt : null;
  const fleetLive = seeded.fleet;
  const liveMap = seeded.map;
  const weeklyReport = seeded.weekly;
  const behaviorHistory = seeded.behavior;

  const loadFleetState = useCallback(async (showLoading = false) => {
    if (!enabled) return;
    const requested = scope, request = ++sequence.current;
    if (showLoading) setIsLoading(true);
    const result = await api.vehicles.list();
    if (!alive.current || requested !== current.current || request !== sequence.current) return;
    if (result.success) {
      setVehicles(result.data.map((vehicle) => ({ ...vehicle, latest_telemetry: vehicle.latest_telemetry || vehicle.latest })));
      setLastSync(new Date());
      setError("");
    } else {
      setVehicles([]); setLastSync(null);
      setError(result.error || "Unable to load vehicles");
    }
    setLoadedScope(requested);
    setIsLoading(false);
  }, [scope, enabled]);

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    async function loadInitial() {
      await loadFleetState(true);
      if (!active || scope !== current.current) return;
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
            <p className="text-text-dim">Fleet vehicles shared with Finance. Estimated work and dated provider readings; no live driving permission.</p>
          </div>
          <div className="text-right">
            <p className="text-[10px] text-text-dim uppercase tracking-widest mb-1">View refreshed</p>
            <p className="text-sm font-mono text-accent-teal">{lastSync ? lastSync.toLocaleTimeString() : "Loading"}</p>
          </div>
        </div>

        {visible && selectedDataset && !error && <FleetKpiBar vehicles={vehicles} dataset={selectedDataset} />}
        {visible && selectedDataset && <EulerComparison vehicles={selectedDataset.vehicles} />}
        {visible && selectedDataset && <FleetBatteryHealth vehicles={selectedDataset.vehicles} />}
        {enabled && <FleetDatasetPanel key={scope} onDataset={selectDataset} />}

        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <Card className="xl:col-span-2">
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <UsersRound className="w-4 h-4 text-accent-teal" />
                Estimated driving profile mix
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
              {!fleetLive?.drivers?.length && <p className="text-sm text-text-dim">No attributed driver profiles are available for the selected dataset vehicles.</p>}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Profile coverage</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {[
                ["Dataset-linked vehicle profiles", fleetLive?.summary?.total_drivers || 0],
                ["Dated work ledger", fleetLive?.summary?.active_drivers || 0],
                ["Seeded profiles", behaviorHistory.length],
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
                Fleet review flags
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-5">
                {[
                  ["Dated work", fleetLive?.summary?.active_drivers ?? 'Unavailable'],
                  ["Estimated risk flags", fleetLive?.summary?.battery_risk_drivers ?? 'Unavailable'],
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
                  const soc = row.latest_soc == null ? null : {value: row.latest_soc, recordedAt: row.latest_seen_at};
                  return (
                  <div key={row.driver_id} className="flex items-center justify-between gap-4 p-3 rounded-lg border border-bg-border bg-bg-primary/30">
                    <div>
                      <p className="text-sm font-semibold text-text-primary">{row.driver_code} - {row.driver_name}</p>
                      <div className="flex flex-wrap items-center gap-2 mt-1">
                        <Badge variant="info">{row.archetype?.display_name || "Unknown"}</Badge>
                        <p className="text-xs text-text-dim">Battery assumptions and source-quality context from the finance ledger.</p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="text-sm font-mono text-text-primary">{soc ? `${soc.value.toFixed(1)}% estimated SOC estimate` : 'No selected battery estimate'}</p>
                      {soc && <p className="text-[10px] text-text-dim">Ledger date {new Date(soc.recordedAt).toLocaleString()}</p>}
                      <p className="text-[10px] uppercase tracking-wider text-text-dim">Estimated indicator: {row.risk_level || "unknown"}</p>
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
                Vehicle activity map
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
                const soc = point.soc == null ? null : {value: point.soc};
                return (
                <div key={`${point.driver_id}-${point.vehicle_id}`} className="text-xs text-text-dim font-mono">
                  {point.driver_code} · last illustrated endpoint {point.location_date}: {Number(point.lat).toFixed(4)}, {Number(point.lng).toFixed(4)} - {soc ? `${soc.value.toFixed(1)}% estimated SOC estimate` : 'No selected battery estimate'}
                </div>
              ); })}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-accent-teal" />
              Weekly dataset report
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
                No weekly live report is available for the selected dataset vehicles. Historical dataset activity is available above.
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
          <><PeriodActivityMetrics start={selectedDataset?.start} end={selectedDataset?.end}/>
          <VehicleCarousel vehicles={vehicles} dataset={selectedDataset} /></>
        )}
      </div>
    </RoleGuard>
  );
}
