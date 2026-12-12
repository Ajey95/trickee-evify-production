# Shared vehicle activity revision

Status: **live on https://www.trickee.co.in** after the user's explicit production authorization. Backend `trickee-backend-activity1212f` serves 100% of traffic; the immutable activity revision is active for all twenty accounts.

The release extends the existing Finance alignment, daily ledger, Fleet projection and shared driver calculators. It retains the multi-page navigation, authentication, source keys, loan/insurance inputs, old revisions and raw telemetry. It does not train a model or release an APK.

## Revision and source boundaries

- Immutable revision: `2bc9c7a7-0c44-53b8-a9b4-58847d754439` (`dataset-activity-v2`).
- Explicit reporting clock: **11 December 2026, 18:00 IST**. Completed work ledger: **11 October–10 December 2026**, 1,220 vehicle-days. Selected comparison: **26 October–6 December**, 840 vehicle-days.
- Original provider periods and timestamps remain in each record; the overall provider window ends on **6 December 2026**. Processing time does not refresh evidence. Later activity remains estimated.
- Six unchanged Parquet files contain 984,459 observations across twenty vehicles. Nineteen have some nonzero in-range coordinates and retain fixes after screening; this does not verify their accuracy, freshness or geographic meaning.
- Mahindra `ckiv000001691`: **59,237 rows, no latitude/longitude**. Its assumed location pattern and estimated work never become provider GPS evidence.
- Coordinate masking/shift remains unconfirmed. No real historical place names, station visits, local tariff entitlement or measured road route is claimed.

## Methods and evidence

Qualification checks source clocks, finite/range/zero coordinate pairs, OEM validity flags, stale/future fixes, repeated and conflicting fixes, ordering and gross jumps. Source-file SHA-256 and row ordinals link retained samples back to the originals. Some OEMs expose only proxy location clocks; that uncertainty is retained.

Movement and candidate departure/arrival windows use eligible speed, ignition and odometer intervals up to ten minutes. Driving, waiting, parking, stationary and unobserved blocks cover each day. They do not confirm passenger journeys. Qualified odometer distance is retained, including stationary zero days. Gaps use deterministic own-history or peer estimates; sampled speed integration is estimated distance, not GPS road distance. No coordinates are shifted to force reconciliation.

Paid trips, fares, payment assumptions, turnaround, charging and other expenses remain estimated/assumed. All allocations reconcile to daily distance. The shared Decimal energy calculator accounts for regen once and charging losses once. Battery kWh and acquisition value carry between days; charging purchases are separate from consumed-energy expense. The retained ANERT rate/date/URL is a planning assumption with no claimed geographic eligibility.

Maps show qualified source samples or clearly estimated areas. Gaps remain visible and no connecting line or public routing result is presented as measured historical travel. Detailed movement/source evidence is requested for the selected vehicle/day, rather than duplicated in every overview row.

## All twenty accounts: before and after

All amounts are INR for the selected comparison period. Qualified odometer contribution is unchanged; only the active work revision changes. Full per-vehicle source periods, quality counters and evidence portions are in the companion JSON.

