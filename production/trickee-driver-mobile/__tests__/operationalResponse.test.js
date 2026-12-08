import React from 'react';
import {act, create} from 'react-test-renderer';
import {useOperationalResponse} from '../src/hooks/useOperationalResponse';
import {ApiError} from '../src/services/api';

const origin = Date.parse('2026-12-09T09:00:00Z');
let mockAuth, mockLive, probe, view;
jest.mock('../src/context/AuthContext', () => ({useAuth: () => mockAuth}));
jest.mock('../src/context/LiveDataContext', () => ({
  useLiveData: () => mockLive,
}));
const supervision = {
  vehicle_id: 'vehicle-a',
  policy_version: 'ev-supervisor-v1',
  mode: 'verified',
  source: 'v4.1',
  can_authorize: true,
  evaluated_at: '2026-12-09T09:00:00Z',
  expires_at: '2026-12-09T09:00:15Z',
  estimated_soc_pct: 40,
  range_lower_km: 22,
  confidence: 'engineering_reserve',
  safety_revision: 4,
  reason_codes: [],
};
const data = {supervision, recommended_charger: {name: 'Old charger'}};
function Probe({scope = 'journey-a', vehicle = 'vehicle-a'}) {
  probe = useOperationalResponse(scope, vehicle);
  return null;
}
beforeEach(() => {
  jest.useFakeTimers({now: origin});
  const key = {};
  mockAuth = {
    token: 'test-only-a',
    sessionKey: key,
    isCurrentSession: candidate => candidate === mockAuth.sessionKey,
  };
  mockLive = {supervision, withdrawSupervision: jest.fn()};
});
afterEach(() => {
  if (view) {
    act(() => view.unmount());
  }
  view = null;
  jest.useRealTimers();
});
const mount = () =>
  act(() => {
    view = create(<Probe />);
  });
const begin = () => {
  let ticket;
  act(() => {
    ticket = probe.begin();
  });
  return ticket;
};

test('a mounted decision response expires without another frame or HTTP result', () => {
  mount();
  const ticket = begin();
  act(() => probe.receive(ticket, data));
  expect(probe.data?.recommended_charger.name).toBe('Old charger');
  act(() => jest.advanceTimersByTime(15_000));
  expect(probe.data).toBeNull();
});

test('a changed journey or asset rejects its delayed prior response', () => {
  mount();
  const ticket = begin();
  act(() => view.update(<Probe scope="journey-b" vehicle="vehicle-b" />));
  act(() => probe.receive(ticket, data));
  expect(probe.data).toBeNull();
});

test('a changed account generation rejects its delayed prior response', () => {
  mount();
  const ticket = begin();
  mockAuth = {...mockAuth, token: 'test-only-b', sessionKey: {}};
  act(() => view.update(<Probe />));
  act(() => probe.receive(ticket, data));
  expect(probe.data).toBeNull();
});

test('new current model input retires a prior response and its pending request even at the same safety revision', () => {
  mount();
  const ticket = begin();
  act(() => probe.receive(ticket, data));
  const old = begin();
  mockLive = {
    ...mockLive,
    supervision: {
      ...supervision,
      input_end_at: '2026-12-09T09:00:01Z',
      prediction_id: 'new-prediction',
    },
  };
  act(() => view.update(<Probe />));
  act(() => probe.receive(old, data));
  expect(probe.data).toBeNull();
});

test('known fault preserves inspection instruction and retires the previous request', () => {
  mount();
  const ticket = begin();
  const fault = {
    mode: 'fault',
    vehicle_id: 'vehicle-a',
    can_authorize: false,
    decision_authorized: false,
    reason_codes: ['battery_fault_requires_review'],
    instruction:
      'Stop in a safe place and arrange a battery inspection before returning to service.',
  };
  act(() => probe.fail(ticket, new ApiError('Unavailable', 503, fault)));
  act(() => probe.receive(ticket, data));
  expect(probe.data).toBeNull();
  expect(probe.error).toContain('Stop in a safe place');
  expect(mockLive.withdrawSupervision).toHaveBeenCalledWith(
    'known_fault',
    fault,
  );
});

test('an unsupported response withdraws and reports unavailable instead of silently showing no result', () => {
  mount();
  const ticket = begin();
  act(() =>
    probe.receive(ticket, {recommended_charger: {name: 'Unqualified charger'}}),
  );
  expect(probe.data).toBeNull();
  expect(probe.error).toMatch(/unavailable/i);
});

test('an informational GPS baseline cannot carry a positive operational authorization claim', () => {
  mount();
  const ticket = begin();
  act(() =>
    probe.receive(ticket, {
      ...data,
      decision_authorized: true,
      supervision: {
        ...supervision,
        mode: 'estimated',
        source: 'gps_vehicle_baseline',
        can_authorize: false,
        confidence: 'heuristic_unvalidated',
      },
    }),
  );
  expect(probe.data).toBeNull();
  expect(probe.error).toMatch(/unavailable/i);
});

test('a current known fault without vehicle selector also withdraws shared current supervision', () => {
  mount();
  const ticket = begin();
  const fault = {
    mode: 'fault',
    vehicle_id: null,
    can_authorize: false,
    decision_authorized: false,
    reason_codes: ['battery_fault_requires_review'],
    instruction:
      'Stop in a safe place and arrange a battery inspection before returning to service.',
  };
  act(() => probe.fail(ticket, new ApiError('Unavailable', 503, fault)));
  expect(probe.supervision?.mode).toBe('fault');
  expect(mockLive.withdrawSupervision).toHaveBeenCalledWith(
    'known_fault',
    fault,
  );
});

test('an old request fault cannot overwrite a newer current response in the same mounted scope', () => {
  mount();
  const old = begin();
  const latest = begin();
  act(() => probe.receive(latest, data));
  const fault = {
    mode: 'fault',
    vehicle_id: 'vehicle-a',
    can_authorize: false,
    decision_authorized: false,
    reason_codes: ['battery_fault_requires_review'],
    instruction:
      'Stop in a safe place and arrange a battery inspection before returning to service.',
  };
  act(() =>
    probe.fail(old, new ApiError('Retired request failure', 503, fault)),
  );
  expect(probe.data?.recommended_charger.name).toBe('Old charger');
  expect(mockLive.withdrawSupervision).not.toHaveBeenCalled();
});
