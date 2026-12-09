import assert from 'node:assert/strict';
import test from 'node:test';
import { supervisorModuleLoader } from './supervisor-module-loader.mjs';

const origin = Date.parse('2026-12-09T09:00:00Z');
const verified = {
  vehicle_id: 'vehicle-a', policy_version: 'ev-supervisor-v1',
  mode: 'verified', source: 'v4.1', can_authorize: true,
  evaluated_at: '2026-12-09T09:00:00Z', expires_at: '2026-12-09T09:00:15Z',
  input_end_at: '2026-12-09T09:00:00Z', bms_observed_at: '2026-12-09T09:00:00Z',
  estimated_soc_pct: 41, range_lower_km: 22, prediction_id: 'prediction-a',
  confidence: 'engineering_reserve', reason_codes: [], safety_revision: 4,
  safety_reviewed_at: null,
};
const fault = {
  mode: 'fault', vehicle_id: 'vehicle-a', can_authorize: false,
  decision_authorized: false, reason_codes: ['battery_fault_requires_review'],
  instruction: 'Stop in a safe place and arrange a battery inspection before returning to service.',
};

function runtime() {
  let wall = origin, mono = 0, serial = 0;
  const timers = new Map(), changes = [];
  const load = supervisorModuleLoader({
      Date: class extends Date { static now() { return wall; } },
      performance: { now: () => mono },
      setTimeout: (run, delay) => { const id = ++serial; timers.set(id, { run, at: mono + delay }); return id; },
      clearTimeout: id => timers.delete(id),
  });
  const exports = load(new URL('../lib/supervisor-state.ts', import.meta.url));
  assert.equal(typeof exports.createSupervisorState, 'function');
  const state = exports.createSupervisorState({
    wallNow: () => wall, monotonicNow: () => mono, onChange: value => changes.push(value),
  });
  state.activate('environment-a/account-a/vehicle-a', 'vehicle-a');
  const advance = milliseconds => {
    const target = mono + milliseconds;
    while (true) {
      const due = [...timers.entries()].filter(([, timer]) => timer.at <= target).sort((a, b) => a[1].at - b[1].at)[0];
      if (!due) break;
      wall += due[1].at - mono;
      mono = due[1].at;
      timers.delete(due[0]);
      due[1].run();
    }
    wall += target - mono;
    mono = target;
  };
  return { state, changes, advance, wall: value => { wall = value; } };
}

test('both platform adapters share the exact core factory and decoder while withdrawal buses stay local', () => {
  const load = supervisorModuleLoader();
  const browser = load(new URL('../lib/supervisor-state.ts', import.meta.url));
  const native = load(new URL('../../trickee-driver-mobile/src/services/supervisorState.ts', import.meta.url));
  assert.equal(browser.createSupervisorState, native.createSupervisorState);
  assert.equal(browser.normalizeKnownSupervisorFault, native.normalizeKnownSupervisorFault);
  const shared = load(new URL('../product/supervisor-core.ts', import.meta.url));
  assert.equal(browser.createSupervisorState, shared.createSupervisorState);
  assert.equal(browser.normalizeKnownSupervisorFault, shared.normalizeKnownSupervisorFault);
  let browserCalls = 0, nativeCalls = 0;
  const stopBrowser = browser.subscribeOperationalWithdrawals(() => browserCalls++);
  const stopNative = native.subscribeOperationalWithdrawals(() => nativeCalls++);
  browser.withdrawOperationalGuidance('disconnected');
  assert.equal(browserCalls, 1);
  assert.equal(nativeCalls, 0);
  native.notifyOperationalSnapshot();
  assert.equal(browserCalls, 1);
  assert.equal(nativeCalls, 1);
  stopBrowser(); stopNative();
});

test('selected vehicle reserve expires on a timer without another frame', () => {
  const { state, changes, advance } = runtime();
  const request = state.begin();
  advance(500);
  state.receive(request, verified);
  assert.equal(state.current().range_lower_km, 22);
  advance(14_500);
  assert.equal(state.current().can_authorize, false);
  assert.equal(state.current().range_lower_km, null);
  assert.equal(changes.at(-1).mode, 'unavailable');
  state.dispose();
});

test('uncertain wall clocks cannot lengthen the server evaluation window', () => {
  for (const rollbackAfterReceipt of [false, true]) {
    const { state, advance, wall } = runtime();
    if (!rollbackAfterReceipt) wall(origin - 3_600_000);
    state.receive(state.begin(), verified);
    advance(5000);
    if (rollbackAfterReceipt) wall(origin - 3_600_000);
    advance(10_000);
    assert.equal(state.current().can_authorize, false);
    assert.equal(state.current().range_lower_km, null);
    state.dispose();
  }
});

test('late old requests cannot undo fault, expiry, disconnect or account withdrawal', () => {
  for (const reason of ['known_fault', 'expired', 'disconnected', 'account_changed']) {
    const { state, advance } = runtime();
    const old = state.begin();
    state.withdraw(reason, reason === 'known_fault' ? fault : undefined);
    state.receive(old, verified);
    advance(60_000);
    assert.equal(state.current().can_authorize, false);
    assert.equal(state.current().range_lower_km, null);
    if (reason === 'known_fault') assert.equal(state.current().instruction, fault.instruction);
    state.dispose();
  }
});

test('a response evaluated for another selected vehicle supplies no reserve', () => {
  const { state, changes } = runtime();
  state.activate('environment-a/account-a/vehicle-b', 'vehicle-b');
  state.receive(state.begin(), verified);
  assert.equal(state.current().range_lower_km, null);
  assert.equal(changes.some(value => value.can_authorize), false);
  state.dispose();
});

test('a documented fault without a vehicle selector still withdraws the current reserve and preserves inspection guidance', () => {
  const { state } = runtime();
  state.receive(state.begin(), verified);
  state.withdraw('known_fault', { ...fault, vehicle_id: null });
  assert.equal(state.current().mode, 'fault');
  assert.equal(state.current().range_lower_km, null);
  assert.equal(state.current().instruction, fault.instruction);
  state.dispose();
});

test('GPS fallback remains informational, and unrecognized source never authorizes', () => {
  const { state, advance } = runtime();
  state.receive(state.begin(), { ...verified, mode: 'estimated', source: 'gps_vehicle_baseline', can_authorize: false, confidence: 'heuristic_unvalidated', reason_codes: ['fallback_informational_only'] });
  assert.equal(state.current().mode, 'estimated');
  assert.equal(state.current().can_authorize, false);
  assert.equal(state.current().range_lower_km, 22);
  advance(15_000);
  assert.equal(state.current().range_lower_km, null);
  state.receive(state.begin(), { ...verified, source: 'unknown-provider' });
  assert.equal(state.current().can_authorize, false);
  state.dispose();
});
