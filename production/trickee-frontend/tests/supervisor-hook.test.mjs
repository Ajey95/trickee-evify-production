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
const origin = Date.parse('2026-12-09T09:00:00Z');
const verified = {
  vehicle_id: 'vehicle-a', policy_version: 'ev-supervisor-v1', mode: 'verified', source: 'v4.1', can_authorize: true,
  evaluated_at: '2026-12-09T09:00:00Z', expires_at: '2026-12-09T09:00:15Z', input_end_at: '2026-12-09T09:00:00Z',
  bms_observed_at: '2026-12-09T09:00:00Z', estimated_soc_pct: 40, range_lower_km: 22, prediction_id: 'prediction-a',
  confidence: 'engineering_reserve', reason_codes: [], safety_revision: 4, safety_reviewed_at: null,
};
const fault = {
  mode: 'fault', vehicle_id: 'vehicle-a', can_authorize: false, decision_authorized: false,
  reason_codes: ['battery_fault_requires_review'], instruction: 'Stop in a safe place and arrange a battery inspection before returning to service.',
};
const account = name => ({ status: 'authenticated', reauthorizing: false, user: { id: name, role: 'driver', driver_id: `${name}-driver`, fleet_id: 'fleet-a' } });
const Auth = React.createContext(account('account-a'));
const deferred = () => { let resolve; const promise = new Promise(done => { resolve = done; }); return { promise, resolve }; };
let visible;
test.beforeEach(() => {
  visible = true;
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => visible ? 'visible' : 'hidden' });
  Object.defineProperty(navigator, 'onLine', { configurable: true, value: true });
});
test.afterEach(() => cleanup());
test.after(() => dom.window.close());

async function mounted(context, read, count = 1) {
  context.mock.timers.enable({ apis: ['setTimeout', 'Date'], now: origin });
  const cache = new Map(), outputs = [], calls = [];
  const modules = {
    react: React,
    '@/components/AuthProvider': { useAuth: () => React.useContext(Auth) },
    '@/lib/api': { api: { predictions: { status: (vehicle, signal) => { calls.push({ vehicle, signal }); return read(vehicle, signal); } } } },
  };
  const load = filename => {
    if (cache.has(filename)) return cache.get(filename);
    const exports = {};
    cache.set(filename, exports);
    if (!existsSync(filename)) return exports;
    const source = ts.transpileModule(readFileSync(filename, 'utf8'), { fileName: filename, compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true } }).outputText;
    new Function('exports', 'require', 'process', 'performance', source)(exports, specifier => {
      if (modules[specifier]) return modules[specifier];
      if (specifier.startsWith('@/') || specifier.startsWith('.')) {
        const base = specifier.startsWith('@/') ? path.join(root, specifier.slice(2)) : path.resolve(path.dirname(filename), specifier);
        const resolved = ['', '.ts', '.tsx', '.mjs'].map(suffix => base + suffix).find(existsSync);
        if (!resolved) throw new Error(`Missing selected-status import: ${specifier}`);
        return resolved.endsWith('.mjs') ? localRequire(resolved) : load(resolved);
      }
      return localRequire(specifier);
    }, { env: { NODE_ENV: 'test', NEXT_PUBLIC_BACKEND_URL: 'https://example.test/api/v1' } }, { now: () => Date.now() - origin });
    return exports;
  };
  const { useSupervisorStatus } = load(path.join(root, 'hooks/useSupervisorStatus.ts'));
  assert.equal(typeof useSupervisorStatus, 'function');
  function Probe({ index }) { outputs[index] = useSupervisorStatus('vehicle-a'); return null; }
  const content = identity => React.createElement(Auth.Provider, { value: identity },
    Array.from({ length: count }, (_, index) => React.createElement(Probe, { index, key: index })));
  let view;
  await act(async () => { view = render(content(account('account-a'))); });
  return {
    calls, outputs,
    tick: async milliseconds => act(async () => context.mock.timers.tick(milliseconds)),
    update: async identity => act(async () => view.rerender(content(identity))),
    withdraw: (...args) => load(path.join(root, 'lib/supervisor-state.ts')).withdrawOperationalGuidance(...args),
    listen: listener => load(path.join(root, 'lib/supervisor-state.ts')).subscribeOperationalWithdrawals(listener),
  };
}