| Account | Vehicle | OEM | km before → after | Payout before → after | Operating contribution before → after | Estimated km after | Inferred movement windows | Unobserved source minutes | Known zero days |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| TF-1001 | ckiv000000405 | Euler | 2,794.03 → 2,794.03 | 53,086.57 → 53,086.57 | 45,690.74 → 45,572.56 | 314.65 | 656 | 19,450.35 | 7 |
| TF-1002 | ckiv000000518 | Piaggio | 1,051.36 → 2,180.70 | 19,975.84 → 41,433.30 | 17,015.79 → 35,418.05 | 2,180.70 | 390 | 17,267.35 | 0 |
| TF-1003 | ckiv000000725 | Piaggio | 3,430.10 → 5,561.98 | 65,171.90 → 105,677.62 | 55,973.31 → 89,942.54 | 5,561.98 | 692 | 27,667.83 | 0 |
| TF-1004 | ckiv000001287 | Mahindra | 1,715.00 → 1,715.00 | 32,585.00 → 32,585.00 | 27,950.68 → 27,862.12 | 100.00 | 1164 | 11,660.99 | 8 |
| TF-1005 | ckiv000001346 | Piaggio | 3,665.07 → 3,053.39 | 69,636.33 → 58,014.41 | 59,991.73 → 49,709.57 | 3,053.39 | 262 | 47,827.86 | 0 |
| TF-1006 | ckiv000001374 | Euler | 2,973.33 → 2,973.33 | 56,493.27 → 56,493.27 | 48,250.08 → 47,890.15 | 803.23 | 669 | 33,152.75 | 7 |
| TF-1007 | ckiv000001432 | Bajaj | 1,228.50 → 1,228.50 | 23,341.50 → 23,341.50 | 19,914.54 → 19,892.33 | 187.50 | 296 | 58,268.39 | 1 |
| TF-1008 | ckiv000001493 | Montra | 2,367.54 → 3,446.94 | 44,983.26 → 65,491.86 | 38,577.83 → 55,860.43 | 3,446.94 | 1940 | 30,094.28 | 0 |
| TF-1009 | ckiv000001691 | Mahindra | 1,322.00 → 1,322.00 | 25,118.00 → 25,118.00 | 21,418.47 → 21,427.43 | 0.00 | 1041 | 17,813.99 | 15 |
| TF-1010 | ckiv000001710 | Piaggio | 1,432.27 → 4,041.26 | 27,213.13 → 76,783.94 | 23,295.59 → 66,217.41 | 4,041.26 | 1036 | 3,604.08 | 0 |
| TF-1011 | ckiv000001804 | Bajaj | 258.00 → 258.00 | 4,902.00 → 4,902.00 | 4,179.85 → 4,177.64 | 81.00 | 70 | 59,510.86 | 6 |
| TF-1012 | ckiv000001968 | Euler | 4,779.56 → 4,779.56 | 90,811.64 → 90,811.64 | 77,273.48 → 77,084.45 | 0.00 | 1506 | 6,245.96 | 0 |
| TF-1013 | ckiv000002198 | Montra | 2,069.36 → 1,789.50 | 39,317.84 → 34,000.50 | 33,658.92 → 29,186.17 | 1,789.50 | 1227 | 45,384.26 | 0 |
| TF-1014 | ckiv000002217 | Bajaj | 6,309.00 → 6,309.00 | 119,871.00 → 119,871.00 | 101,693.27 → 101,756.08 | 423.00 | 1451 | 48,450.79 | 0 |
| TF-1015 | ckiv000002466 | Mahindra | 3,629.00 → 3,629.00 | 68,951.00 → 68,951.00 | 59,251.67 → 59,232.34 | 0.00 | 2831 | 14,170.41 | 3 |
| TF-1016 | ckiv000002742 | Bajaj | 3,718.04 → 3,718.04 | 70,642.76 → 70,642.76 | 60,296.60 → 60,707.47 | 745.04 | 604 | 52,787.19 | 3 |
| TF-1017 | ckiv000003175 | Mahindra | 8,204.20 → 8,204.20 | 155,879.80 → 155,879.80 | 131,578.97 → 131,403.81 | 0.00 | 3298 | 2,963.01 | 0 |
| TF-1018 | ckiv000003338 | Euler | 1,882.28 → 1,882.28 | 35,763.32 → 35,763.32 | 30,623.93 → 30,589.63 | 68.32 | 853 | 19,697.63 | 2 |
| TF-1019 | ckiv000003668 | Jsa | 6,684.25 → 6,684.25 | 127,000.75 → 127,000.75 | 107,682.18 → 107,693.31 | 554.05 | 1429 | 29,998.30 | 0 |
| TF-1020 | ckiv000003677 | Jsa | 6,371.45 → 6,371.45 | 121,057.55 → 121,057.55 | 102,743.82 → 102,679.51 | 357.95 | 1233 | 27,588.35 | 0 |

Recorded/qualified distance: **48,233.90 km**. Estimated distance: **23,708.51 km**. Aligned total: **71,942.41 km**. Estimated payout: **₹13,66,905.79**. Operating contribution before financing: **₹11,64,303.00**. Charging purchases: **₹58,762.64**. Cash surplus: **₹11,64,258.33**.

