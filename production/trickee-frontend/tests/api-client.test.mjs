import assert from 'node:assert/strict';
import test from 'node:test';
import vm from 'node:vm';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
import { resolveBrowserBackendUrl } from '../lib/backend-url.mjs';

function client(handler, initial = { refresh_token: 'refresh-old' }, timers = {setTimeout,clearTimeout}, readOnly=false) {
  let session = initial;
  const storage = {
    readCachedProfile:()=>readOnly?{role:"fleet_operator",access_mode:"read_only"}:null,
    isReadOnlyAccount:()=>readOnly,
    readAccessToken: () => session?.access_token,
    readRefreshToken: () => session?.refresh_token,
    writeAuthSession: (value) => { session = value; },
  };
  const exports = {};
  const source = ts.transpileModule(readFileSync(new URL('../lib/api.ts', import.meta.url), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  vm.runInNewContext(source, {
    exports,
    require: (specifier) => specifier.includes('fleet-workspace-session') ? {fleetWorkspaceRequest:()=>null} : specifier.includes('backend-url')
      ? { resolveBrowserBackendUrl }
      : storage,
    process: { env: {} },
    window: timers, AbortController, Headers, Error,
    fetch: handler, console,
  });
  return { ...exports, session: () => session };
}
const response = (data, status = 200) => new Response(JSON.stringify(data), { status });

test('a body read interrupted by abort is a timeout, not an invalid server response', async () => {
  const c=client(async()=>({ok:true,status:200,json:async()=>{throw Object.assign(new Error('Body stream aborted'),{name:'AbortError'});}}),{access_token:'access'});
  assert.equal((await c.api.fleet.dataset('2026-10-26','2026-12-06')).error,'Request timed out');
});

test('the full fleet ledger has a longer transfer budget without changing ordinary reads', async () => {
  const deadlines=[];
  const c=client(async()=>response({success:true,data:[]}),{access_token:'access'},{setTimeout(callback,ms){deadlines.push(ms);return setTimeout(callback,ms);},clearTimeout});
  await c.api.fleet.dataset('2026-10-26','2026-12-06');
  await c.fetcher('/fleet/dataset/impact?report_date=2026-12-06');
  await c.fetcher('/fleet/dataset/charts?days=7');
  await c.api.auth.me();
  assert.equal(deadlines[0],60000);
  assert.equal(deadlines[1],60000);
  assert.equal(deadlines[2],60000);
  assert.equal(deadlines[3],12000);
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

test('view-only Fleet preview is pure; saving and other actions remain blocked',async()=>{
 const calls=[];const c=client(async(url,options)=>{calls.push({url,options});return response({success:true,data:{}});},{access_token:'access'},{setTimeout,clearTimeout},true);
 assert.equal((await c.api.fleet.weekPreview({vehicle_id:'owned',start_date:'2026-12-13'})).success,true);
 assert.equal((await c.api.fleet.weekSave({vehicle_id:'owned',start_date:'2026-12-13'})).status,403);
 assert.equal((await c.api.fleet.summary({})).status,403);assert.equal(calls.length,1);assert.match(calls[0].url,/fleet\/planning\/week\/preview$/);
});

test('email OTP requests are public and never reuse or refresh a cached session',async()=>{
 const calls=[];
 const c=client(async(url,options)=>{calls.push({url,options});return response({success:true,data:{challenge_id:'opaque'}});},{access_token:'old-access',refresh_token:'old-refresh'},{setTimeout,clearTimeout},true);
 await c.api.auth.requestEmailOtp('viewer@example.com');
 await c.api.auth.verifyEmailOtp('viewer@example.com','opaque','000007');
 assert.equal(calls.length,2);
 assert.match(calls[0].url,/\/auth\/email-otp\/request$/);
 assert.deepEqual(JSON.parse(calls[1].options.body),{email:'viewer@example.com',challenge_id:'opaque',code:'000007'});
 for(const call of calls)assert.equal(new Headers(call.options.headers).get('Authorization'),null);
 assert.equal(c.session().access_token,'old-access');
});
