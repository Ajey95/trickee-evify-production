import type {MobileLocationPoint, MobileMe} from './types';
import {meterKwhInput} from './chargingFinance';

export function reportedChargingKwh(raw: string) {
  const value = meterKwhInput(raw);
  return value === undefined ? undefined : Number(value);
}

const MAX_AGE_MS = 5 * 60_000;
function fresh(timestamp: string | null | undefined, now: number) {
  if (!timestamp) return false;
  // The mobile API serializes both UTC-naive and offset timestamps.
  const time = Date.parse(
    /(?:Z|[+-]\d\d:\d\d)$/i.test(timestamp) ? timestamp : timestamp + 'Z',
  );
  return Number.isFinite(time) && time <= now && now - time <= MAX_AGE_MS;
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
): {location?: {lat: number; lng: number}; soc?: number} {
  if (!raw?.driver?.id) return {};
  const driverId = raw.driver.id;
  const reading = [raw.latest_telemetry, raw.vehicle?.latest].find(
    row =>
      row?.driver_id === driverId &&
      !!vehicleId &&
      row.vehicle_id === vehicleId &&
      fresh(row.recorded_at, now),
  );
  const ownFix =
    foreground?.driver_id === driverId &&
    (!foreground.vehicle_id || foreground.vehicle_id === vehicleId) &&
    fresh(foreground.captured_at, now)
      ? coordinates(foreground)
      : undefined;
  const location = ownFix ?? coordinates(reading);
  const soc = reading?.soc;
  return {
    ...(location ? {location} : {}),
    ...(soc != null && Number.isFinite(soc) && soc >= 0 && soc <= 100
      ? {soc}
      : {}),
  };
}
