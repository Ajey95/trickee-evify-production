import {api, ApiError} from '../src/services/api';

jest.mock('../src/config', () => ({
  API_BASE_URL: 'https://example.test/api/v1',
  REQUEST_TIMEOUT_MS: 12000,
}));

const instruction =
  'Stop in a safe place and arrange a battery inspection before returning to service.';
const fault = {
  mode: 'fault',
  vehicle_id: 'vehicle-a',
  can_authorize: false,
  decision_authorized: false,
  reason_codes: ['battery_fault_requires_review'],
  instruction,
};
let originalFetch;
beforeEach(() => {
  originalFetch = global.fetch;
});
afterEach(() => {
  global.fetch = originalFetch;
});
const reply = (data, status = 503) => ({
  ok: status < 400,
  status,
  json: async () => data,
});

test('the operational adapter preserves the bounded known-fault 503 without success', async () => {
  global.fetch = jest.fn(async () =>
    reply({
      success: false,
      data: {...fault, raw_debug: 'private-credential'},
      error: 'decision_deadline_exceeded',
      message: instruction,
    }),
  );
  const error = await api.mobileMe('ordinary-bearer').catch(value => value);
  expect(error).toBeInstanceOf(ApiError);
  expect(error.status).toBe(503);
  expect(error.data).toEqual(fault);
  expect(error.message).toBe(instruction);
  expect(JSON.stringify(error)).not.toContain('private-credential');
});

test('an arbitrary 503 payload cannot become retained operational guidance', async () => {
  global.fetch = jest.fn(async () =>
    reply({success: false, data: {mode: 'verified', can_authorize: true}}),
  );
  const error = await api.mobileMe('ordinary-bearer').catch(value => value);
  expect(error.status).toBe(503);
  expect(error.data).toBeNull();
});

test('a fault-shaped payload with positive authorization is rejected', async () => {
  global.fetch = jest.fn(async () =>
    reply({success: false, data: {...fault, can_authorize: true}}),
  );
  const error = await api.mobileMe('ordinary-bearer').catch(value => value);
  expect(error.data).toBeNull();
});

test('current vehicle status reaches the accepted provider-free GET endpoint', async () => {
  global.fetch = jest.fn(async () =>
    reply(
      {
        success: true,
        data: {
          vehicle_id: 'vehicle-a',
          policy_version: 'ev-supervisor-v1',
          mode: 'unavailable',
          source: null,
          can_authorize: false,
          evaluated_at: '2026-12-09T09:00:00Z',
          expires_at: '2026-12-09T09:00:00Z',
          input_end_at: null,
          estimated_soc_pct: null,
          range_lower_km: null,
          prediction_id: null,
          confidence: 'unavailable',
          reason_codes: ['no_verified_prediction'],
        },
      },
      200,
    ),
  );
  expect(typeof api.supervisorStatus).toBe('function');
  await api.supervisorStatus('ordinary-bearer', 'vehicle-a');
  expect(global.fetch).toHaveBeenCalledWith(
    'https://example.test/api/v1/predictions/vehicle-a/status',
    expect.objectContaining({
      method: 'GET',
      headers: expect.objectContaining({
        Authorization: 'Bearer ordinary-bearer',
      }),
    }),
  );
});
