export const FAULT_INSTRUCTION =
  'Stop in a safe place and arrange a battery inspection before returning to service.';

export type KnownSupervisorFault = {
  mode: 'fault';
  vehicle_id: string | null;
  can_authorize: false;
  decision_authorized: false;
  reason_codes: string[];
  instruction: string;
};
export type SupervisorStatus = {
  vehicle_id: string | null;
  mode: 'verified' | 'estimated' | 'unavailable' | 'fault';
  source: string | null;
  can_authorize: boolean;
  range_lower_km: number | null;
  estimated_soc_pct: number | null;
  reason_codes: string[];
  evaluated_at?: string;
  expires_at?: string;
  input_end_at?: string | null;
  bms_observed_at?: string | null;
  safety_revision?: number;
  confidence?: string;
  instruction?: string;
  policy_version?: string;
  prediction_id?: string | null;
  safety_reviewed_at?: string | null;
};

const object = (value: unknown): Record<string, unknown> | null =>
  value !== null && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null;
const vehicleId = (value: unknown): value is string | null =>
  value === null || (typeof value === 'string' && value.length > 0 && value.length <= 64);
const reasonsOf = (value: unknown) => Array.isArray(value)
  ? value.filter((reason): reason is string => typeof reason === 'string' && /^[a-z0-9_]{1,80}$/.test(reason)).slice(0, 20)
  : [];

// Only the documented late-fault 503 envelope crosses the error boundary.
// Neither arbitrary error bodies nor their instructions become UI guidance.
export function normalizeKnownSupervisorFault(value: unknown): KnownSupervisorFault | null {
  const data = object(value);
  if (!data || data.mode !== 'fault' || data.can_authorize !== false ||
      data.decision_authorized !== false || !vehicleId(data.vehicle_id) ||
      !Array.isArray(data.reason_codes) ||
      !data.reason_codes.includes('battery_fault_requires_review')) return null;
  return {
    mode: 'fault', vehicle_id: data.vehicle_id, can_authorize: false,
    decision_authorized: false, reason_codes: ['battery_fault_requires_review'],
    instruction: FAULT_INSTRUCTION,
  };
}

export function createOperationalInvalidations() {
  const revisions = new Map<string, number>();
  return {
    clear: () => revisions.clear(),
    revision: (vehicle?: string | null) => vehicle ? revisions.get(vehicle) ?? -1 : -1,
    accept(value: unknown, driver?: string | null, vehicle?: string | null) {
      const data = object(value);
      if (!data || data.version !== 1 || data.invalidate !== true ||
          typeof data.vehicle_id !== 'string' || !vehicleId(data.vehicle_id) ||
          typeof data.driver_id !== 'string' || !vehicleId(data.driver_id) ||
          typeof data.safety_revision !== 'number' || !Number.isSafeInteger(data.safety_revision) || data.safety_revision < 0 ||
          (data.reason !== 'battery_fault_requires_review' && data.reason !== 'current_status_required') ||
          (driver && data.driver_id !== driver) || (vehicle && data.vehicle_id !== vehicle)) return null;
      if (data.safety_revision <= (revisions.get(data.vehicle_id) ?? -1)) return null;
      revisions.set(data.vehicle_id, data.safety_revision);
      return {
        vehicle: data.vehicle_id, revision: data.safety_revision,
        fault: data.reason === 'battery_fault_requires_review' ? {
          mode: 'fault' as const, vehicle_id: data.vehicle_id, can_authorize: false as const,
          decision_authorized: false as const, reason_codes: ['battery_fault_requires_review'],
          instruction: FAULT_INSTRUCTION,
        } : undefined,
      };
    },
  };
}

type RequestGeneration = {
  generation: number;
  scope: string;
  vehicle: string;
  startedWall: number;
  startedMono: number;
};
type Options = {
  wallNow?: () => number;
  monotonicNow?: () => number;
  onChange: (status: SupervisorStatus) => void;
};

