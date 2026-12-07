import type {
  ChargingCostMode,
  ChargingCostView,
  EconomicsCommand,
  EconomicsData,
} from './economicsTypes';

export type ChargingCorrection = {
  amount: string;
  note: string;
  kwh: string;
  latitude: string;
  longitude: string;
};

function decimal(value: string, places: number, limit: number) {
  return (
    new RegExp(`^(?:\\d+(?:\\.\\d{0,${places}})?|\\.\\d{1,${places}})$`).test(
      value,
    ) && Number(value) <= limit
  );
}

export function meterKwhInput(raw: string) {
  const value = raw.trim();
  if (!value) return undefined;
  if (!decimal(value, 6, 10000)) {
    throw new Error(
      'Enter meter kWh from 0 to 10,000 with up to six decimal places.',
    );
  }
  return value;
}

export function chargingCommand(
  receipt: ChargingCostView,
  mode: ChargingCostMode,
  form: ChargingCorrection,
  actionId: string,
): EconomicsCommand {
  if (!receipt.can_edit) throw new Error('This charging session is read-only.');
  if (mode !== 'manual' && receipt.linked_expense_id) {
    throw new Error('Void the linked charging payment in Expenses first.');
  }
  const note = form.note.trim();
  if (mode !== 'estimate' && note.length < 3) {
    throw new Error('Enter a reason with at least three characters.');
  }
  const body: Record<string, unknown> = {
    asset_id: receipt.asset_id,
    currency: receipt.currency,
    action_id: actionId,
    expected_revision: receipt.revision,
    mode,
  };
  if (note) body.note = note;
  if (mode === 'manual') {
    const amount = form.amount.trim();
    if (!decimal(amount, 2, 999999999999.99)) {
      throw new Error('Enter a paid amount with up to two decimal places.');
    }
    body.amount = amount;
  }
  if (mode !== 'exclude') {
    const kwh = meterKwhInput(form.kwh);
    if (kwh !== undefined) body.charged_kwh = kwh;
    const lat = form.latitude.trim();
    const lng = form.longitude.trim();
    if (lat || lng) {
      const coordinate = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/;
      if (
        !coordinate.test(lat) ||
        !coordinate.test(lng) ||
        Math.abs(Number(lat)) > 90 ||
        Math.abs(Number(lng)) > 180
      ) {
        throw new Error('Enter a valid latitude and longitude together.');
      }
      body.latitude = Number(lat);
      body.longitude = Number(lng);
    }
  }
  if (mode === 'estimate' && ['manual', 'excluded'].includes(receipt.status)) {
    body.replace_manual = true;
  }
  return {kind: 'charging', sessionId: receipt.session_id, body};
}

export function scopedChargingSessions(
  data: Pick<EconomicsData, 'charging_sessions'> | null,
  scope: {
    assetId: string;
    owner?: string | null;
    start: string;
    end: string;
    currency: string;
  },
) {
  return (data?.charging_sessions ?? []).filter(
    item =>
      item.asset_id === scope.assetId &&
      (!scope.owner || item.owner_key === scope.owner) &&
      item.local_date >= scope.start &&
      item.local_date <= scope.end &&
      item.currency === scope.currency,
  );
}

export function chargingExpenseOptions(
  sessions: ChargingCostView[],
  entryId?: string,
) {
  return sessions.filter(
    session =>
      session.can_edit &&
      (!session.linked_expense_id || session.linked_expense_id === entryId),
  );
}

export function linkedChargingExpense(
  category: string,
  selectedId: string,
  existingId: string | null | undefined,
  isVoid: boolean,
) {
  if (existingId) {
    if (
      !isVoid &&
      (category !== 'charging' || (selectedId && selectedId !== existingId))
    ) {
      throw new Error(
        'Void the linked charging payment before changing its session or category.',
      );
    }
    return {charging_session_id: existingId};
  }
  return category === 'charging' && selectedId && !isVoid
    ? {charging_session_id: selectedId}
    : {};
}
