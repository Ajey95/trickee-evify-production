import type {Telemetry} from './types';

export function reportedTimestamp(recorded?: string | null) {
  if (!recorded) {
    return null;
  }
  const timestamp = Date.parse(
    /(?:Z|[+-]\d\d:\d\d)$/i.test(recorded) ? recorded : `${recorded}Z`,
  );
  return Number.isFinite(timestamp) && timestamp <= Date.now()
    ? timestamp
    : null;
}
export function observedSoc(telemetry?: Telemetry | null) {
  const value = telemetry?.soc;
  const recorded = telemetry?.soc_recorded_at ?? telemetry?.recorded_at;
  if (
    typeof value !== 'number' ||
    !Number.isFinite(value) ||
    value < 0 ||
    value > 100 ||
    !recorded
  ) {
    return null;
  }
  // Existing API serializers emit some UTC timestamps without a zone.
  const timestamp = reportedTimestamp(recorded);
  return timestamp !== null
    ? {value, recordedAt: new Date(timestamp).toISOString()}
    : null;
}
