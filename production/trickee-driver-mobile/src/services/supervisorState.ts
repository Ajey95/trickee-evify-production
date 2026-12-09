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
) => void;
const withdrawalListeners = new Set<WithdrawalListener>();
export function withdrawOperationalGuidance(
  reason: string,
  fault?: KnownSupervisorFault,
  vehicle?: string,
) {
  for (const listener of withdrawalListeners) {
    listener(reason, fault, vehicle);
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
