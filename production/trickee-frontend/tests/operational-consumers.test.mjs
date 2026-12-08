import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import test from 'node:test';
import React, { act } from 'react';
import { JSDOM } from 'jsdom';
import ts from 'typescript';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://dashboard.example.test/' });
globalThis.window = dom.window; globalThis.document = dom.window.document;
Object.defineProperty(globalThis, 'navigator', { configurable: true, value: dom.window.navigator });
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' });
Object.defineProperty(navigator, 'onLine', { configurable: true, value: true });
const { render, cleanup, fireEvent } = await import('@testing-library/react');
const requireLocal = createRequire(import.meta.url);
const root = path.resolve(new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const origin = Date.parse('2026-12-09T09:00:00Z');
const Auth = React.createContext({ status: 'authenticated', user: { id: 'account-a', role: 'fleet_operator', fleet_id: 'fleet-a' } });
const supervision = { vehicle_id: 'vehicle-a', policy_version: 'ev-supervisor-v1', mode: 'verified', source: 'v4.1', can_authorize: true,
  evaluated_at: '2026-12-09T09:00:00Z', expires_at: '2026-12-09T09:00:15Z', estimated_soc_pct: 40, range_lower_km: 22,
  confidence: 'engineering_reserve', safety_revision: 4, reason_codes: [] };
const yes = data => Promise.resolve({ success: true, data });
const deferred = () => { let resolve; const promise = new Promise(done => { resolve = done; }); return { promise, resolve }; };
test.afterEach(() => cleanup()); test.after(() => dom.window.close());

async function mount(context, target, reply) {
  context.mock.timers.enable({ apis: ['setTimeout', 'Date'], now: origin });
  const drivers = ['a', 'b'].map(id => ({ id: `driver-${id}`, driver_code: `DRV-${id}`, full_name: id }));
  const vehicles = drivers.map((driver, index) => ({ id: `vehicle-${index ? 'b' : 'a'}`, vehicle_code: `VEH-${index}`,
    latest_dynamic_range_km: 80, latest: { driver_id: driver.id, soc: 40, lat: 10, lng: 76, speed: 0, recorded_at: new Date(origin).toISOString() } }));
  const card = ({ children }) => React.createElement('section', null, children);
  const api = {
    drivers: { list: () => yes(drivers), me: () => yes(drivers[0]) }, vehicles: { list: () => yes(vehicles), mine: () => yes(vehicles) },
    predictions: { status: () => yes(supervision) }, assistant: { message: reply },
    intelligence: { liveMap: () => yes({ vehicle_points: [] }), fleetLive: () => yes({ drivers: [] }),
      waits: () => yes([]), orderAssignments: () => yes([]), chargingDecisions: () => yes([]), nudges: () => yes([]),
      waitTime: () => yes({ wait_type: 'preparation', estimated_wait_min: 2 }), assignOrder: reply, chargingDecision: reply },
  };
  const modules = { react: React, '@/components/AuthProvider': { useAuth: () => React.useContext(Auth) }, '@/lib/api': { api },
    '@/components/layout/RoleGuard': { RoleGuard: ({ children }) => children },
    '@/components/ui/Card': { Card: card, CardContent: card, CardHeader: card, CardTitle: card },
    '@/components/ui/Badge': { Badge: card },
    '@/components/ui/Button': { Button: ({ children, isLoading, variant, ...props }) => React.createElement('button', { ...props, 'data-variant': variant, disabled: props.disabled || isLoading }, children) },
    '@/hooks/useSpeechRecognition': { useSpeechRecognition: () => ({ cancel() {}, start() {}, stop() {} }) },
    '@/components/intelligence/PitchTelemetryCharts': { PitchTelemetryCharts: () => null },
    'lucide-react': new Proxy({}, { get: () => () => null }),
  };
  const cache = new Map();
  function load(filename) {
    if (cache.has(filename)) return cache.get(filename);
    const exports = {}; cache.set(filename, exports);
    const source = ts.transpileModule(readFileSync(filename, 'utf8'), { fileName: filename, compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true } }).outputText;
    new Function('exports', 'require', 'performance', source)(exports, specifier => {
      if (modules[specifier]) return modules[specifier];
      if (specifier.startsWith('@/') || specifier.startsWith('.')) {
        const base = specifier.startsWith('@/') ? path.join(root, specifier.slice(2)) : path.resolve(path.dirname(filename), specifier);
        const resolved = ['', '.ts', '.tsx', '.mjs'].map(suffix => base + suffix).find(existsSync);
        if (!resolved) throw Error(`Missing consumer dependency: ${specifier}`);
        return resolved.endsWith('.mjs') ? requireLocal(resolved) : load(resolved);
      }
      return requireLocal(specifier);
    }, { now: () => Date.now() - origin });
    return exports;
  }
  const file = target === 'chat' ? 'components/intelligence/FloatingIntelligenceChat.tsx' : `app/(dashboard)/${target}/page.tsx`;
  const exported = load(path.join(root, file)); const Page = exported.default || exported.FloatingIntelligenceChat;
  let view;
  const content = id => React.createElement(Auth.Provider, { value: { status: 'authenticated', user: { id, role: 'fleet_operator', fleet_id: id } } }, React.createElement(Page));
  await act(async () => { view = render(content('account-a')); });
  const run = async () => {
    if (target === 'decisions') {
      const values = ['ORDER-A', '2', '5', '6', '10', '76', '11', '77'];
      const fields = view.container.querySelectorAll('form input');
      await act(async () => fields.forEach((field, index) => fireEvent.change(field, { target: { value: values[index] } })));
      await act(async () => fireEvent.submit(view.container.querySelector('form')));
    } else if (target === 'ai') await act(async () => fireEvent.click(view.getByText('Ask assistant')));
    else {
      if (view.queryByLabelText('Open Trickee AI intelligence chat')) await act(async () => fireEvent.click(view.getByLabelText('Open Trickee AI intelligence chat')));
      await act(async () => fireEvent.change(view.getByPlaceholderText('Ask about this driver and vehicle...'), { target: { value: 'Can I continue?' } }));
      await act(async () => fireEvent.click(view.getByLabelText('Send message')));
    }
  };
  return { view, run, tick: async ms => act(async () => context.mock.timers.tick(ms)),
    again: async () => act(async () => fireEvent.submit(view.container.querySelector('form'))),
    account: async () => act(async () => view.rerender(content('account-b'))),
    withdraw: async () => act(async () => load(path.join(root, 'lib/supervisor-state.ts')).withdrawOperationalGuidance('disconnected')) };
}

