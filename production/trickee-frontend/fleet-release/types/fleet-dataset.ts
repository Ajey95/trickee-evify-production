export type FleetTotals = Record<'observed_km' | 'estimated_km' | 'aligned_km' | 'payout' | 'operating_net' | 'charging_cash' | 'work_cash_surplus', string | null>;
export interface FleetDay {
  movement_count?:number; date: string; observed_km: string | null; estimated_km: string | null; aligned_km: string | null;
  payout: string | null; operating_net: string | null; charging_cash: string | null; work_cash_surplus: string | null; trip_count: number | null;
  trips: {reference: string; time: string; route: string; km: string; payout: string; energy_cost: string; operating_net: string}[];
  charges: {time: string; kwh: string; cost: string; source: string}[];
  expenses: {category: string; amount: string}[];
}
export interface FleetDatasetVehicle {
  euler_comparison?: Record<string, import('../components/fleet/EulerComparison').EulerDay> | null;
  source_signals?: import("./provider-signals").ProviderSignalQuality;
  catalog?:import('./week-plan').PlanVehicle;
  activity_revision?:string;activity_version?:string;reporting_at?:string;provider_period?:import('@/types/activity').SourcePeriod;source_quality?:Record<string,number>;geographic_note?:string;
  presentation?: {archetype?:{style:string;label:string;display_name:string;evidence:string;basis:string;version:string};vehicle_name_reference?:import('@/fleet-release/types').Vehicle['vehicle_name_reference'];review_priority?:import('@/fleet-release/lib/map-vehicle-status').ReviewPriority;location_observed_at?:string|null;location_date?: string; date?: string; estimated_soc?: number|null; charging_stops?: number; style?: string; location?: {evidence_status?:string;name?: string; latitude: number; longitude: number}; maintenance?: {status?: string}; provenance: string};
  vehicle_id: string; vehicle_code: string; source_vehicle: string; oem: string;
  observed_km: string | null; distance_status: string; distance_reason: string | null; source_as_of: string | null;
  fields: Record<string, {unit: string; observed: number; total: number; states: string[]; mean: number | null}>;
  issues: string[]; history_days: {date: string; distance_km: number | null; sample_count: number | null}[];
  days: FleetDay[]; totals: FleetTotals;
}
export interface FleetDataset {
  signal_quality_summary?: import("./provider-signals").SignalQualitySummary;
  alerts?: import("@/fleet-release/types").Alert[];
  projection?:string;planning_today?:string;history_window?:{start:string;end:string};
  provider_period?:import('@/types/activity').SourcePeriod;start: string; end: string; currency: string; vehicles: FleetDatasetVehicle[];
  totals: FleetTotals; eligible_vehicles: number; evidence: string;
}


