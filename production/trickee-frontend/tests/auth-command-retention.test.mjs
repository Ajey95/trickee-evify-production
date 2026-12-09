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
const owner = { id: 'owner-a', role: 'driver', driver_id: 'driver-a', email: 'a@example.test', full_name: 'Owner A' };
let originalFetch;
test.afterEach(() => { cleanup(); globalThis.fetch = originalFetch; });
test.after(() => dom.window.close());

async function mountWorkspace({ delaySummary = false, strict = false, delayCommand = false, abortSummary = false, delayedCommandSuccess = false, missingSharing = false, seedCommand = true, sharingScenario = false, partnerScenario = false } = {}) {
  originalFetch = globalThis.fetch;
  let token = 'access-before-rotation';
  let auth;
  const commands = [];
  let currentOwner = { ...owner }, failure = null;
  let consent = {revision: 1, active: true, share_id: 'driver-handle', shared_fields: []};
  let sharedRevoked = false;
  const environment = { env: { NODE_ENV: 'test', NEXT_PUBLIC_BACKEND_URL: 'https://example.test/api/v1' } };
  const failureStatus = () => failure?.includes('unavailable') ? 503 : 403;
  let assetId = 'asset-a', beneficiary = 'beneficiary-a';
  let summaryReads = 0, resolveOldSummary;
  const oldSummary = new Promise(resolve => { resolveOldSummary = resolve; });
  let rejectOldCommand, resolveOldCommand, releaseMe, holdMe = false, rotation;
  const oldCommand = new Promise((resolve, reject) => { resolveOldCommand = resolve; rejectOldCommand = reject; });
  // Install an observer before the explicit test rejection, even when unused.
  oldCommand.catch(() => {});
  const pausedMe = new Promise(resolve => { releaseMe = resolve; });
  const cache = new Map();
  const storage = {
    AUTH_SESSION_EVENT: 'trickee:auth-session-changed',
    readAccessToken: () => token,
    readRefreshToken: () => 'refresh-before-rotation',
    writeCachedProfile: () => {},
    writeAuthSession: data => { token = data?.access_token; },
  };
  const modules = {
    react: React,
    '@/lib/auth-storage': storage,
    '@/lib/api': { api: { auth: { me: async () => {
      if (holdMe) await pausedMe;
      return failure ? ({ success: false, data: null, error: failure, status: failureStatus() }) : ({ success: true, data: { ...currentOwner } });
    } } }, resetApiClientState: () => {} },
    '@/product/Driver': { DriverProduct: () => null },
  };
  const load = filename => {
    if (cache.has(filename)) return cache.get(filename);
    const exports = {};
    cache.set(filename, exports);
    const source = ts.transpileModule(readFileSync(filename, 'utf8'), { fileName: filename, compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true } }).outputText;
    new Function('exports', 'require', 'process', source)(exports, specifier => {
      if (modules[specifier]) return modules[specifier];
      if (specifier.startsWith('@/') || specifier.startsWith('.')) {
        const base = specifier.startsWith('@/') ? path.join(root, specifier.slice(2)) : path.resolve(path.dirname(filename), specifier);
        const resolved = ['', '.ts', '.tsx', '.mjs'].map(suffix => base + suffix).find(existsSync);
        if (!resolved) throw new Error(`Missing private-boundary import: ${specifier}`);
        return resolved.endsWith('.mjs') ? localRequire(resolved) : load(resolved);
      }
      return localRequire(specifier);
    }, environment);
    return exports;
  };
  const provider = load(path.join(root, 'components/AuthProvider.tsx'));
  modules['@/components/AuthProvider'] = provider;
  const { ProductSession } = load(path.join(root, 'components/product/ProductSession.tsx'));
  const { useCommands, useUI, useRead, Notice } = load(path.join(root, 'product/ui.tsx'));
  const {Sharing, PartnerSummary} = load(path.join(root, 'product/Sharing.tsx'));
  const response = data => ({ ok: true, status: 200, json: async () => ({ success: true, data }) });
  globalThis.fetch = async (url, options = {}) => {
    if (url.endsWith('/auth/me')) return failure
      ? { ok: false, status: failureStatus(), json: async () => ({ success: false, error: failure }) }
      : response({ ...currentOwner });
    if (url.endsWith('/mobile/finance/economics/context')) return response({ assets: [{ id: assetId, label: 'Financial asset', partner_id: 'partner-a', timezone: 'Asia/Kolkata', can_write: true }] });
    if (sharingScenario && url.includes('/mobile/programmes/sharing')) {
      if (options.method === 'PUT') consent = {...consent, revision: consent.revision + 1, active: JSON.parse(options.body).granted, share_id: null};
      return response(consent);
    }
    if (partnerScenario && url.includes('/finance/planning/driver-handle/forecast')) return sharedRevoked
      ? {ok: false, status: 404, json: async () => ({detail: 'Consent unavailable'})}
      : response({state: 'available', emi_colours: ['amber']});
    if (url.includes('/mobile/programmes/sharing?')) return { ok: false, status: 404, json: async () => ({ detail: 'No programme consent' }) };
    if (url.includes('/mobile/programmes/insurance?')) return assetId === 'asset-a'
      ? response({ beneficiary_id: beneficiary })
      : { ok: false, status: 403, json: async () => ({ detail: 'Assignment changed' }) };
    if (url.includes('/mobile/programmes/summary?')) {
      if (abortSummary) return new Promise((resolve, reject) => options.signal.addEventListener('abort',
        () => reject(new DOMException('Current read deadline exceeded', 'AbortError')), { once: true }));
      if (++summaryReads === 1 && delaySummary) return oldSummary;
      return response({ pending_trips: 2 });
    }
    if (url.endsWith('/mobile/finance/planning/goal') && options.method === 'PUT') {
      commands.push(JSON.parse(options.body));
      if (delayCommand && commands.length === 1) {
        await oldCommand;
        if (delayedCommandSuccess) return response({ revision: 1 });
      }
      throw new Error('Acknowledgement connection lost');
    }
    throw new Error(`Unexpected private-boundary request: ${url}`);
  };
  function Draft() {
    const { Field, Button, Status, Text } = useUI();
    const command = useCommands('cash-goal');
    const context = useRead('/mobile/finance/economics/context');
    const insurance = useRead('/mobile/programmes/insurance?asset_id=asset-a&month=2026-12-01');
    const summary = useRead('/mobile/programmes/summary?asset_id=asset-a&month=2026-12-01');
    const sharing = useRead(missingSharing ? '/mobile/programmes/sharing?asset_id=asset-a' : null, 0, true);
    const [cash, setCash] = React.useState('10');
    return React.createElement(React.Fragment, null,
      React.createElement(Field, { label: 'Private cash draft', value: cash, onChange: setCash }),
      React.createElement(Button, { label: 'Record private draft', disabled: command.busy, onPress: () => command.send('/mobile/finance/planning/goal', 'PUT', { expected_revision: 0, cash }) }),
      React.createElement(Button, { label: 'Refresh record', onPress: () => setCash('1000') }),
      React.createElement(Text, null, `Asset ${context.data?.assets?.[0]?.id ?? 'unavailable'}; beneficiary ${insurance.data?.beneficiary_id ?? 'unavailable'}; Pending trips ${summary.data?.pending_trips ?? 'unavailable'}`),
      React.createElement(Notice, { read: summary }),
      sharing.missing && React.createElement(Text, null, 'Programme sharing has not been granted.'),
      React.createElement(Status, null, command.message));
  }
  function Capture() { auth = provider.useAuth(); return React.createElement(ProductSession, { roles: ['driver'] }, sharingScenario ? React.createElement(Sharing, {asset: 'asset-a', programme: true}) : partnerScenario ? React.createElement(PartnerSummary, {partner: 'partner-a', month: '2026-12-01', currency: 'INR', programme: false, admin: false}) : React.createElement(Draft)); }
  let view;
  await act(async () => {
    const tree = React.createElement(provider.AuthProvider, null, React.createElement(Capture));
    view = render(strict ? React.createElement(React.StrictMode, null, tree) : tree);
  });
  if ((sharingScenario || partnerScenario) && view.queryByText('Discard retained draft and refresh records'))
    await act(async () => fireEvent.click(view.getByText('Discard retained draft and refresh records')));
  if (seedCommand) {
    await act(async () => fireEvent.change(view.getByLabelText('Private cash draft'), { target: { value: '42' } }));
    await act(async () => fireEvent.click(view.getByText('Record private draft')));
    assert.equal(commands.length, 1);
    assert.equal(commands[0].cash, '42');
  }
  return {
    view, commands, revokeShared: () => {sharedRevoked = true;},
    rotate: async (changes = {}) => act(async () => {
      token = 'access-after-rotation';
      currentOwner = changes.owner ?? currentOwner;
      assetId = changes.asset ?? assetId;
      beneficiary = changes.beneficiary ?? beneficiary;
      if (changes.environment) environment.env.NEXT_PUBLIC_BACKEND_URL = changes.environment;
      failure = changes.failure ?? null;
      await auth.refreshUser();
    }),
    completeOldSummary: async () => act(async () => resolveOldSummary(response({ pending_trips: 1 }))),
    storageRotation: async (changes = {}) => act(async () => {
      token = 'access-after-storage-rotation'; currentOwner = changes.owner ?? currentOwner;
      holdMe = changes.delay === true;
      window.dispatchEvent(new dom.window.StorageEvent('storage', { key: 'trickee:access-token' }));
    }),
    completeStoredRotation: async () => act(async () => releaseMe()),
    rotateRawCredentialAndAcknowledge: async () => act(async () => {
      token = 'access-before-storage-notice'; resolveOldCommand();
    }),
    beginRotation: async () => act(async () => { holdMe = true; token = 'access-after-rotation'; rotation = auth.refreshUser(); }),
    settleOldCommand: async () => act(async () => rejectOldCommand(new Error('Uncertain old connection'))),
    finishRotation: async (changes = {}) => act(async () => { assetId = changes.asset ?? assetId; releaseMe(); await rotation; }),
  };
}