test('two current-view consumers coalesce status reads to at most one flight per five seconds', async context => {
  let reads = 0;
  const view = await mounted(context, async () => ({ success: true, data: ++reads === 1 ? verified : {
    ...verified, evaluated_at: '2026-12-09T09:00:05Z', expires_at: '2026-12-09T09:00:20Z',
    input_end_at: '2026-12-09T09:00:05Z', bms_observed_at: '2026-12-09T09:00:05Z', prediction_id: 'prediction-b',
  } }), 2);
  assert.equal(view.calls.length, 1);
  assert.equal(view.outputs[0].supervision.range_lower_km, 22);
  assert.equal(view.outputs[1].supervision.range_lower_km, 22);
  await act(async () => { view.outputs[0].refresh(); view.outputs[1].refresh(); });
  assert.equal(view.calls.length, 1);
  await view.tick(5000);
  assert.equal(view.calls.length, 2);
});

test('known fault invalidation rejects a delayed previous positive status', async context => {
  const pending = deferred();
  const view = await mounted(context, () => pending.promise);
  await act(async () => view.withdraw('known_fault', fault));
  await act(async () => pending.resolve({ success: true, data: verified }));
  assert.equal(view.outputs[0].supervision.mode, 'fault');
  assert.equal(view.outputs[0].supervision.range_lower_km, null);
});

test('an old-account status cannot overwrite the next account current vehicle', async context => {
  const pending = deferred();
  let reads = 0;
  const view = await mounted(context, () => ++reads === 1 ? pending.promise : Promise.resolve({ success: true, data: { ...verified, range_lower_km: 11 } }));
  await view.update(account('account-b'));
  await act(async () => pending.resolve({ success: true, data: verified }));
  assert.equal(view.outputs[0].supervision.range_lower_km, 11);
});

test('hidden current view withdraws reserve and pauses the active five-second cadence', async context => {
  const view = await mounted(context, async () => ({ success: true, data: verified }));
  await act(async () => { visible = false; document.dispatchEvent(new dom.window.Event('visibilitychange')); });
  assert.equal(view.outputs[0].supervision.can_authorize, false);
  assert.equal(view.outputs[0].supervision.range_lower_km, null);
  await view.tick(30_000);
  assert.equal(view.calls.length, 1);
});

test('a failed current status request withdraws previous reserve without a new stream frame', async context => {
  let reads = 0;
  const view = await mounted(context, async () => ++reads === 1 ? ({ success: true, data: verified }) : ({ success: false, status: 503, data: null, error: 'Current operational data is unavailable. Try again.' }));
  await view.tick(5000);
  assert.equal(view.outputs[0].supervision.mode, 'unavailable');
  assert.equal(view.outputs[0].supervision.range_lower_km, null);
});

test('a GPS-to-model source change retires older informational guidance and caches', async context => {
  let reads = 0;
  const view = await mounted(context, async () => ({ success: true, data: ++reads === 1 ? {
    ...verified, mode: 'estimated', source: 'gps_vehicle_baseline', can_authorize: false, confidence: 'heuristic_unvalidated', prediction_id: null,
  } : { ...verified, evaluated_at: '2026-12-09T09:00:05Z', expires_at: '2026-12-09T09:00:20Z',
    input_end_at: '2026-12-09T09:00:05Z', bms_observed_at: '2026-12-09T09:00:05Z', prediction_id: 'prediction-b' } }));
  const reasons = [];
  const unsubscribe = view.listen(reason => reasons.push(reason));
  try {
    await view.tick(5000);
    assert.equal(view.outputs[0].supervision.mode, 'verified');
    assert.ok(reasons.includes('authority_changed'));
  } finally { unsubscribe(); }
});
