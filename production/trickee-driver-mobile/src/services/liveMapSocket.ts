import {WS_LIVE_MAP_URL} from '../config';
import {api} from './api';
import {acceptOperationalInvalidation, resetOperationalRevisions} from './supervisorState';
import type {LiveMapSnapshot} from './types';

type Options = {
  token: string;
  driverId?: string | null;
  vehicleId?: string | null;
  sessionKey?: object | null;
  onSnapshot: (snapshot: LiveMapSnapshot) => void;
  onConnectionChange?: (connected: boolean) => void;
  onError?: (error: unknown) => void;
};
let current: Options | null = null;
let stopped = true,
  generation = 0,
  failures = 0;
let socket: WebSocket | null = null;
let pending: AbortController | null = null;
let retry: ReturnType<typeof setTimeout> | null = null;
let expiry: ReturnType<typeof setTimeout> | null = null;
let silence: ReturnType<typeof setTimeout> | null = null;
const mono = () =>
  typeof performance === 'object' && typeof performance.now === 'function'
    ? performance.now()
    : NaN;
const sameScope = (a: Options | null, b: Options) =>
  a &&
  a.token === b.token &&
  a.driverId === b.driverId &&
  a.vehicleId === b.vehicleId &&
  a.sessionKey === b.sessionKey;

function retire() {
  generation++;
  if (retry !== null) {
    clearTimeout(retry);
  }
  if (expiry !== null) {
    clearTimeout(expiry);
  }
  if (silence !== null) {
    clearTimeout(silence);
  }
  retry = expiry = silence = null;
  pending?.abort();
  pending = null;
  const previous = socket;
  socket = null;
  if (previous) {
    previous.onopen =
      previous.onmessage =
      previous.onerror =
      previous.onclose =
        null;
    previous.close();
  }
  current?.onConnectionChange?.(false);
}
function reconnect() {
  retire();
  if (stopped || !current) {
    return;
  }
  const delay = Math.min(30000, 1000 * 2 ** Math.min(failures++, 5));
  retry = setTimeout(() => {
    retry = null;
    void connect();
  }, delay * (0.8 + Math.random() * 0.2));
}
async function connect() {
  if (stopped || !current || socket || pending) {
    return;
  }
  const options = current,
    attempt = ++generation;
  const controller = new AbortController();
  pending = controller;
  const started = mono();
  const active = () =>
    !stopped &&
    attempt === generation &&
    !controller.signal.aborted &&
    sameScope(current, options);
  try {
    const result = await api.wsTicket(options.token, controller.signal);
    if (!active()) {
      return;
    }
    pending = null;
    const remaining = result.expires_in_seconds * 1000 - (mono() - started);
    if (!result.ticket || !Number.isFinite(remaining) || remaining <= 0) {
      return reconnect();
    }
    const query = options.driverId
      ? `?driver_id=${encodeURIComponent(options.driverId)}`
      : '';
    const ws = new WebSocket(`${WS_LIVE_MAP_URL}${query}`, [
      'trickee.live.v1',
      `trickee.ticket.${result.ticket}`,
    ]);
    socket = ws;
    let opened = false;
    const ownsSocket = () => active() && socket === ws;
    const expectSnapshot = () => {
      if (silence !== null) {
        clearTimeout(silence);
      }
      silence = setTimeout(() => {
        if (ownsSocket()) {
          reconnect();
        }
      }, 15000);
    };
    ws.onopen = () => {
      if (!ownsSocket()) {
        return;
      }
      if (ws.protocol !== 'trickee.live.v1') {
        return reconnect();
      }
      opened = true;
      failures = 0;
      current?.onConnectionChange?.(true);
      expectSnapshot();
    };
    ws.onmessage = event => {
      if (!ownsSocket() || !opened) {
        return;
      }
      let message;
      try {
        message = JSON.parse(String(event.data));
      } catch {
        current?.onError?.(new Error('Invalid live-map frame.'));
        return;
      }
      if (message.type === 'operational_invalidation') {
        acceptOperationalInvalidation(message.data, options.driverId, options.vehicleId);
      }
      if (
        message.type === 'live_map' &&
        Array.isArray(message.data?.vehicle_points)
      ) {
        for (const update of Array.isArray(message.data.operational_invalidations) ? message.data.operational_invalidations : []) {
          acceptOperationalInvalidation(update, options.driverId, options.vehicleId);
        }
        expectSnapshot();
        current?.onSnapshot(message.data as LiveMapSnapshot);
      }
    };
    ws.onerror = () => {
      if (!ownsSocket()) {
        return;
      }
      current?.onError?.(new Error('Live map connection is unavailable.'));
      reconnect();
    };
    ws.onclose = () => {
      if (ownsSocket()) {
        reconnect();
      }
    };
    expiry = setTimeout(() => {
      if (ownsSocket()) {
        reconnect();
      }
    }, remaining);
  } catch {
    if (!active()) {
      return;
    }
    current?.onError?.(new Error('Live map connection is unavailable.'));
    reconnect();
  }
}
export function startLiveMapSocket(options: Options) {
  if (
    !stopped &&
    sameScope(current, options) &&
    (socket || pending || retry !== null)
  ) {
    current = options;
    return;
  }
  retire();
  resetOperationalRevisions();
  current = options;
  stopped = false;
  failures = 0;
  void connect();
}
export function stopLiveMapSocket() {
  stopped = true;
  retire();
  current = null;
}
