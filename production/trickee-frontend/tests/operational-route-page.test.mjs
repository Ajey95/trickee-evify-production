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
Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' });
Object.defineProperty(navigator, 'onLine', { configurable: true, value: true });
const { render, cleanup, fireEvent } = await import('@testing-library/react');
const localRequire = createRequire(import.meta.url);
const root = path.resolve(new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const origin = Date.parse('2026-12-09T09:00:00Z');
const Auth = React.createContext({ status: 'authenticated', user: { id: 'operator-a', role: 'fleet_operator', fleet_id: 'fleet-a' } });
const deferred = () => { let resolve; const promise = new Promise(done => { resolve = done; }); return { promise, resolve }; };
const supervision = {
  vehicle_id: 'vehicle-a', policy_version: 'ev-supervisor-v1', mode: 'verified', source: 'v4.1', can_authorize: true,
  evaluated_at: '2026-12-09T09:00:00Z', expires_at: '2026-12-09T09:00:15Z', input_end_at: '2026-12-09T09:00:00Z',
  bms_observed_at: '2026-12-09T09:00:00Z', estimated_soc_pct: 40, range_lower_km: 22, prediction_id: 'prediction-a',
  confidence: 'engineering_reserve', reason_codes: [], safety_revision: 4, safety_reviewed_at: null,
};
const road = { route: 'A', name: 'Verified road route', distance_km: 10, personalized_eta_min: 12, is_feasible: true, feasibility_reason: null, source: 'google_directions' };
const approved = { success: true, data: {
  supervision, decision_authorized: true, ranked_routes: [road], recommended_route: road, fallback_route: null,
  best_informational_route: road, all_routes_infeasible: false, route_status: 'route_available', route_source: 'google_directions',
  nudge: { message: 'Approved within the current planning reserve.' },
} };
const instruction = 'Stop in a safe place and arrange a battery inspection before returning to service.';
test.afterEach(() => cleanup());
test.after(() => dom.window.close());

async function mount(context, score) {
  context.mock.timers.enable({ apis: ['setTimeout', 'Date'], now: origin });
  const cache = new Map();
  const drivers = [{ id: 'driver-a', full_name: 'Driver A', driver_code: 'D-A' }, { id: 'driver-b', full_name: 'Driver B', driver_code: 'D-B' }];
  const vehicles = drivers.map((driver, index) => ({ id: `vehicle-${index ? 'b' : 'a'}`, vehicle_code: index ? 'VEH-B' : 'VEH-A', latest: { driver_id: driver.id, lat: 10, lng: 76, soc: 40, recorded_at: '2026-12-09T09:00:00Z' } }));
  const card = ({ children }) => React.createElement('div', null, children);
  const modules = {
    react: React,
    '@/components/AuthProvider': { useAuth: () => React.useContext(Auth) },
    '@/lib/api': { api: {
      drivers: { list: async () => ({ success: true, data: drivers }) },
      vehicles: { list: async () => ({ success: true, data: vehicles }) },
      predictions: { status: async () => ({ success: true, data: supervision }) },
      routes: { score, reroute: async () => ({ success: false, data: null, status: 503, error: 'Unavailable' }) },
    } },
    '@/components/layout/RoleGuard': { RoleGuard: ({ children }) => children },
    '@/components/ui/Card': { Card: card, CardContent: card },
    '@/components/ui/Button': { Button: ({ children, onClick, disabled, isLoading }) => React.createElement('button', { onClick, disabled: disabled || isLoading }, children) },
    '@/components/ui/Badge': { Badge: card },
    'lucide-react': new Proxy({}, { get: () => () => null }),
    '@/components/intelligence/MapPicker': { MapPicker: ({ onDestinationChange }) => React.createElement('button', { onClick: () => onDestinationChange({ label: 'New selected destination', lat: 11, lng: 77 }) }, 'Change destination') },
    '@/components/charts/EnergyBarChart': { EnergyBarChart: () => null },
    '@/components/routes/RouteCompareCards': { RouteCompareCards: ({ routes }) => React.createElement('output', { 'aria-label': 'Ranked route data' }, JSON.stringify(routes)) },
    '@/components/driver/NudgeCard': { NudgeCard: ({ nudge }) => nudge ? React.createElement('output', null, `Departure recommendation: ${nudge.message}`) : React.createElement('p', null, 'No active recommendation') },
  };
  const load = filename => {
    if (cache.has(filename)) return cache.get(filename);
    const exports = {}; cache.set(filename, exports);
    const source = ts.transpileModule(readFileSync(filename, 'utf8'), { fileName: filename, compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true } }).outputText;
    new Function('exports', 'require', 'process', 'performance', source)(exports, specifier => {
      if (modules[specifier]) return modules[specifier];
      if (specifier.startsWith('@/') || specifier.startsWith('.')) {
        const base = specifier.startsWith('@/') ? path.join(root, specifier.slice(2)) : path.resolve(path.dirname(filename), specifier);
        const resolved = ['', '.ts', '.tsx', '.mjs'].map(suffix => base + suffix).find(existsSync);
        if (!resolved) throw new Error(`Missing operational-route import: ${specifier}`);
        return resolved.endsWith('.mjs') ? localRequire(resolved) : load(resolved);
      }
      return localRequire(specifier);
    }, { env: { NODE_ENV: 'test', NEXT_PUBLIC_BACKEND_URL: 'https://example.test/api/v1' } }, { now: () => Date.now() - origin });
    return exports;
  };
  const Page = load(path.join(root, 'app/(dashboard)/routes/page.tsx')).default;
  let view;
  const content = (reauthorizing = false) => React.createElement(Auth.Provider, { value: {
    status: 'authenticated', reauthorizing, user: { id: 'operator-a', role: 'fleet_operator', fleet_id: 'fleet-a' },
  } }, React.createElement(Page));
  await act(async () => { view = render(content()); });
  return { view, score: async () => act(async () => fireEvent.click(view.getByText('Score'))),
    change: async () => act(async () => fireEvent.click(view.getByText('Change destination'))),
    reauthorize: async () => act(async () => view.rerender(content(true))),
    tick: async milliseconds => act(async () => context.mock.timers.tick(milliseconds)) };
}

