import React from 'react';
import {act, create} from 'react-test-renderer';
import {AuthProvider, useAuth} from '../src/context/AuthContext';
import {LiveDataProvider, useLiveData} from '../src/context/LiveDataContext';
import {api} from '../src/services/api';
import {Features} from '../src/config';
import {subscribeNativeQuickActions} from '../src/services/nativeQuickActions';
import {startLiveMapSocket} from '../src/services/liveMapSocket';
import {postForegroundLocation} from '../src/services/mobileLocation';

const mockStartStorage = new Map();
jest.mock('@react-native-community/netinfo', () => ({
  addEventListener: callback => {
    callback({isConnected: true, isInternetReachable: true});
    return () => {};
  },
}));
jest.mock('@react-native-async-storage/async-storage', () => ({
  getItem: jest.fn(async key => mockStartStorage.get(key) ?? null),
  setItem: jest.fn(async (key, value) => mockStartStorage.set(key, value)),
  removeItem: jest.fn(async key => mockStartStorage.delete(key)),
  multiGet: jest.fn(async keys => keys.map(key => [key, null])),
  multiRemove: jest.fn(async () => {}),
}));
jest.mock('react-native-keychain', () => ({
  ACCESSIBLE: {WHEN_UNLOCKED_THIS_DEVICE_ONLY: 'device-only'},
  getGenericPassword: jest.fn(async () => false),
  setGenericPassword: jest.fn(async () => true),
  resetGenericPassword: jest.fn(async () => true),
}));
jest.mock('../src/config', () => ({
  Features: {},
  LIVE_POLL_INTERVAL_MS: 15_000,
  LOCATION_PING_INTERVAL_MS: 60_000,
}));
jest.mock('../src/services/mobileLocation', () => ({
  startRoadPositionTracking: jest.fn(() => () => {}),
  postForegroundLocation: jest.fn(),
}));
jest.mock('../src/services/backgroundLocation', () => ({
  startBackgroundLocation: jest.fn(async () => {}),
  stopBackgroundLocation: jest.fn(async () => {}),
}));
jest.mock('../src/services/liveMapSocket', () => ({
  startLiveMapSocket: jest.fn(),
  stopLiveMapSocket: jest.fn(),
}));
jest.mock('../src/services/nativeQuickActions', () => ({
  consumePendingNativeQuickAction: jest.fn(async () => null),
  startNativeQuickAccessNotification: jest.fn(async () => {}),
  stopNativeQuickAccessNotification: jest.fn(),
  subscribeNativeQuickActions: jest.fn(() => ({remove: jest.fn()})),
}));
jest.mock('../src/services/api', () => ({
  api: {
    login: jest.fn(),
    mobileMe: jest.fn(),
    startCharging: jest.fn(),
    chargingSubmission: jest.fn(),
    mobileAlerts: jest.fn(async () => []),
    supervisorStatus: jest.fn(async (token, vehicleId) => ({
      vehicle_id: vehicleId,
      policy_version: 'ev-supervisor-v1',
      mode: 'unavailable',
      source: null,
      can_authorize: false,
      range_lower_km: null,
      estimated_soc_pct: null,
      evaluated_at: '2026-12-09T09:00:00Z',
      expires_at: '2026-12-09T09:00:00Z',
      input_end_at: null,
      prediction_id: null,
      confidence: 'unavailable',
      reason_codes: ['no_verified_prediction'],
    })),
  },
  ApiError: class extends Error {},
}));

function deferred() {
  let resolve;
  const promise = new Promise(done => {
    resolve = done;
  });
  return {promise, resolve};
}

