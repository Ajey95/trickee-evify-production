import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import test from 'node:test';
import React, { act } from 'react';
import { JSDOM } from 'jsdom';
import ts from 'typescript';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://dashboard.example.test/' });
globalThis.window = dom.window;
globalThis.document = dom.window.document;
Object.defineProperty(globalThis, 'navigator', { configurable: true, value: dom.window.navigator });
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const { render, cleanup } = await import('@testing-library/react');
const localRequire = createRequire(import.meta.url);
const root = path.resolve(new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const account = name => ({ status: 'authenticated', user: { id: name, role: 'driver', driver_id: `${name}-driver`, fleet_id: 'fleet-a' } });
const Auth = React.createContext(account('account-a'));
const deferred = () => { let resolve; const promise = new Promise(done => { resolve = done; }); return { promise, resolve }; };
const fullSnapshot = {
  generated_at: '2026-12-09T09:00:00Z',
  vehicle_points: [{ driver_id: 'driver-a', vehicle_id: 'vehicle-a', lat: 10, lng: 76, soc: 0, source: 'android_app', recorded_at: '2026-12-09T09:00:00Z' }],
  low_soc_zones: [], frequent_stop_zones: [], charger_points: [],
};
let sockets, visible, online, ticketCalls, getTicket;
class TestSocket {
  constructor(url, protocols) { this.url = url; this.protocols = protocols; this.protocol = 'trickee.live.v1'; this.closed = false; sockets.push(this); }
  close() { this.closed = true; }
  open() { this.onopen?.({}); }
  frame(type, data) { this.onmessage?.({ data: JSON.stringify({ type, data }) }); }
}

function hook() {
  const cache = new Map();
  const mocked = {
    react: React,
    '@/components/AuthProvider': { useAuth: () => React.useContext(Auth) },
    '@/lib/api': { api: { auth: { wsTicket: () => { ticketCalls++; return getTicket(); } } } },
  };
  const load = filename => {
    if (cache.has(filename)) return cache.get(filename);
    const exports = {};
    cache.set(filename, exports);
    const compiled = ts.transpileModule(readFileSync(filename, 'utf8'), {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
    }).outputText;
    new Function('exports', 'require', 'process', compiled)(exports, specifier => {
      if (mocked[specifier]) return mocked[specifier];
      if (specifier.startsWith('@/') || specifier.startsWith('.')) {
        const base = specifier.startsWith('@/') ? path.join(root, specifier.slice(2)) : path.resolve(path.dirname(filename), specifier);
        const resolved = ['', '.ts', '.tsx', '.mjs'].map(suffix => base + suffix).find(existsSync);
        if (!resolved) throw new Error(`Missing local test import: ${specifier}`);
        return resolved.endsWith('.mjs') ? localRequire(resolved) : load(resolved);
      }
      return localRequire(specifier);
    }, { env: { NEXT_PUBLIC_WS_URL: 'wss://example.test' } });
    return exports;
  };
  return {useLive: load(path.join(root, 'hooks/useDriverLocationWS.ts')).useDriverLocationWS, safety: load(path.join(root, 'lib/supervisor-state.ts'))};
}

test.beforeEach(() => {
  sockets = []; visible = true; online = true; ticketCalls = 0;
  getTicket = async () => ({ success: true, data: { ticket: 'purpose-ticket-a', expires_in_seconds: 30 } });
  globalThis.WebSocket = TestSocket;
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => visible ? 'visible' : 'hidden' });
  Object.defineProperty(navigator, 'onLine', { configurable: true, get: () => online });
});
test.afterEach(() => cleanup());
test.after(() => dom.window.close());

async function mount(identity = account('account-a'), driver = 'driver-a') {
  let output;
  const {useLive, safety} = hook();
  function Probe({ driverId }) { output = useLive(driverId); return React.createElement('output', null, output.connected ? 'connected' : 'disconnected'); }
  let view;
  await act(async () => { view = render(React.createElement(Auth.Provider, { value: identity }, React.createElement(Probe, { driverId: driver }))); });
  return {
    current: () => output,
    safety,
    update: async (next, driverId = driver) => act(async () => view.rerender(React.createElement(Auth.Provider, { value: next }, React.createElement(Probe, { driverId })))),
  };
}

test('mounted browser hook offers the purpose ticket in protocols and keeps the URL credential free', async () => {
  const view = await mount();
  assert.equal(sockets.length, 1);
  const socket = sockets[0];
  assert.equal(socket.url, 'wss://example.test/ws/live-map?driver_id=driver-a');
  assert.deepEqual(socket.protocols, ['trickee.live.v1', 'trickee.ticket.purpose-ticket-a']);
  assert.doesNotMatch(socket.url, /ticket/);
  await act(async () => { socket.open(); socket.frame('live_map', fullSnapshot); });
  assert.equal(view.current().connected, true);
  assert.equal(view.current().data.vehicle_points[0].soc, 0);
});

