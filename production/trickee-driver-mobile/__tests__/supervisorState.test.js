import fs from 'fs';
import path from 'path';

const implementation = path.join(
  __dirname,
  '../src/services/supervisorState.ts',
);
// The initial red run must report the missing state boundary as an assertion;
// once present, loading errors propagate and cannot be mistaken for that red.
const stateModule = fs.existsSync(implementation)
  ? require('../src/services/supervisorState')
  : {};
const origin = Date.parse('2026-12-09T09:00:00Z');
const verified = {
  vehicle_id: 'vehicle-a',
  policy_version: 'ev-supervisor-v1',
  mode: 'verified',
  source: 'v4.1',
  can_authorize: true,
  evaluated_at: '2026-12-09T09:00:00Z',
  expires_at: '2026-12-09T09:00:15Z',
  input_end_at: '2026-12-09T09:00:00Z',
  bms_observed_at: '2026-12-09T09:00:00Z',
  estimated_soc_pct: 41,
  range_lower_km: 22,
  prediction_id: 'prediction-a',
  confidence: 'engineering_reserve',
  reason_codes: [],
  safety_revision: 4,
  safety_reviewed_at: null,
};
const knownFault = {
  mode: 'fault',
  vehicle_id: 'vehicle-a',
  can_authorize: false,
  decision_authorized: false,
  reason_codes: ['battery_fault_requires_review'],
  instruction:
    'Stop in a safe place and arrange a battery inspection before returning to service.',
};
let state;
let changes;
beforeEach(() => {
  jest.useFakeTimers({now: origin});
  changes = [];
});
afterEach(() => {
  state?.dispose();
  state = null;
  jest.useRealTimers();
});
function create() {
  expect(typeof stateModule.createSupervisorState).toBe('function');
  state = stateModule.createSupervisorState({
    wallNow: () => Date.now(),
    monotonicNow: () => global.performance.now(),
    onChange: value => changes.push(value),
  });
  state.activate('environment-a/account-a/vehicle-a', 'vehicle-a');
  return state;
}

test('native adapter exposes the packaged shared factory and fault decoder', () => {
  const shared = require('@trickee/driver-product/supervisor-core');
  expect(stateModule.createSupervisorState).toBe(shared.createSupervisorState);
  expect(stateModule.normalizeKnownSupervisorFault).toBe(
    shared.normalizeKnownSupervisorFault,
  );
});

test('positive reserve expires without another response or frame', () => {
  create();
  const request = state.begin();
  jest.advanceTimersByTime(500);
  state.receive(request, verified);
  expect(state.current().range_lower_km).toBe(22);
  jest.advanceTimersByTime(14_500);
  expect(state.current().can_authorize).toBe(false);
  expect(state.current().range_lower_km).toBeNull();
  expect(changes.at(-1).mode).toBe('unavailable');
});

test('a client clock behind the server cannot extend the evaluated-to-expiry lifetime', () => {
  jest.setSystemTime(origin - 3_600_000);
  create();
  const request = state.begin();
  state.receive(request, verified);
  jest.advanceTimersByTime(15_000);
  expect(state.current().can_authorize).toBe(false);
  expect(state.current().range_lower_km).toBeNull();
});

test('wall-clock rollback after receipt cannot extend a positive permit', () => {
  create();
  state.receive(state.begin(), verified);
  jest.advanceTimersByTime(5_000);
  jest.setSystemTime(origin - 3_600_000);
  jest.advanceTimersByTime(10_000);
  expect(state.current().can_authorize).toBe(false);
});

test('a slow old response arriving beyond its validity never publishes reserve', () => {
  create();
  const request = state.begin();
  jest.advanceTimersByTime(15_001);
  state.receive(request, verified);
  expect(changes.some(value => value.can_authorize)).toBe(false);
  expect(state.current().range_lower_km).toBeNull();
});

test('known fault withdrawal survives a late older positive response and timer', () => {
  create();
  const request = state.begin();
  state.withdraw('known_fault', knownFault);
  state.receive(request, verified);
  jest.advanceTimersByTime(60_000);
  expect(state.current().mode).toBe('fault');
  expect(state.current().can_authorize).toBe(false);
  expect(state.current().instruction).toBe(knownFault.instruction);
  expect(changes.some(value => value.can_authorize)).toBe(false);
});

test('disconnect clears a current reserve and rejects a queued reply without another frame', () => {
  create();
  state.receive(state.begin(), verified);
  const queued = state.begin();
  state.withdraw('disconnected');
  state.receive(queued, verified);
  expect(state.current().can_authorize).toBe(false);
  expect(state.current().range_lower_km).toBeNull();
});

test('a documented fault with no vehicle selector withdraws reserve and preserves inspection guidance', () => {
  create();
  state.receive(state.begin(), verified);
  state.withdraw('known_fault', {...knownFault, vehicle_id: null});
  expect(state.current().mode).toBe('fault');
  expect(state.current().range_lower_km).toBeNull();
  expect(state.current().instruction).toBe(knownFault.instruction);
});

test('account, environment and vehicle generations cannot revive each other', () => {
  create();
  const previous = state.begin();
  state.activate('environment-b/account-b/vehicle-b', 'vehicle-b');
  state.receive(previous, verified);
  expect(state.current().can_authorize).toBe(false);
  const current = state.begin();
  state.receive(current, verified);
  expect(state.current().can_authorize).toBe(false);
  expect(state.current().range_lower_km).toBeNull();
});

test('GPS baseline remains informational and its estimate expires', () => {
  create();
  state.receive(state.begin(), {
    ...verified,
    mode: 'estimated',
    source: 'gps_vehicle_baseline',
    can_authorize: false,
    confidence: 'heuristic_unvalidated',
    reason_codes: ['fallback_informational_only'],
  });
  expect(state.current().mode).toBe('estimated');
  expect(state.current().can_authorize).toBe(false);
  expect(state.current().range_lower_km).toBe(22);
  jest.advanceTimersByTime(15_000);
  expect(state.current().range_lower_km).toBeNull();
});

test.each([
  {expires_at: null},
  {evaluated_at: null},
  {source: 'unknown-provider'},
  {mode: 'estimated', source: 'gps_vehicle_baseline', can_authorize: true},
])('unsupported or incomplete supervision cannot approve: %p', override => {
  create();
  state.receive(state.begin(), {...verified, ...override});
  expect(state.current().can_authorize).toBe(false);
  expect(state.current().range_lower_km).toBeNull();
});
