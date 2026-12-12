# Charging Activity: recorded status periods and estimated plans

Prepared 12 December 2026 for local review. **Not deployed or pushed.** Branch `codex/charging-activity-review-1212` is an isolated worktree based on `318be3c59e85cfb40796d3b37e70a762178498ed`. The unrelated main/finance worktree edits were preserved. No cloud build, production write, seeder, migration, model training, email, hosted-load test or APK release was performed.

## Deployed problem and complete flow inspected first

Read-only actual browser inspection of `https://www.trickee.co.in/decisions` found “Charging Decisions”, one “Decisions” series, and 116 **estimated** sessions for 30 November–6 December. There was no OEM-status series. The deployed frontend source was `e1eab738e2f7803069096e7e2a969767e26e0775` / Vercel `dpl_Dy8TFDeZ6DPKDFXe2QRtaeGHnGuq`; backend was `trickee-backend-waitingtime1212b` at 100% traffic. These are inspection observations, not a release of this change.

Actual path: `PitchTelemetryCharts` → `api.intelligence.reportCharts` → dataset workspace adapter → `/fleet/dataset/charts` → scoped `fleet_dataset.dataset_view` → `activity_ledger_views.chart_projection` → per-day `len(charges)` from the immutable work/battery ledger. Existing `charging_cash` supplies financial costs. Reduced analytical/OEM traces are not full charging-status evidence; raw source statuses were not part of this chart.

New path keeps the same scoped shared ledger and adds an immutable, independently hashed status projection built offline from original Parquet files. Chart reads attach it only to explicitly matching source fingerprint, dataset version, OEM and canonical account vehicle. `charging_projection` supplies both series and their row IDs. A new read-only `/fleet/dataset/charging-activity?start=&end=&vehicle_id=&fleet_id=` endpoint uses the same service for drill-down vehicle filters. Fleet membership and role checks remain mandatory; foreign vehicles return 404 and foreign fleet scopes 403. No status catalogue is added to the ordinary initial Fleet dataset response, avoiding extra payload on unrelated screens.

## Sources, clocks and unavailable mappings

The six original files contain 984,459 rows for 20 vehicles. All original files remain unchanged; the builder checks original SHA-256 before and after reading. It verifies the original vehicle index, row counts and complete 20-vehicle coverage. It writes outside the original source directory. Serving needs no Parquet dependency or original-file access.

- Montra: `vehicle_status` literal Charging is positive; Moving, Idle, Stop are negative. 11,494 raw charging rows.
- Mahindra: `state` literal CHARGING is positive; IDLE, DRIVING are negative. 78,597 raw charging rows. `-` is unknown. The GPS validity flag is not treated as a charging validity flag. Mahindra ckiv000001691 is included despite having no GPS; this creates no coordinates.
- Piaggio: boolean `battery_charging`; all 27,713 raw values false. This means **no charging observed in available records**, never that charging could not have happened.
- JSA: `battery_state` numeric codes remain unavailable. Repository, local provider review material and public documentation searches did not establish a provider-specific code dictionary. Generic unrelated CAN/BMS code tables were not adopted.
- Euler: undocumented numeric `vehicle_mode` remains unavailable.
- Bajaj: `ESS_BMS_iOvercharge_St_B_signal` is a protection flag and is not mapped to ordinary charging.

Observation clocks are Montra `event_utc_time`, Mahindra `last_connected`, Piaggio `can_timestamp`. Aware, valid `recorded_at` is also required to check source-clock age. In the supplied supported files these clocks equal `recorded_at`; none have stale/future/invalid clocks. The logic nevertheless rejects those conditions, covered by fixtures. Ingest/processing time is never substituted as observation time. Unknown statuses stay unknown.

## Exact grouping and date rules

