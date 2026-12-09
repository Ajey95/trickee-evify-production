import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import {API_BASE_URL} from '../config';
import {api, ApiError} from '../services/api';
import {
  operationalRevision,
  createSupervisorState,
  normalizeKnownSupervisorFault,
  subscribeOperationalWithdrawals,
  type KnownSupervisorFault,
  type SupervisorStatus,
} from '../services/supervisorState';

const REFRESH_MS = 5000;
const unavailable: SupervisorStatus = {
  vehicle_id: null,
  mode: 'unavailable',
  source: null,
  can_authorize: false,
  range_lower_km: null,
  estimated_soc_pct: null,
  reason_codes: ['awaiting_current_supervision'],
};
type Options = {
  token: string | null;
  sessionKey: object | null;
  isCurrentSession: (key: object | null) => boolean;
  vehicleId: string | null;
  enabled: boolean;
};
type Instance = {
  marker: object;
  active: boolean;
  lastStarted: number;
  machine: ReturnType<typeof createSupervisorState>;
};
const mono = () =>
  typeof performance === 'object' && typeof performance.now === 'function'
    ? performance.now()
    : NaN;

export function useLiveSupervisor({
  token,
  sessionKey,
  isCurrentSession,
  vehicleId,
  enabled,
}: Options) {
  const [record, publish] = useState<{
    marker: object;
    status: SupervisorStatus;
  } | null>(null);
  const instance = useMemo<Instance>(() => {
    const next: Instance = {
      marker: {vehicleId},
      active: false,
      lastStarted: -Infinity,
      machine: createSupervisorState({
        onChange: status => {
          if (next.active && isCurrentSession(sessionKey)) {
            publish({marker: next.marker, status});
          }
        },
      }),
    };
    return next;
  }, [sessionKey, isCurrentSession, vehicleId]);
  const latest = useRef(instance);
  latest.current = instance;
  const refreshRef = useRef<(() => void) | null>(null);
  const withdrawRef = useRef<
    ((reason: string, fault?: KnownSupervisorFault) => void) | null
  >(null);
  useLayoutEffect(() => {
    instance.active = true;
    instance.machine.activate(
      JSON.stringify([API_BASE_URL, vehicleId]),
      vehicleId || '',
      operationalRevision(vehicleId),
    );
    return () => {
      instance.active = false;
      instance.machine.dispose();
    };
  }, [instance, vehicleId]);
  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout> | null = null;
    let request: AbortController | null = null;
    let pending = false;
    const current = () =>
      live &&
      enabled &&
      Boolean(token && vehicleId) &&
      isCurrentSession(sessionKey);
    const clearTimer = () => {
      if (timer !== null) {
        clearTimeout(timer);
      }
      timer = null;
    };
    const cancel = () => {
      clearTimer();
      request?.abort();
      request = null;
    };
    const schedule = () => {
      clearTimer();
      if (!current()) {
        return;
      }
      const elapsed = mono() - instance.lastStarted;
      timer = setTimeout(
        () => {
          timer = null;
          void refresh();
        },
        Number.isFinite(elapsed)
          ? Math.max(0, REFRESH_MS - elapsed)
          : REFRESH_MS,
      );
    };
    async function refresh() {
      if (!current() || pending || !token || !vehicleId) {
        return;
      }
      if (!Number.isFinite(mono())) {
        instance.machine.withdraw('client_clock_uncertain');
        schedule();
        return;
      }
      if (mono() - instance.lastStarted < REFRESH_MS) {
        schedule();
        return;
      }
      clearTimer();
      instance.lastStarted = mono();
      const controller = new AbortController();
      request = controller;
      pending = true;
      const generation = instance.machine.begin();
      try {
        const value = await api.supervisorStatus(
          token,
          vehicleId,
          controller.signal,
        );
        if (current() && !controller.signal.aborted) {
          instance.machine.receive(generation, value);
        }
      } catch (error) {
        if (current() && !controller.signal.aborted) {
          instance.machine.withdraw(
            'status_unavailable',
            error instanceof ApiError
              ? normalizeKnownSupervisorFault(error.data) || undefined
              : undefined,
          );
        }
      } finally {
        pending = false;
        if (request === controller) {
          request = null;
        }
        schedule();
      }
    }
    const withdrawCurrent = (reason: string, fault?: KnownSupervisorFault) => {
      cancel();
      instance.machine.withdraw(reason, fault);
      schedule();
    };
    withdrawRef.current = withdrawCurrent;
    refreshRef.current = current()
      ? () => {
          void refresh();
        }
      : null;
    if (current()) {
      void refresh();
    } else {
      instance.machine.withdraw('view_or_stream_unavailable');
    }
    const unsubscribe = subscribeOperationalWithdrawals(
      (reason, fault, subject, revision) => {
        if (
          reason === 'authority_changed' ||
          (subject && subject !== vehicleId) ||
          (fault?.vehicle_id && fault.vehicle_id !== vehicleId)
        ) {
          return;
        }
        if (reason === 'current_snapshot') {
          void refresh();
          return;
        }
        cancel();
        if (revision !== undefined) instance.machine.invalidate(revision, fault);
        else instance.machine.withdraw(reason, fault);
        schedule();
      },
    );
    return () => {
      live = false;
      cancel();
      unsubscribe();
      if (withdrawRef.current === withdrawCurrent) {
        withdrawRef.current = null;
        refreshRef.current = null;
      }
      instance.machine.withdraw('view_or_stream_unavailable');
    };
  }, [instance, token, sessionKey, isCurrentSession, vehicleId, enabled]);
  const refresh = useCallback(() => refreshRef.current?.(), []);
  const withdraw = useCallback(
    (reason: string, fault?: KnownSupervisorFault) => {
      if (withdrawRef.current) {
        withdrawRef.current(reason, fault);
      } else {
        latest.current.machine.withdraw(reason, fault);
      }
    },
    [],
  );
  const scoped =
    record?.marker === instance.marker && isCurrentSession(sessionKey)
      ? record.status
      : unavailable;
  const supervision = enabled || scoped.mode === 'fault' ? scoped : unavailable;
  return {supervision, refresh, withdraw};
}
