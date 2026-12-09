import {roadPosition} from '@trickee/driver-product/journey';
import {PermissionsAndroid, Platform} from 'react-native';
import Geolocation from 'react-native-geolocation-service';
import {api, type MobileLocationPayload} from './api';
import {enqueueLocation} from './offlineQueue';
import type {MobileMe, TrackingState} from './types';

type LocationSnapshot = {
  timestamp?: number;
  lat: number;
  lng: number;
  accuracy_m?: number;
  speed_mps?: number;
  heading_deg?: number;
};

let deniedThisSession = false;
let preciseLocationGranted = false;

export function trackingStateFor(me: MobileMe): TrackingState {
  if (me.active_charging) {
    return 'charging';
  }
  if (me.active_waiting) {
    return 'waiting';
  }
  if (me.active_trip) {
    return 'trip_active';
  }
  return 'ready';
}

export async function ensureForegroundLocationPermission() {
  if (Platform.OS !== 'android') {
    return false;
  }
  if (deniedThisSession) {
    return false;
  }

  const fine = PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION;
  const coarse = PermissionsAndroid.PERMISSIONS.ACCESS_COARSE_LOCATION;
  const [fineAlreadyGranted, coarseAlreadyGranted] = await Promise.all([
    PermissionsAndroid.check(fine),
    PermissionsAndroid.check(coarse),
  ]);
  preciseLocationGranted = fineAlreadyGranted;
  if (fineAlreadyGranted || coarseAlreadyGranted) {
    return true;
  }

  const result = await PermissionsAndroid.requestMultiple([fine, coarse]);
  const granted =
    result[fine] === PermissionsAndroid.RESULTS.GRANTED ||
    result[coarse] === PermissionsAndroid.RESULTS.GRANTED;
  preciseLocationGranted = result[fine] === PermissionsAndroid.RESULTS.GRANTED;
  deniedThisSession = !granted;
  return granted;
}

export function getCurrentLocation(
  maximumAge = 10000,
): Promise<LocationSnapshot> {
  return new Promise((resolve, reject) => {
    Geolocation.getCurrentPosition(
      position => {
        const {coords} = position;
        resolve({
          timestamp: position.timestamp,
          lat: coords.latitude,
          lng: coords.longitude,
          accuracy_m: coords.accuracy,
          speed_mps: coords.speed ?? undefined,
          heading_deg: coords.heading ?? undefined,
        });
      },
      reject,
      {
        enableHighAccuracy: preciseLocationGranted,
        accuracy: {
          android: preciseLocationGranted ? 'high' : 'balanced',
        },
        showLocationDialog: true,
        forceRequestLocation: true,
        timeout: 15000,
        maximumAge,
      },
    );
  });
}

export function locationPayloadFor(
  location: LocationSnapshot,
  me: MobileMe,
  idPrefix = 'loc',
): MobileLocationPayload {
  const {timestamp, ...coords} = location;
  // GPS has no vehicle SOC measurement. Echoing HTTP SOC would give it this fix's timestamp.
  return {
    ...coords,
    captured_at: new Date(timestamp ?? Date.now()).toISOString(),
    tracking_state: trackingStateFor(me),
    vehicle_id: me.vehicle?.id ?? me.active_trip?.vehicle_id ?? undefined,
    idempotency_key: `${idPrefix}-${Date.now()}`,
  };
}

export async function postOrQueueLocation(
  token: string,
  payload: MobileLocationPayload,
  isCurrent?: () => boolean,
) {
  try {
    return await api.postLocation(token, payload);
  } catch (err) {
    if (!isCurrent || isCurrent()) await enqueueLocation(payload);
    throw err;
  }
}

export async function postForegroundLocation(
  token: string,
  me: MobileMe,
  isCurrent: () => boolean,
) {
  const allowed = await ensureForegroundLocationPermission();
  if (!allowed || !isCurrent()) {
    return null;
  }

  const location = await getCurrentLocation();
  if (!isCurrent()) return null;
  return postOrQueueLocation(
    token,
    locationPayloadFor(location, me),
    isCurrent,
  );
}

export function startRoadPositionTracking(
  token: string,
  me: MobileMe,
  isCurrent: () => boolean,
) {
  let active = true;
  let timer: ReturnType<typeof setTimeout> | null = null;
  const vehicle = me.vehicle?.id ?? me.active_trip?.vehicle_id;
  const driver = me.driver?.id;
  async function tick() {
    if (!active || !isCurrent() || !vehicle || !driver) return;
    const started = Date.now();
    try {
      if (
        !(await ensureForegroundLocationPermission()) ||
        !active ||
        !isCurrent()
      )
        return;
      const capture = await getCurrentLocation(0);
      if (!active || !isCurrent()) return;
      const position = roadPosition(capture, vehicle, driver);
      if (position) await api.postRoadPosition(token, position);
    } catch {
      // Missing/old captures never extend road evidence; no offline replay.
    } finally {
      if (active && isCurrent())
        timer = setTimeout(
          () => void tick(),
          Math.max(0, 5000 - (Date.now() - started)),
        );
    }
  }
  void tick();
  return () => {
    active = false;
    if (timer !== null) clearTimeout(timer);
  };
}
