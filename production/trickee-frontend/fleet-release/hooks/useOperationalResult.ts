'use client';

import { useEffect, useLayoutEffect, useMemo, useState } from 'react';
import {ownsFleetDemoResult} from '@/fleet-release/lib/fleet-workspace-session';
import { useAuth } from '@/fleet-release/components/FleetAuthBridge';
import { AUTH_SESSION_EVENT, isAuthSessionEvent, readAuthSessionVersion } from '@/lib/auth-storage';
import { checkedDecisionEvidence, operationalMono } from '@/fleet-release/lib/operational-evidence';
import {
  normalizeKnownSupervisorFault, subscribeOperationalWithdrawals,
  type KnownSupervisorFault, type SupervisorStatus,
} from '@/fleet-release/lib/supervisor-state';

type Response<T> = { success: boolean; data: T; status?: number; error?: string };
type Ticket = { generation: number; wall: number; mono: number };
type Published<T> = { scope: string; data: T | null; error: string; supervision: SupervisorStatus | null };

export function useOperationalResult<T>(subjectScope: string, vehicle?: string | null, requireAuthority = false, requireEvidence = false) {
  const { user, status, reauthorizing } = useAuth();
  const [epoch, bump] = useState(0);
  const allowed = Boolean(status === 'authenticated' && !reauthorizing && user &&
    ['driver', 'fleet_operator', 'trickee_admin'].includes(user.role));
  const scope = JSON.stringify([subjectScope, vehicle, status, reauthorizing, user?.id, user?.role,
    user?.fleet_id, user?.driver_id, readAuthSessionVersion(), epoch]);
  const [published, setPublished] = useState<Published<T> | null>(null);
  const box = useMemo(() => {
    const context = {
      vehicle: vehicle || null, generation: 0, active: false,
      timer: null as ReturnType<typeof setTimeout> | null,
      warning: null as KnownSupervisorFault | null,
    };
    const clearTimer = () => { if (context.timer !== null) clearTimeout(context.timer); context.timer = null; };
    const withdraw = (reason: string, fault?: KnownSupervisorFault) => {
      context.generation++; clearTimer();
      if (fault && (!context.vehicle || fault.vehicle_id === context.vehicle)) context.warning = fault;
      if (context.active) setPublished({ scope, data: null, error: context.warning?.instruction || reason, supervision: context.warning
        ? { ...context.warning, source: null, range_lower_km: null, estimated_soc_pct: null } : null });
    };
    return {
      start() { context.active = allowed; withdraw(''); },
      stop() { context.active = false; context.generation++; clearTimer(); },
      withdraw,
      begin(): Ticket {
        withdraw('');
        return { generation: context.generation, wall: Date.now(), mono: operationalMono() };
      },
      receive(ticket: Ticket, response: Response<T>) {
        if (!context.active || ticket.generation !== context.generation) return;
        if (!response.success) {
          const fault = response.status === 503 ? normalizeKnownSupervisorFault(response.data) : null;
          return withdraw(fault?.instruction || response.error || 'Current guidance is unavailable.', fault || undefined);
        }
        if (ownsFleetDemoResult(response.data, vehicle)) {
          clearTimer();
          setPublished({scope, data: response.data, error: '', supervision: null});
          return;
        }
        const evidence = checkedDecisionEvidence(response.data, ticket.wall, ticket.mono, vehicle);
        context.vehicle = evidence.vehicle;
        if (evidence.supervision.mode === 'fault') {
          const fault = normalizeKnownSupervisorFault({ ...evidence.supervision, decision_authorized: false });
          return withdraw(fault?.instruction || 'Vehicle inspection is required.', fault || undefined);
        }
        if (requireEvidence && (!['verified', 'estimated'].includes(evidence.supervision.mode) || evidence.remainingMs <= 0)) {
          const body = response.data as Record<string, unknown> | null;
          if (!requireAuthority && !evidence.hasClaim && body?.escalated === true && body.decision_authorized !== true) {
            setPublished({ scope, data: {
              escalated: true,
              answer: 'This may be a safety issue. Stop in a safe place and contact fleet support immediately.',
            } as unknown as T, error: '', supervision: null });
            return;
          }
          return withdraw('Current supervisor evidence is unavailable. Request fresh guidance.');
        }
        if (requireAuthority && !evidence.authorized) return withdraw('Current journey guidance is unavailable.');
        if ((requireAuthority || evidence.hasClaim) &&
            (!evidence.hasClaim || !evidence.supervision.can_authorize || evidence.remainingMs <= 0))
          return withdraw('Current journey guidance is unavailable. Refresh the vehicle and route evidence.');
        context.warning = null;
        clearTimer();
        setPublished({ scope, data: response.data, error: '', supervision: evidence.supervision });
        if (evidence.remainingMs > 0) context.timer = setTimeout(() => withdraw('Current guidance has expired.'), evidence.remainingMs);
      },
      subject: () => context.vehicle,
    };
  }, [scope, vehicle, requireAuthority, requireEvidence, allowed]);
  useLayoutEffect(() => {
    box.start();
    return () => box.stop();
  }, [box]);
  useEffect(() => {
    const unsubscribe = subscribeOperationalWithdrawals((reason, fault, subject) => {
      if (reason === 'current_snapshot' || (subject && box.subject() && subject !== box.subject()) ||
          (fault?.vehicle_id && box.subject() && fault.vehicle_id !== box.subject())) return;
      box.withdraw(fault?.instruction || 'Current guidance was withdrawn.', fault);
    });
    const unavailable = () => {
      if (document.visibilityState !== 'visible' || navigator.onLine === false) box.withdraw('Current guidance is unavailable while this view is inactive.');
    };
    const changed = (event: Event) => { if (isAuthSessionEvent(event)) bump(value => value + 1); };
    document.addEventListener('visibilitychange', unavailable);
    window.addEventListener('offline', unavailable);
    window.addEventListener(AUTH_SESSION_EVENT, changed);
    window.addEventListener('storage', changed);
    return () => {
      unsubscribe(); document.removeEventListener('visibilitychange', unavailable);
      window.removeEventListener('offline', unavailable);
      window.removeEventListener(AUTH_SESSION_EVENT, changed);
      window.removeEventListener('storage', changed);
    };
  }, [box]);
  const value = published?.scope === scope ? published : null;
  return { data: value?.data || null, error: value?.error || '', supervision: value?.supervision || null,
    begin: box.begin, receive: box.receive, clear: box.withdraw };
}
