import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { useAuth } from '@/fleet-release/components/FleetAuthBridge';
import { AUTH_SESSION_EVENT, isAuthSessionEvent, readAuthSessionVersion } from '@/lib/auth-storage';
import { acceptOperationalInvalidation, resetOperationalRevisions, notifyOperationalSnapshot, withdrawOperationalGuidance } from '@/fleet-release/lib/supervisor-state';

export type LiveMapData = {
  generated_at?: string;
  vehicle_points?: any[];
  low_soc_zones?: any[];
  frequent_stop_zones?: any[];
  charger_points?: any[];
};

function mergeVehiclePoint(current: LiveMapData, point: any): LiveMapData {
  const rows = current.vehicle_points || [];
  const index = rows.findIndex(row =>
    (point.driver_id && row.driver_id === point.driver_id) ||
    (point.vehicle_id && row.vehicle_id === point.vehicle_id));
  const nextPoint = { ...(index >= 0 ? rows[index] : {}), ...point, risk_level: point.risk_level ?? null };
  return {
    ...current,
    generated_at: point.recorded_at || current.generated_at,
    vehicle_points: index >= 0
      ? rows.map((row, rowIndex) => rowIndex === index ? nextPoint : row)
      : [...rows, nextPoint],
  };
}

function wsBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_WS_URL || 'wss://trickee-backend-397358873357.asia-south1.run.app')
    .replace(/\/$/, '').replace(/\/api\/v1$/, '')
    .replace(/^https:/, 'wss:').replace(/^http:/, 'ws:');
}

export function useDriverLocationWS(driverId?: string): {
  data: LiveMapData | null;
  connected: boolean;
} {
  const { user, status, reauthorizing } = useAuth();
  const [sessionVersion, changeSession] = useState(0);
  const operational = !activeFleetWorkspace() && Boolean(status === 'authenticated' && !reauthorizing && user &&
    ['driver', 'fleet_operator', 'trickee_admin'].includes(user.role));
  const scope = JSON.stringify([wsBaseUrl(), status, reauthorizing, user?.id, user?.role, user?.fleet_id, user?.driver_id, driverId, sessionVersion, readAuthSessionVersion()]);
  const [state, setState] = useState<{ scope: string; data: LiveMapData | null; connected: boolean } | null>(null);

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
    resetOperationalRevisions();
    let active = true;
    let generation = 0;
    let socket: WebSocket | null = null;
    let retry: ReturnType<typeof setTimeout> | null = null;
    let expiry: ReturnType<typeof setTimeout> | null = null;
    let silence: ReturnType<typeof setTimeout> | null = null;
    let ticketRequest: AbortController | null = null;
    let failures = 0;
    let snapshot: LiveMapData | null = null;
    const visible = () => document.visibilityState === 'visible' && navigator.onLine !== false;
    const publish = (connected = false, data: LiveMapData | null = null) => {
      if (active) setState({ scope, connected, data });
    };
    const retire = () => {
      generation++;
      if (retry !== null) clearTimeout(retry);
      if (expiry !== null) clearTimeout(expiry);
      if (silence !== null) clearTimeout(silence);
      retry = expiry = null;
      silence = null;
      ticketRequest?.abort();
      ticketRequest = null;
      snapshot = null;
      const old = socket;
      socket = null;
      if (old) {
        old.onopen = old.onmessage = old.onclose = old.onerror = null;
        old.close();
      }
      publish();
    };
    const reconnect = () => {
      retire();
      withdrawOperationalGuidance('disconnected');
      if (!active || !operational || !visible()) return;
      const delay = Math.min(30_000, 1000 * 2 ** Math.min(failures++, 5));
      retry = setTimeout(connect, delay * (0.8 + Math.random() * 0.2));
    };
    async function connect() {
      if (!active || !operational || !visible() || socket || ticketRequest) return;
      const attempt = ++generation;
      const controller = new AbortController();
      ticketRequest = controller;
      const started = performance.now();
      const current = () => active && attempt === generation && !controller.signal.aborted && visible();
      try {
        const result = await api.auth.wsTicket(controller.signal);
        if (!current()) return;
        ticketRequest = null;
        const ticket = result.success ? result.data?.ticket : null;
        const ttl = result.success ? result.data?.expires_in_seconds : null;
        const remaining = typeof ttl === 'number' ? ttl * 1000 - (performance.now() - started) : NaN;
        if (!ticket || !Number.isFinite(remaining) || remaining <= 0) return reconnect();
        const query = driverId ? `?driver_id=${encodeURIComponent(driverId)}` : '';
        const ws = new WebSocket(`${wsBaseUrl()}/ws/live-map${query}`, ['trickee.live.v1', `trickee.ticket.${ticket}`]);
        socket = ws;
        let opened = false;
        const ownsSocket = () => current() && socket === ws;
        const expectSnapshot = () => {
          if (silence !== null) clearTimeout(silence);
          // The server documents full scoped snapshots every five seconds.
          // Three missed snapshots withdraw this view, never extend authority.
          silence = setTimeout(() => { if (ownsSocket()) reconnect(); }, 15_000);
        };
        ws.onopen = () => {
          if (!ownsSocket()) return;
          if (ws.protocol !== 'trickee.live.v1') return reconnect();
          opened = true;
          failures = 0;
          publish(true);
          expectSnapshot();
        };
        ws.onmessage = event => {
          if (!ownsSocket() || !opened) return;
          let message;
          try { message = JSON.parse(String(event.data)); }
          catch { return; }
          if (message.type === 'live_map' && Array.isArray(message.data?.vehicle_points)) {
            for (const update of Array.isArray(message.data.operational_invalidations) ? message.data.operational_invalidations : [])
              acceptOperationalInvalidation(update, driverId || user?.driver_id);
            snapshot = message.data;
            expectSnapshot();
            publish(true, snapshot);
            notifyOperationalSnapshot();
          } else if (message.type === 'operational_invalidation') {
            acceptOperationalInvalidation(message.data, driverId || user?.driver_id);
          } else if (message.type === 'vehicle_point' && snapshot && message.data && typeof message.data === 'object') {
            snapshot = mergeVehiclePoint(snapshot, message.data);
            publish(true, snapshot);
          }
        };
        ws.onclose = ws.onerror = () => {
          if (ownsSocket()) reconnect();
        };
        expiry = setTimeout(() => {
          if (ownsSocket()) reconnect();
        }, remaining);
      } catch {
        if (current()) reconnect();
      }
    }
    const visibilityChanged = () => {
      retire();
      withdrawOperationalGuidance(visible() ? 'stream_reconnecting' : 'view_unavailable');
      if (visible()) void connect();
    };
    publish();
    if (operational) void connect();
    document.addEventListener('visibilitychange', visibilityChanged);
    window.addEventListener('offline', visibilityChanged);
    window.addEventListener('online', visibilityChanged);
    return () => {
      active = false;
      retire();
      document.removeEventListener('visibilitychange', visibilityChanged);
      window.removeEventListener('offline', visibilityChanged);
      window.removeEventListener('online', visibilityChanged);
    };
  }, [scope, driverId, operational, user?.driver_id]);

  return state?.scope === scope ? { data: state.data, connected: state.connected } : { data: null, connected: false };
}
