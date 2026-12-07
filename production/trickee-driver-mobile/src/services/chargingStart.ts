import AsyncStorage from '@react-native-async-storage/async-storage';
import {api, ApiError} from './api';
import type {MobileChargingSession} from './types';

type StartBody = NonNullable<Parameters<typeof api.startCharging>[1]>;
const sending = new Map<string, Promise<MobileChargingSession | undefined>>();

// Both start buttons share the same submission. Persist the captured inputs
// before sending so a lost response or app restart can replay the same stop.
export function submitChargingStart(
  token: string,
  userId: string,
  driverId: string,
  inputs: StartBody,
  isCurrent: () => boolean,
): Promise<MobileChargingSession | undefined> {
  const key =
    'charging-start:' +
    JSON.stringify([userId, driverId, inputs.vehicle_id ?? null]);
  const existing = sending.get(key);
  if (existing) {
    return existing;
  }
  async function send() {
    const stored = await AsyncStorage.getItem(key);
    if (!isCurrent()) {
      return;
    }
    const body: StartBody = stored
      ? JSON.parse(stored)
      : {
          ...inputs,
          started_at: new Date().toISOString(),
          idempotency_key: `charge-start-${Date.now()}-${Math.random()
            .toString(36)
            .slice(2)}`,
        };
    if (!stored) {
      await AsyncStorage.setItem(key, JSON.stringify(body));
    }
    if (!isCurrent()) {
      return;
    }
    let result;
    try {
      result = await api.startCharging(token, body);
    } catch (error) {
      if (
        error instanceof ApiError &&
        [400, 404, 409, 422].includes(error.status)
      ) {
        await AsyncStorage.removeItem(key);
      }
      throw error;
    }
    await AsyncStorage.removeItem(key);
    return result;
  }
  const request = send().finally(() => sending.delete(key));
  sending.set(key, request);
  return request;
}
