'use client';

import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { useAuth } from '@/fleet-release/components/FleetAuthBridge';
import { api } from '@/lib/api';
import { AUTH_SESSION_EVENT, isAuthSessionEvent, readAuthSessionVersion } from '@/lib/auth-storage';
import { resolveBrowserBackendUrl } from '@/fleet-release/lib/backend-url.mjs';
import {
  operationalRevision, createSupervisorState, normalizeKnownSupervisorFault, subscribeOperationalWithdrawals,
  withdrawOperationalGuidance, type SupervisorStatus,
} from '@/fleet-release/lib/supervisor-state';

const REFRESH_MS = 5000;
const unavailable: SupervisorStatus = {
  vehicle_id: null, mode: 'unavailable', source: null, can_authorize: false,
  range_lower_km: null, estimated_soc_pct: null, reason_codes: ['awaiting_current_supervision'],
};
const mono = () => typeof performance === 'object' && typeof performance.now === 'function' ? performance.now() : NaN;
type StatusStore = {
  snapshot: () => SupervisorStatus;
  refresh: () => void;
  subscribe: (listener: () => void) => () => void;
  unused: () => boolean;
  stop: () => void;
};

function statusStore(scope: string, vehicle: string): StatusStore {
  const listeners = new Set<() => void>();
  let snapshot = unavailable;
  let active = false, streamPaused = false;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let flight: Promise<void> | null = null;
  let controller: AbortController | null = null;
  let lastStarted = -Infinity;
  let unsubscribe = () => {};
  const machine = createSupervisorState({ onChange: value => {
    const previous = snapshot;
    snapshot = value;
    for (const listener of listeners) listener();
    const wasAvailable = previous.mode === 'verified' || previous.mode === 'estimated';
    const changedAuthority = wasAvailable && (previous.mode !== value.mode || previous.source !== value.source ||
      previous.input_end_at !== value.input_end_at || previous.prediction_id !== value.prediction_id ||
      previous.safety_revision !== value.safety_revision || previous.safety_reviewed_at !== value.safety_reviewed_at);
    if (changedAuthority || value.mode === 'fault') {
      const fault = value.mode === 'fault' ? normalizeKnownSupervisorFault({ ...value, decision_authorized: false }) : null;
      withdrawOperationalGuidance('authority_changed', fault || undefined, vehicle);
    }
  } });
  machine.activate(scope, vehicle, operationalRevision(vehicle));
  const canRead = () => active && !streamPaused && document.visibilityState === 'visible' && navigator.onLine !== false;
  const clearTimer = () => { if (timer !== null) clearTimeout(timer); timer = null; };
  const schedule = () => {
    clearTimer();
    if (canRead()) timer = setTimeout(() => { timer = null; void refresh(); }, Math.max(0, REFRESH_MS - (mono() - lastStarted)));
  };
  async function refresh() {
    if (flight) return flight;
    if (!canRead()) return;
    if (!Number.isFinite(mono())) { machine.withdraw('client_clock_uncertain'); return; }
    if (mono() - lastStarted < REFRESH_MS) { schedule(); return; }
    clearTimer();
    lastStarted = mono();
    const request = machine.begin();
    const pending = new AbortController();
    controller = pending;
    const work = (async () => {
      try {
        await Promise.resolve();
        if (!active || pending.signal.aborted) return;
        const result = await api.predictions.status(vehicle, pending.signal);
        if (!active || pending.signal.aborted) return;
        if (result.success) machine.receive(request, result.data);
        else machine.withdraw('status_unavailable', normalizeKnownSupervisorFault(result.data) || undefined);
      } catch {
        if (active && !pending.signal.aborted) machine.withdraw('status_unavailable');
      } finally {
        if (controller === pending) controller = null;
        flight = null;
        schedule();
      }
    })();
    flight = work;
    return work;
  }
  const changedVisibility = () => {
    if (document.visibilityState !== 'visible' || navigator.onLine === false) {
      clearTimer(); controller?.abort(); machine.withdraw('view_unavailable');
    } else void refresh();
  };
  const start = () => {
    if (active) return;
    active = true;
    machine.activate(scope, vehicle, operationalRevision(vehicle));
    unsubscribe = subscribeOperationalWithdrawals((reason, fault, subject, revision) => {
      if (reason === 'authority_changed' || (subject && subject !== vehicle) || (fault?.vehicle_id && fault.vehicle_id !== vehicle)) return;
      if (reason === 'current_snapshot') { streamPaused = false; void refresh(); return; }
      controller?.abort();
      if (revision !== undefined) machine.invalidate(revision, fault);
      else machine.withdraw(reason, fault);
      if (reason === 'disconnected' || reason === 'stream_reconnecting') streamPaused = true;
      clearTimer();
      schedule();
    });
    document.addEventListener('visibilitychange', changedVisibility);
    window.addEventListener('offline', changedVisibility);
    window.addEventListener('online', changedVisibility);
    void refresh();
  };
  const stop = () => {
    active = false; clearTimer(); controller?.abort(); controller = null;
    unsubscribe(); machine.dispose();
    document.removeEventListener('visibilitychange', changedVisibility);
    window.removeEventListener('offline', changedVisibility);
    window.removeEventListener('online', changedVisibility);
  };
  const store: StatusStore = {
    snapshot: () => snapshot,
    refresh: () => { void refresh(); },
    subscribe(listener: () => void) {
      listeners.add(listener);
      start();
      return () => {
        listeners.delete(listener);
        queueMicrotask(() => {
          if (!listeners.size) { stop(); if (stores.get(scope) === store) stores.delete(scope); }
        });
      };
    },
    unused: () => listeners.size === 0,
    stop,
  };
  return store;
}
const stores = new Map<string, StatusStore>();
function selectedStore(scope: string, vehicle: string) {
  let store = stores.get(scope);
  if (!store) {
    // This is a current/selected-view cache, never a fleet-row poller.
    if (stores.size >= 16) for (const [key, existing] of stores) if (existing.unused()) { existing.stop(); stores.delete(key); }
    if (stores.size >= 16) return null;
    store = statusStore(scope, vehicle);
    stores.set(scope, store);
  }
  return store;
}