test('same-owner credential rotation preserves the actual private command identity and controlled draft', async () => {
  const { view, commands, rotate } = await mountWorkspace();
  await rotate();
  assert.equal(view.getByLabelText('Private cash draft').value, '42');
  await act(async () => fireEvent.click(view.getByText('Record private draft')));
  assert.equal(commands.length, 2);
  assert.equal(commands[1].cash, '42');
  assert.equal(commands[1].action_id, commands[0].action_id);
});

test('the documented missing optional sharing record remains a usable private workspace, not revocation', async () => {
  const { view, commands } = await mountWorkspace({ missingSharing: true, seedCommand: false });
  assert.equal(Boolean(view.queryByLabelText('Private cash draft')), true);
  assert.match(view.container.textContent, /Programme sharing has not been granted/);
  assert.equal(commands.length, 0);
});

test('a write settling while same-owner Me is pending retains a usable identical retry after reveal', async () => {
  const { view, commands, beginRotation, settleOldCommand, finishRotation } = await mountWorkspace({ delayCommand: true });
  await beginRotation();
  assert.match(view.container.textContent, /facts and controls withheld/);
  await settleOldCommand();
  await finishRotation();
  assert.equal(view.getByLabelText('Private cash draft').value, '42');
  assert.equal(view.getByText('Record private draft').disabled, false);
  await act(async () => fireEvent.click(view.getByText('Record private draft')));
  assert.equal(commands.length, 2);
  assert.deepEqual(commands[1], commands[0]);
});