Inferred source-state minutes across the selected 840 days: driving: 168,360.59, waiting: 16,884.87, parked: 148,744.14, stationary: 302,005.77, unobserved: 573,604.63. These are recording-coverage portions, not verified passenger work hours. Geographic road distance, passenger attribution, actual paid fare/receipts, bank funds and insurer acceptance remain unknown unless independently evidenced.

## Financial terms and preservation

Vehicle prices, original source-check dates and URLs remain unchanged. EMI retains 23% annual reducing-balance interest, 36 months and 20% down payment. Insurance input/rule references are retained; dependent exposure is recalculated from the same estimated ledger. JSA retains one paid-history and one never-paid example; Piaggio retains two of each. Repayment revision `c5ad57f2-6eff-5341-bcb3-b5c00570d73c` is unchanged. Settled balances are zero, future bills stay separate from overdue amounts, and forecast tests reserve earlier unpaid obligations once. Assumed receipt histories remain Assumed.

The local seed changed only the twenty activation mappings and appended earnings/manifest rows: 69 of 72 tables were byte-identical, and all old batch/earnings prefixes were retained. Production activation separately checks exact identities, protected mappings and repayment head, fingerprints all existing rows, appends the exact qualified rows, and updates only work_alignment. A mismatch rolls back the transaction. Repeated activation returns already_present without writes. No migrations, identity imports, memberships, manual/bill edits or telemetry changes are required.

## Verification

- 141 focused production-compatible backend checks passed, covering qualification, windows/gaps, allocation, legacy compatibility, financial/insurance calculations, battery carry/cash, repayment reserves, scope/revocation and immutable/idempotent revision creation.
- TypeScript passed; 90 frontend tests passed, including Fleet screen/session isolation, navigation, chart/report aggregation, grounded Assistant answers and failed-load recovery.
- All 1,220 local days reconcile trip/day/vehicle totals, energy stock/value and charging cash. No nearly continuously stationary source day was assigned positive work in the additional stationary audit.
- Actual local HTTP responses reconcile all twenty Finance and Fleet accounts; twenty downloaded day CSVs and the 80-row repayment CSV match their API values, dates, scope and evidence status. A portfolio CSV was also downloaded through the actual browser control.
- Rendered Finance/Fleet overviews, notification panel, nine account examples (all JSA/Piaggio scenarios, recorded GPS, substantial Montra gaps, and no-GPS Mahindra), Finance earnings/costs/reports/accounts/insurance/battery/shared pages, and recorded/no-GPS vehicle evidence were checked. The actual live-domain continuation waits for data to finish loading; its page, map, chart, mobile and refresh checks are listed in the production receipt. Loading-only snapshots are excluded from qualification.
- Existing model artifact/version and datetime deprecation warnings remain. Held hosted-load testing and email sending were not resumed.

## Limitations and release controls

Provider location masking/shift and actual passenger/payment evidence need external confirmation. Battery hardware/consumption, paid-work rates and unrecorded expenses remain assumptions; a calculated range does not authorize driving. Dedicated five-minute model evidence stays separate from the inventory outlook. Local PostgreSQL-only rehearsals without a configured disposable QA database remain unrun; production dry run checks the actual deployed schema and protected terms before activation.

The backend release overlays the exact existing image and checks all prior API paths/methods. Existing role checks, schema, environment and secret references remain unchanged. Fresh Cloud SQL backup `1797046986412` completed SUCCESSFUL before activation. Previous application revisions remain retained. After activation, any application rollback must remain compatible with the active v2 ledger and preserve appended history; a data rollback requires a separately audited appended revision, rather than deletion or restoration of the pre-activation database.

## Production verification and review

Code commit: `d551de01fda50d505b01053a4d76eee162fe4c5f`. Website deployment: `dpl_7vGLvmNagvjnKTu7BzHJ1hhhJqvT` (READY, custom-domain aliases checked). The backend overlay preserves the existing image/runtime, all 170 original API paths and the existing 0019 schema; it adds ten API paths. Secret references, CPU, service account, volumes and timeout are unchanged. Final capacity is 2 GiB memory and four concurrent requests per instance; see the capacity follow-up below.

