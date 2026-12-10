export type ChargingStatus = "pending" | "unavailable" | "estimated" | "manual" | "excluded";

export type ChargingLocation = {
  latitude: number | null;
  longitude: number | null;
  area: string | null;
  station_name: string | null;
  place_id: string | null;
  maps_url: string | null;
};

export type ChargingCost = {
  costing?: import("./charging-costing").CostSnapshot | null;
  bill?: import("./charging-costing").BillPhoto | null;
  duration_minutes?: number | null;
  started_at?:string;
  ended_at?:string;
  session_id: string;
  asset_id: string;
  owner_key: string;
  revision: number;
  local_date: string;
  status: ChargingStatus;
  amount: number | null;
  estimated_amount: number | null;
  estimated_currency?: string | null;
  currency: string;
  energy_kwh: number | null;
  energy_source: "driver_reported" | "battery_capacity_soc" | "charging_telemetry" | "engineering_model" | null;
  unit_price_per_kwh: number | null;
  session_fee: number | null;
  charging_efficiency: number | null;
  source: "manual" | "reviewed_tariff" | "google_search" | "unavailable" | "pending";
  source_url: string | null;
  source_checked_on: string | null;
  source_quote: string | null;
  location: ChargingLocation;
  reason: string | null;
  correction_note: string | null;
  can_edit: boolean;
  can_estimate: boolean;
  tariff_id: string | null;
  linked_expense_id?: string | null;
};

export type ChargingPurchaseFields = {
  charging_estimated_cost?: number | null;
  charging_cost_total?: number | null;
  estimated_cash_after_costs?: number | null;
  missing_charging_cost_count?: number;
};

export type ChargingTariffCommand = {
  partner_id: string;
  action_id: string;
  supersedes_tariff_id?: string;
  name: string;
  region: string;
  latitude?: number | null;
  longitude?: number | null;
  radius_m: number;
  station_place_id?: string | null;
  currency: string;
  unit_price_per_kwh: string;
  session_fee: string;
  charging_efficiency: string;
  valid_from: string;
  valid_to: string;
  source_url: string;
  source_checked_on: string;
};

export type ChargingTariff = Omit<ChargingTariffCommand,
  "unit_price_per_kwh" | "session_fee" | "charging_efficiency" | "action_id"
> & {
  id: string;
  is_active: boolean;
  unit_price_per_kwh: number;
  session_fee: number;
  charging_efficiency: number;
};

export type ChargingCostCommand = {
  partner_id: string;
  asset_id: string;
  action_id: string;
  expected_revision: number;
  currency: string;
  mode: "estimate" | "manual" | "exclude";
  amount?: string;
  charged_kwh?: string | null;
  tariff_id?: string | null;
  station_name?: string | null;
  station_place_id?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  note?: string;
  replace_manual?: boolean;
};