1. Process the entire immutable per-vehicle source before applying chart/vehicle/date filters. Keep original source row ordinals, field values and file hash.
2. Cadence is the median positive gap between distinct valid source-clock instants over the full source. Maximum grouping gap is `ceil(3 × median)`, bounded 60–600 seconds. Fewer than two instants gives gap 0: a single positive observation stands alone.
3. Source times more than 5 seconds after their packet `recorded_at`, or older than `max(60 seconds, gap limit)`, are rejected as charging evidence. After-cutoff packets are excluded. Valid packet times may mark unknown boundaries, never new positive readings.
4. Collapse identical-status duplicates at an instant. Sample count means unique accepted instants; raw row count is separate. Conflicting status labels at the same instant are withheld entirely, without majority vote, and break continuity.
5. Sort eligible instants. Missing/unknown/conflicting statuses split a run. An entirely untimed row partitions its original delivery sequence so sorting cannot bridge that unlocated gap. Positive readings farther apart than the maximum gap split into separate observed periods; missing intervals are not filled.
6. Store first/last positive observation, span `last-first`, unique/raw sample counts, largest internal gap, before/after boundary evidence, original row ranges and source identifiers. Adjacent negative statuses within the gap limit bracket transition windows; **exact physical session boundaries are always unconfirmed**. A single sample has zero observed span, not an invented duration. Observed spans must not be used as delivered-electricity integration.
7. Count each period once on the **Asia/Kolkata date of its first positive observation**. A cross-midnight period is not restarted at midnight or at the selected window. Carry-in periods remain inspectable and are marked not counted again. Daily counts are starts, not all periods overlapping a day.
8. A supported vehicle/day with valid status observations and no starts has known zero. A day without usable observations, or an unsupported mapping, has null/unavailable, not zero. Portfolio recorded counts are explicitly partial coverage, 10/20 vehicles in the checked range. Estimated counts always remain separate.

Full-source cadence and observed-period counts:

| Vehicle | OEM | Median cadence | Maximum gap | Full-source observed periods |
|---|---|---:|---:|---:|
| ckiv000000518 | Piaggio | 364.0 s | 600 s | 0 |
| ckiv000000725 | Piaggio | 362.0 s | 600 s | 0 |
| ckiv000001287 | Mahindra | 64.0 s | 192 s | 458 |
| ckiv000001346 | Piaggio | 365.0 s | 600 s | 0 |
| ckiv000001493 | Montra | 60.0 s | 180 s | 59 |
| ckiv000001691 | Mahindra | 85.0 s | 255 s | 76 |
| ckiv000001710 | Piaggio | 365.0 s | 600 s | 0 |
| ckiv000002198 | Montra | 60.0 s | 180 s | 25 |
| ckiv000002466 | Mahindra | 69.0 s | 207 s | 233 |
| ckiv000003175 | Mahindra | 63.0 s | 189 s | 605 |

This is 1,456 observed periods over the full source. Recording gaps can split one physical charging session into several periods; the chart does not claim 1,456 complete sessions. Montra has 48 conflicting timestamp groups in total, withheld. Unsupported files are retained with source hashes/value counts and unavailable status.

## Immutable identity and financial preservation

Projection version `charging-status-periods-v1`; projection fingerprint `489bfd5ad3e68ca560c0360b47b5e75f1659b1e756265cbe3989a31f0da53c8c`; original source fingerprint `cee2c30a0e5db2c9fe6b5018df1094ccf853215a9a838e260bde50c274308e78`. Input dataset version `provider-20261209-v1` is retained. Evidence cutoff remains `2026-12-06T18:30:00+00:00` (7 December 00:00 IST). Existing financial activity revision and reporting timestamp `2026-12-11T18:00:00+05:30` remain unchanged. 12 December is preparation time, not fresh telemetry.

The builder was rerun against the originals with byte-identical output; changed inputs/calculation outputs require a new filename/version rather than overwriting a different projection. Missing/corrupt/mismatched serving projections return unavailable while retaining estimated ledger counts. No DB activity revision or financial row was created or replaced.