test('a write settling during reauthorization cannot revive a changed asset draft or ticket', async () => {
  const { view, commands, beginRotation, settleOldCommand, finishRotation } = await mountWorkspace({ delayCommand: true });
  await beginRotation(); await settleOldCommand(); await finishRotation({ asset: 'asset-b' });
  assert.equal(Boolean(view.queryByLabelText('Private cash draft')), false);
  assert.equal(commands.length, 1);
});

test('a same-owner credential rotation observed through storage retains the immutable uncertain command', async () => {
  const { view, commands, storageRotation, completeStoredRotation } = await mountWorkspace();
  await storageRotation({ delay: true });
  assert.equal(Boolean(view.queryByRole('button', { name: 'Record private draft' })), false);
  await completeStoredRotation();
  assert.equal(view.getByLabelText('Private cash draft').value, '42');
  await act(async () => fireEvent.click(view.getByText('Record private draft')));
  assert.equal(commands.length, 2);
  assert.deepEqual(commands[1], commands[0]);
});

test('a storage credential change confirmed as another account clears the old private draft', async () => {
  const { view, commands, storageRotation, completeStoredRotation } = await mountWorkspace();
  await storageRotation({ owner: { ...owner, id: 'owner-b', driver_id: 'driver-b' }, delay: true });
  assert.equal(Boolean(view.queryByRole('button', { name: 'Record private draft' })), false);
  await completeStoredRotation();
  const field = view.queryByLabelText('Private cash draft');
  if (field) assert.notEqual(field.value, '42');
  assert.equal(commands.length, 1);
});

test('a real current private read timeout surfaces its failure rather than leaving perpetual loading', async context => {
  context.mock.timers.enable({ apis: ['setTimeout', 'Date'], now: Date.parse('2026-12-09T09:00:00Z') });
  const { view } = await mountWorkspace({ abortSummary: true });
  assert.match(view.container.textContent, /Loading…/);
  await act(async () => context.mock.timers.tick(15_000));
  assert.match(view.container.textContent, /Current read deadline exceeded/);
  assert.doesNotMatch(view.container.textContent, /Loading…/);
});

