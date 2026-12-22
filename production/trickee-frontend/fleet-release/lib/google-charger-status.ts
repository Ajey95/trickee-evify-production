export type Connector = {
  type?: string;
  count: number;
  maxChargeRateKw?: number;
  availableCount?: number;
  outOfServiceCount?: number;
  availabilityLastUpdateTime?: Date;
};

const MAX_STATUS_AGE_MS = 15 * 60 * 1000;
export function freshStatus(connector: Connector, now: number) {
  const age = now - (connector.availabilityLastUpdateTime?.getTime() ?? NaN);
  return age >= 0 && age <= MAX_STATUS_AGE_MS;
}

export function stationStatus(businessStatus: string | undefined, connectors: Connector[], now: number) {
  if (businessStatus === 'CLOSED_PERMANENTLY' || businessStatus === 'CLOSED_TEMPORARILY') return 'Site closed';
  if (businessStatus === 'FUTURE_OPENING') return 'Not open yet';
  const fresh = connectors.filter(connector => freshStatus(connector, now));
  if (fresh.some(connector => (connector.availableCount ?? 0) > 0)) return 'Connectors available';
  if (fresh.length && fresh.length === connectors.length) {
    if (fresh.every(connector => connector.count > 0 && connector.outOfServiceCount === connector.count)) return 'All connectors out of service';
    if (fresh.every(connector => connector.availableCount === 0)) return 'No free connectors';
  }
  return 'Availability unknown';
}
