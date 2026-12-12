export type EnergyInputs = {
  distance_km: string; baseline_wh_per_km: string; driving_style: "smooth" | "mixed" | "aggressive";
  traffic: "light" | "mixed" | "heavy"; load_fraction: string; terrain: "flat" | "rolling" | "hilly";
  weather: "dry" | "wet"; tyres: "normal" | "low"; auxiliary_kw: string; duration_minutes: string;
  regen_fraction: string; charging_efficiency: string;
  measured_net_kwh?: string | null; measured_discharge_kwh?: string | null; measured_regen_kwh?: string | null;
};
export type EnergyBreakdown = {
  basis: string; baseline_kwh: string; gross_traction_kwh: string; regen_kwh: string;
  auxiliary_kwh: string; net_battery_kwh: string; wall_equivalent_kwh: string; charging_loss_kwh: string;
  adjustments: { label: string; factor: string; kwh: string }[];
  inputs: EnergyInputs; method: string; assumption_note: string; source_url: string;
};
export type CostInputs = {
  source_kind: "driver_reported" | "location_estimate"; evidence_kind: "manual_entry" | "bill_photo";
  reported_amount: string | null; station_name: string; operator: string; charger_type: "AC" | "DC";
  latitude: number; longitude: number; started_at: string; duration_minutes: string; meter_kwh: string | null;
  energy: EnergyInputs; session_fee: string; parking_fee: string; idle_minutes: string; idle_grace_minutes: string;
  idle_fee_per_minute: string; extra_tax_percent: string; discount_amount: string;
};
export type BillPhoto = { id: string; filename: string; content_type: string; width: number; height: number; provenance: string };
export type CostSnapshot = {
  source_kind: CostInputs["source_kind"] | 'planning_assumption'; evidence_kind: string; verification: string; amount: string; currency: string;
  wall_kwh: string; quantity_basis: string; energy: EnergyBreakdown; inputs: CostInputs;
  provenance?: string; ledger_amount_differs?: boolean; original_reported_amount?: string;
  location: { station_name: string; operator: string; latitude: number | null; longitude: number | null; maps_url: string | null };
  reference_note: string | null; extra_fee_note: string;
  reference_estimate: null | {
    amount: string; energy_charge: string; unit_price: string; session_fee: string; parking_fee: string;
    idle_fee: string; extra_tax: string; discount: string; source_url: string; source_title: string;
    source_published_on: string; source_checked_on: string; source_note: string;
    segments: { start: string; end: string; period: string; kwh: string; unit_price: string; amount: string }[];
  };
};
