// DTOs for the shared finance economics API; calculations stay on the server.
export type RateCard = {
  id: string;
  partner_id: string;
  name: string;
  region: string;
  work_type: 'ride' | 'delivery';
  vehicle_type: string;
  currency: string;
  valid_from: string;
  valid_to: string;
  source_url: string;
  source_checked_on: string;
  is_active: boolean;
  rates: Record<string, string | null>;
};
export type EconomicsAsset = {
  id: string;
  label: string;
  rate_card_ids: string[];
};
export type ChargingCostView = {
  session_id: string;
  asset_id: string;
  owner_key: string;
  revision: number;
  local_date: string;
  status: 'pending' | 'unavailable' | 'estimated' | 'manual' | 'excluded';
  amount: number | null;
  estimated_amount: number | null;
  estimated_currency?: string | null;
  currency: string;
  energy_kwh: number | null;
  energy_source:
    | 'driver_reported'
    | 'charging_telemetry'
    | 'battery_capacity_soc'
    | null;
  unit_price_per_kwh: number | null;
  session_fee: number | null;
  charging_efficiency: number | null;
  source:
    | 'manual'
    | 'reviewed_tariff'
    | 'google_search'
    | 'unavailable'
    | 'pending';
  source_url: string | null;
  source_checked_on: string | null;
  source_quote: string | null;
  location: {
    latitude: number | null;
    longitude: number | null;
    area: string | null;
    station_name: string | null;
    place_id: string | null;
    maps_url: string | null;
  };
  reason: string | null;
  correction_note: string | null;
  can_edit: boolean;
  can_estimate: boolean;
  tariff_id: string | null;
  linked_expense_id?: string | null;
};
export type ChargingCostMode = 'estimate' | 'manual' | 'exclude';
type ChargingTotals = {
  charging_estimated_cost?: number | null;
  charging_cost_total?: number | null;
  estimated_cash_after_costs?: number | null;
  missing_charging_cost_count?: number;
};
export type WorkExpense = {
  id: string;
  asset_id: string;
  owner_key: string;
  entry_id: string;
  revision: number;
  local_date: string;
  currency: string;
  category: 'charging' | 'toll' | 'parking' | 'maintenance' | 'other';
  amount: number;
  note: string;
  is_void: boolean;
  charging_session_id?: string | null;
};
export type DayCoverage = {
  earnings_complete?: boolean;
  expenses_complete?: boolean;
  energy_cost_override?: string | null;
  energy_reference?: string;
};
export type Efficiency = {
  state: string;
  wh_per_km: number | null;
  distance_km: number | null;
  net_kwh: number | null;
  regen_kwh: number | null;
  extra_energy_cost: number | null;
  reason: string;
};
export type DailyEconomics = ChargingTotals & {
  date: string;
  asset_id: string;
  asset_label: string;
  owner_key: string;
  driver_reference: string;
  currency: string;
  gross: number | null;
  payout: number | null;
  energy_cost: number | null;
  other_expenses: number;
  charging_cash_paid: number;
  charging_stop_count: number;
  net: number | null;
  cash_after_recorded_costs: number | null;
  energy_cost_source: string;
  reported_trip_count: number;
  estimated_trip_count: number;
  documented_trip_count: number;
  unpaid_trip_count: number;
  unresolved_trip_count: number;
  complete: boolean;
  reasons: string[];
  efficiency: Efficiency;
  expenses: WorkExpense[];
  coverage: DayCoverage;
  coverage_revision: number;
};
export type EconomicsRollup = ChargingTotals & {
  currency: string;
  gross: number | null;
  payout: number | null;
  recorded_payout: number;
  energy_cost: number | null;
  other_expenses: number;
  charging_cash_paid: number;
  net: number | null;
  cash_after_recorded_costs: number | null;
  incomplete_rows: number;
  reported_trip_count: number;
  estimated_trip_count: number;
  documented_trip_count: number;
  unresolved_trip_count: number;
  charging_stop_count: number;
};
export type TripEconomics = {
  job_id: string;
  session_id: string | null;
  asset_id: string;
  owner_key: string;
  completed_at: string;
  local_date: string;
  status: string;
  ride_reference: string | null;
  revision: number;
  bill_revision: number;
  source_reference: string | null;
  mode: string | null;
  command: Record<string, unknown> | null;
  calculation: {
    gross: number | null;
    payout: number | null;
    income_source: string;
    energy_cost: number | null;
    energy_source: string;
    energy_cost_source: string;
    energy_kwh: number | null;
    distance_km: number | null;
    distance_source: string;
    regen_kwh: number | null;
    rate_card: RateCard | null;
  } | null;
  effective_payout: number | null;
  effective_income_source: string;
  effective_currency: string;
  can_edit: boolean;
  counted_once: boolean;
};
export type EconomicsData = {
  start_date: string;
  end_date: string;
  asset_id: string;
  partner_id: string;
  timezone: string;
  daily: DailyEconomics[];
  chart_daily: (EconomicsRollup & {date: string})[];
  totals: EconomicsRollup[];
  trips: TripEconomics[];
  charging_sessions?: ChargingCostView[];
  note: string;
  automatic_bill_collection: 'blocked';
};

export type DriverFinanceAsset = {
  id: string;
  partner_id: string;
  partner_name: string;
  label: string;
  timezone: string;
  can_write: boolean;
  rates: RateCard[];
};
export type EconomicsCommand = {
  kind: 'trip' | 'expense' | 'coverage' | 'charging';
  sessionId?: string;
  body: Record<string, unknown>;
};
export type StatementReceipt = {
  id: string;
  revision: number;
  calculation?: TripEconomics['calculation'];
};
