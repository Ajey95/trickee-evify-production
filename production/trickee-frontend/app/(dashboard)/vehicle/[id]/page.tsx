"use client";

import React, { useState, useEffect, useCallback, useRef } from "react";
import { useParams } from "next/navigation";
import { SocLineChart } from "@/components/charts/SocLineChart";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/Card";
import { api } from "@/lib/api";
import { useVisibilityPolling } from "@/hooks/useVisibilityPolling";
import { useSupervisorStatus } from "@/hooks/useSupervisorStatus";
import { SupervisorPanel } from "@/components/vehicle/SupervisorPanel";
import { useAuth } from "@/components/AuthProvider";
import { observedSoc } from "@/lib/observed-telemetry";
import type { Vehicle } from "@/types";

export default function VehiclePage() {
  const { id } = useParams<{ id: string }>();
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
  const metric = (value: unknown, digits: number) => typeof value === 'number' && Number.isFinite(value) ? value.toFixed(digits) : 'Unavailable';
  return <div className="space-y-6 pb-12">
    <h1 className="page-title mb-0">{visible?.vehicle?.vehicle_code || id}</h1>
    <SupervisorPanel status={status} />
    {visible?.error && <Card><p>{visible.error}</p></Card>}
    <Card>
      <CardHeader><CardTitle>Observed battery history</CardTitle><CardDescription>Past measurements; separate from the current reserve and future SOC estimate.</CardDescription></CardHeader>
      <CardContent>
        <p>{observation ? `Observed SOC ${observation.value.toFixed(1)}% · recorded ${new Date(observation.recordedAt).toLocaleString()}` : 'SOC observation unavailable'}</p>
        {visible && <p className="text-xs text-text-dim">Records fetched {visible.refreshed}</p>}
        <SocLineChart data={chartData} />
      </CardContent>
    </Card>
    <Card>
      <CardHeader><CardTitle>Recorded vehicle signals</CardTitle><CardDescription>Values belong to the dated telemetry record, with missing measurements unavailable.</CardDescription></CardHeader>
      <CardContent className="space-y-2">
        <p>Thermal momentum: {metric(latest?.temp_rise_rate, 3)} C/min</p>
        <p>Motor load stress: {metric(latest?.power_density, 3)} kW/kWh</p>
        <p>Pack resistance: {metric(latest?.r_internal_mohm, 1)} mOhm</p>
      </CardContent>
    </Card>
  </div>;
}