const id = name => ({
  id: name,
  full_name: name,
  email: `${name}@example.test`,
  role: 'driver',
});
const mobile = name => ({
  user: id(name),
  driver: {id: `${name}-driver`},
  vehicle: null,
});
const assigned = (driver, vehicle) => ({
  ...mobile('driver-a'),
  driver: {id: driver},
  vehicle: {id: vehicle},
});
const fix = (lat, captured, driver = 'driver-1', vehicle = 'car-a') => ({
  driver_id: driver,
  vehicle_id: vehicle,
  lat,
  lng: 76.28,
  captured_at: new Date(captured).toISOString(),
});
let current;
beforeEach(() => {
  jest.clearAllMocks();
  mockStartStorage.clear();
});
function Capture() {
  const auth = useAuth();
  const live = useLiveData();
  current = {auth, live};
  return null;
}

describe('foreground fixes across live polls', () => {
  let view;
  const origin = Date.parse('2026-12-07T09:00:00Z');
  async function poll(milliseconds) {
    await act(async () => {
      jest.advanceTimersByTime(milliseconds);
    });
  }
  beforeEach(async () => {
    jest.useFakeTimers({now: origin});
    Features.foregroundLocationPings = true;
    api.login.mockResolvedValue({
      access_token: 'token-a',
      user: id('driver-a'),
    });
    api.mobileMe.mockResolvedValue(assigned('driver-1', 'car-a'));
    postForegroundLocation.mockResolvedValue(null);
    await act(async () => {
      view = create(
        <AuthProvider>
          <LiveDataProvider>
            <Capture />
          </LiveDataProvider>
        </AuthProvider>,
      );
    });
  });
  afterEach(async () => {
    await act(async () => {
      view.unmount();
    });
    Features.foregroundLocationPings = false;
    Features.liveWebSocket = false;
    jest.useRealTimers();
  });
  const signIn = () =>
    act(async () => {
      await current.auth.login('driver-a', 'test-password');
    });
  test('a lost charging start response retries the same scoped action and captured evidence', async () => {
    await signIn();
    const completed = {
      id: 'charge-a',
      ended_at: new Date(origin + 1_000).toISOString(),
    };
    api.startCharging
      .mockRejectedValueOnce(new TypeError('Lost response'))
      .mockResolvedValue(completed);
    api.chargingSubmission.mockResolvedValueOnce(completed);
    const warning = jest.spyOn(console, 'warn').mockImplementation(() => {});
    try {
      const [nativeAction] =
        subscribeNativeQuickActions.mock.calls.slice(-1)[0];
      await act(async () => nativeAction('charging'));
      expect(warning).toHaveBeenCalledWith(
        'Native quick action failed',
        'Lost response',
      );
    } finally {
      warning.mockRestore();
    }
    api.mobileMe.mockResolvedValue({
      ...assigned('driver-1', 'car-a'),
      active_trip: {id: 'another-trip', vehicle_id: 'car-a'},
      latest_telemetry: {
        driver_id: 'driver-1',
        vehicle_id: 'car-a',
        lat: 12,
        lng: 72,
        soc: 50,
        recorded_at: new Date(origin + 14_000).toISOString(),
      },
    });
    await poll(15_000);
    expect(current.live.getChargingEvidence('car-a').location).toEqual({
      lat: 12,
      lng: 72,
    });
    expect(await current.live.startCharging()).toEqual(completed);
    const [first] = api.startCharging.mock.calls;
    expect(api.startCharging).toHaveBeenCalledTimes(1);
    expect(first[1].idempotency_key).toBeTruthy();
    expect(first[1].started_at).toBe(new Date(origin).toISOString());
    expect(api.chargingSubmission).toHaveBeenCalledWith(
      'token-a',
      first[1].idempotency_key,
      'car-a',
    );
  });
  const socketPoint = (driver, car, lat, time) => ({
    driver_id: driver,
    vehicle_id: car,
    lat,
    lng: 76.28,
    recorded_at: new Date(time).toISOString(),
  });
  test.each([undefined, 81])(
    'a newer phone fix carries forward vehicle measurements despite a battery echo of %s',
    async batteryEcho => {
      Features.liveWebSocket = true;
      const pending = deferred();
      postForegroundLocation.mockReturnValueOnce(pending.promise);
      await signIn();
      const socket = startLiveMapSocket.mock.calls[0][0];
      await act(async () =>
        socket.onSnapshot({
          vehicle_points: [
            {
              ...socketPoint('driver-1', 'car-a', 9, origin),
              soc: 36,
              speed: 20,
            },
          ],
        }),
      );
      await poll(15_000);
      expect(current.live.telemetry).toMatchObject({
        lat: 9,
        soc: 36,
        speed: 20,
      });
      await act(async () =>
        pending.resolve({
          ...fix(10, origin + 15_000),
          battery_pct: batteryEcho,
        }),
      );
      expect(current.live.telemetry).toMatchObject({
        lat: 10,
        soc: 36,
        speed: 20,
      });
      expect(current.live.getChargingEvidence('car-a')).toEqual({
        location: {lat: 10, lng: 76.28},
      });
      api.mobileMe.mockResolvedValue(assigned('driver-1', 'car-b'));
      postForegroundLocation.mockResolvedValueOnce(
        fix(12, origin + 20_000, 'driver-1', 'car-b'),
      );
      await poll(15_000);
      expect(current.live.telemetry).toMatchObject({
        lat: 12,
        vehicle_id: 'car-b',
        soc: null,
        speed: null,
      });
    },
  );
  test('the native speed in km/h wins over the same phone capture relayed by the socket', async () => {
    Features.liveWebSocket = true;
    const pending = deferred();
    postForegroundLocation.mockReturnValueOnce(pending.promise);
    await signIn();
    const socket = startLiveMapSocket.mock.calls[0][0];
    await act(async () =>
      socket.onSnapshot({
        vehicle_points: [
          {
            ...socketPoint('driver-1', 'car-a', 10, origin),
            speed: 5,
          },
        ],
      }),
    );
    await act(async () => pending.resolve({...fix(10, origin), speed_mps: 5}));
    expect(current.live.telemetry).toMatchObject({lat: 10, speed: 18});
  });
  test('each displayed vehicle measurement follows its own capture time across coordinate-only updates', async () => {
    Features.liveWebSocket = true;
    await signIn();
    const socket = startLiveMapSocket.mock.calls[0][0];
    await act(async () =>
      socket.onSnapshot({
        vehicle_points: [
          {
            ...socketPoint('driver-1', 'car-a', 9, origin),
            soc: 36,
            speed: 20,
          },
        ],
      }),
    );
    await poll(15_000);
    await act(async () =>
      socket.onSnapshot({
        vehicle_points: [socketPoint('driver-1', 'car-a', 10, origin + 15_000)],
      }),
    );
    expect(current.live.telemetry).toMatchObject({
      lat: 10,
      soc: 36,
      speed: 20,
      soc_recorded_at: new Date(origin).toISOString(),
    });
    api.mobileMe.mockResolvedValue({
      ...assigned('driver-1', 'car-a'),
      latest_telemetry: {
        driver_id: 'driver-1',
        vehicle_id: 'car-a',
        soc: 41,
        battery_voltage: 70,
        current: 1,
        recorded_at: new Date(origin + 5_000).toISOString(),
      },
    });
    await poll(15_000);
    expect(current.live.telemetry).toMatchObject({
      lat: 10,
      soc: 41,
      speed: 20,
      soc_recorded_at: new Date(origin + 5_000).toISOString(),
      signals_recorded_at: new Date(origin + 5_000).toISOString(),
    });
    await act(async () =>
      socket.onSnapshot({
        vehicle_points: [
          {
            ...socketPoint('driver-1', 'car-a', 8, origin + 10_000),
            soc: 43,
            speed: 24,
          },
        ],
      }),
    );
    expect(current.live.telemetry).toMatchObject({
      lat: 10,
      soc: 43,
      speed: 24,
      signals_recorded_at: new Date(origin + 5_000).toISOString(),
    });
    expect(current.live.getChargingEvidence('car-a').soc).toBe(41);
    expect(
      current.live.getChargingEvidence(
        'car-a',
        new Date(origin + 10_000).toISOString(),
      ).soc,
    ).toBeUndefined();
  });
  test('a retired assignment socket cannot publish while the current socket filters both vehicle and driver', async () => {
    Features.liveWebSocket = true;
    await signIn();
    const socket = startLiveMapSocket.mock.calls[0][0];
    api.mobileMe.mockResolvedValue(assigned('driver-1', 'car-b'));
    await poll(15_000);
    const currentSocket = startLiveMapSocket.mock.calls.at(-1)[0];
    expect(currentSocket.vehicleId).toBe('car-b');
    expect(current.live.telemetry).toBeNull();
    await act(async () =>
      socket.onSnapshot({
        vehicle_points: [
          socketPoint('driver-1', 'car-a', 8, origin),
          socketPoint('driver-2', 'car-b', 9, origin),
        ],
      }),
    );
    expect(current.live.telemetry).toBeNull();
    await act(async () =>
      socket.onSnapshot({
        vehicle_points: [socketPoint('driver-1', 'car-b', 10, origin + 15_000)],
      }),
    );
    expect(current.live.telemetry).toBeNull();
    await act(async () =>
      currentSocket.onSnapshot({
        vehicle_points: [
          socketPoint('driver-1', 'car-a', 8, origin),
          socketPoint('driver-2', 'car-b', 9, origin),
        ],
      }),
    );
    expect(current.live.telemetry).toBeNull();
    await act(async () =>
      currentSocket.onSnapshot({
        vehicle_points: [socketPoint('driver-1', 'car-b', 10, origin + 15_000)],
      }),
    );
    expect(current.live.telemetry).toMatchObject({
      vehicle_id: 'car-b',
      lat: 10,
    });
  });
  test('the socket cannot replay an older point after the foreground overlay expires', async () => {
    Features.liveWebSocket = true;
    postForegroundLocation.mockResolvedValueOnce(fix(9.92, origin));
    await signIn();
    const socket = startLiveMapSocket.mock.calls[0][0];
    expect(current.live.telemetry.lat).toBe(9.92);
    await poll(105_000);
    const deliver = (lat, time) =>
      act(async () =>
        socket.onSnapshot({
          vehicle_points: [socketPoint('driver-1', 'car-a', lat, time)],
        }),
      );
    await deliver(8, origin - 1000);
    expect(current.live.telemetry?.lat).not.toBe(8);
    await deliver(10, origin + 100_000);
    expect(current.live.telemetry.lat).toBe(10);
    await deliver(9, origin + 90_000);
    expect(current.live.telemetry.lat).toBe(10);
  });
  test('a poll keeps an outstanding fix for the same driver and vehicle', async () => {
    const outstanding = deferred();
    postForegroundLocation.mockReturnValueOnce(outstanding.promise);
    await signIn();
    await poll(15_000);
    expect(api.mobileMe).toHaveBeenCalledTimes(2);
    await act(async () => {
      outstanding.resolve(fix(9.91, origin));
    });
    expect(current.live.getChargingEvidence('car-a').location).toEqual({
      lat: 9.91,
      lng: 76.28,
    });
  });
  test('an older capture arriving on a later ping cannot replace newer evidence', async () => {
    postForegroundLocation.mockResolvedValueOnce(fix(9.92, origin));
    await signIn();
    postForegroundLocation.mockResolvedValueOnce(fix(9.91, origin - 1000));
    await poll(60_000);
    expect(postForegroundLocation).toHaveBeenCalledTimes(2);
    expect(current.live.getChargingEvidence('car-a').location).toEqual({
      lat: 9.92,
      lng: 76.28,
    });
    expect(current.live.telemetry.lat).toBe(9.92);
  });
  test.each([
    ['driver-1', 'car-b'],
    ['driver-2', 'car-a'],
  ])(
    'an assignment change to %s / %s drops a cached fix and rejects its outstanding ping',
    async (driver, vehicle) => {
      const outstanding = deferred();
      postForegroundLocation
        .mockResolvedValueOnce(fix(9.92, origin))
        .mockReturnValueOnce(outstanding.promise);
      await signIn();
      await poll(60_000);
      api.mobileMe.mockResolvedValue(assigned(driver, vehicle));
      await poll(15_000);
      await act(async () => {
        outstanding.resolve(fix(9.93, origin + 60_000));
      });
      expect(current.live.getChargingEvidence(vehicle)).toEqual({});
      expect(current.live.telemetry).toBeNull();
    },
  );
});