The production transaction appended 1,220 daily earnings rows, activated exactly twenty account mappings and checked all prior rows across 48 protected tables. Repeat activation returned `already_present`, zero appended earnings and zero account updates. The fresh successful backup remains available. Previous revisions, repayment head, raw telemetry, identities and unrelated work remain intact.

Actual production Finance/Fleet responses reconcile all twenty accounts, including identical selected-date battery inventory/range. Twenty daily CSVs, the 80-row repayment CSV, full and filtered portfolio CSVs, the 31-row cash forecast, and the 704-row charging CSV were downloaded and parsed (25 files). Charging purchases total ₹58,762.64. The portfolio export includes revision, reporting date, selected dates, evidence status and canonical money columns; provider unknowns stay unknown. Negative forecast balances retain spreadsheet-injection protection in CSV text cells.

The live website portfolio CSV was also downloaded through its visible control and totals ₹13,66,905.79 payout for 26 October–6 December. Rendered account examples cover all six paid/never-paid JSA/Piaggio cases, recorded-GPS Euler405, substantial-gap Montra1493 and no-GPS Mahindra1691. Source details, loan assumptions, daily calculation rows, chart zoom and refresh state were checked in the final continuation. The Costs summary now has an explicit estimated-purchases category alongside the genuine zero reported-charge categories.

Qualified live checks: finance-overview, notifications, account-TF-1005, account-TF-1020, account-TF-1010, account-TF-1001, account-TF-1009, account-TF-1003, account-TF-1002, account-TF-1019, account-TF-1008, finance-earnings, finance-costs, finance-reports, finance-attention, finance-recommendations, finance-soc5, finance-shared, trip-map, fleet-map, assistant, fleet, routes, schedule, impact, scorecards, reports, alerts, report-speed-power, report-charts, mobile-reports, finance-refresh, workspace-scope-restricted, charging-purchase-summary, loan-calculation, daily-calculation-and-evidence, selected-day-ckiv000000405, selected-day-ckiv000001493, selected-day-ckiv000001691, decisions-initial-results, decisions-manual-results, finance-chart-zoom-preserved. Uncaught application errors: zero; unexpected write requests: zero. Workspace switching passed in isolated local qualification; the existing production Fleet role correctly exposes only its permitted Finance workspace, and foreign-company requests are denied.

No approved driver account is actively assigned to this cohort in production, so live driver-login verification remains externally blocked without changing protected identity/enrollment records. Shared driver API contracts, scope tests and deployment path compatibility passed. No APK was published. Provider geography and real passenger/payment evidence still require confirmation; none is claimed by this release.

[Production receipt](../qualification/2026-12-12/vehicle-activity-production-release.json) · [All twenty before/after records](../qualification/2026-12-12/vehicle-activity-before-after.json).

<details><summary>Changed files in the implementation release</summary>

