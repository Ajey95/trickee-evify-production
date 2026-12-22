"use client";
import {PeriodActivityMetrics} from '@/fleet-release/components/intelligence/ActivityMetrics';

import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import { sohLabel } from "@/fleet-release/components/fleet/FleetBatteryHealth";
import React, { useState, useEffect, useCallback, useRef } from "react";
import { useParams } from "next/navigation";
import { SocLineChart } from "@/fleet-release/components/charts/SocLineChart";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/fleet-release/components/ui/Card";
import { api } from "@/lib/api";
import { useVisibilityPolling } from "@/fleet-release/hooks/useVisibilityPolling";
import { useSupervisorStatus } from "@/fleet-release/hooks/useSupervisorStatus";
import { SupervisorPanel } from "@/fleet-release/components/vehicle/SupervisorPanel";
import {VehicleActivity} from '@/fleet-release/components/vehicle/VehicleActivity';
import { useAuth } from "@/fleet-release/components/FleetAuthBridge";
import { observedSoc } from "@/fleet-release/lib/observed-telemetry";
import type { Vehicle } from "@/fleet-release/types";

export default function VehiclePage() {
  const { id } = useParams<{ id: string }>();
  const workspace = activeFleetWorkspace();
  const auth = useAuth();
  const scope = JSON.stringify([id, auth.status, auth.reauthorizing, auth.user?.id, auth.user?.role, auth.user?.fleet_id]);
  const current = useRef(scope); current.current = scope;
  const generation = useRef(0);
  const [record, setRecord] = useState<{ scope: string; vehicle: Vehicle | null; rows: any[]; error: string; refreshed: string } | null>(null);
  const allowed = auth.status === 'authenticated' && !auth.reauthorizing;
  const loadData = useCallback(async () => {
    if (!allowed) return;
    const request = ++generation.current;
    let vehicleResult = await api.vehicles.get(id);
    if (!vehicleResult.success) {
      const list = await api.vehicles.list();
      const match = list.success ? list.data.find(vehicle => vehicle.vehicle_code === id) : null;
      if (match) vehicleResult = { success: true, data: match };
    }
    if (current.current !== scope || request !== generation.current) return;
    const rows = vehicleResult.success ? await api.vehicles.telemetry(vehicleResult.data.id, 20) : null;
    if (current.current !== scope || request !== generation.current) return;
    setRecord({ scope, vehicle: vehicleResult.success ? vehicleResult.data : null, rows: rows?.success ? rows.data : [],
      error: vehicleResult.success ? '' : 'Vehicle observations are unavailable.', refreshed: new Date().toLocaleString() });
  }, [id, scope, allowed]);
  useEffect(() => { loadData(); return () => { generation.current++; }; }, [loadData]);
  useVisibilityPolling(loadData, { intervalMs: 30_000 });
  const visible = record?.scope === scope && allowed ? record : null;
  const { supervision: status } = useSupervisorStatus(visible?.vehicle?.id);
  const latest = visible?.rows[0];
  const observation = observedSoc(latest);
  const chartData = [...(visible?.rows || [])].reverse().flatMap(row => {
    const observed = observedSoc(row);
    return observed ? [{ time: new Date(observed.recordedAt).toLocaleString(), soc: observed.value }] : [];
  });
  const metric = (value: unknown, digits: number) => typeof value === 'number' && Number.isFinite(value) ? value.toFixed(digits) : 'Needs verification';
  return <div className="space-y-6 pb-12">
    <h1 className="page-title mb-0">{visible?.vehicle?.vehicle_code || id}</h1>
    {visible?.vehicle && <p>Battery state of health (SOH): <strong>{sohLabel(workspace?.data.vehicles.find(v => v.vehicle_id === visible.vehicle?.id))}</strong></p>}
    <SupervisorPanel status={status} />
    {activeFleetWorkspace()&&<VehicleActivity vehicleId={id}/>}
    {activeFleetWorkspace()&&visible?.vehicle&&<details><summary className="cursor-pointer">Historical battery inventory range</summary><Card><CardContent><p>Battery reserve range: {visible.vehicle.latest_dynamic_range_km?.toFixed(1)} km under the same shared energy ledger and 15% reserve.</p><p className="text-xs text-text-dim">Calculated from dated battery inventory and estimated consumption. This historical snapshot is separate from the selected journey starting condition.</p></CardContent></Card></details>}
    <details><summary className="cursor-pointer">Detailed activity evidence and CSV</summary><PeriodActivityMetrics requireVehicle start={activeFleetWorkspace()?.data.start} end={activeFleetWorkspace()?.data.end} vehicleId={visible?.vehicle?.id}/></details>
    {visible?.error && <Card><p>{visible.error}</p></Card>}
    {!activeFleetWorkspace()&&<Card>
      <CardHeader><CardTitle>{activeFleetWorkspace()?"Calculated battery inventory":"Observed battery history"}</CardTitle><CardDescription>Past measurements; separate from the current reserve and future SOC estimate.</CardDescription></CardHeader>
      <CardContent>
        <p>{observation ? `${activeFleetWorkspace()?"Estimated":"Observed"} SOC ${observation.value.toFixed(1)}% · recorded ${new Date(observation.recordedAt).toLocaleString()}` : 'SOC observation unavailable'}</p>
        {visible && <p className="text-xs text-text-dim">Records fetched {visible.refreshed}</p>}
        <SocLineChart data={chartData} />
      </CardContent>
    </Card>}
    <Card>
      <CardHeader><CardTitle>{activeFleetWorkspace()?"Recorded and assumed planning signals":"Recorded vehicle signals"}</CardTitle><CardDescription>Values belong to the dated telemetry record, with missing measurements unavailable.</CardDescription></CardHeader>
      <CardContent className="space-y-2">
        <p>Thermal momentum: {metric(latest?.temp_rise_rate, 3)} C/min</p>
        <p>Motor load stress: {metric(latest?.power_density, 3)} kW/kWh</p>
        <p>Pack resistance: {metric(latest?.r_internal_mohm, 1)} mOhm</p>
      </CardContent>
    </Card>
  </div>;
}
