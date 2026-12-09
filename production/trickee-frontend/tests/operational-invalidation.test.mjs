import assert from 'node:assert/strict';
import test from 'node:test';
import { supervisorModuleLoader } from './supervisor-module-loader.mjs';

const event = (revision = 4, reason = 'battery_fault_requires_review') => ({
  version: 1, vehicle_id: 'vehicle-a', driver_id: 'driver-a', safety_revision: revision,
  reason, invalidate: true, delivery_kind: 'durable_latch_publish',
});
function core() {
  return supervisorModuleLoader()(new URL('../product/supervisor-core.ts', import.meta.url));
}

test('stream revisions are scoped, strictly decoded, deduplicated and retained for later consumers', () => {
  const shared = core();
  assert.equal(typeof shared.createOperationalInvalidations, 'function');
  const revisions = shared.createOperationalInvalidations();
  assert.equal(revisions.accept(event(), 'other-driver'), null);
  for (const invalid of [null, [], {...event(), version: 2}, {...event(), invalidate: false},
    {...event(), safety_revision: -1}, {...event(), safety_revision: 1.5},
    {...event(), reason: 'arbitrary_instruction'}, {...event(), vehicle_id: ''}]) {
    assert.equal(revisions.accept(invalid), null);
  }
  const fault = revisions.accept(event(), 'driver-a', 'vehicle-a');
  assert.equal(fault.fault.instruction, shared.FAULT_INSTRUCTION);
  assert.equal(revisions.revision('vehicle-a'), 4);
  assert.equal(revisions.accept(event()), null);
  assert.equal(revisions.accept(event(3)), null);
  assert.equal(revisions.accept(event(5, 'current_status_required')).fault, undefined);
  assert.equal(revisions.revision('vehicle-a'), 5);
  revisions.clear();
  assert.equal(revisions.revision('vehicle-a'), -1);
});

test('a fault retires an in-flight positive; only a current revision can restore guidance', () => {
  const shared = core();
  const now = Date.now();
  const machine = shared.createSupervisorState({onChange() {}});
  machine.activate('scope', 'vehicle-a');
  assert.equal(typeof machine.invalidate, 'function');
  const positive = {
    vehicle_id: 'vehicle-a', mode: 'verified', source: 'v4.1', can_authorize: true,
    confidence: 'engineering_reserve', policy_version: 'ev-supervisor-v1',
    range_lower_km: 22, estimated_soc_pct: 70, safety_revision: 3,
    evaluated_at: new Date(now).toISOString(), expires_at: new Date(now + 15000).toISOString(),
  };
  const pending = machine.begin();
  machine.invalidate(4, {mode: 'fault', vehicle_id: 'vehicle-a', can_authorize: false,
    decision_authorized: false, reason_codes: ['battery_fault_requires_review'], instruction: shared.FAULT_INSTRUCTION});
  machine.receive(pending, positive);
  assert.equal(machine.current().mode, 'fault');
  machine.receive(machine.begin(), positive);
  assert.notEqual(machine.current().mode, 'verified');
  machine.receive(machine.begin(), {...positive, safety_revision: undefined});
  assert.notEqual(machine.current().mode, 'verified');
  machine.invalidate(5);
  machine.receive(machine.begin(), {...positive, safety_revision: 5});
  assert.equal(machine.current().mode, 'verified');
  machine.invalidate(5);
  assert.equal(machine.current().mode, 'verified', 'equal snapshot revision must not repeatedly withdraw a fresh response');
  machine.dispose();
  const later = shared.createSupervisorState({onChange() {}});
  later.activate('same-scope-new-view', 'vehicle-a', 5);
  later.receive(later.begin(), positive);
  assert.notEqual(later.current().mode, 'verified');
  later.dispose();
});
