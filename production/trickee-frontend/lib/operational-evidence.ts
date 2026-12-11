import { operationalRevision, createSupervisorState, type SupervisorStatus } from './supervisor-state';

const record = (value: unknown): Record<string, any> | null =>
  value && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, any> : null;
export const operationalMono = () => typeof performance === 'object' && typeof performance.now === 'function' ? performance.now() : NaN;

export function decisionEvidence(value: unknown, subject?: string | null) {
  const data = record(value);
  if (!data) return { supervision: null, hasClaim: false, authorized: false, vehicle: subject || null };
  const primary = record(data.supervision) || record(data.assigned_driver?.supervision) ||
    record(data.route_recommendation?.supervision) || record(data.profile?.supervision) ||
    (typeof data.mode === 'string' ? data : null);
  const vehicle = subject || (typeof primary?.vehicle_id === 'string' ? primary.vehicle_id : null);
  const states: Record<string, any>[] = [];
  let hasClaim = false, visited = 0;
  const walk = (item: unknown, depth: number) => {
    if (!item || typeof item !== 'object' || depth > 8 || visited++ > 256) return;
    if (Array.isArray(item)) { for (const child of item.slice(0, 100)) walk(child, depth + 1); return; }
    const row = item as Record<string, any>;
    if (row.decision_authorized === true) hasClaim = true;
    if (typeof row.mode === 'string' && 'can_authorize' in row) {
      if (!vehicle || row.vehicle_id === vehicle) states.push(row);
      return;
    }
    for (const child of Object.values(row)) walk(child, depth + 1);
  };
  walk(data, 0);
  const fault = states.find(state => state.mode === 'fault');
  const authorized = data.decision_authorized === true;
  if (fault) return { supervision: fault, hasClaim, authorized: false, vehicle };
  if (!primary || (vehicle && primary.vehicle_id !== vehicle)) return { supervision: null, hasClaim, authorized: false, vehicle };
  const positiveStates = states.filter(state => state.can_authorize === true);
  const expiredNested = states.some(state => state.mode === 'unavailable' || state.mode === 'fault');
  if (hasClaim && expiredNested) return { supervision: null, hasClaim, authorized: false, vehicle };
  const expiries = positiveStates.map(state => Date.parse(state.expires_at)).filter(Number.isFinite);
  return { supervision: expiries.length ? { ...primary, expires_at: new Date(Math.min(...expiries)).toISOString() } : primary, hasClaim, authorized, vehicle };
}

export function checkedDecisionEvidence(value: unknown, startedWall: number, startedMono: number, subject?: string | null) {
  const evidence = decisionEvidence(value, subject);
  let wall = startedWall, mono = startedMono;
  const machine = createSupervisorState({ wallNow: () => wall, monotonicNow: () => mono, onChange: () => {} });
  machine.activate('decision-response', evidence.vehicle || '', operationalRevision(evidence.vehicle));
  const request = machine.begin();
  wall = Date.now(); mono = operationalMono();
  machine.receive(request, evidence.supervision);
  const supervision = machine.current();
  const remainingMs = machine.remainingMs();
  machine.dispose();
  return { ...evidence, supervision: supervision as SupervisorStatus, remainingMs };
}