- `docs/analysis/2026-12-12-vehicle-activity-revision.md`
- `docs/qualification/2026-12-12/vehicle-activity-before-after.json`
- `docs/qualification/2026-12-12/vehicle-activity-reconciliation.json`
- `production/backend/app/routers/finance.py`
- `production/backend/app/routers/finance_economics.py`
- `production/backend/app/routers/fleet.py`
- `production/backend/app/services/activity_ledger_views.py`
- `production/backend/app/services/activity_reporting.py`
- `production/backend/app/services/charging_costing.py`
- `production/backend/app/services/driver_insights.py`
- `production/backend/app/services/finance_daily.py`
- `production/backend/app/services/finance_dealer.py`
- `production/backend/app/services/finance_dealer_daily.py`
- `production/backend/app/services/finance_demo_alignment.py`
- `production/backend/app/services/finance_emi.py`
- `production/backend/app/services/finance_forecast.py`
- `production/backend/app/services/fleet_dataset.py`
- `production/backend/app/services/oem_reports.py`
- `production/backend/app/services/soc_energy_planning.py`
- `production/backend/app/services/source_vehicle_activity.py`
- `production/backend/app/services/vehicle_activity.py`
- `production/backend/scripts/activate_dataset_activity.py`
- `production/backend/scripts/seed_dataset_activity.py`
- `production/backend/tests/test_activity_projections.py`
- `production/backend/tests/test_activity_revision.py`
- `production/backend/tests/test_driver_insights.py`
- `production/backend/tests/test_finance_evidence_boundaries.py`
- `production/backend/tests/test_vehicle_activity.py`
- `production/trickee-frontend/components/activity/ActivityEvidence.tsx`
- `production/trickee-frontend/components/charging/ChargingCosts.tsx`
- `production/trickee-frontend/components/charging/CostExplanation.tsx`
- `production/trickee-frontend/components/finance/DailyEarnings.tsx`
- `production/trickee-frontend/components/finance/DealerAnalytics.tsx`
- `production/trickee-frontend/components/finance/DealerLists.tsx`
- `production/trickee-frontend/components/finance/DealerPage.tsx`
- `production/trickee-frontend/components/finance/FinanceOutlook.tsx`
- `production/trickee-frontend/components/finance/FinanceWorkspace.tsx`
- `production/trickee-frontend/components/finance/InsuranceEstimate.tsx`
- `production/trickee-frontend/components/finance/ReplayControls.tsx`
- `production/trickee-frontend/components/finance/SocEnergyPlanning.tsx`
- `production/trickee-frontend/components/finance/SocForecast.tsx`
- `production/trickee-frontend/components/finance/dealer.tsx`
- `production/trickee-frontend/fleet-release/app/(dashboard)/decisions/page.tsx`
- `production/trickee-frontend/fleet-release/app/(dashboard)/fleet/page.tsx`
- `production/trickee-frontend/fleet-release/app/(dashboard)/impact/page.tsx`
- `production/trickee-frontend/fleet-release/app/(dashboard)/reports/page.tsx`
- `production/trickee-frontend/fleet-release/app/(dashboard)/vehicle/[id]/page.tsx`
- `production/trickee-frontend/fleet-release/components/driver/TripHistoryTable.tsx`
- `production/trickee-frontend/fleet-release/components/fleet/FleetDatasetPanel.tsx`
- `production/trickee-frontend/fleet-release/components/fleet/FleetKpiBar.tsx`
- `production/trickee-frontend/fleet-release/components/fleet/FleetWorkspaceBoundary.tsx`
- `production/trickee-frontend/fleet-release/components/fleet/VehicleCarousel.tsx`
- `production/trickee-frontend/fleet-release/components/map/LiveMapPanel.tsx`
- `production/trickee-frontend/fleet-release/components/map/TripRouteMap.tsx`
- `production/trickee-frontend/fleet-release/components/vehicle/SupervisorPanel.tsx`
- `production/trickee-frontend/fleet-release/components/vehicle/VehicleActivity.tsx`
- `production/trickee-frontend/fleet-release/lib/fleet-dataset.ts`
- `production/trickee-frontend/fleet-release/lib/fleet-insights.ts`
- `production/trickee-frontend/fleet-release/lib/fleet-workspace.ts`
- `production/trickee-frontend/fleet-release/types/fleet-dataset.ts`
- `production/trickee-frontend/lib/api.ts`
- `production/trickee-frontend/lib/finance-api.ts`
- `production/trickee-frontend/tests/api-client.test.mjs`
- `production/trickee-frontend/tests/charging-summary.test.mjs`
- `production/trickee-frontend/tests/finance-read.test.mjs`
- `production/trickee-frontend/tests/fleet-loading.test.mjs`
- `production/trickee-frontend/tests/fleet-release.test.mjs`
- `production/trickee-frontend/tests/vehicle-activity.test.mjs`
- `production/trickee-frontend/types/activity.ts`
- `production/trickee-frontend/types/charging-costing.ts`

</details>

## Final capacity follow-up

The final error-log audit found one 1,024 MiB instance using 1,028 MiB and restarting during functional qualification. The same tested image was redeployed as `trickee-backend-activity1212f` with 2 GiB memory and concurrency 4 (previously 1 GiB / 80). This bounds simultaneous heavy ledger reads and permits earlier instance scaling. Candidate health, all twenty Finance/Fleet totals, retained API paths and unauthorized-scope denials passed again before traffic promotion. No data, schema, CPU, secret, service-account or calculation changes were made. This configuration can increase active-instance cost; hosted-load testing remains paused, so no capacity guarantee is claimed.
