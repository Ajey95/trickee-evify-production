import type {
  ChargingCost,
  ChargingCostCommand,
  ChargingLocation,
  ChargingPurchaseFields,
  ChargingTariff,
  ChargingTariffCommand,
} from "../types/finance-charging";
import type { DailyEconomics, WorkExpense } from "../types/finance-economics";

export const chargingStatusLabels = {
  pending: "Estimate pending",
  unavailable: "Cost unavailable",
  estimated: "Estimated purchase",
  manual: "Driver-reported amount",
  excluded: "Excluded from purchases",
};

const energyLabels = {
  engineering_model: "Declared energy estimate",
  driver_reported: "Reported meter reading",
  battery_capacity_soc: "Battery capacity and charge level",
  charging_telemetry: "Charging telemetry",
};

export function chargingEnergySource(source: ChargingCost["energy_source"]) {
  return source ? energyLabels[source] : "Unavailable";
}

export function chargingLocationLabel(location: ChargingLocation) {
  return location.station_name || location.area ||
    (location.latitude != null && location.longitude != null
      ? `${location.latitude}, ${location.longitude}`
      : "Location unavailable");
}

export function httpsLink(value?: string | null) {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    if (url.protocol === "https:" && !url.username && !url.password) return url.href;
  } catch {
    // Older data can contain an incomplete source reference.
  }
  return undefined;
}

export function chargingInvestigation(location: ChargingLocation) {
  const position = location.latitude != null && location.longitude != null
    ? `${location.latitude},${location.longitude}` : undefined;
  const query = location.station_name || position || location.area;
  if (!query) return {};
  const mapsQuery = new URLSearchParams({ api: "1", query });
  if (location.place_id) mapsQuery.set("query_place_id", location.place_id);
  const searchQuery = new URLSearchParams({
    q: [location.station_name || position, location.area, "EV charging operator tariff"].filter(Boolean).join(" "),
  });
  return {
    maps: httpsLink(location.maps_url) || `https://www.google.com/maps/search/?${mapsQuery}`,
    search: `https://www.google.com/search?${searchQuery}`,
  };
}

export function chargingChartPoints<T extends ChargingPurchaseFields>(rows: T[]) {
  return rows.map((row) => ({
    ...row,
    charging_estimated_cost: row.charging_estimated_cost ?? null,
    charging_cost_total: row.charging_cost_total ?? null,
    estimated_cash_after_costs: row.estimated_cash_after_costs ?? null,
  }));
}

type DayScope = Pick<DailyEconomics, "asset_id" | "owner_key" | "date" | "currency">;

export function chargingSessionsForDay(sessions: ChargingCost[], day: DayScope) {
  return sessions.filter((session) =>
    session.asset_id === day.asset_id &&
    session.owner_key === day.owner_key &&
    session.local_date === day.date &&
    session.currency === day.currency,
  );
}

export function availableChargingSessions(sessions: ChargingCost[], day: DayScope, editing?: WorkExpense | null) {
  return chargingSessionsForDay(sessions, day).filter((session) =>
    session.can_edit &&
    (!session.linked_expense_id || session.linked_expense_id === editing?.entry_id),
  );
}

export function expenseChargingLink(
  sessions: ChargingCost[],
  day: DayScope,
  editing: WorkExpense | null,
  category: WorkExpense["category"],
  requested: string,
  voided = false,
) {
  const existing = editing?.is_void ? null : editing?.charging_session_id;
  if (existing) {
    if (category !== "charging" || (requested && requested !== existing)) {
      throw new Error("Void the linked payment before changing its session or category.");
    }
    return existing;
  }
  if (voided || category !== "charging" || !requested) return undefined;
  if (!availableChargingSessions(sessions, day, editing).some((session) => session.session_id === requested)) {
    throw new Error("That charging session is unavailable for this payment.");
  }
  return requested;
}

function decimal(raw: string, field: string, min: number, max: number, places?: number) {
  const value = raw.trim();
  const numeric = Number(value);
  const fraction = (value.split(".")[1] || "").replace(/0+$/, "");
  if (
    !/^-?(?:\d+(?:\.\d*)?|\.\d+)$/.test(value) ||
    !Number.isFinite(numeric) || numeric < min || numeric > max ||
    (places != null && fraction.length > places)
  ) {
    throw new Error(`Enter a valid ${field}.`);
  }
  return value;
}

function position(latitude: string, longitude: string) {
  if (!latitude && !longitude) return {};
  if (!latitude || !longitude) throw new Error("Enter both latitude and longitude.");
  return {
    latitude: Number(decimal(latitude, "latitude from -90 to 90", -90, 90)),
    longitude: Number(decimal(longitude, "longitude from -180 to 180", -180, 180)),
  };
}

