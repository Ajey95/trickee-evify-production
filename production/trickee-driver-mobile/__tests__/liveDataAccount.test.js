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
  LIVE_POLL_INTERVAL_MS: 60_000,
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
let current;
function Capture() {
  const auth = useAuth();
  const live = useLiveData();
  current = {auth, live};
  return null;
}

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
