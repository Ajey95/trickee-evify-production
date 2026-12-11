import assert from 'node:assert/strict';
import test from 'node:test';
import React, {act} from 'react';
import {JSDOM} from 'jsdom';
import {supervisorModuleLoader} from './supervisor-module-loader.mjs';

const dom = new JSDOM('<html><body></body></html>', {url: 'https://example.test/'});
globalThis.window = dom.window;
globalThis.document = dom.window.document;
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const {render, cleanup} = await import('@testing-library/react');
test.afterEach(() => cleanup());
test.after(() => dom.window.close());
const deferred = () => {let resolve; const promise = new Promise(done => resolve = done); return {resolve, promise};};
const body = {vehicle_id: 'vehicle-a', driver_id: 'driver-a', waypoints: [{lat: 21, lng: 72}], preview: true, trip_id: null};
const status = {generation: 'generation-a', vehicle_id: 'vehicle-a', driver_id: 'driver-a', state: 'pending', decision_authorized: false};
async function mount(transport) {
  const {useJourney} = supervisorModuleLoader({}, {react: React})(new URL('../product/useJourney.ts', import.meta.url));
  let output;
  function Probe({scope}) {output = useJourney(scope, transport); return null;}
  let view;
  await act(async () => {view = render(React.createElement(Probe, {scope: 'destination-a'}));});
  return {current: () => output, scope: next => act(async () => view.rerender(React.createElement(Probe, {scope: next})))};
}

test('changed destinations retire late preparations and late status responses without preparing on refresh', async () => {
  const pending = deferred(), pendingStatus = deferred(), cancelled = [];
  let prepares = 0;
  const view = await mount({prepare: () => {prepares++; return pending.promise;}, status: () => pendingStatus.promise,
    cancel: async generation => cancelled.push(generation)});
  let preparing;
  await act(async () => {preparing = view.current().prepare(body);});
  await view.scope('destination-b');
  await act(async () => {pending.resolve(status); await preparing;});
  assert.equal(view.current().status, null);
  assert.deepEqual(cancelled, ['generation-a']);
  await act(async () => {await view.current().prepare(body);});
  let refreshing;
  await act(async () => {refreshing = view.current().refresh();});
  await view.scope('destination-c');
  await act(async () => {pendingStatus.resolve({...status, state: 'ready'}); await refreshing;});
  assert.equal(view.current().status, null);
  assert.equal(prepares, 2);
});

test('cancellation clears locally even on network failure, and preparation never publishes another vehicle', async () => {
  const transport = {prepare: async () => status, status: async () => status, cancel: async () => {throw Error('offline');}};
  const view = await mount(transport);
  await act(async () => {await view.current().prepare(body);});
  assert.equal(view.current().status.generation, 'generation-a');
  await act(async () => {await view.current().cancel();});
  assert.equal(view.current().status, null);
  assert.match(view.current().error, /could not be confirmed/);
  transport.prepare = async () => ({...status, vehicle_id: 'foreign-vehicle'});
  await act(async () => {await view.current().prepare(body);});
  assert.equal(view.current().status, null);
});


test('double tapping preparation coalesces the pending client command', async () => {
  const pending = deferred();
  let calls = 0;
  const view = await mount({prepare: () => {calls++; return pending.promise;}, status: async () => status, cancel: async () => {}});
  let first;
  await act(async () => {first = view.current().prepare(body); void view.current().prepare(body);});
  assert.equal(calls, 1);
  await act(async () => {pending.resolve(status); await first;});
  assert.equal(view.current().status.generation, 'generation-a');
  assert.equal(view.current().preparing, false);
});