test('an overlapping old live request cannot pair the new account token with the old user', async () => {
  const old = deferred();
  const overlapping = deferred();
  api.login.mockImplementation(async name => ({
    access_token: `token-${name}`,
    user: id(name),
  }));
  api.mobileMe
    .mockImplementationOnce(() => old.promise)
    .mockImplementationOnce(() => overlapping.promise)
    .mockResolvedValueOnce(mobile('driver-b'));
  let view;
  try {
    await act(async () => {
      view = create(
        <AuthProvider>
          <LiveDataProvider>
            <Capture />
          </LiveDataProvider>
        </AuthProvider>,
      );
    });
    await act(async () => {
      await current.auth.login('driver-a', 'test-password');
    });
    await act(async () => {
      void current.live.refresh();
    });
    expect(api.mobileMe.mock.calls.map(([token]) => token)).toEqual([
      'token-driver-a',
      'token-driver-a',
    ]);
    await act(async () => {
      await current.auth.login('driver-b', 'test-password');
    });
    expect([
      current.auth.token,
      current.auth.user.id,
      current.live.me.user.id,
    ]).toEqual(['token-driver-b', 'driver-b', 'driver-b']);
    await act(async () => {
      old.resolve(mobile('driver-a'));
      overlapping.resolve(mobile('driver-a'));
    });
    expect([
      current.auth.token,
      current.auth.user.id,
      current.live.me.user.id,
    ]).toEqual(['token-driver-b', 'driver-b', 'driver-b']);
  } finally {
    if (view) {
      await act(async () => {
        view.unmount();
      });
    }
  }
});

