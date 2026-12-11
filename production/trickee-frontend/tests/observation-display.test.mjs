import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import test from 'node:test';
import React, { act } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { JSDOM } from 'jsdom';
import ts from 'typescript';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://dashboard.example.test/' });
globalThis.window = dom.window;
globalThis.document = dom.window.document;
Object.defineProperty(globalThis, 'navigator', { configurable: true, value: dom.window.navigator });
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' });
Object.defineProperty(navigator, 'onLine', { configurable: true, value: true });
const { render, cleanup } = await import('@testing-library/react');
const localRequire = createRequire(import.meta.url);
const root = path.resolve(new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const Auth = React.createContext({ status: 'authenticated', user: { id: 'account-a', role: 'driver' } });
const deferred = () => { let resolve; const promise = new Promise(done => { resolve = done; }); return { promise, resolve }; };
const vehicle = {
  id: 'vehicle-a', vehicle_code: 'VEH-A', make: 'Example', model: 'EV',
  latest_telemetry: { id: 'sample-a', vehicle_id: 'vehicle-a', driver_id: 'driver-a', soc: 0, recorded_at: '2026-12-08T09:00:00Z' },
  latest_prediction: { predicted_next_soc: 81, dynamic_range_km: 145 },
};

function load(relative, overrides = {}) {
  const cache = new Map();
  const modules = {
    react: React,
    '@/components/AuthProvider': { useAuth: () => React.useContext(Auth) },
    '@/hooks/useVisibilityPolling': { useVisibilityPolling: () => {} },
    'lucide-react': new Proxy({}, { get: () => () => null }),
    'next/link': { __esModule: true, default: ({ children }) => React.createElement('a', null, children) },
    '@/components/ui/Card': { Card: ({ children }) => React.createElement('section', null, children) },
    '@/components/ui/Badge': { Badge: ({ children }) => React.createElement('span', null, children) },
    ...overrides,
  };
  const compile = filename => {
    if (cache.has(filename)) return cache.get(filename);
    const exports = {};
    cache.set(filename, exports);
    const source = ts.transpileModule(readFileSync(filename, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.React, target: ts.ScriptTarget.ES2022, esModuleInterop: true } }).outputText;
    new Function('exports', 'require', source)(exports, specifier => {
      if (modules[specifier]) return modules[specifier];
      if (specifier.startsWith('@/') || specifier.startsWith('.')) {
        const base = specifier.startsWith('@/') ? path.join(root, specifier.slice(2)) : path.resolve(path.dirname(filename), specifier);
        const resolved = ['', '.ts', '.tsx', '.mjs'].map(suffix => base + suffix).find(existsSync);
        if (!resolved) throw new Error(`Missing local display import: ${specifier}`);
        return resolved.endsWith('.mjs') ? localRequire(resolved) : compile(resolved);
      }
      return localRequire(specifier);
    });
    return exports;
  };
  return compile(path.join(root, relative));
}
test.afterEach(() => cleanup());
test.after(() => dom.window.close());

test('SOC badge shows an explicitly dated observed zero instead of a future prediction', async () => {
  const { FloatingSocBadge } = load('components/layout/FloatingSocBadge.tsx', { '@/lib/api': { api: { vehicles: { mine: async () => ({ success: true, data: [vehicle] }) } } } });
  let view;
  await act(async () => { view = render(React.createElement(FloatingSocBadge)); });
  assert.match(view.container.textContent, /observed SOC/i);
  assert.match(view.container.textContent, /0\.0/);
  assert.doesNotMatch(view.container.textContent, /81\.0|Live SOC/);
  assert.match(view.container.textContent, /recorded|observed.*2026|2026.*observed/i);
});

test('a forecast-only fleet cannot appear live, stable or zero-percent observed', async () => {
  const { FloatingSocBadge } = load('components/layout/FloatingSocBadge.tsx', { '@/lib/api': { api: { vehicles: { mine: async () => ({ success: true, data: [{ ...vehicle, latest_telemetry: null }] }) } } } });
  let view;
  await act(async () => { view = render(React.createElement(FloatingSocBadge)); });
  assert.match(view.container.textContent, /unavailable|no observation/i);
  assert.doesNotMatch(view.container.textContent, /81\.0|Live SOC|Stable|0\.0/);
});

test('a delayed fleet observation cannot repopulate the next account badge', async () => {
  const old = deferred();
  let calls = 0;
  const { FloatingSocBadge } = load('components/layout/FloatingSocBadge.tsx', { '@/lib/api': { api: { vehicles: { mine: () => ++calls === 1 ? old.promise : Promise.resolve({ success: true, data: [] }) } } } });
  let view;
  const page = name => React.createElement(Auth.Provider, { value: { status: 'authenticated', user: { id: name, role: 'driver' } } }, React.createElement(FloatingSocBadge));
  await act(async () => { view = render(page('account-a')); });
  await act(async () => { view.rerender(page('account-b')); });
  await act(async () => old.resolve({ success: true, data: [vehicle] }));
  assert.doesNotMatch(view.container.textContent, /81\.0|0\.0|1 vehicles/);
  assert.match(view.container.textContent, /unavailable|no observation/i);
});

