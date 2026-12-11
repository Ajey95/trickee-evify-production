import type { ChargingCost } from "@/types/finance-charging";
import type { CostInputs, EnergyInputs } from "@/types/charging-costing";

const energy: EnergyInputs = { distance_km: "100", baseline_wh_per_km: "45", driving_style: "mixed", traffic: "mixed", load_fraction: "0.5", terrain: "flat", weather: "dry", tyres: "normal", auxiliary_kw: "0.12", duration_minutes: "240", regen_fraction: "0.1", charging_efficiency: "0.9" };
const initial: CostInputs = { source_kind: "location_estimate", evidence_kind: "manual_entry", reported_amount: null, station_name: "", operator: "ANERT", charger_type: "AC", latitude: 0, longitude: 0, started_at: "", duration_minutes: "30", meter_kwh: null, energy, session_fee: "0", parking_fee: "0", idle_minutes: "0", idle_grace_minutes: "0", idle_fee_per_minute: "0", extra_tax_percent: "0", discount_amount: "0" };
export function chargingEntryInputs(existing?: ChargingCost): CostInputs {
  if (existing?.costing) return existing.costing.inputs;
  if (!existing) return initial;
  return { ...initial, source_kind: "driver_reported", started_at: existing.started_at || "",
    duration_minutes: String(existing.duration_minutes ?? 30),
    station_name: existing.location.station_name || "", latitude: existing.location.latitude ?? 0,
    longitude: existing.location.longitude ?? 0,
    meter_kwh: existing.energy_source === "driver_reported" && existing.energy_kwh != null ? String(existing.energy_kwh) : null };
}