test('foreground and socket callbacks from the previous login cannot alter the new live view', async () => {
  const oldFix = deferred();
  Features.foregroundLocationPings = true;
  Features.liveWebSocket = true;
  postForegroundLocation
    .mockReturnValueOnce(oldFix.promise)
    .mockResolvedValueOnce(null);
  api.login.mockImplementation(async name => ({
    access_token: `token-${name}`,
    user: id(name),
  }));
  api.mobileMe
    .mockResolvedValueOnce(mobile('driver-a'))
    .mockResolvedValueOnce(mobile('driver-b'));
  let view;
  try {
    await act(async () => {
      view = create(
        <AuthProvider>
          <LiveDataProvider>
            <Capture />
          </LiveDataProvider>
        </AuthProvider>,
      );
    });
    await act(async () => {
      await current.auth.login('driver-a', 'test-password');
    });
    const oldSocket = startLiveMapSocket.mock.calls[0][0];
    await act(async () => {
      await current.auth.login('driver-b', 'test-password');
    });
    await act(async () => {
      oldFix.resolve({
        driver_id: 'driver-a-driver',
        lat: 9.97,
        lng: 76.28,
        captured_at: new Date().toISOString(),
      });
      oldSocket.onSnapshot({
        vehicle_points: [
          {driver_id: 'driver-b-driver', lat: 1, lng: 2, soc: 44},
        ],
      });
    });
    expect(current.live.me.user.id).toBe('driver-b');
    expect(current.live.telemetry).toBeNull();
  } finally {
    Features.foregroundLocationPings = false;
    Features.liveWebSocket = false;
    if (view) {
      await act(async () => {
        view.unmount();
      });
    }
  }
});
