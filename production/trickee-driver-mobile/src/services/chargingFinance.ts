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
  stationDecision?: 'keep' | 'clear';
  clearMeter?: boolean;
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

function chargingReason(raw: string, required: boolean) {
  const note = raw.trim();
  if (
    (required || note) &&
    (note.length < 3 || note.length > 255 || !/[\p{L}\p{N}]/u.test(note))
  ) {
    throw new Error('Enter a reason with at least three characters.');
  }
  return note;
}

export function chargingExpenseAuditNote(sessionId: unknown, note: string) {
  return sessionId ? chargingReason(note, true) : note;
}

function coordinatesChanged(
  receipt: ChargingCostView,
  form: ChargingCorrection,
) {
  return (
    (form.latitude.trim() &&
      Number(form.latitude) !== receipt.location.latitude) ||
    (form.longitude.trim() &&
      Number(form.longitude) !== receipt.location.longitude)
  );
}

export function chargingEstimateReasonRequired(
  receipt: ChargingCostView,
  form: ChargingCorrection,
) {
  return (
    ['manual', 'excluded'].includes(receipt.status) ||
    !!form.clearMeter ||
    form.stationDecision === 'clear' ||
    !!coordinatesChanged(receipt, form) ||
    (!!form.kwh.trim() &&
      (receipt.energy_source !== 'driver_reported' ||
        Number(form.kwh) !== receipt.energy_kwh))
  );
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
  if (mode === 'estimate' && !receipt.can_estimate) {
    throw new Error(
      'Refreshing an estimate requires the current finance enrollment.',
    );
  }
  const body: Record<string, unknown> = {
    asset_id: receipt.asset_id,
    currency: receipt.currency,
    action_id: actionId,
    expected_revision: receipt.revision,
    mode,
  };

  if (mode === 'manual') {
    const amount = form.amount.trim();
    if (!decimal(amount, 2, 999999999999.99)) {
      throw new Error('Enter a paid amount with up to two decimal places.');
    }
    body.amount = amount;
  }
  if (mode !== 'exclude') {
    const kwh = form.clearMeter ? null : meterKwhInput(form.kwh);
    if (kwh !== undefined) body.charged_kwh = kwh;
    if (form.stationDecision === 'clear') {
      body.station_name = null;
      body.station_place_id = null;
    } else if (form.stationDecision === 'keep' && receipt.location.place_id) {
      body.station_place_id = receipt.location.place_id;
    } else if (receipt.location.place_id && coordinatesChanged(receipt, form)) {
      throw new Error(
        'Confirm or remove the recorded station identity when correcting coordinates.',
      );
    }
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
  const note = chargingReason(
    form.note,
    mode !== 'estimate' || chargingEstimateReasonRequired(receipt, form),
  );
  if (note) body.note = note;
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