test('a vehicle with missing telemetry does not display zero range or an idle healthy state', () => {
  const { VehicleCard } = load('components/fleet/VehicleCard.tsx');
  const html = renderToStaticMarkup(React.createElement(VehicleCard, { vehicle: { id: 'missing', vehicle_code: 'MISSING', make: 'Example', model: 'EV' } }));
  const text = html.replace(/<[^>]*>/g, ' ');
  assert.match(text, /unavailable|unknown/i);
  assert.doesNotMatch(text, /0\.0 km|Idle|Current SOC\s+0%/);
});

test('UTC-naive observation timestamps retain the actual server UTC instant', () => {
  const { observedSoc } = load('lib/observed-telemetry.ts');
  const result = observedSoc({ soc: 0, recorded_at: '2026-12-08T09:00:00' }, Date.parse('2026-12-08T09:01:00Z'));
  assert.equal(result.recordedAt, Date.parse('2026-12-08T09:00:00Z'));
});

test('GPS baseline SOC is a projected estimate rather than a future model forecast', () => {
  const { SupervisorPanel } = load('components/vehicle/SupervisorPanel.tsx');
  const html = renderToStaticMarkup(React.createElement(SupervisorPanel, { status: {
    vehicle_id: 'vehicle-a', mode: 'estimated', source: 'gps_vehicle_baseline', can_authorize: false,
    range_lower_km: 22, estimated_soc_pct: 40, reason_codes: ['fallback_informational_only'], confidence: 'heuristic_unvalidated',
  } }));
  const rendered = html.replace(/<[^>]*>/g, ' ');
  assert.match(rendered, /GPS baseline.*informational/i);
  assert.match(rendered, /Estimated SOC/);
  assert.doesNotMatch(rendered, /future SOC|measured SOC|live SOC/i);
});

for (const page of ['vehicle/[id]', 'driver']) {
  test(`${page} with unavailable current supervision cannot retain historical range or label forecasts live`, async () => {
    const record = { ...vehicle, latest: { ...vehicle.latest_telemetry, soc: null }, latest_telemetry: { ...vehicle.latest_telemetry, soc: null }, latest_dynamic_range_km: 145 };
    const card = ({ children }) => React.createElement('section', null, children);
    const yes = data => Promise.resolve({ success: true, data });
    const Page = load(`app/(dashboard)/${page}/page.tsx`, {
      'next/navigation': { useParams: () => ({ id: 'vehicle-a' }) },
      '@/components/ui/Card': { Card: card, CardHeader: card, CardTitle: card, CardDescription: card, CardContent: card },
      '@/components/layout/RoleGuard': { RoleGuard: ({ children }) => children },
      '@/components/driver/DriverMobileReadiness': { DriverMobileReadiness: () => null },
      '@/components/driver/DriverProfileCard': { DriverProfileCard: () => null },
      '@/components/driver/NudgeCard': { NudgeCard: () => null },
      '@/components/driver/TripHistoryTable': { TripHistoryTable: () => null },
      '@/components/intelligence/ArchetypePanel': { ArchetypePanel: () => null },
      '@/components/charts/SocLineChart': { SocLineChart: () => null },
      '@/lib/api': { api: {
        drivers: { me: () => yes({ id: 'driver-a', full_name: 'A' }), trips: () => yes([]) },
        vehicles: { get: () => yes(record), list: () => yes([record]), mine: () => yes([record]), telemetry: () => yes([record.latest]) },
        predictions: { infer: () => yes({ actual_soc: null, predicted_next_soc: 81, dynamic_range_km: 145 }), status: () => yes({ vehicle_id: 'vehicle-a', mode: 'unavailable', source: null, can_authorize: false, reason_codes: ['no_verified_prediction'] }) },
        intelligence: { driverBehavior: () => yes({}), driverLiveProfile: () => yes({ profile_status: 'live', next_best_action: 'Old drive instruction' }), driverLiveDecision: () => yes({ personalized_range: { estimated_range_km: 145 } }), liveMap: () => yes({}) },
      } },
    }).default;
    let view;
    await act(async () => { view = render(React.createElement(Page)); });
    assert.match(view.container.textContent, /guidance unavailable/i);
    assert.doesNotMatch(view.container.textContent, /145\.0|Dynamic Range \(Now\)|Live Monitoring|Old drive instruction|low \(0\)/);
  });
}