function stationReference(raw: string) {
  const input = raw.trim();
  if (!input) return undefined;
  let value = input;
  if (input.includes("://")) {
    const link = httpsLink(input);
    if (!link) throw new Error("Enter a Google Maps station link or Place ID.");
    const url = new URL(link);
    value = url.searchParams.get("query_place_id") ||
      url.searchParams.get("destination_place_id") || url.searchParams.get("place_id") || "";
    if (!["www.google.com", "maps.google.com", "google.com"].includes(url.hostname)) value = "";
  }
  if (!/^[\w-]{1,255}$/.test(value)) {
    throw new Error("Enter a Google Maps station link containing a Place ID, or paste the Place ID.");
  }
  return value;
}

export function chargingReason(raw: string, optional = false) {
  const note = raw.trim();
  if (optional && !note) return undefined;
  if (note.length < 3 || note.length > 255 || !/[\p{L}\p{N}]/u.test(note)) throw new Error("Enter a reason between 3 and 255 characters.");
  return note;
}

export type ChargingCorrectionDraft = {
  mode: ChargingCostCommand["mode"];
  amount: string;
  charged_kwh: string;
  latitude: string;
  longitude: string;
  station_name: string;
  station_reference: string;
  tariff_id: string | null;
  clear_station?: boolean;
  clear_meter?: boolean;
  clear_position?: boolean;
  note: string;
  replace_manual: boolean;
};

export function canCorrectCharging(role: string | undefined, receipt: ChargingCost) {
  return role === "trickee_admin" && receipt.can_edit;
}

export function expenseAuditNote(sessionId: string | undefined, note: string) {
  return sessionId ? chargingReason(note) ?? "" : note;
}

export function chargingTariffOptions(
  tariffs: ChargingTariff[],
  receipt: ChargingCost,
  draft: ChargingCorrectionDraft,
) {
  let station: string | null | undefined = draft.clear_station ? null : receipt.location?.place_id;
  if (draft.station_reference.trim()) {
    try {
      station = stationReference(draft.station_reference);
    } catch {
      station = undefined;
    }
  }
  return tariffs.filter((tariff) => station ? tariff.station_place_id === station : !tariff.station_place_id);
}

export function estimateReasonRequired(receipt: ChargingCost, draft: ChargingCorrectionDraft) {
  const location = receipt.location;
  return ["excluded", "manual"].includes(receipt.status) ||
    !!draft.clear_station || !!draft.clear_meter || !!draft.clear_position || draft.tariff_id !== "" ||
    (!!draft.latitude.trim() && Number(draft.latitude) !== location?.latitude) ||
    (!!draft.longitude.trim() && Number(draft.longitude) !== location?.longitude) ||
    (!!draft.station_name.trim() && draft.station_name.trim() !== location?.station_name) ||
    (!!draft.station_reference.trim() && draft.station_reference.trim() !== location?.place_id) ||
    (!!draft.charged_kwh.trim() &&
      (receipt.energy_source !== "driver_reported" || Number(draft.charged_kwh) !== receipt.energy_kwh));
}

export function chargingCorrection(
  role: string | undefined,
  partnerId: string,
  receipt: ChargingCost,
  draft: ChargingCorrectionDraft,
  tariffs: ChargingTariff[] = [],
): Omit<ChargingCostCommand, "action_id"> {
  if (!partnerId || !canCorrectCharging(role, receipt)) {
    throw new Error("This charging receipt is read-only.");
  }
  if (draft.mode !== "manual" && receipt.linked_expense_id) {
    throw new Error("Void the linked payment before changing the estimate.");
  }
  if (draft.mode === "estimate" && !receipt.can_estimate) {
    throw new Error("Automatic estimates require the original driver and vehicle to be in the current enrollment.");
  }
  const replacesDecision = draft.mode === "estimate" && ["excluded", "manual"].includes(receipt.status);
  if (replacesDecision && !draft.replace_manual) {
    throw new Error("Confirm that this estimate can replace the prior decision.");
  }
  const base = {
    partner_id: partnerId,
    asset_id: receipt.asset_id,
    expected_revision: receipt.revision,
    currency: receipt.currency,
    mode: draft.mode,
  };
  if (draft.mode === "exclude") return { ...base, note: chargingReason(draft.note) };
  const coordinates = draft.clear_position
    ? { latitude: null, longitude: null }
    : position(draft.latitude.trim(), draft.longitude.trim());
  const place = stationReference(draft.station_reference);
  const station = draft.station_name.trim();
  if (station.length > 255) throw new Error("Enter a station name up to 255 characters.");
  const charged = draft.charged_kwh.trim() &&
    decimal(draft.charged_kwh, "meter energy in kWh", 0, 10000, 6);
  if (draft.tariff_id && !chargingTariffOptions(tariffs, receipt, draft).some((item) => item.id === draft.tariff_id)) {
    throw new Error("Confirm a matching station reference before applying this tariff.");
  }
  const location = receipt.location;
  if (location?.place_id && !place && !draft.clear_station &&
      ((station && station !== location.station_name) ||
       (coordinates.latitude !== undefined &&
        (coordinates.latitude !== location.latitude || coordinates.longitude !== location.longitude)))) {
    throw new Error("Confirm or clear the station reference when changing the financial location.");
  }
  const note = chargingReason(draft.note, draft.mode === "estimate" && !estimateReasonRequired(receipt, draft));
  return {
    ...base,
    ...coordinates,
    ...(note ? { note } : {}),
    ...(draft.clear_meter ? { charged_kwh: null } : charged ? { charged_kwh: charged } : {}),
    ...(station ? { station_name: station } : draft.clear_station ? { station_name: null } : {}),
    ...(place ? { station_place_id: place } : draft.clear_station ? { station_place_id: null } : {}),
    ...(draft.tariff_id !== "" ? { tariff_id: draft.tariff_id } : {}),
    ...(replacesDecision ? { replace_manual: true } : {}),
    ...(draft.mode === "manual" ? { amount: decimal(draft.amount, "payment amount", 0, 999999999999.99, 2) } : {}),
  };
}

