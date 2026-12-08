type Observation = { soc?: number | null; recorded_at?: string | null };

export function reportedTimestamp(raw: unknown, now = Date.now()) {
  const recorded = typeof raw === 'string'
    ? Date.parse(/(?:Z|[+-]\d\d:\d\d)$/i.test(raw) ? raw : raw + 'Z') : NaN;
  return Number.isFinite(recorded) && recorded <= now ? recorded : null;
}

export function observedSoc(reading: Observation | null | undefined, now = Date.now()) {
  const recorded = reportedTimestamp(reading?.recorded_at, now);
  return typeof reading?.soc === 'number' && Number.isFinite(reading.soc) &&
    reading.soc >= 0 && reading.soc <= 100 && recorded !== null
    ? { value: reading.soc, recordedAt: recorded } : null;
}
