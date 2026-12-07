import React from 'react';
import {act, create} from 'react-test-renderer';
import {AuthProvider, useAuth} from '../src/context/AuthContext';
import {LiveDataProvider, useLiveData} from '../src/context/LiveDataContext';
import {api} from '../src/services/api';
import {Features} from '../src/config';
import {startLiveMapSocket} from '../src/services/liveMapSocket';
import {postForegroundLocation} from '../src/services/mobileLocation';

jest.mock('@react-native-async-storage/async-storage', () => ({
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
  subscribeNativeQuickActions: () => ({remove: jest.fn()}),
}));
jest.mock('../src/services/api', () => ({
  api: {
    login: jest.fn(),
    mobileMe: jest.fn(),
    mobileAlerts: jest.fn(async () => []),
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
beforeEach(() => jest.clearAllMocks());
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
    jest.useRealTimers();
  });
  const signIn = () =>
    act(async () => {
      await current.auth.login('driver-a', 'test-password');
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
    if (view)
      await act(async () => {
        view.unmount();
      });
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
    if (view)
      await act(async () => {
        view.unmount();
      });
  }
});
