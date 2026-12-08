import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import test from 'node:test';
import React, { act } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { JSDOM } from 'jsdom';
import ts from 'typescript';
const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://dashboard.example.test/', pretendToBeVisual: true });
globalThis.window = dom.window; globalThis.document = dom.window.document;
Object.defineProperty(globalThis, 'navigator', { configurable: true, value: dom.window.navigator });
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' });
const { render, cleanup } = await import('@testing-library/react');
const requireLocal = createRequire(import.meta.url);
const root = path.resolve(new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const Auth = React.createContext({ status: 'authenticated', user: { id: 'account-a', role: 'fleet_operator' } });
const point = { driver_id: 'driver-a', driver_code: 'OLD-SCOPED-VEHICLE', vehicle_id: 'vehicle-a', lat: 10, lng: 76,
  soc: null, risk_level: null, recorded_at: '2026-12-08T09:00:00Z' };
const Stream = React.createContext({ connected: true, data: { vehicle_points: [point] } });
const deferred = () => { let resolve; const promise = new Promise(done => { resolve = done; }); return { promise, resolve }; };
const yes = data => Promise.resolve({ success: true, data });
test.afterEach(() => cleanup()); test.after(() => dom.window.close());
function load(relative, overrides = {}) {
  const card = ({ children }) => React.createElement('section', null, children);
  const modules = { react: React, '@/components/AuthProvider': { useAuth: () => React.useContext(Auth) },
    '@/hooks/useDriverLocationWS': { useDriverLocationWS: () => React.useContext(Stream) },
    '@/hooks/useVisibilityPolling': { useVisibilityPolling() {} },
    '@/components/layout/RoleGuard': { RoleGuard: ({ children }) => children },
    '@/components/ui/Card': { Card: card, CardContent: card, CardHeader: card, CardTitle: card },
    '@/components/ui/Badge': { Badge: card }, '@/components/ui/Spinner': { Spinner: () => null },
    '@/components/ui/Button': { Button: ({ children, onClick }) => React.createElement('button', { onClick }, children) },
    '@/components/fleet/FleetKpiBar': { FleetKpiBar: () => null }, '@/components/fleet/VehicleCarousel': { VehicleCarousel: () => null },
    'react-markdown': { __esModule: true, default: card }, 'lucide-react': new Proxy({}, { get: () => () => null }), ...overrides };
  const cache = new Map();
  function compile(filename) {
    if (cache.has(filename)) return cache.get(filename);
    const exports = {}; cache.set(filename, exports);
    const source = ts.transpileModule(readFileSync(filename, 'utf8'), { fileName: filename,
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true } }).outputText;
    new Function('exports', 'require', source)(exports, specifier => {
      if (modules[specifier]) return modules[specifier];
      if (specifier.startsWith('@/') || specifier.startsWith('.')) {
        const base = specifier.startsWith('@/') ? path.join(root, specifier.slice(2)) : path.resolve(path.dirname(filename), specifier);
        const resolved = ['', '.ts', '.tsx', '.mjs'].map(suffix => base + suffix).find(existsSync);
        if (!resolved) throw Error(`Missing map boundary dependency: ${specifier}`);
        return resolved.endsWith('.mjs') ? requireLocal(resolved) : compile(resolved);
      }
      return requireLocal(specifier);
    });
    return exports;
  }
  return compile(path.join(root, relative));
}
async function mountMap(pending) {
  let reads = 0;
  const Page = load('app/(dashboard)/map/page.tsx', {
    '@/components/map/LiveMapPanel': { LiveMapPanel: () => null },
    '@/lib/api': { api: { intelligence: { liveMap: () => ++reads === 1 ? pending.promise : yes({ vehicle_points: [] }), fleetLive: () => yes({ drivers: [] }) } } },
  }).default;
  const content = (account = 'account-a', stream = { connected: true, data: { vehicle_points: [point] } }) =>
    React.createElement(Auth.Provider, { value: { status: 'authenticated', user: { id: account, role: 'fleet_operator' } } },
      React.createElement(Stream.Provider, { value: stream }, React.createElement(Page)));
  let view; await act(async () => { view = render(content()); });
  return { view, update: async (account, stream) => act(async () => view.rerender(content(account, stream))) };
}
test('actual map page withdraws its rendered snapshot when the upstream mounted transport clears', async () => {
  const page = await mountMap(deferred());
  assert.match(page.view.container.textContent, /OLD-SCOPED-VEHICLE/);
  await page.update('account-a', { connected: false, data: null });
  assert.doesNotMatch(page.view.container.textContent, /OLD-SCOPED-VEHICLE/);
});
test('an old REST map response cannot repopulate the next account after stream clearance', async () => {
  const old = deferred(); const page = await mountMap(old);
  await page.update('account-b', { connected: false, data: null });
  await act(async () => old.resolve({ success: true, data: { vehicle_points: [point] } }));
  assert.doesNotMatch(page.view.container.textContent, /OLD-SCOPED-VEHICLE/);
});
test('actual map markers render missing SOC and risk as unknown, preserving real zero separately', () => {
  const { LiveMapPanel } = load('components/map/LiveMapPanel.tsx');
  const html = renderToStaticMarkup(React.createElement(LiveMapPanel, { data: { vehicle_points: [point] } }));
  assert.doesNotMatch(html, /risk-low/);
  assert.doesNotMatch(html.replace(/<[^>]*>/g, ''), /\b0(?:\.0)?%/);
  assert.match(html.replace(/<[^>]*>/g, ''), /unknown|unavailable/i);
  const zero = renderToStaticMarkup(React.createElement(LiveMapPanel, { data: { vehicle_points: [{ ...point, soc: 0 }] } }));
  assert.match(zero.replace(/<[^>]*>/g, ''), /0% reported SOC/);
});
test('fleet risk records do not manufacture low risk or zero SOC from missing observations', async () => {
  const Page = load('app/(dashboard)/fleet/page.tsx', { '@/lib/api': { api: { vehicles: { list: () => yes([]) }, intelligence: {
    fleetLive: () => yes({ risk_lists: { battery_risk: [{ driver_id: 'driver-a', driver_code: 'Unknown driver', latest_soc: null, risk_level: null }] } }),
    liveMap: () => yes({ vehicle_points: [] }), driverBehaviorHistory: () => yes([]), weeklyReport: () => yes({}),
  } } } }).default;
  let view; await act(async () => { view = render(React.createElement(Page)); });
  assert.equal(Boolean(view.queryByText('low', { exact: true })), false);
  assert.equal(Boolean(view.queryByText('0.0%', { exact: true })), false);
  assert.match(view.container.textContent, /unknown|unavailable/i);
});