for (const target of ['decisions', 'ai', 'chat']) {
  const reply = { success: true, data: { supervision, decision_authorized: true, answer: 'Scoped current instruction',
    message: 'Scoped current instruction', chosen_option: 'continue', strategy: 'Scoped current instruction', assigned_driver_id: 'driver-a' } };
  test(`${target} withdraws rendered current guidance on actual expiry with no new frame`, async context => {
    const page = await mount(context, target, async () => reply); await page.run();
    assert.match(page.view.container.textContent, /Scoped current instruction/);
    await page.tick(15_000);
    assert.doesNotMatch(page.view.container.textContent, /Scoped current instruction/);
  });
  test(`${target} rejects a delayed old-account response`, async context => {
    const pending = deferred(); const page = await mount(context, target, () => pending.promise); await page.run();
    await page.account(); await act(async () => pending.resolve(reply));
    assert.doesNotMatch(page.view.container.textContent, /Scoped current instruction/);
  });
}

for (const target of ['ai', 'chat']) {
  test(`${target} cannot present operational text without current supervisor evidence`, async context => {
    const page = await mount(context, target, async () => ({ success: true, data: { answer: 'Unqualified range instruction', message: 'Unqualified range instruction' } }));
    await page.run();
    assert.doesNotMatch(page.view.container.textContent, /Unqualified range instruction/);
    assert.match(page.view.container.textContent, /unavailable|evidence/i);
  });
  test(`${target} preserves the existing explicit negative escalation without inventing positive authority`, async context => {
    const page = await mount(context, target, async () => ({ success: true, data: { escalated: true,
      answer: 'This may be a safety issue. Stop in a safe place and contact fleet support immediately.' } }));
    await page.run();
    assert.match(page.view.container.textContent, /Stop in a safe place/);
  });
}

test('decision retries cannot reuse a previous positive cache after operational withdrawal', async context => {
  let requests = 0;
  const page = await mount(context, 'decisions', async () => ({ success: true, data: {
    supervision, decision_authorized: true, strategy: `Response ${++requests}`, message: 'Current scoped response', assigned_driver_id: 'driver-a',
  } }));
  await page.run(); assert.equal(requests, 2);
  await page.withdraw();
  await page.again();
  assert.equal(requests, 4);
});
