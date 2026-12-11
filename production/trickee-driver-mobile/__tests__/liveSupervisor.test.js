import React from 'react';
import {act, create} from 'react-test-renderer';
import {LiveDataProvider, useLiveData} from '../src/context/LiveDataContext';
import {api, ApiError} from '../src/services/api';
import {
  startLiveMapSocket,
  stopLiveMapSocket,
} from '../src/services/liveMapSocket';

let mockSession;
let mockAppState;
let mockNetwork;
let mockSocket;
let mockSnapshotOnStart;
jest.mock('@react-native-async-storage/async-storage', () =>
  require('@react-native-async-storage/async-storage/jest/async-storage-mock'),
);
jest.mock('../src/context/AuthContext', () => ({useAuth: () => mockSession}));
jest.mock('../src/config', () => ({
  Features: {liveWebSocket: true},
  LIVE_POLL_INTERVAL_MS: 15000,
  LOCATION_PING_INTERVAL_MS: 60000,
}));
jest.mock('react-native', () => {
  const native = jest.requireActual('react-native');
  const appState = {
    currentState: 'active',
    addEventListener: (event, callback) => {
      mockAppState = callback;
      return {remove: () => {}};
    },
  };
  return new Proxy(native, {
    get: (target, key) =>
      key === 'AppState' ? appState : Reflect.get(target, key),
  });
});
jest.mock('@react-native-community/netinfo', () => ({
  addEventListener: callback => {
    mockNetwork = callback;
    callback({isConnected: true, isInternetReachable: true});
    return () => {};
  },
}));
jest.mock('../src/services/mobileLocation', () => ({
  postForegroundLocation: jest.fn(),
}));
jest.mock('../src/services/backgroundLocation', () => ({
  startBackgroundLocation: jest.fn(async () => {}),
  stopBackgroundLocation: jest.fn(async () => {}),
}));
jest.mock('../src/services/nativeQuickActions', () => ({
  consumePendingNativeQuickAction: jest.fn(async () => null),
  startNativeQuickAccessNotification: jest.fn(async () => {}),
  stopNativeQuickAccessNotification: jest.fn(),
  subscribeNativeQuickActions: jest.fn(() => ({remove: jest.fn()})),
}));
jest.mock('../src/services/liveMapSocket', () => ({
  startLiveMapSocket: jest.fn(options => {
    mockSocket = options;
    options.onConnectionChange?.(true);
    if (mockSnapshotOnStart) {
      options.onSnapshot({vehicle_points: []});
    }
  }),
  stopLiveMapSocket: jest.fn(),
}));
jest.mock('../src/services/api', () => ({
  api: {
    mobileMe: jest.fn(),
    mobileAlerts: jest.fn(async () => []),
    supervisorStatus: jest.fn(),
  },
  ApiError: class extends Error {
    constructor(message, status, data = null) {
      super(message);
      this.status = status;
      this.data = data;
      this.isAuth = status === 401 || status === 403;
    }
  },
}));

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
  estimated_soc_pct: 40,
  range_lower_km: 22,
  prediction_id: 'prediction-a',
  confidence: 'engineering_reserve',
  reason_codes: [],
  safety_revision: 4,
  safety_reviewed_at: null,
};
const fault = {
  mode: 'fault',
  vehicle_id: 'vehicle-a',
  can_authorize: false,
  decision_authorized: false,
  reason_codes: ['battery_fault_requires_review'],
  instruction:
    'Stop in a safe place and arrange a battery inspection before returning to service.',
};
const mobile = (account = 'account-a', vehicle = 'vehicle-a') => ({
  user: {id: account, full_name: account, role: 'driver'},
  driver: {id: `${account}-driver`, driver_code: 'DRV-A'},
  vehicle: {id: vehicle, vehicle_code: 'VEH-A', latest_dynamic_range_km: 120},
  latest_telemetry: {
    id: 'sample-a',
    driver_id: `${account}-driver`,
    vehicle_id: vehicle,
    soc: 40,
    speed: 0,
    lat: 10,
    lng: 76,
    recorded_at: '2026-12-09T09:00:00Z',
  },
  active_trip: null,
  active_waiting: null,
  active_charging: null,
});
const deferred = () => {
  let resolve;
  const promise = new Promise(done => {
    resolve = done;
  });
  return {promise, resolve};
};
let view;
let current;
function Capture() {
  current = useLiveData();
  return null;
}
const render = () => (
  <LiveDataProvider>
    <Capture />
  </LiveDataProvider>
);
const mount = async () =>
  act(async () => {
    view = create(render());
  });
beforeEach(() => {
  jest.useFakeTimers({now: origin});
  jest.clearAllMocks();
  mockSnapshotOnStart = true;
  mockSession = {
    token: 'token-a',
    user: mobile().user,
    sessionKey: {},
    isCurrentSession: key => key === mockSession.sessionKey,
    logout: jest.fn(),
    setUser: jest.fn(),
  };
  api.mobileMe.mockResolvedValue(mobile());
  api.supervisorStatus.mockResolvedValue(verified);
});
afterEach(() => {
  if (view) {
    act(() => view.unmount());
  }
  view = null;
  mockSocket = mockAppState = mockNetwork = null;
  jest.useRealTimers();
});

