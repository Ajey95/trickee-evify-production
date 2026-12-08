import assert from "node:assert/strict";
import test from "node:test";

const decisions = await import("../lib/decision-run-cache.mjs").catch(() => ({}));

test("a partial retry reuses successful decisions and executes only the failed request", async () => {
  assert.equal(typeof decisions.createDecisionRunCache, "function");
  assert.equal(typeof decisions.runCachedDecisionSteps, "function");

  const cache = decisions.createDecisionRunCache();
  const attempts = { wait: 0, order: 0, charging: 0 };
  const steps = () => [
    {
      id: "wait",
      payload: { prep_min: 8, driver_location: { lng: 72.8, lat: 21.1 } },
      run: async () => {
        attempts.wait += 1;
        return { success: true, data: { estimated_wait_min: 11 } };
      },
    },
    {
      id: "order",
      payload: { order: { order_id: "ORDER-7" }, available_drivers: [{ driver_id: "D-1" }] },
      run: async () => {
        attempts.order += 1;
        return attempts.order === 1
          ? { success: false, data: null, error: "Assignment service unavailable" }
          : { success: true, data: { assigned_driver_id: "D-1" } };
      },
    },
    {
      id: "charging",
      payload: { driver: { driver_id: "D-1" }, order: { order_id: "ORDER-7" } },
      run: async () => {
        attempts.charging += 1;
        return { success: true, data: { chosen_option: "continue" } };
      },
    },
  ];

  const first = await decisions.runCachedDecisionSteps(cache, steps());
  assert.deepEqual(attempts, { wait: 1, order: 1, charging: 1 });
  assert.equal(first.wait.result.success, true);
  assert.equal(first.order.result.success, false);
  assert.equal(first.charging.result.success, true);

  const retry = await decisions.runCachedDecisionSteps(cache, steps());
  assert.deepEqual(attempts, { wait: 1, order: 2, charging: 1 });
  assert.equal(retry.wait.cached, true);
  assert.equal(retry.wait.result.data.estimated_wait_min, 11);
  assert.equal(retry.order.cached, false);
  assert.equal(retry.order.result.data.assigned_driver_id, "D-1");
  assert.equal(retry.charging.cached, true);
  assert.equal(retry.charging.result.data.chosen_option, "continue");
});

test("cache identity uses the exact request content independent of object insertion order", async () => {
  assert.equal(typeof decisions.createDecisionRunCache, "function");
  assert.equal(typeof decisions.runCachedDecisionSteps, "function");

  const cache = decisions.createDecisionRunCache();
  let attempts = 0;
  const execute = (payload) => decisions.runCachedDecisionSteps(cache, [{
    id: "wait",
    payload,
    run: async () => {
      attempts += 1;
      return { success: true, data: { attempt: attempts } };
    },
  }]);

  await execute({ location: { lat: 21.1, lng: 72.8 }, prep_min: 8 });
  const reordered = await execute({ prep_min: 8, location: { lng: 72.8, lat: 21.1 } });
  const changed = await execute({ prep_min: 9, location: { lng: 72.8, lat: 21.1 } });

  assert.equal(attempts, 2);
  assert.equal(reordered.wait.cached, true);
  assert.equal(reordered.wait.result.data.attempt, 1);
  assert.equal(changed.wait.cached, false);
  assert.equal(changed.wait.result.data.attempt, 2);
});

const supervision = {
  vehicle_id: 'vehicle-a', policy_version: 'ev-supervisor-v1', mode: 'verified', source: 'v4.1', can_authorize: true,
  evaluated_at: '2026-12-09T09:00:00Z', expires_at: '2026-12-09T09:00:15Z', input_end_at: '2026-12-09T09:00:00Z',
  bms_observed_at: '2026-12-09T09:00:00Z', estimated_soc_pct: 40, range_lower_km: 22, prediction_id: 'prediction-a',
  confidence: 'engineering_reserve', reason_codes: [], safety_revision: 4, safety_reviewed_at: null,
};

test('successful guarded decisions are not reused after their actual supervisor expiry', async context => {
  context.mock.timers.enable({ apis: ['Date'], now: Date.parse('2026-12-09T09:00:00Z') });
  const cache = decisions.createDecisionRunCache();
  let calls = 0;
  const steps = [{ id: 'charging', payload: { driver: { driver_id: 'driver-a' } }, run: async () => {
    calls++;
    return { success: true, data: { decision_authorized: true, action: 'continue_delivery', supervision: calls === 1 ? supervision : { ...supervision, evaluated_at: '2026-12-09T09:00:16Z', expires_at: '2026-12-09T09:00:31Z' } } };
  } }];
  await decisions.runCachedDecisionSteps(cache, steps);
  context.mock.timers.setTime(Date.parse('2026-12-09T09:00:16Z'));
  const next = await decisions.runCachedDecisionSteps(cache, steps);
  assert.equal(calls, 2);
  assert.equal(next.charging.cached, false);
});

test('clearing a decision generation rejects a late old result instead of restoring its cache', async () => {
  const cache = decisions.createDecisionRunCache();
  let finish;
  const pending = decisions.runCachedDecisionSteps(cache, [{ id: 'charging', payload: { driver: { driver_id: 'driver-a' } }, run: () => new Promise(resolve => { finish = resolve; }) }]);
  cache.clear();
  finish({ success: true, data: { decision_authorized: true, supervision } });
  const result = await pending;
  assert.equal(result.charging.result.success, false);
  assert.equal(cache.size, 0);
});
