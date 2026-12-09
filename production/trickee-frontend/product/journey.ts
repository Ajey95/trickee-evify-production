export type JourneyRequest = {
  vehicle_id: string;
  driver_id: string;
  waypoints: {lat: number; lng: number}[];
  preview: boolean;
  trip_id: string | null;
};
export type JourneyStatus = {
  generation: string;
  vehicle_id: string;
  driver_id: string;
  state: 'pending' | 'leased' | 'ready' | 'failed' | 'superseded';
  reason?: string;
  safety_revision?: number;
  distance_evidence?: {remaining_road_m: number; expires_at: string; kind: string; source: string} | null;
  decision_authorized: false;
};
export type RoadPosition = {
  vehicle_id: string; driver_id: string; lat: number; lng: number;
  fix_identity: string; fix_sequence: number; captured_at: string; accuracy_m: number | null;
};

// Identity and sequence describe the native capture, including retries. An old
// location without a source timestamp must never acquire a new capture time.
export function roadPosition(location: {lat: number; lng: number; timestamp?: number; accuracy_m?: number}, vehicle: string, driver: string): RoadPosition | null {
  const timestamp = location.timestamp;
  if (!Number.isSafeInteger(timestamp) || (timestamp ?? -1) < 0 ||
      !Number.isFinite(location.lat) || !Number.isFinite(location.lng) ||
      Math.abs(location.lat) > 90 || Math.abs(location.lng) > 180 || !vehicle || !driver) return null;
  return {
    vehicle_id: vehicle, driver_id: driver, lat: location.lat, lng: location.lng,
    fix_identity: `gnss-${timestamp}`, fix_sequence: timestamp as number,
    captured_at: new Date(timestamp as number).toISOString(),
    accuracy_m: typeof location.accuracy_m === 'number' && Number.isFinite(location.accuracy_m) ? location.accuracy_m : null,
  };
}

export function journeyDistance(status: JourneyStatus | null, now = Date.now()): number | null {
  const evidence = status?.state === 'ready' ? status.distance_evidence : null;
  return evidence && evidence.kind === 'engineering_road_distance' && evidence.source === 'osm_geofabrik_valhalla' &&
    Number.isFinite(evidence.remaining_road_m) && evidence.remaining_road_m >= 0 && Date.parse(evidence.expires_at) > now
    ? evidence.remaining_road_m / 1000 : null;
}
