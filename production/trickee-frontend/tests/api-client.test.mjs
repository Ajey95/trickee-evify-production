import assert from 'node:assert/strict';
import test from 'node:test';
import vm from 'node:vm';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
import { resolveBrowserBackendUrl } from '../lib/backend-url.mjs';
import { supervisorModuleLoader } from './supervisor-module-loader.mjs';

function client(handler, initial = { refresh_token: 'refresh-old' }) {
  let session = initial;
  let authVersion = 0;
  const storage = {
    readAccessToken: () => session?.access_token,
    readCachedProfile: () => null,
    isReadOnlyAccount: () => false,
    readRefreshToken: () => session?.refresh_token,
    readAuthSessionVersion: () => authVersion,
    writeAuthSession: (value) => { session = value; authVersion++; },
  };
  const exports = {};
  const supervisor = supervisorModuleLoader()(new URL('../lib/supervisor-state.ts', import.meta.url));
  const source = ts.transpileModule(readFileSync(new URL('../lib/api.ts', import.meta.url), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  vm.runInNewContext(source, {
    exports,
    require: (specifier) => specifier.includes('backend-url')
      ? { resolveBrowserBackendUrl }
      : specifier.includes('supervisor-state') ? supervisor : storage,
    process: { env: {} },
    window: { setTimeout, clearTimeout }, AbortController, Headers,
    fetch: handler, console,
  });
  return { ...exports, session: () => session, replaceSession: value => { session = value; authVersion++; } };
}
const response = (data, status = 200) => new Response(JSON.stringify(data), { status });

test('an export response arriving after account change never creates a download', async () => {
  let finish;
  const c = client(async () => new Promise(resolve => { finish = resolve; }), { access_token: 'account-a-access' });
  const pending = c.downloadAuthenticated('/finance/export.csv', 'report.csv');
  await Promise.resolve();
  await Promise.resolve();
  c.replaceSession({ access_token: 'account-b-access' });
  finish(new Response('private,csv', { status: 200, headers: { 'Content-Type': 'text/csv' } }));
  await assert.rejects(pending, /account changed/);
});

test('journey lifecycle is uncached and reroute retains the selected actor, vehicle and destination', async () => {
  const requests = [];
  const c = client(async (url, options) => {
    requests.push({url, options});
    return response({success: true, data: {generation: 'generation-a', state: 'pending', decision_authorized: false}});
  }, {access_token: 'ordinary-bearer'});
  assert.equal(typeof c.api.routes.prepareJourney, 'function');
  await c.api.routes.prepareJourney({vehicle_id: 'vehicle-a', driver_id: 'driver-a', waypoints: [{lat: 21, lng: 72}], preview: true, trip_id: null});
  await c.api.routes.journeyStatus('generation-a');
  await c.api.routes.cancelJourney('generation-a');
  assert.deepEqual(requests.map(r => r.options.method || 'GET'), ['POST', 'GET', 'DELETE']);
  for (const request of requests) assert.equal(request.options.cache, 'no-store');
  await c.api.routes.reroute({vehicle_id: 'vehicle-a', driver_id: 'driver-a', incident_route_id: 'A', incident_type: 'traffic_jam', current_soc: 40,
    day_type: 'weekday', slot: 'morning', destination: {lat: 21, lng: 72}});
  const payload = JSON.parse(requests.at(-1).options.body);
  assert.equal(payload.vehicle_id, 'vehicle-a');
  assert.equal(payload.driver_id, 'driver-a');
  assert.deepEqual(payload.destination, {lat: 21, lng: 72});
});

test('concurrent expired sessions rotate once and authenticate both reads', async () => {
  let refreshes = 0;
  const auth = [];
  const c = client(async (url, options) => {
    if (url.endsWith('/auth/refresh')) {
      refreshes++;
      return response({ success: true, data: { access_token: 'new-access', refresh_token: 'rotated' } });
    }
    auth.push(new Headers(options.headers).get('Authorization'));
    return response({ success: true, data: [] });
  });
  await Promise.all([c.api.vehicles.list(), c.api.drivers.list()]);
  assert.equal(refreshes, 1);
  assert.equal(c.session()?.refresh_token, 'rotated');
  assert.deepEqual(auth, ['Bearer new-access', 'Bearer new-access']);
});

test('temporary refresh failure preserves the refresh session', async () => {
  const c = client(async () => response({ detail: 'Temporarily unavailable' }, 503));
  await c.api.auth.me();
  assert.equal(c.session()?.refresh_token, 'refresh-old');
});

test('a rejected access token refreshes and retries the protected request once', async () => {
  let reads = 0;
  const c = client(async (url, options) => {
    if (url.endsWith('/auth/refresh')) return response({ success: true, data: { access_token: 'new', refresh_token: 'rotated' } });
    reads++;
    return new Headers(options.headers).get('Authorization') === 'Bearer new'
      ? response({ success: true, data: { id: 'user' } })
      : response({ detail: 'Expired' }, 401);
  }, { access_token: 'old', refresh_token: 'refresh-old' });
  assert.equal((await c.api.auth.me()).success, true);
  assert.equal(reads, 2);
});

test('validation errors are readable strings and malformed responses fail safely', async () => {
  const c = client(async () => response({ detail: [{ loc: ['body', 'email'], msg: 'Invalid email' }] }, 422), {});
  assert.equal(typeof (await c.api.auth.me()).error, 'string');
  const malformed = client(async () => new Response('<html>Gateway error</html>'), {});
  assert.equal((await malformed.api.auth.me()).success, false);
});

test('logout reset prevents a pending refresh from restoring a session', async () => {
  let finish;
  const c = client(async (url) => {
    if (url.endsWith('/auth/refresh')) return new Promise(resolve => { finish = resolve; });
    return response({ success: true, data: [] });
  });
  const pending = c.api.vehicles.list();
  await Promise.resolve();
  c.resetApiClientState();
  finish(response({ success: true, data: { access_token: 'new', refresh_token: 'rotated' } }));
  await pending;
  assert.equal(c.session()?.access_token, undefined);
});

const faultInstruction = 'Stop in a safe place and arrange a battery inspection before returning to service.';
const knownFault = {
  mode: 'fault', vehicle_id: 'vehicle-a', can_authorize: false,
  decision_authorized: false, reason_codes: ['battery_fault_requires_review'],
  instruction: faultInstruction,
};

test('a known supervisor 503 retains only bounded fault data and remains a failed request', async () => {
  const c = client(async () => response({
    success: false, data: { ...knownFault, raw_debug: 'private-credential' },
    message: faultInstruction, error: 'decision_deadline_exceeded',
  }, 503), { access_token: 'ordinary-bearer' });
  const result = await c.api.vehicles.get('vehicle-a');
  assert.equal(result.success, false);
  assert.equal(result.status, 503);
  assert.deepEqual(JSON.parse(JSON.stringify(result.data)), knownFault);
  assert.equal(result.error, faultInstruction);
  assert.doesNotMatch(JSON.stringify(result), /private-credential/);
});

test('arbitrary or authorizing 503 data cannot be retained as supervisor guidance', async () => {
  for (const data of [{ mode: 'verified', can_authorize: true }, { ...knownFault, can_authorize: true }]) {
    const c = client(async () => response({ success: false, data }, 503), { access_token: 'ordinary-bearer' });
    const result = await c.api.vehicles.get('vehicle-a');
    assert.equal(result.success, false);
    assert.equal(result.data, null);
  }
});

test('an old refresh cannot overwrite a newly signed-in account credential generation', async () => {
  let finish;
  const c = client(async url => url.endsWith('/auth/refresh')
    ? new Promise(resolve => { finish = resolve; })
    : response({ success: true, data: [] }));
  const pending = c.api.vehicles.list();
  await Promise.resolve();
  c.replaceSession({ access_token: 'account-b-access', refresh_token: 'account-b-refresh' });
  finish(response({ success: true, data: { access_token: 'retired-account-a-access', refresh_token: 'retired-account-a-refresh' } }));
  await pending;
  assert.equal(c.session().access_token, 'account-b-access');
  assert.equal(c.session().refresh_token, 'account-b-refresh');
});

test('an old operational read cannot publish success after the credential generation changes', async () => {
  let finish;
  const c = client(async () => new Promise(resolve => { finish = resolve; }), { access_token: 'account-a-access' });
  const pending = c.api.vehicles.list();
  await Promise.resolve();
  c.replaceSession({ access_token: 'account-b-access' });
  finish(response({ success: true, data: [{ id: 'account-a-private-vehicle' }] }));
  const result = await pending;
  assert.equal(result.success, false);
  assert.equal(result.data, null);
});

test('selected vehicle supervision uses the published uncached provider-free status endpoint', async () => {
  let request;
  const c = client(async (url, options) => { request = { url, options }; return response({ success: true, data: {
    mode: 'unavailable', vehicle_id: 'vehicle-a', policy_version: 'ev-supervisor-v1', source: null, can_authorize: false,
    evaluated_at: '2026-12-09T09:00:00Z', expires_at: '2026-12-09T09:00:00Z', input_end_at: null,
    estimated_soc_pct: null, range_lower_km: null, prediction_id: null, confidence: 'unavailable', reason_codes: ['no_verified_prediction'],
  } }); }, { access_token: 'ordinary-bearer' });
  assert.equal(typeof c.api.predictions.status, 'function');
  const controller = new AbortController();
  await c.api.predictions.status('vehicle-a', controller.signal);
  assert.equal(request.url, '/api/backend/predictions/vehicle-a/status');
  assert.equal(new Request(new URL(request.url, 'https://dashboard.example.test'), request.options).method, 'GET');
  assert.equal(request.options.cache, 'no-store');
  assert.equal(new Headers(request.options.headers).get('Authorization'), 'Bearer ordinary-bearer');
});
