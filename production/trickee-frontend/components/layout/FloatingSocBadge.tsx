"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BatteryCharging, Radio } from "lucide-react";
import { api } from "@/lib/api";
import { useVisibilityPolling } from "@/hooks/useVisibilityPolling";
import { Vehicle } from "@/types";
import { useAuth } from "@/components/AuthProvider";
import { AUTH_SESSION_EVENT, isAuthSessionEvent } from '@/lib/auth-storage';
import { observedSoc } from '@/lib/observed-telemetry';

export function FloatingSocBadge() {
  const { user, status, reauthorizing } = useAuth();
  const [sessionVersion, changeSession] = useState(0);
  const scope = JSON.stringify([status, reauthorizing, user?.id, user?.role, user?.fleet_id, user?.driver_id, sessionVersion]);
  const role = user?.role;
  const operational = Boolean(status === 'authenticated' && !reauthorizing && role && ['driver', 'fleet_operator', 'trickee_admin'].includes(role));
  const [state, setState] = useState<{ scope: string; vehicles: Vehicle[] } | null>(null);
  const request = useRef<{ scope: string; controller: AbortController } | null>(null);

  const loadVehicles = useCallback(async () => {
    if (!operational || request.current?.scope === scope) return;
    request.current?.controller.abort();
    const pending = { scope, controller: new AbortController() };
    request.current = pending;
    const options = { signal: pending.controller.signal, cacheTtlMs: 0, cache: 'no-store' as const };
    try {
      const result = role === 'driver' ? await api.vehicles.mine(options) : await api.vehicles.list(options);
      if (request.current !== pending || pending.controller.signal.aborted) return;
      setState({ scope, vehicles: result.success ? result.data : [] });
    } finally {
      if (request.current === pending) request.current = null;
    }
  }, [operational, role, scope]);

  useEffect(() => {
    const changed = (event: Event) => { if (isAuthSessionEvent(event)) changeSession(value => value + 1); };
    window.addEventListener(AUTH_SESSION_EVENT, changed);
    window.addEventListener('storage', changed);
    return () => {
      window.removeEventListener(AUTH_SESSION_EVENT, changed);
      window.removeEventListener('storage', changed);
    };
  }, []);

  useEffect(() => {
    void loadVehicles();
    return () => {
      request.current?.controller.abort();
      request.current = null;
    };
  }, [loadVehicles]);

  useVisibilityPolling(loadVehicles, { intervalMs: 30_000, enabled: operational });

  const socSummary = useMemo(() => {
    const values = (state?.scope === scope ? state.vehicles : [])
      .map(vehicle => observedSoc(vehicle.latest_telemetry || vehicle.latest))
      .filter(value => value !== null);
    if (!values.length) return { average: null, lowCount: 0, activeCount: 0, oldestAt: null };
    const average = values.reduce((sum, value) => sum + value.value, 0) / values.length;
    return {
      average,
      lowCount: values.filter(value => value.value < 20).length,
      activeCount: values.length,
      oldestAt: Math.min(...values.map(value => value.recordedAt)),
    };
  }, [scope, state]);

  const average = socSummary.average;
  const label = average === null ? "Unavailable" : "Recorded";
  const colorClass = average === null ? "text-text-dim" : average < 20 ? "text-accent-red" : average < 45 ? "text-accent-amber" : "text-accent-teal";

  return (
    <aside className="fixed right-7 top-[88px] z-40 hidden w-[230px] rounded-2xl border border-accent-teal/45 bg-bg-primary/85 p-4 shadow-2xl shadow-accent-teal/10 backdrop-blur-xl 2xl:block">
      <div className="absolute inset-0 rounded-2xl bg-[radial-gradient(circle_at_20%_0%,rgba(0,180,216,0.18),transparent_42%)]" />
      <div className="relative">
        <div className="mb-3 flex items-center justify-between">
          <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-text-dim">Observed SOC</p>
          <div className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-widest text-text-dim">
            <Radio className="h-3 w-3" />
            {label}
          </div>
        </div>
        <div className="flex items-end gap-2">
          <p className={`font-mono text-4xl font-black tracking-tight ${colorClass}`}>
            {average === null ? "--" : average.toFixed(1)}
          </p>
          <p className="pb-1 font-mono text-xl font-black text-text-primary">%</p>
        </div>
        <div className="mt-3 flex items-center justify-between border-t border-bg-border/70 pt-3 text-[11px] text-text-dim">
          <span className="flex items-center gap-1.5">
            <BatteryCharging className="h-3.5 w-3.5 text-accent-teal" />
            {socSummary.activeCount} vehicles
          </span>
          <span>{socSummary.lowCount} low</span>
        </div>
        <p className="mt-2 text-[10px] uppercase tracking-[0.16em] text-text-dim">
          {socSummary.oldestAt !== null ? `Oldest recorded: ${new Date(socSummary.oldestAt).toLocaleString()}` : 'No observation available'}
        </p>
        <p className="mt-1 text-[10px] text-text-dim">Dated observations; no driving permission.</p>
      </div>
    </aside>
  );
}