export function createSupervisorState({
  wallNow = () => Date.now(),
  monotonicNow = () => typeof performance === 'object' && typeof performance.now === 'function' ? performance.now() : NaN,
  onChange,
}: Options) {
  let generation = 0;
  let scope = '';
  let vehicle = '';
  let latest: RequestGeneration | null = null;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let expiresMono = -Infinity;
  let receivedWall = Infinity;
  let maxRevision = -1;
  const unavailable = (reason: string): SupervisorStatus => ({
    vehicle_id: vehicle || null, mode: 'unavailable', source: null,
    can_authorize: false, range_lower_km: null, estimated_soc_pct: null,
    reason_codes: [reason],
  });
  let status = unavailable('vehicle_context_required');
  const cancelTimer = () => {
    if (timer !== null) clearTimeout(timer);
    timer = null;
  };
  const publish = (value: SupervisorStatus) => {
    cancelTimer();
    status = value;
    onChange(value);
  };
  const withdraw = (reason: string, fault?: KnownSupervisorFault) => {
    generation++;
    latest = null;
    const matchingFault = fault && (fault.vehicle_id === null || fault.vehicle_id === vehicle);
    if (matchingFault) {
      publish({ ...fault, source: null, range_lower_km: null, estimated_soc_pct: null });
    } else if (status.mode === 'fault') {
      // A broken connection cannot establish inspection or clearance.
      publish(status);
    } else publish(unavailable(reason));
  };
  const current = () => {
    if ((status.mode === 'verified' || status.mode === 'estimated') &&
        (!Number.isFinite(monotonicNow()) || monotonicNow() >= expiresMono ||
         wallNow() < receivedWall || wallNow() >= Date.parse(status.expires_at || ''))) {
      withdraw('decision_expired_or_clock_uncertain');
    }
    return status;
  };
  return {
    activate(nextScope: string, nextVehicle: string, minimumRevision = -1) {
      generation++;
      scope = nextScope;
      vehicle = nextVehicle;
      latest = null;
      maxRevision = minimumRevision;
      publish(unavailable('awaiting_current_supervision'));
    },
    invalidate(revision: number, fault?: KnownSupervisorFault) {
      if (!Number.isSafeInteger(revision) || revision <= maxRevision) return;
      maxRevision = revision;
      withdraw('safety_state_changed', fault);
      publish({ ...status, safety_revision: revision });
    },
    begin(): RequestGeneration {
      latest = { generation, scope, vehicle, startedWall: wallNow(), startedMono: monotonicNow() };
      return latest;
    },
    receive(request: RequestGeneration, value: unknown) {
      if (latest !== request || request.generation !== generation ||
          request.scope !== scope || request.vehicle !== vehicle) return;
      const data = object(value);
      if (!data || data.vehicle_id !== vehicle) return withdraw('vehicle_context_changed');
      const revision = typeof data.safety_revision === 'number' && Number.isSafeInteger(data.safety_revision)
        ? data.safety_revision : null;
      if (maxRevision >= 0 && (revision === null || revision < maxRevision)) return withdraw('safety_state_changed');
      if (revision !== null) maxRevision = Math.max(maxRevision, revision);
      if (data.mode === 'fault' && data.can_authorize === false) {
        return withdraw('battery_fault_requires_review', {
          mode: 'fault', vehicle_id: vehicle, can_authorize: false, decision_authorized: false,
          reason_codes: ['battery_fault_requires_review'], instruction: FAULT_INSTRUCTION,
        });
      }
      if (data.mode === 'unavailable') {
        generation++;
        latest = null;
        const reasons = reasonsOf(data.reason_codes);
        return publish({ ...unavailable('supervision_unavailable'), ...(reasons.length ? { reason_codes: reasons } : {}) });
      }
      const verified = data.mode === 'verified' && data.source === 'v4.1' &&
        data.can_authorize === true && data.confidence === 'engineering_reserve';
      const estimated = data.mode === 'estimated' && data.source === 'gps_vehicle_baseline' &&
        data.can_authorize === false && data.confidence === 'heuristic_unvalidated';
      const evaluated = typeof data.evaluated_at === 'string' ? Date.parse(data.evaluated_at) : NaN;
      const expires = typeof data.expires_at === 'string' ? Date.parse(data.expires_at) : NaN;
      const nowMono = monotonicNow();
      const nowWall = wallNow();
      const elapsed = nowMono - request.startedMono;
      // Subtract the entire flight from the server evaluation window. This
      // remains conservative when the client wall clock is behind the server.
      const remaining = Math.min(expires - nowWall, expires - evaluated - elapsed);
      if ((!verified && !estimated) || data.policy_version !== 'ev-supervisor-v1' ||
          typeof data.range_lower_km !== 'number' || !Number.isFinite(data.range_lower_km) || data.range_lower_km < 0 ||
          typeof data.estimated_soc_pct !== 'number' || !Number.isFinite(data.estimated_soc_pct) ||
          data.estimated_soc_pct < 0 || data.estimated_soc_pct > 100 ||
          !Number.isFinite(remaining) || remaining <= 0 || elapsed < 0 ||
          !Number.isFinite(nowMono) || !Number.isFinite(nowWall) || nowWall < request.startedWall) {
        return withdraw('supervision_expired_or_unsupported');
      }
      const reasons = reasonsOf(data.reason_codes);
      expiresMono = nowMono + remaining;
      receivedWall = nowWall;
      publish({
        vehicle_id: vehicle, mode: verified ? 'verified' : 'estimated', source: data.source as string,
        can_authorize: verified, range_lower_km: data.range_lower_km,
        estimated_soc_pct: data.estimated_soc_pct, reason_codes: reasons,
        evaluated_at: data.evaluated_at as string, expires_at: data.expires_at as string,
        input_end_at: typeof data.input_end_at === 'string' ? data.input_end_at : null,
        bms_observed_at: typeof data.bms_observed_at === 'string' ? data.bms_observed_at : null,
        ...(revision !== null ? { safety_revision: revision } : {}),
        confidence: data.confidence as string,
        policy_version: 'ev-supervisor-v1',
        prediction_id: typeof data.prediction_id === 'string' ? data.prediction_id.slice(0, 128) : null,
        safety_reviewed_at: typeof data.safety_reviewed_at === 'string' ? data.safety_reviewed_at : null,
      });
      timer = setTimeout(() => withdraw('decision_expired'), remaining);
    },
    current,
    remainingMs() {
      return status.mode === 'verified' || status.mode === 'estimated'
        ? Math.max(0, Math.min(expiresMono - monotonicNow(), Date.parse(status.expires_at || '') - wallNow())) : 0;
    },
    withdraw,
    dispose() {
      generation++;
      latest = null;
      cancelTimer();
    },
  };
}
