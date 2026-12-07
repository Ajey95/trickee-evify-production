import type {MobileLocationPoint, MobileMe} from './types';
import {meterKwhInput} from './chargingFinance';

export function reportedChargingKwh(raw: string) {
  const value = meterKwhInput(raw);
  return value === undefined ? undefined : Number(value);
}

const MAX_AGE_MS = 5 * 60_000;
export function utcTime(timestamp: string | null | undefined) {
  if (!timestamp) return NaN;
  // The mobile API serializes both UTC-naive and offset timestamps.
  return Date.parse(
    /(?:Z|[+-]\d\d:\d\d)$/i.test(timestamp) ? timestamp : timestamp + 'Z',
  );
}
function fresh(time: number, now: number) {
  return time <= now && now - time <= MAX_AGE_MS;
}

function coordinates(
  point?: {lat?: number | null; lng?: number | null} | null,
) {
  if (
    point?.lat == null ||
    point.lng == null ||
    !(Math.abs(point.lat) <= 90 && Math.abs(point.lng) <= 180)
  )
    return undefined;
  return {lat: point.lat, lng: point.lng};
}

// Consume only raw vehicle telemetry. The display snapshot combines location and SOC
// from independent timestamps, and location battery_pct can echo an older vehicle SOC.
export function chargingEvidence(
  raw: MobileMe | null,
  foreground: MobileLocationPoint | null,
  vehicleId: string | null | undefined,
  now = Date.now(),
  chargingStartedAt?: string | null,
): {location?: {lat: number; lng: number}; soc?: number} {
  if (!raw?.driver?.id) return {};
  const driverId = raw.driver.id;
  const readings = [raw.latest_telemetry, raw.vehicle?.latest]
    .filter(
      row =>
        row?.driver_id === driverId &&
        !!vehicleId &&
        row.vehicle_id === vehicleId,
    )
    .map(row => ({row, time: utcTime(row?.recorded_at)}))
    .filter(({time}) => fresh(time, now))
    .sort((a, b) => b.time - a.time);
  const ownFix =
    foreground?.driver_id === driverId &&
    (!foreground.vehicle_id || foreground.vehicle_id === vehicleId) &&
    fresh(utcTime(foreground.captured_at), now)
      ? coordinates(foreground)
      : undefined;
  const location =
    ownFix ?? readings.map(({row}) => coordinates(row)).find(Boolean);
  const earliestSoc =
    chargingStartedAt === undefined
      ? now - MAX_AGE_MS
      : utcTime(chargingStartedAt);
  const soc = readings.find(
    ({row, time}) =>
      time >= earliestSoc &&
      row?.soc != null &&
      Number.isFinite(row.soc) &&
      row.soc >= 0 &&
      row.soc <= 100,
  )?.row?.soc;
  return {
    ...(location ? {location} : {}),
    ...(soc != null ? {soc} : {}),
  };
}