test('current vehicle status uses the accepted provider-free endpoint on one five-second cadence', async () => {
  await mount();
  expect(current.supervision?.mode).toBe('verified');
  expect(current.supervision.range_lower_km).toBe(22);
  expect(api.supervisorStatus).toHaveBeenCalledTimes(1);
  expect(api.supervisorStatus).toHaveBeenCalledWith(
    'token-a',
    'vehicle-a',
    expect.any(global.AbortSignal),
  );
  await act(async () => {
    jest.advanceTimersByTime(5000);
  });
  expect(api.supervisorStatus).toHaveBeenCalledTimes(2);
  expect(api.mobileMe).toHaveBeenCalledTimes(1);
});

test('a transport handshake without a current authorized full snapshot cannot start positive guidance', async () => {
  mockSnapshotOnStart = false;
  await mount();
  expect(current.supervision.mode).toBe('unavailable');
  expect(api.supervisorStatus).not.toHaveBeenCalled();
  await act(async () => mockSocket.onSnapshot({vehicle_points: []}));
  expect(api.supervisorStatus).toHaveBeenCalledTimes(1);
  expect(current.supervision.mode).toBe('verified');
});

test('backgrounding immediately withdraws reserve and closes only the live-view socket', async () => {
  await mount();
  expect(startLiveMapSocket).toHaveBeenCalled();
  await act(async () => mockAppState('background'));
  expect(stopLiveMapSocket).toHaveBeenCalled();
  expect(current.supervision?.mode).toBe('unavailable');
  expect(current.supervision.range_lower_km).toBeNull();
  const reads = api.supervisorStatus.mock.calls.length;
  await act(async () => {
    jest.advanceTimersByTime(30_000);
  });
  expect(api.supervisorStatus).toHaveBeenCalledTimes(reads);
});

test('disconnect retires an in-flight positive response before it can revive reserve', async () => {
  const pending = deferred();
  api.supervisorStatus.mockReturnValue(pending.promise);
  await mount();
  await act(async () => mockSocket.onConnectionChange?.(false));
  await act(async () => pending.resolve(verified));
  expect(current.supervision?.mode).toBe('unavailable');
  expect(current.supervision.range_lower_km).toBeNull();
});

test('offline withdrawal does not wait for another HTTP response or frame', async () => {
  await mount();
  expect(typeof mockNetwork).toBe('function');
  await act(async () =>
    mockNetwork({isConnected: false, isInternetReachable: false}),
  );
  expect(current.supervision?.mode).toBe('unavailable');
  expect(current.supervision.range_lower_km).toBeNull();
});

test('known fault 503 remains a stop-and-inspection state', async () => {
  api.supervisorStatus.mockRejectedValue(
    new ApiError(fault.instruction, 503, fault),
  );
  await mount();
  expect(current.supervision?.mode).toBe('fault');
  expect(current.supervision.instruction).toBe(fault.instruction);
  expect(current.supervision.can_authorize).toBe(false);
});

test('known fault withdrawal resumes bounded current status checks and clears only after fresh reviewed state', async () => {
  await mount();
  await act(async () => current.withdrawSupervision('known_fault', fault));
  expect(current.supervision.mode).toBe('fault');
  api.supervisorStatus.mockResolvedValue({
    ...verified,
    safety_revision: 5,
    safety_reviewed_at: '2026-12-09T09:00:04Z',
    evaluated_at: '2026-12-09T09:00:05Z',
    expires_at: '2026-12-09T09:00:20Z',
  });
  await act(async () => jest.advanceTimersByTime(4999));
  expect(current.supervision.mode).toBe('fault');
  await act(async () => jest.advanceTimersByTime(1));
  expect(api.supervisorStatus).toHaveBeenCalledTimes(2);
  expect(current.supervision.mode).toBe('verified');
  expect(current.supervision.safety_revision).toBe(5);
});

test('a previous account status response cannot populate the next account vehicle', async () => {
  const old = deferred();
  api.supervisorStatus
    .mockReturnValueOnce(old.promise)
    .mockResolvedValue({...verified, vehicle_id: 'vehicle-b'});
  await mount();
  mockSession = {
    ...mockSession,
    token: 'token-b',
    user: mobile('account-b', 'vehicle-b').user,
    sessionKey: {},
  };
  api.mobileMe.mockResolvedValue(mobile('account-b', 'vehicle-b'));
  await act(async () => {
    view.update(render());
  });
  await act(async () => old.resolve(verified));
  expect(current.supervision?.vehicle_id).toBe('vehicle-b');
  expect(current.supervision.range_lower_km).toBe(22);
});
