export type DrivingScore = {
  version: string; value: number | null; out_of: number; style: string; provenance: string;
  state: string; reason: string; moving_seconds: number; eligible_trips: number;
  braking_events: number; acceleration_events: number; method: string; limitations: string;
  components: { label: string; events: number; per_hour: string; weight: number; cap: number; penalty: string }[];
};
export type InsuranceTerms = {
  insured_value: string; own_damage_rate: string; no_claim_discount: string;
  third_party: string; personal_accident: string; add_ons: string; tax_rate: string; effective_on: string;
};
export type InsuranceCalculation = {
  currency: string; frequency: "annual"; terms: InsuranceTerms; driving_score: DrivingScore;
  qualifying_trips: number; distinct_days: number; rule_version: string; score_discount_pct: number;
  discount_eligible: boolean; reason: string; base_own_damage: string; no_claim_reduction: string;
  own_damage_after_ncb: string; driving_reduction: string; own_damage_after_driving: string;
  subtotal: string; tax: string; baseline_annual: string; annual_premium: string; annual_saving: string;
  monthly_equivalent: string; renewal_on: string; provenance: string; status: string;
  programme: { status: string; minimum_trips: number; minimum_days: number; minimum_moving_seconds: number;
    tiers: { min_score: number; discount_pct: number }[]; benefit: string };
  reference_url: string; reference_checked_on: string; reference_note: string; assumptions: string; cost_scope: string;
};
export type VehicleInsuranceEstimate = InsuranceCalculation & {
  renewal_outlook?: import("./finance-outlook").RenewalOutlook;
  assumed_model: string; city: string; price_reference_url: string; price_reference_note: string;
  assumed_on: string; as_of: string; expiry_on: string;
};