test('account generation change clears the rendered snapshot and rejects a queued old frame', async () => {
  const view = await mount();
  const previous = sockets[0];
  await act(async () => { previous.open(); previous.frame('live_map', fullSnapshot); });
  const queued = previous.onmessage;
  await view.update(account('account-b'));
  assert.equal(view.current().data, null);
  assert.equal(view.current().connected, false);
  assert.equal(previous.closed, true);
  await act(async () => queued({ data: JSON.stringify({ type: 'live_map', data: fullSnapshot }) }));
  assert.equal(view.current().data, null);
});

test('disconnect withdraws a snapshot without needing a new frame', async () => {
  const view = await mount();
  await act(async () => { sockets[0].open(); sockets[0].frame('live_map', fullSnapshot); });
  await act(async () => sockets[0].onclose({}));
  assert.equal(view.current().connected, false);
  assert.equal(view.current().data, null);
});

test('hidden and offline views close the operational stream and clear data', async () => {
  for (const event of ['visibilitychange', 'offline']) {
    const view = await mount();
    await act(async () => { sockets.at(-1).open(); sockets.at(-1).frame('live_map', fullSnapshot); });
    const previous = sockets.at(-1);
    await act(async () => {
      if (event === 'visibilitychange') { visible = false; document.dispatchEvent(new dom.window.Event(event)); }
      else { online = false; window.dispatchEvent(new dom.window.Event(event)); }
    });
    assert.equal(previous.closed, true);
    assert.equal(view.current().connected, false);
    assert.equal(view.current().data, null);
    cleanup(); visible = true; online = true;
  }
});

test('a pending old-account purpose ticket cannot start the next account connection', async () => {
  const pending = deferred();
  getTicket = () => pending.promise;
  const view = await mount();
  getTicket = async () => ({ success: true, data: { ticket: 'current-ticket', expires_in_seconds: 30 } });
  await view.update(account('account-b'));
  await act(async () => pending.resolve({ success: true, data: { ticket: 'retired-ticket', expires_in_seconds: 30 } }));
  assert.equal(sockets.some(socket => socket.protocols?.includes('trickee.ticket.retired-ticket')), false);
});

test('an operationally unauthorized finance account obtains no live-map ticket', async () => {
  await mount({ status: 'authenticated', user: { id: 'partner', role: 'finance_partner' } });
  assert.equal(ticketCalls, 0);
  assert.equal(sockets.length, 0);
});

test('a point delta cannot establish a new account snapshot before its full authorized snapshot', async () => {
  const view = await mount();
  await act(async () => { sockets[0].open(); sockets[0].frame('vehicle_point', fullSnapshot.vehicle_points[0]); });
  assert.equal(view.current().data, null);
  await act(async () => sockets[0].frame('live_map', fullSnapshot));
  assert.equal(view.current().data.vehicle_points.length, 1);
});

test('an unselected or unexpected subprotocol cannot mark a socket connected', async () => {
  const view = await mount();
  sockets[0].protocol = '';
  await act(async () => sockets[0].open());
  assert.equal(view.current().connected, false);
  assert.equal(sockets[0].closed, true);
});

test('a silent stream withdraws after three missed five-second full snapshots', async context => {
  context.mock.timers.enable({ apis: ['setTimeout'] });
  const view = await mount();
  const socket = sockets[0];
  await act(async () => { socket.open(); socket.frame('live_map', fullSnapshot); });
  await act(async () => context.mock.timers.tick(15_000));
  assert.equal(socket.closed, true);
  assert.equal(view.current().connected, false);
  assert.equal(view.current().data, null);
});


test('current fault publishes immediately without a telemetry append and reconnect snapshots retain the fence', async () => {
  const view = await mount();
  const seen = [];
  const unsubscribe = view.safety.subscribeOperationalWithdrawals((reason, fault, vehicle, revision) => {
    if (revision !== undefined) seen.push({reason, fault, vehicle, revision});
  });
  const event = {version: 1, vehicle_id: 'vehicle-a', driver_id: 'driver-a', safety_revision: 4,
    reason: 'battery_fault_requires_review', invalidate: true};
  await act(async () => {
    sockets[0].open();
    sockets[0].frame('operational_invalidation', event);
  });
  assert.equal(seen.length, 1);
  assert.equal(seen[0].fault.mode, 'fault');
  assert.equal(view.safety.operationalRevision('vehicle-a'), 4);
  await act(async () => {
    sockets[0].frame('live_map', {...fullSnapshot, operational_invalidations: [event]});
    sockets[0].frame('operational_invalidation', {...event, safety_revision: 5, driver_id: 'foreign-driver'});
  });
  assert.equal(seen.length, 1);
  await act(async () => sockets[0].frame('live_map', {...fullSnapshot,
    operational_invalidations: [{...event, safety_revision: 5, reason: 'current_status_required'}]}));
  assert.equal(seen.length, 2);
  assert.equal(seen[1].fault, undefined);
  unsubscribe();
});