Recorded status rows do not contain cost, delivered/purchased energy, payment, recommendation compliance, charger AC/DC type or charging cash. Estimated rows read the original `work_ledger.charges` entries, without deriving money from statuses. The legacy `charging_decisions` count/cost contract remains additive-compatible and is explicitly estimated. Every 20-vehicle/day financial, battery and charging-purchase row and each account/portfolio total exactly match the deployed baseline.

## UI and reconciliation

Decisions and Reports reuse one “Charging Activity” grouped bar chart, with **Recorded charging periods** and **Estimated charging sessions**. Separate summary figures are never added into an actual total. Vehicle and period selection, absent-vs-zero states, literal source values and IST dates are shared with the API. Tooltips preview evidence records; an expandable list supplies all records without hover, with pagination and a daily values table. Continuing periods remain accessible from a zero-start day. Sources, clocks, cadence, gap thresholds and physical-boundary limitations remain visible in the drill-down. Existing navigation, auth/roles, order controls, forecasts, waiting chart, other reports and financial controls remain. The older daily charging series in Reports is also labelled estimated.

Checked daily counts (30 November–6 December):

| IST date | Recorded period starts | Estimated ledger sessions |
|---|---:|---:|
| 2026-11-30 | 29 | 16 |
| 2026-12-01 | 74 | 11 |
| 2026-12-02 | 24 | 19 |
| 2026-12-03 | 15 | 19 |
| 2026-12-04 | 44 | 19 |
| 2026-12-05 | 41 | 17 |
| 2026-12-06 | 29 | 15 |
| **Total** | **256** | **116** |

All 20 vehicles, before/after mapping for that same window. “Before” counts were modelled entries labelled Decisions; they are retained as estimated sessions. No conversion of them into observed evidence occurs.

| Vehicle | OEM | Before: generic Decisions | After: recorded period starts | After: estimated sessions |
|---|---|---:|---:|---:|
| ckiv000000405 | Euler | 5 | Unavailable | 5 |
| ckiv000000518 | Piaggio | 4 | 0 | 4 |
| ckiv000000725 | Piaggio | 7 | 0 | 7 |
| ckiv000001287 | Mahindra | 3 | 76 | 3 |
| ckiv000001346 | Piaggio | 6 | 0 | 6 |
| ckiv000001374 | Euler | 6 | Unavailable | 6 |
| ckiv000001432 | Bajaj | 2 | Unavailable | 2 |
| ckiv000001493 | Montra | 5 | 8 | 5 |
| ckiv000001691 | Mahindra | 4 | 17 | 4 |
| ckiv000001710 | Piaggio | 5 | 0 | 5 |
| ckiv000001804 | Bajaj | 0 | Unavailable | 0 |
| ckiv000001968 | Euler | 8 | Unavailable | 8 |
| ckiv000002198 | Montra | 2 | 2 | 2 |
| ckiv000002217 | Bajaj | 11 | Unavailable | 11 |
| ckiv000002466 | Mahindra | 6 | 51 | 6 |
| ckiv000002742 | Bajaj | 6 | Unavailable | 6 |
| ckiv000003175 | Mahindra | 13 | 102 | 13 |
| ckiv000003338 | Euler | 3 | Unavailable | 3 |
| ckiv000003668 | JSA | 9 | Unavailable | 9 |
| ckiv000003677 | JSA | 11 | Unavailable | 11 |

Known Piaggio zeros differ from unavailable JSA/Bajaj/Euler values. All 20 accounts remain included.

## Verification

