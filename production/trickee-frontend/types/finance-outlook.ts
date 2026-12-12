import type { InsuranceCalculation, InsuranceTerms } from "./finance-insurance";

export type WorkCalendar = { work_weekdays: number[]; days_off: string[] };
export type EmiForecastTerms = WorkCalendar & {
  target_ref: string | null; reserved_funds: string | null; allocation_pct: string;
  settlement_delay_days: number; other_commitments: string; daily_capacity_km: string;
};
export type EmiOutlook = {
  cash_explanation?: EmiCashExplanation;
  version: string; as_of: string; currency: string; provenance: string; baseline_source?: string; baseline_provenance?: string; verified_repayment_capacity?: boolean;
  state: "on_track" | "tight" | "projected_gap" | "needs_data";
  assumptions: EmiForecastTerms; options: { ref: string; due_date: string; scheduled: string }[];
  due_date: string | null; target_ref: string | null; target_amount: string | null;
  funds_low: string | null; funds_base: string | null; funds_high: string | null; gap: string | null;
  extra_trips: number | null; extra_km: string | null; suggestion: string;
  observations: number; lookback_start: string; last_observation: string | null;
  source_as_of: string | null; source_ref: string | null; reasons: string[]; method: string; limitations: string;
  planned_workdays?: number; settling_workdays?: number; earlier_instalments?: string;
  daily_payout?: string; daily_charging?: string; daily_other?: string; daily_net?: string;
  daily_trips?: number; daily_km?: number; allocated_per_trip?: string; projected_allocation?: string;
  prior_payments?: { ref: string; due_date: string; reserved_amount: string; verification: string }[];
  rows: { date: string; low: string | null; base: string | null; high: string | null; target: string; contribution: string }[];
  baseline?: { date: string; payout: string; charging: string; other: string; net: string; km: number; trips: number; alignment?: {observed_available?:boolean;observed_km:string;estimated_km:string;estimate_basis:string}|null }[];
};
export type EmiCashExplanation = {
  version: string; vehicle: string; account_ref?: string; asset_id?: string; currency: string; as_of: string;
  target_ref: string|null; due_date: string|null; average_basis: string; notes: string[];
  rows: { key:string; label:string; value:string|number|null; provenance:string; kind:string; percentage?:string; percentage_provenance?:string; position?:string }[];
  workdays: {date:string;settlement_date:string;eligible:boolean;payout:string;charging:string;other:string;net:string;allocated:string;source_dates:string[];basis:string;provenance:string}[];
  prior_payments: {ref:string;due_date:string;reserved_amount:string;verification:string}[];
  payment_provenance: string; late_charges:{value:string|null;provenance:string|null;detail:string};
  reference_day?: {date:string;complete_day:boolean|null;provenance:string;summary:Record<string,string|number|null>|null};
};
export type RenewalTerms = WorkCalendar & {
  policy?: InsuranceTerms | null; depreciation_pct: string; event_change_pct: string;
};
export type RenewalOutlook = {
  version: string; as_of: string; provenance: string; baseline_source?: string; baseline_provenance?: string; insurer_approved?: boolean; state: string; renewal_on: string;
  assumptions: RenewalTerms; current_score: number | null; current_annual: string;
  method: string; limitations: string; reason: string;
  insured_value_now?: string; insured_value_at_renewal?: string; base_own_damage?: string;
  improvement_saving?: string; future_workdays?: number; daily_trips?: number; moving_minutes_per_trip?: string;
  curve: { date: string; steady: number | null; improved: number | null; worse: number | null }[];
  scenarios: { key: string; label: string; score: number | null; style: string; trips: number;
    moving_minutes: number; days: number; discount_pct: number; annual: string; saving_vs_no_driving: string;
    own_damage: string; tax: string; reason: string; braking_events: number; acceleration_events: number;
    calculation: InsuranceCalculation }[];
};
