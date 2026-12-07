import AsyncStorage from '@react-native-async-storage/async-storage';
import {Alert} from 'react-native';
import {submitChargingStart} from '../src/services/chargingStart';
import {api} from '../src/services/api';

const mockStore = new Map();
jest.mock('@react-native-async-storage/async-storage', () => ({
  getItem: jest.fn(async key => mockStore.get(key) ?? null),
  setItem: jest.fn(async (key, val) => mockStore.set(key, val)),
  removeItem: jest.fn(async key => mockStore.delete(key)),
}));
jest.mock('../src/services/api', () => ({
  api: {startCharging: jest.fn(), chargingSubmission: jest.fn()},
  ApiError: class extends Error {},
}));
const inputs = lat => ({
  vehicle_id: 'car',
  location: {lat, lng: 72},
  soc_start: lat,
});
const send = lat =>
  submitChargingStart(
    'token',
    'owner',
    'driver',
    'car',
    () => inputs(lat),
    () => true,
  );
beforeEach(() => {
  mockStore.clear();
  jest.clearAllMocks();
});
afterEach(() => jest.restoreAllMocks());
test.each(['Retry earlier stop', 'Start new here', 'Cancel'])(
  'a missing prior start requires %s',
  async choice => {
    api.startCharging
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValue({id: 'accepted'});
    await expect(send(21)).rejects.toThrow('offline');
    const original = api.startCharging.mock.calls[0][1];
    api.chargingSubmission.mockResolvedValueOnce(null);
    const prompt = jest
      .spyOn(Alert, 'alert')
      .mockImplementation((_title, message, buttons) => {
        expect(message).toContain('21');
        expect(message).toContain(
          new Date(original.started_at).toLocaleString(),
        );
        expect(buttons.map(button => button.text).sort()).toEqual([
          'Cancel',
          'Retry earlier stop',
          'Start new here',
        ]);
        buttons.find(button => button.text === choice).onPress();
      });
    await send(25);
    expect(prompt).toHaveBeenCalledTimes(1);
    if (choice === 'Cancel') {
      expect(api.startCharging).toHaveBeenCalledTimes(1);
      expect(JSON.parse([...mockStore.values()][0])).toEqual(original);
    } else {
      const second = api.startCharging.mock.calls[1][1];
      if (choice === 'Retry earlier stop') expect(second).toEqual(original);
      else {
        expect(second.idempotency_key).not.toBe(original.idempotency_key);
        expect(second.location.lat).toBe(25);
        expect(second.soc_start).toBe(25);
      }
      expect(mockStore.size).toBe(0);
    }
  },
);
test('lookup transport failure keeps the previous command and makes no write', async () => {
  api.startCharging.mockRejectedValueOnce(new Error('lost'));
  await expect(send(21)).rejects.toThrow('lost');
  const stored = [...mockStore.values()][0];
  api.chargingSubmission.mockRejectedValueOnce(new Error('lookup offline'));
  await expect(send(25)).rejects.toThrow('lookup offline');
  expect([...mockStore.values()]).toEqual([stored]);
  expect(api.startCharging).toHaveBeenCalledTimes(1);
});

test('an account or vehicle change while the recovery choice is open preserves the earlier command', async () => {
  api.startCharging.mockRejectedValueOnce(new Error('lost'));
  await expect(send(21)).rejects.toThrow('lost');
  const original = [...mockStore.values()][0];
  api.chargingSubmission.mockResolvedValueOnce(null);
  let current = true;
  jest.spyOn(Alert, 'alert').mockImplementation((_title, _message, buttons) => {
    current = false;
    buttons.find(button => button.text === 'Start new here').onPress();
  });
  await submitChargingStart(
    'token',
    'owner',
    'driver',
    'car',
    () => inputs(25),
    () => current,
  );
  expect(api.startCharging).toHaveBeenCalledTimes(1);
  expect([...mockStore.values()]).toEqual([original]);
});