test('route and departure guidance expire without another response or frame', async context => {
  const { view, score, tick } = await mount(context, async () => approved);
  await score();
  assert.match(view.container.textContent, /Approved within the current planning reserve/);
  await tick(15_000);
  assert.equal(Boolean(view.queryByLabelText('Ranked route data')), false);
  assert.doesNotMatch(view.container.textContent, /Approved within the current planning reserve/);
});

test('a changed destination clears old route guidance and rejects its delayed reply', async context => {
  const pending = deferred();
  const { view, score, change } = await mount(context, () => pending.promise);
  await score();
  await change();
  await act(async () => pending.resolve(approved));
  assert.equal(Boolean(view.queryByLabelText('Ranked route data')), false);
  assert.doesNotMatch(view.container.textContent, /Approved within the current planning reserve/);
});

test('a known fault 503 withdraws every old route and nudge while retaining its inspection instruction', async context => {
  let requests = 0;
  const { view, score } = await mount(context, async () => ++requests === 1 ? approved : ({ success: false, status: 503, error: instruction, data: {
    mode: 'fault', vehicle_id: 'vehicle-a', can_authorize: false, decision_authorized: false, reason_codes: ['battery_fault_requires_review'], instruction,
  } }));
  await score();
  await score();
  assert.match(view.container.textContent, /Stop in a safe place/);
  assert.equal(Boolean(view.queryByLabelText('Ranked route data')), false);
  assert.doesNotMatch(view.container.textContent, /Approved within the current planning reserve/);
});

test('unknown route feasibility cannot manufacture a departure recommendation', async context => {
  const { view, score } = await mount(context, async () => ({ success: true, data: {
    ...approved.data, supervision: { ...supervision, mode: 'unavailable', source: null, can_authorize: false, range_lower_km: null },
    decision_authorized: false, ranked_routes: [], recommended_route: null, best_informational_route: null,
    all_routes_infeasible: null, route_status: 'guidance_unavailable', nudge: { message: 'Current journey guidance is unavailable.' },
  } }));
  await score();
  assert.doesNotMatch(view.container.textContent, /Departure recommendation:/);
  assert.equal(Boolean(view.queryByLabelText('Ranked route data')), false);
});

test('route controls cannot dispatch using retained scope while current account confirmation is pending', async context => {
  let requests = 0;
  const page = await mount(context, async () => { requests++; return approved; });
  await page.reauthorize();
  assert.equal(page.view.getByText('Score').disabled, true);
  await page.score();
  assert.equal(requests, 0);
});
