import {useCallback, useEffect, useRef, useState} from 'react';
import type {JourneyRequest, JourneyStatus} from './journey';

export type JourneyTransport = {
  prepare: (body: JourneyRequest) => Promise<JourneyStatus>;
  status: (generation: string) => Promise<JourneyStatus>;
  cancel: (generation: string) => Promise<unknown>;
};

export function useJourney(scope: string, transport: JourneyTransport, enabled = true) {
  const [record, setRecord] = useState<{scope: string; status: JourneyStatus | null; error: string} | null>(null);
  const epoch = useRef(0);
  const busy = useRef<number | null>(null);
  const current = useRef<JourneyStatus | null>(null);
  const publish = useCallback((status: JourneyStatus | null, error = '') => {
    current.current = status;
    setRecord({scope, status, error});
  }, [scope]);
  useEffect(() => {
    current.current = null;
    return () => {
      epoch.current++;
      busy.current = null;
      const old = current.current;
      current.current = null;
      if (old) void transport.cancel(old.generation).catch(() => {});
    };
  }, [scope, transport]);
  const cancel = useCallback(async () => {
    const own = ++epoch.current;
    const old = current.current;
    publish(null);
    if (old) {
      try { await transport.cancel(old.generation); }
      catch { if (own === epoch.current) publish(null, 'Cancellation could not be confirmed. Guidance is withdrawn; reconnect and check the journey.'); }
    }
  }, [transport, publish]);
  const prepare = useCallback(async (body: JourneyRequest) => {
    if (!enabled || busy.current !== null) return;
    const own = ++epoch.current;
    busy.current = own;
    const old = current.current;
    publish(null);
    try {
      if (old) await transport.cancel(old.generation);
      if (own !== epoch.current) return;
      const status = await transport.prepare(body);
      if (own !== epoch.current) {
        await transport.cancel(status.generation);
        return;
      }
      if (status.vehicle_id !== body.vehicle_id || status.driver_id !== body.driver_id || status.decision_authorized !== false)
        throw Error('Invalid journey scope');
      publish(status);
    } catch {
      if (own === epoch.current) publish(null, 'Journey preparation is unavailable. A fresh GPS fix, supported vehicle and current access are required.');
    } finally {
      if (busy.current === own) {
        busy.current = null;
        setRecord(previous => previous ? {...previous} : previous);
      }
    }
  }, [enabled, transport, publish]);
  const refresh = useCallback(async () => {
    const old = current.current;
    if (!enabled || !old) return;
    const own = epoch.current;
    try {
      const status = await transport.status(old.generation);
      if (own !== epoch.current) return;
      if (status.generation !== old.generation || status.vehicle_id !== old.vehicle_id || status.driver_id !== old.driver_id || status.decision_authorized !== false)
        throw Error('Invalid journey scope');
      publish(status);
    } catch {
      if (own === epoch.current) publish(null, 'Current journey status is unavailable. Guidance is withdrawn.');
    }
  }, [enabled, transport, publish]);
  const status = record?.scope === scope ? record.status : null;
  useEffect(() => {
    if (!enabled || !status || ['failed', 'superseded'].includes(status.state)) return;
    const timer = setTimeout(() => void refresh(), status.state === 'ready' ? 5000 : 1000);
    return () => clearTimeout(timer);
  }, [enabled, status, refresh]);
  return {status, preparing: busy.current !== null, error: record?.scope === scope ? record.error : '', prepare, cancel, refresh};
}
