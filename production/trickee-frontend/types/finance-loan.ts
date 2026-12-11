export type LoanTerms = {
  ex_showroom: string;
  insurance: string;
  registration_other: string;
  accessories: string;
  down_payment: string;
  financed_fees: string;
  upfront_fees: string;
  annual_rate: string;
  months: number;
};

export type LoanCalculation = {
  currency: "INR";
  method: "monthly_reducing_balance";
  terms: LoanTerms;
  on_road: string;
  principal: string;
  monthly_rate_percent: string;
  emi: string;
  total_interest: string;
  total_repaid: string;
  upfront: string;
  total_outlay: string;
  formula: string;
  formula_source: string;
  schedule: { month: number; opening: string; payment: string; principal: string; interest: string; closing: string }[];
};

export type VehicleLoanEstimate = LoanCalculation & {
  version: string;
  provenance: "declared_scenario";
  assumed_on: string;
  city: string;
  city_basis: string;
  recorded_model: string | null;
  assumed_model: string;
  candidate_model: string;
  identity_conflicts: string[];
  source_url: string;
  source_checked_on: string;
  source_note: string;
  assumptions: string;
};