test('a successful old write response racing before credential-change notification retains its uncertain identity', async () => {
  const { view, commands, rotateRawCredentialAndAcknowledge } = await mountWorkspace({ delayCommand: true, delayedCommandSuccess: true });
  await rotateRawCredentialAndAcknowledge();
  assert.equal(view.getByText('Record private draft').disabled, false);
  await act(async () => fireEvent.click(view.getByText('Record private draft')));
  assert.equal(commands.length, 2);
  assert.deepEqual(commands[1], commands[0]);
});

test('React Strict Mode effect replay preserves a usable authorized workspace and identical retry', async () => {
  const { view, commands, rotate } = await mountWorkspace({ strict: true });
  await rotate();
  assert.equal(view.getByLabelText('Private cash draft').value, '42');
  await act(async () => fireEvent.click(view.getByText('Record private draft')));
  assert.equal(commands.length, 2);
  assert.equal(commands[1].action_id, commands[0].action_id);
});

for (const changes of [
  { asset: 'asset-b' },
  { beneficiary: 'beneficiary-b' },
  { environment: 'https://other.test/api/v1' },
  { owner: { ...owner, id: 'owner-b', driver_id: 'driver-b' } },
]) test(`changed private identity clears the old draft and uncertain command: ${JSON.stringify(changes)}`, async () => {
  const { view, commands, rotate } = await mountWorkspace();
  await rotate(changes);
  assert.doesNotMatch(view.container.textContent, /Acknowledgement unavailable/);
  const field = view.queryByLabelText('Private cash draft');
  if (field) assert.notEqual(field.value, '42');
  assert.equal(commands.length, 1);
});

for (const failure of ['Access revoked', 'User is inactive', 'Reauthorization unavailable'])
  test(`failed current authorization clears private facts and commands: ${failure}`, async () => {
    const { view, commands, rotate } = await mountWorkspace();
    await rotate({ failure });
    assert.equal(Boolean(view.queryByLabelText('Private cash draft')), false);
    assert.doesNotMatch(view.container.textContent, /beneficiary-a|Asset asset-a|Acknowledgement unavailable/);
    assert.equal(commands.length, 1);
  });

test('an old private read cannot publish facts into a retained same-owner draft after reauthorization', async () => {
  const { view, rotate, completeOldSummary } = await mountWorkspace({ delaySummary: true });
  await rotate();
  assert.match(view.container.textContent, /Awaiting record refresh\/reconciliation/);
  await completeOldSummary();
  assert.doesNotMatch(view.container.textContent, /Pending trips 1|Pending trips 2/);
});

test('a retained uncertain command pins the body and blocks refresh until retry or explicit discard', async () => {
  const { view, commands, rotate } = await mountWorkspace();
  await rotate();
  assert.equal(view.getByText('Refresh record').disabled, true);
  await act(async () => fireEvent.click(view.getByText('Refresh record')));
  await act(async () => fireEvent.change(view.getByLabelText('Private cash draft'), { target: { value: '99' } }));
  assert.equal(view.getByLabelText('Private cash draft').value, '42');
  assert.doesNotMatch(view.container.textContent, /Asset asset-a|beneficiary-a|Pending trips 2/);
  await act(async () => fireEvent.click(view.getByText('Discard retained draft and refresh records')));
  assert.equal(view.getByLabelText('Private cash draft').value, '10');
  assert.equal(commands.length, 1);
  await act(async () => fireEvent.click(view.getByText('Record private draft')));
  assert.equal(commands.length, 2);
  assert.notEqual(commands[1].action_id, commands[0].action_id);
});


test('a driver can revoke their own sharing while retaining an authorized usable workspace', async () => {
  const {view} = await mountWorkspace({sharingScenario: true, seedCommand: false});
  await act(async () => fireEvent.click(view.getByText('Revoke sharing')));
  assert.ok(view.queryByText('Private'));
  assert.ok(view.queryByText('Grant sharing'));
  assert.equal(view.queryByRole('alert'), null);
});

test('a revoked partner handle clears its facts and input without removing the lookup console', async () => {
  const {view, revokeShared} = await mountWorkspace({partnerScenario: true, seedCommand: false});
  await act(async () => fireEvent.change(view.getByLabelText('Budget consent handle'), {target: {value: 'driver-handle'}}));
  await act(async () => fireEvent.click(view.getByText('Open shared summary')));
  assert.match(view.container.textContent, /amber/);
  revokeShared();
  await act(async () => fireEvent.click(view.getByText('Open shared summary')));
  assert.doesNotMatch(view.container.textContent, /amber/);
  assert.equal(view.getByLabelText('Budget consent handle').value, '');
  assert.ok(view.queryByText('Open shared summary'));
});