test('actual fleet KPIs exclude missing SOC from dated averages and preserve genuine zero', () => {
  const { FleetKpiBar } = load('components/fleet/FleetKpiBar.tsx');
  const unknown = { id: 'unknown', latest: { soc: null, recorded_at: point.recorded_at } };
  const renderKpis = vehicles => renderToStaticMarkup(React.createElement(FleetKpiBar, { vehicles })).replace(/<[^>]*>/g, '');
  assert.doesNotMatch(renderKpis([unknown]), /0\.0%/);
  assert.match(renderKpis([unknown]), /Unavailable/);
  assert.match(renderKpis([unknown, { id: 'full', latest: { soc: 100, recorded_at: point.recorded_at } }]), /100\.0%/);
  const zero = renderKpis([unknown, { id: 'zero', latest: { soc: 0, recorded_at: point.recorded_at } }]);
  assert.match(zero, /0\.0%/);
  assert.match(zero, /Recorded low SOC01/);
  assert.match(zero, /Recorded|Dated/);
});

test('actual mounted map removes existing Leaflet layers when its current data is withdrawn', async () => {
  const active = new Set();
  const map = { on() {}, getZoom: () => 12, invalidateSize() {}, setView() {}, fitBounds() {}, remove: () => active.clear() };
  const leaflet = { map: () => map, tileLayer: () => ({ addTo() {} }), divIcon: value => value,
    marker: () => {
      const layer = { setLatLng() {}, setIcon() {}, bindTooltip: () => layer,
        addTo: () => { active.add(layer); return layer; }, remove: () => active.delete(layer) };
      return layer;
    } };
  const { LiveMapPanel } = load('components/map/LiveMapPanel.tsx', { leaflet });
  let view;
  await act(async () => { view = render(React.createElement(LiveMapPanel, { data: { vehicle_points: [] } })); });
  await act(async () => view.rerender(React.createElement(LiveMapPanel, { data: { vehicle_points: [point] } })));
  assert.equal(active.size, 1);
  await act(async () => view.rerender(React.createElement(LiveMapPanel, { data: null })));
  assert.equal(active.size, 0);
});