- Independent direct Parquet audit, separate from the serving helper, reconstructed every supported vehicle's positive-status runs and reconciled all 1,456 full-source periods, first/last timestamps, unique/raw counts and every retained row ordinal. Read-only original hashes checked before/after the repeat build.
- Actual local FastAPI against an isolated SQLite backup of the existing QA database: all 20 selected-vehicle reads, daily counts, full-window totals, source/account binding and denied fleet/vehicle scopes reconcile. Original deployed day rows/totals and all 116 estimated sessions/financial charging amounts match exactly. No charging-status projection is added to the initial Fleet payload. Its keys and all financial/day rows match the deployed baseline; existing analytical floating means differ only by local-vs-hosted roundoff (maximum absolute difference below 1e-10).
- Focused tests cover duplicates/order/conflicts, unknown/missing/stale/future clocks, excessive gaps and exact thresholds, Asia/Kolkata midnight/carry-in, cutoff, zero vs unknown, unsupported mappings, corrupt catalogue, estimate ID collisions, immutable originals, financial independence and fleet isolation. Frontend regressions include late-response retirement, session withdrawal and continuing period details.
- Actual Next.js rendering with the real local backend, no response mocks: Decisions and Reports SVG bars and tooltips, API-to-daily-table equality, Montra detail, Mahindra 1691 without GPS, Piaggio zeros, JSA unavailable, desktop 1440 px and mobile 390 px. No uncaught browser errors or unexpected API writes. Local-only QA auth was created in the copied QA DB; production auth was not changed and fresh Google sign-in was not repeated.
- Full backend suite: **411 passed, 1 skipped** (existing disposable PostgreSQL fixture URL absent). Fleet frontend: **53 passed**, including 2 new charging behavior cases; both passed again after the final bar-spacing adjustment. TypeScript and targeted ESLint passed. Actual one-day 6 December view reconciled 29 recorded period starts and 15 estimated sessions; selected Montra 1493 reconciled 2 and 1. Real 30-second background refresh retained vehicle and record-date selections. Light-theme/mobile checks passed. Final receipts are in the qualification JSON. Local dependencies use available Next 16.5.1 versus source lock 16.3.3; no package/lock changes were made. No hosted candidate exists because publication is intentionally held.

The main external evidence limitation is the missing provider-specific code dictionaries for JSA/Euler and the lack of physical-session, power/meter, charger and payment evidence. These are explicit unavailable fields; no decoder or financial evidence was fabricated.

[Qualification receipt](../qualification/2026-12-12/charging-activity.json)

![Inspected deployed graph before the change](../qualification/2026-12-12/deployed-charging-before.png)

![Actual implemented graph, local real backend](../qualification/2026-12-12/charging-activity-desktop.png)

![Piaggio no charging observed](../qualification/2026-12-12/charging-piaggio-zero.png)

![Unsupported mapping remains unavailable](../qualification/2026-12-12/charging-unsupported.png)

## Changed implementation files

- `production/backend/app/services/charging_observations.py`: pure OEM status qualification and period derivation.
- `production/backend/scripts/build_charging_activity.py` and `app/data/provider_charging_activity_v1.json`: repeatable offline projection and immutable source/row evidence.
- `.gitattributes`: retain LF bytes for this immutable catalogue across Windows/Linux checkouts.
- `production/backend/app/services/charging_activity.py`: shared scoped daily aggregation and ledger-estimate separation.
- `production/backend/app/services/fleet_dataset.py`, `activity_ledger_views.py`, `app/routers/fleet.py`: source binding and additive chart/drill-down reads; no financial edits.
- `production/trickee-frontend/fleet-release/components/intelligence/ChargingActivityChart.tsx`, `types/charging-activity.ts`, `PitchTelemetryCharts.tsx`, Reports page: shared graph and accessible evidence controls.
- Backend `test_charging_observations.py`, `test_fleet_dataset.py`, waiting-test fixture identity; frontend `tests/fleet-release.test.mjs`: regression checks.
- This report, qualification evidence and project context/implementation/daily logs.

To regenerate the same projection offline (requires pyarrow), from `production/backend`:

```powershell
python -X utf8 scripts/build_charging_activity.py --source D:/Trickee-OEM-Review/2026-12-09/extracted --output app/data/provider_charging_activity_v1.json --evidence-cutoff 2026-12-06T18:30:00+00:00
```

![Actual one-day graph in light theme](../qualification/2026-12-12/charging-one-day-light.png)

![Actual 390px mobile viewport](../qualification/2026-12-12/charging-mobile-viewport.png)