export function useSupervisorStatus(vehicle?: string | null, enabled = true) {
  const { user, status, reauthorizing } = useAuth();
  const [epoch, bump] = useState(0);
  const allowed = Boolean(enabled && vehicle && status === 'authenticated' && !reauthorizing && user &&
    ['driver', 'fleet_operator', 'trickee_admin'].includes(user.role));
  const base = resolveBrowserBackendUrl(process.env.NODE_ENV, process.env.NEXT_PUBLIC_BACKEND_URL);
  const scope = JSON.stringify([base, user?.id, user?.role, user?.fleet_id, user?.driver_id, vehicle, readAuthSessionVersion(), epoch]);
  const store = useMemo(() => allowed && vehicle ? selectedStore(scope, vehicle) : null, [scope, vehicle, allowed]);
  useEffect(() => {
    const changed = (event: Event) => { if (isAuthSessionEvent(event)) bump(value => value + 1); };
    window.addEventListener(AUTH_SESSION_EVENT, changed);
    window.addEventListener('storage', changed);
    return () => { window.removeEventListener(AUTH_SESSION_EVENT, changed); window.removeEventListener('storage', changed); };
  }, []);
  const subscribe = useCallback((listener: () => void) => store ? store.subscribe(listener) : () => {}, [store]);
  const getSnapshot = useCallback(() => store?.snapshot() || unavailable, [store]);
  const supervision = useSyncExternalStore(subscribe, getSnapshot, () => unavailable);
  const refresh = useCallback(() => store?.refresh(), [store]);
  return { supervision, refresh };
}
