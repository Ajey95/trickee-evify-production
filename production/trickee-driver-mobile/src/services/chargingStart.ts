import AsyncStorage from '@react-native-async-storage/async-storage';
import {Alert} from 'react-native';
import {api} from './api';
import type {MobileChargingSession} from './types';

type StartBody = NonNullable<Parameters<typeof api.startCharging>[1]>;
type StartAttempt = StartBody & {idempotency_key: string; started_at: string};
type Choice = 'retry' | 'new' | 'cancel';
const sending = new Map<string, Promise<MobileChargingSession | undefined>>();

function chooseStart(body: StartAttempt): Promise<Choice> {
  const location = body.location
    ? `${body.location.lat.toFixed(5)}, ${body.location.lng.toFixed(5)}`
    : 'location unavailable';
  const time = new Date(body.started_at).toLocaleString();
  return new Promise(resolve => {
    Alert.alert(
      'Earlier charging start',
      `The server has no record of your start at ${time} (${location}). Retry that stop, or record a new start using the current time and any available location.`,
      [
        {text: 'Cancel', style: 'cancel', onPress: () => resolve('cancel')},
        {text: 'Retry earlier stop', onPress: () => resolve('retry')},
        {text: 'Start new here', onPress: () => resolve('new')},
      ],
      {cancelable: true, onDismiss: () => resolve('cancel')},
    );
  });
}

// A persisted command is ambiguous until an account-scoped server lookup.
export function submitChargingStart(
  token: string,
  userId: string,
  driverId: string,
  vehicleId: string | undefined,
  capture: () => StartBody,
  isCurrent: () => boolean,
): Promise<MobileChargingSession | undefined> {
  const key =
    'charging-start:' + JSON.stringify([userId, driverId, vehicleId ?? null]);
  const existing = sending.get(key);
  if (existing) return existing;
  async function send() {
    const stored = await AsyncStorage.getItem(key);
    if (!isCurrent()) return;
    let body: StartAttempt | undefined;
    if (stored) {
      const earlier: StartAttempt = JSON.parse(stored);
      const match = await api.chargingSubmission(
        token,
        earlier.idempotency_key,
        vehicleId,
      );
      if (!isCurrent()) return;
      if (match) {
        await AsyncStorage.removeItem(key);
        return match;
      }
      const choice = await chooseStart(earlier);
      if (!isCurrent() || choice === 'cancel') return;
      if (choice === 'retry') body = earlier;
    }
    if (!body) {
      body = {
        ...capture(),
        vehicle_id: vehicleId,
        started_at: new Date().toISOString(),
        idempotency_key: `charge-start-${Date.now()}-${Math.random()
          .toString(36)
          .slice(2)}`,
      };
      await AsyncStorage.setItem(key, JSON.stringify(body));
    }
    if (!isCurrent()) return;
    const result = await api.startCharging(token, body);
    await AsyncStorage.removeItem(key);
    return result;
  }
  const request = send().finally(() => sending.delete(key));
  sending.set(key, request);
  return request;
}
