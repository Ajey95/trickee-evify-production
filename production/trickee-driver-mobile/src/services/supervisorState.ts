import { createOperationalInvalidations } from '@trickee/driver-product/supervisor-core';
import type {KnownSupervisorFault} from '@trickee/driver-product/supervisor-core';
export {
  FAULT_INSTRUCTION,
  createSupervisorState,
  normalizeKnownSupervisorFault,
} from '@trickee/driver-product/supervisor-core';
export type {
  KnownSupervisorFault,
  SupervisorStatus,
} from '@trickee/driver-product/supervisor-core';

type WithdrawalListener = (
  reason: string,
  fault?: KnownSupervisorFault,
  vehicle?: string,
  revision?: number,
) => void;
const withdrawalListeners = new Set<WithdrawalListener>();
export function withdrawOperationalGuidance(
  reason: string,
  fault?: KnownSupervisorFault,
  vehicle?: string,
  revision?: number,
) {
  for (const listener of withdrawalListeners) {
    listener(reason, fault, vehicle, revision);
  }
}
export function notifyOperationalSnapshot() {
  for (const listener of withdrawalListeners) {
    listener('current_snapshot');
  }
}
export function subscribeOperationalWithdrawals(listener: WithdrawalListener) {
  withdrawalListeners.add(listener);
  return () => {
    withdrawalListeners.delete(listener);
  };
}

const invalidations = createOperationalInvalidations();
export const operationalRevision = invalidations.revision;
export const resetOperationalRevisions = invalidations.clear;
export function acceptOperationalInvalidation(value: unknown, driver?: string | null, vehicle?: string | null) {
  const update = invalidations.accept(value, driver, vehicle);
  if (update) withdrawOperationalGuidance('safety_state_changed', update.fault, update.vehicle, update.revision);
}
