import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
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
const deferred = () => { let resolve; const promise = new Promise(done => { resolve = done; }); return { promise, resolve }; };
const user = id => ({ id, role: 'driver', email: `${id}@example.test`, full_name: id, driver_id: `${id}-driver` });
const success = id => ({ success: true, data: user(id) });

async function mount(read) {
  let token = 'token-a';
  const cached = [];
  const exports = {};
  const storage = {
    AUTH_SESSION_EVENT: 'trickee:auth-session-changed',
    readAccessToken: () => token,
    readRefreshToken: () => undefined,
    writeAuthSession: value => { token = value?.access_token; },
    writeCachedProfile: value => cached.push(value),
  };
  const modules = {
    react: React,
    '@/lib/auth-storage': storage,
    '@/lib/api': { api: { auth: { me: read, logout: async () => {} } }, resetApiClientState: () => {} },
  };
  const source = ts.transpileModule(readFileSync(new URL('../components/AuthProvider.tsx', import.meta.url), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText;
  new Function('exports', 'require', source)(exports, name => {
    if (!(name in modules)) throw new Error(`Unexpected auth test import: ${name}`);
    return modules[name];
  });
  let current;
  function Capture() { current = exports.useAuth(); return React.createElement('output', null, current.status); }
  await act(async () => render(React.createElement(exports.AuthProvider, null, React.createElement(Capture))));
  return {
    current: () => current,
    cached,
    change: async () => act(async () => { token = 'token-b'; window.dispatchEvent(new dom.window.Event(storage.AUTH_SESSION_EVENT)); }),
  };
}
test.afterEach(() => cleanup());
test.after(() => dom.window.close());

test('an old profile response cannot restore an account after sign-out', async () => {
  const old = deferred();
  const view = await mount(() => old.promise);
  await act(async () => view.current().signOut());
  await act(async () => old.resolve(success('account-a')));
  assert.equal(view.current().status, 'unauthenticated');
  assert.equal(view.current().user, null);
  assert.equal(view.cached.at(-1), null);
});

test('credential generation change clears the old profile before the next account read completes', async () => {
  const next = deferred();
  let reads = 0;
  const view = await mount(() => ++reads === 1 ? Promise.resolve(success('account-a')) : next.promise);
  assert.equal(view.current().user.id, 'account-a');
  await view.change();
  assert.equal(view.current().user, null);
  assert.equal(view.current().status, 'loading');
  await act(async () => next.resolve(success('account-b')));
  assert.equal(view.current().user.id, 'account-b');
  assert.equal(view.cached.at(-1).id, 'account-b');
});

test('late old-account profile completion cannot overwrite the current account or its cached profile', async () => {
  const old = deferred();
  let reads = 0;
  const view = await mount(() => ++reads === 1 ? old.promise : Promise.resolve(success('account-b')));
  await view.change();
  await act(async () => old.resolve(success('account-a')));
  assert.equal(view.current().user.id, 'account-b');
  assert.equal(view.cached.at(-1).id, 'account-b');
});