export type ChargingTariffDraft = {
  name: string;
  region: string;
  latitude: string;
  longitude: string;
  radius_m: string;
  station_reference: string;
  currency: string;
  unit_price_per_kwh: string;
  session_fee: string;
  efficiency_percent: string;
  valid_from: string;
  valid_to: string;
  source_url: string;
  source_checked_on: string;
};

function utcDay(day: string) {
  const date = new Date(`${day}T00:00:00Z`);
  if (!Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== day) {
    throw new Error("Enter a valid date.");
  }
  return date.getTime() / 86400000;
}

export function chargingTariffCommand(
  partnerId: string,
  draft: ChargingTariffDraft,
  reviewed: boolean,
  today: string,
  supersedes?: string,
): Omit<ChargingTariffCommand, "action_id"> {
  if (!partnerId || !reviewed) throw new Error("Review the operator source before publishing.");
  const name = draft.name.trim();
  const region = draft.region.trim();
  if (!name || name.length > 120 || !region || region.length > 120) {
    throw new Error("Enter a tariff name and locality of up to 120 characters each.");
  }
  const station = stationReference(draft.station_reference);
  const location = position(draft.latitude.trim(), draft.longitude.trim());
  if (!station && location.latitude == null) throw new Error("Enter a station reference or a complete geofence.");
  const source = draft.source_url.trim();
  if (source.length > 1000 || !httpsLink(source)) throw new Error("Use a public HTTPS operator source.");
  const validity = utcDay(draft.valid_to) - utcDay(draft.valid_from);
  if (validity < 0 || validity > 366) throw new Error("Choose a validity period of up to 366 days.");
  const age = utcDay(today) - utcDay(draft.source_checked_on);
  if (age < 0 || age > 90) throw new Error("Review the operator source within the last 90 days.");
  const currency = draft.currency.trim().toUpperCase();
  if (!/^[A-Z]{3}$/.test(currency)) throw new Error("Enter a three-letter currency code.");
  return {
    partner_id: partnerId,
    ...(supersedes ? { supersedes_tariff_id: supersedes } : {}),
    name,
    region,
    ...location,
    radius_m: Number(decimal(draft.radius_m, "radius from 1 to 25,000 metres", 1, 25000, 0)),
    ...(station ? { station_place_id: station } : {}),
    currency,
    unit_price_per_kwh: decimal(draft.unit_price_per_kwh, "price per kWh", 0, 1_000_000, 4),
    session_fee: decimal(draft.session_fee || "0", "fixed session fee", 0, 999999999999.99, 2),
    charging_efficiency: String(Number(decimal(draft.efficiency_percent, "charging efficiency from 10 to 100 percent", 10, 100, 4)) / 100),
    valid_from: draft.valid_from,
    valid_to: draft.valid_to,
    source_url: source,
    source_checked_on: draft.source_checked_on,
  };
}

export function createChargingSubmission(nextActionId = () => crypto.randomUUID()) {
  let mounted = true;
  let pending: AbortController | null = null;
  const retryIds = new Map<string, string>();
  return {
    close() {
      mounted = false;
      pending?.abort();
      retryIds.clear();
    },
    start<Body extends object, Result>(
      path: string,
      body: Body,
      send: (body: Body & { action_id: string }, signal: AbortSignal) => Promise<Result>,
    ) {
      if (pending || !mounted) return undefined;
      const key = JSON.stringify([path, body]);
      const action = retryIds.get(key) ?? nextActionId();
      retryIds.set(key, action);
      const controller = new AbortController();
      pending = controller;
      async function submit() {
        try {
          const result = await send({ ...body, action_id: action }, controller.signal);
          retryIds.delete(key);
          return result;
        } finally {
          pending = null;
        }
      }
      return { result: submit(), isCurrent: () => mounted };
    },
  };
}
