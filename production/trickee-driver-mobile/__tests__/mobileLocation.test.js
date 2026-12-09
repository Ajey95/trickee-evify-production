import {PermissionsAndroid, Platform} from 'react-native';
import {api} from '../src/services/api';
import Geolocation from 'react-native-geolocation-service';
import {
  startRoadPositionTracking,
  getCurrentLocation,
  locationPayloadFor,
} from '../src/services/mobileLocation';

jest.mock('react-native-geolocation-service', () => ({
  getCurrentPosition: jest.fn(),
}));
jest.mock('../src/services/offlineQueue', () => ({enqueueLocation: jest.fn()}));
jest.mock('../src/services/api', () => ({
  api: {postRoadPosition: jest.fn(async () => ({accepted: true}))},
}));

test('a cached Android position keeps its native capture time in the location payload', async () => {
  Geolocation.getCurrentPosition.mockImplementationOnce(success =>
    success({
      timestamp: Date.parse('2026-12-07T10:00:00Z'),
      coords: {latitude: 9.97, longitude: 76.28, accuracy: 15},
    }),
  );
  const position = await getCurrentLocation();
  expect(locationPayloadFor(position, {vehicle: {id: 'car-a'}})).toMatchObject({
    lat: 9.97,
    lng: 76.28,
    captured_at: '2026-12-07T10:00:00.000Z',
  });
});
test('a GPS ping cannot publish an old vehicle SOC as a fresh socket measurement', () => {
  const payload = locationPayloadFor(
    {lat: 9, lng: 76},
    {
      vehicle: {id: 'car-a', latest: {soc: 81}},
      latest_telemetry: {soc: 79},
    },
  );
  expect(payload.battery_pct).toBeUndefined();
});

test('foreground road capture runs at five seconds, requests fresh native fixes and stops before account retirement can send', async () => {
  jest.useFakeTimers();
  const old = Object.getOwnPropertyDescriptor(Platform, 'OS');
  Object.defineProperty(Platform, 'OS', {configurable: true, value: 'android'});
  const permission = jest
    .spyOn(PermissionsAndroid, 'check')
    .mockResolvedValue(true);
  const flush = async () => {
    for (let i = 0; i < 10; i++) await Promise.resolve();
  };
  Geolocation.getCurrentPosition.mockImplementation(success =>
    success({
      timestamp: Date.now(),
      coords: {latitude: 21, longitude: 72, accuracy: 8},
    }),
  );
  api.postRoadPosition.mockClear();
  let current = true;
  const stop = startRoadPositionTracking(
    'token-a',
    {driver: {id: 'driver-a'}, vehicle: {id: 'vehicle-a'}},
    () => current,
  );
  try {
    await flush();
    expect(api.postRoadPosition).toHaveBeenCalledTimes(1);
    expect(Geolocation.getCurrentPosition.mock.calls.at(-1)[2].maximumAge).toBe(
      0,
    );
    const first = api.postRoadPosition.mock.calls[0][1];
    expect(first.fix_identity).toBe(`gnss-${first.fix_sequence}`);
    jest.advanceTimersByTime(5000);
    await flush();
    expect(api.postRoadPosition).toHaveBeenCalledTimes(2);
    current = false;
    jest.advanceTimersByTime(5000);
    await flush();
    expect(api.postRoadPosition).toHaveBeenCalledTimes(2);
  } finally {
    stop();
    permission.mockRestore();
    Object.defineProperty(Platform, 'OS', old);
    jest.useRealTimers();
  }
});
