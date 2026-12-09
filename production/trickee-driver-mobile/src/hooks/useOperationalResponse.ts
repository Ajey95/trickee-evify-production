import {useCallback, useLayoutEffect, useMemo, useRef, useState} from 'react';
import {useAuth} from '../context/AuthContext';
import {useLiveData} from '../context/LiveDataContext';
import {ApiError} from '../services/api';
import {
  operationalRevision,
  subscribeOperationalWithdrawals,
  createSupervisorState,
  normalizeKnownSupervisorFault,
  type SupervisorStatus,
} from '../services/supervisorState';

type Machine = ReturnType<typeof createSupervisorState>;
type Instance = {
  key: object;
  active: boolean;
  machine: Machine;
  pending: Ticket | null;
};
type Ticket = {instance: Instance; generation: ReturnType<Machine['begin']>};

export function useOperationalResponse<T extends {supervision?: unknown}>(
  scope: string,
  vehicleId?: string | null,
) {
  const {token, sessionKey, isCurrentSession} = useAuth();
  const {supervision, withdrawSupervision} = useLiveData();
  const [record, publish] = useState<{
    key: object;
    data: T | null;
    status: SupervisorStatus | null;
    error: string;
  } | null>(null);
  const instance = useMemo<Instance>(() => {
    const next: Instance = {
      key: {
        scope,
        vehicleId,
        mode: supervision?.mode,
        source: supervision?.source,
        revision: supervision?.safety_revision,
        inputEnd: supervision?.input_end_at,
        prediction: supervision?.prediction_id,
        reviewed: supervision?.safety_reviewed_at,
      },
      active: false,
      pending: null,
      machine: createSupervisorState({
        onChange: status => {
          if (
            next.active &&
            token &&
            isCurrentSession(sessionKey) &&
            ['unavailable', 'fault'].includes(status.mode)
          ) {
            publish({
              key: next.key,
              data: null,
              status,
              error:
                status.mode === 'fault'
                  ? status.instruction || ''
                  : status.reason_codes.some(
                      reason =>
                        ![
                          'awaiting_current_supervision',
                          'awaiting_current_response',
                        ].includes(reason),
                    )
                  ? 'Current guidance is unavailable. Request fresh evidence.'
                  : '',
            });
          }
        },
      }),
    };
    return next;
  }, [
    scope,
    vehicleId,
    token,
    sessionKey,
    isCurrentSession,
    supervision?.mode,
    supervision?.source,
    supervision?.safety_revision,
    supervision?.input_end_at,
    supervision?.prediction_id,
    supervision?.safety_reviewed_at,
  ]);
  const latest = useRef(instance);
  latest.current = instance;
  useLayoutEffect(() => {
    instance.active = Boolean(token);
    instance.machine.activate(scope, vehicleId || '', operationalRevision(vehicleId));
    const unsubscribe = subscribeOperationalWithdrawals((reason, fault, subject, revision) => {
      if (reason === 'current_snapshot' || (subject && subject !== vehicleId)) return;
      if (revision !== undefined) instance.machine.invalidate(revision, fault);
      else instance.machine.withdraw(reason, fault);
    });
    return () => {
      instance.active = false;
      unsubscribe();
      instance.machine.dispose();
    };
  }, [instance, scope, vehicleId, token]);
  const begin = useCallback((): Ticket => {
    const source = latest.current;
    source.machine.withdraw('awaiting_current_response');
    const ticket = {instance: source, generation: source.machine.begin()};
    source.pending = ticket;
    return ticket;
  }, []);
  const receive = useCallback(
    (ticket: Ticket, data: T, signal?: AbortSignal) => {
      const source = latest.current;
      if (
        ticket.instance !== source ||
        source.pending !== ticket ||
        !source.active ||
        signal?.aborted ||
        !isCurrentSession(sessionKey)
      ) {
        return;
      }
      source.pending = null;
      source.machine.receive(ticket.generation, data.supervision);
      const status = source.machine.current();
      if (
        (data as {decision_authorized?: unknown}).decision_authorized ===
          true &&
        !status.can_authorize
      ) {
        source.machine.withdraw('unsupported_authorization_claim');
        return false;
      }
      if (status.mode === 'verified' || status.mode === 'estimated') {
        publish({key: source.key, data, status, error: ''});
        return true;
      }
      return false;
    },
    [isCurrentSession, sessionKey],
  );
  const fail = useCallback(
    (ticket: Ticket, error: unknown, signal?: AbortSignal) => {
      const source = latest.current;
      if (
        ticket.instance !== source ||
        source.pending !== ticket ||
        !source.active ||
        signal?.aborted ||
        !isCurrentSession(sessionKey)
      ) {
        return;
      }
      source.pending = null;
      const fault =
        error instanceof ApiError
          ? normalizeKnownSupervisorFault(error.data)
          : null;
      source.machine.withdraw('response_unavailable', fault || undefined);
      if (
        fault &&
        (fault.vehicle_id === null || fault.vehicle_id === vehicleId)
      ) {
        withdrawSupervision('known_fault', fault);
      }
      publish({
        key: source.key,
        data: null,
        status: source.machine.current(),
        error: fault?.instruction || 'Current guidance is unavailable.',
      });
    },
    [isCurrentSession, sessionKey, vehicleId, withdrawSupervision],
  );
  const value = record?.key === instance.key ? record : null;
  return {
    data: value?.data || null,
    supervision: value?.status || null,
    error: value?.error || '',
    begin,
    receive,
    fail,
  };
}
