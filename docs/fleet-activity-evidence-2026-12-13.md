# Fleet activity evidence correction — 13 December 2026

Local review only. No push, deployment, source-dataset change, seeding, migration, financial-record mutation, email sending, model training, mobile release or hosted-load test is authorized or performed.

## Scope and baseline

Inspected the requested dirty `finance-partner` checkout, its uncommitted Fleet/Finance/distance changes, current documentation, and the latest release worktree. Unrelated work remains in place. Implementation is isolated in `codex/wait-order-evidence-1213`, based on `b4ea6f2`. The already reviewed charging/history implementations (`204e3e2`, `bd5a2f5`) are reused locally, including their gap rules and source-bound history. They are not being published by this task. No subagents were used.

Three paths were traced: database application records in `daily_impact_report.py`; immutable activity receipts in `activity_ledger_views.py` and `fleet_dataset.py`; and browser workspace projections in `fleet-workspace.ts` / `fleet-insights.ts`. The real local application was checked with a read-only SQLite snapshot. Production pages were not exercised for this local-only change; earlier hosted screenshots are not current runtime evidence. No new screenshot with numeric Useful charging/Wait captured values was supplied.

## Before and after

| Previous field / label | Previous calculation | Revised behavior |
|---|---|---|
| Useful charging / charge_minutes_captured | Modelled charge durations, or recommendation chargeable-window minutes | Deprecated alias null; separate recorded and modelled duration fields |
| Wait captured / wait_minutes | Three minutes per estimated trip in the browser; summed WaitEvent duration in the application path | Deprecated alias null. Assumed turnaround, inferred stationary and actual application waiting stay separate |
| Optimized charging sessions | Number of modelled charges or OPTION_A/B evaluations | Unsupported optimization outcome null. Separate provider periods, application sessions and modelled ledger entries |
| Time saved | Browser pace comparison; application chargeable window plus a fraction of preparation time | Null without intervention/counterfactual/outcome evidence |
| Extra orders | Opportunity minutes divided by assumed work duration | Null; estimated work allocations remain explicitly estimated |
| Risks avoided | Seed refills crossing 25% or resolved alert count | Null; neither establishes an avoided incident |
| Charging value / operating value | Planning expenditure or assumed monetary value of time/risk | Deprecated benefit aliases null. Existing operating contribution and charging purchases retain their separate, unchanged ledger values |

## Rules

- Calculation contract: `activity-duration-evidence-v1`. Values carry unit, classification, verification/source status, IST reporting period, available/selected/contributing vehicle counts, contributing-record count, source references, exclusions, assumptions, source publication/evidence dates and version. Only ten contributing references per metric are returned; existing decision-history groups are independently paged (maximum 50). No raw GPS arrays or private financial receipts are added to metric responses.
- IST calendar windows are start-inclusive, next-day-end-exclusive. Normalize stored application naive timestamps under the existing UTC convention; provider timestamps must be aware. Qualify positive application intervals, reject incomplete/reversed/malformed timestamps, cancelled/superseded/scenario-tagged rows and unspecified historical vehicle assignment. Latest known identity revision wins; conflicting same-time revisions are excluded. Cutoff-aware qualification withholds revisions not known at a requested cutoff. Mutable application tables cannot reconstruct an earlier overwritten version.
- Charging status grouping is reused: supported Montra vehicle_status, Mahindra state and Piaggio battery_charging. Maximum observation gap is three times median distinct cadence, rounded up and bounded 60–600 seconds per vehicle. Duplicate readings collapse; conflicting/unknown statuses and excessive gaps break continuity. Count each observed period once on the IST date of its first observation. Duration is its clipped observed span, with unconfirmed physical boundaries. All-false Piaggio readings mean no charging observed in available records, not proof charging never happened. Unsupported OEM codes remain unavailable.
- Application charging sessions and waits come from MobileChargingSession and MobileWaitEvent, not saved recommendations. Two batched vehicle-scoped queries also require driver and vehicle fleet membership to match. Driver-reported records are not meter verified. Telemetry WaitEvent classifier records remain inspectable but do not establish recorded order waiting or qualified continuous duration by themselves.
- Stationary spans reuse the qualified immutable activity states. The newer recorded-distance-v3 path reuses its existing stationary index, bound to activated revision, source hash, cutoff, immutable archive digest and index revision. Cross-midnight carry-ins are retained; absent/unmounted/mismatched evidence stays unavailable. No financial seeder or distance calculation is copied into this fix. Its known publication time is separate from provider evidence time. The index/archive caches are bounded and keyed by source revision and file identity/stat changes.
- Merge intervals per vehicle before summing. Round each vehicle duration to two decimal minutes, then aggregate. Charging/waiting overlap is the union intersection of independently qualified intervals for the same vehicle. No common qualifying vehicle is unavailable; qualified disjoint intervals produce zero. Modelled intervals are excluded from recorded overlap. Inferred stationary overlap is explicitly distinct from recorded waiting. Neither overlap is time saved.
- Modelled charge count uses ledger entries on their assigned IST workday even when duration is unknown. Duration requires valid times/duration; energy/power/loss assumptions remain in the source calculation. Legacy turnaround is the sum of explicit trip allowances (historically three minutes per illustrated trip), never a waiting event or benefit. A newer revision without those allowances returns unavailable.
- Legacy benefit/capture keys remain present as null with a compatibility contract; their meanings are not silently changed. New named fields are used by current UI and exports. Known zero is preserved. Missing values export as empty numeric cells with classification and reason. Application charging evaluations, assignment evaluations and examples are not physical outcomes. Acknowledgement needs a persisted acknowledgement timestamp; no notification is sent.
- Decisions, Daily Impact, Fleet overview, vehicle detail, Reports, assistant benefit summaries and CSVs use the same definitions. Both old and new workspace revisions now route report/impact reads through shared backend services. The generic browser impact calculator is removed. Financial calculations and original receipt/source fields remain untouched.

## Local snapshot reconciliation

Window: **30 November–6 December 2026**, Asia/Kolkata. This QA snapshot had already been advanced by earlier authorized work to recorded-distance-v3; it is not the earlier deployed activity snapshot. Comparing it with a dated v2 export initially exposed that mismatch. The preservation check therefore ran baseline release code against the exact same unchanged read-only database, then compared every vehicle daily row and total. All 20 match. No snapshot was reseeded.

Underlying v3 evidence revision: `2dfe1441bc765cab1fca0e1911a7c68629a6a734fe25af2db751b7b4e20bf010`. Existing ledger revision: `823e4e68-829d-5cec-8e76-f42c31e59780`. Provider evidence cutoff: **6 December 2026 18:30 UTC / 7 December 00:00 IST, exclusive**. Its retained publication/reporting metadata is shown per source. This task creates a calculation version, not a new activity/data revision.

| Metric | Known portion in the local window |
|---|---:|
| Provider-recorded charging observed spans (min) | 13,728.80 |
| Inferred stationary duration, purpose unknown (min) | 42,750.46 |
| Observed charging periods starting in window | 256.00 |
| Modelled charging ledger entries | 107.00 |
| Modelled charging duration (min) | Unavailable |
| Recorded application waiting (min) | Unavailable |
| Charging during recorded waiting (min) | Unavailable |
| Charging during qualified inferred stationary time (min) | 0.00 |

These are partial evidence totals, not complete physical fleet activity. The newer refill-budget rows do not establish durations. No qualified application waiting/charging sessions exist in this selected snapshot/window. The observed zero stationary overlap is not savings. Unsupported time saved, extra completed orders, risks avoided and optimization outcomes are all unavailable.

| Vehicle | OEM | Recorded charging span min | Inferred stationary min | Modelled entries | Charging / inferred-stationary overlap min |
|---|---|---:|---:|---:|---:|
| ckiv000000405 | euler | Unavailable | 6,129.77 | 5.00 | Unavailable |
| ckiv000000518 | piaggio | 0.00 | 6,176.95 | 3.00 | Unavailable |
| ckiv000000725 | piaggio | 0.00 | 2,389.42 | 9.00 | Unavailable |
| ckiv000001287 | mahindra | 4,242.77 | 90.28 | 1.00 | 0.00 |
| ckiv000001346 | piaggio | 0.00 | 1,252.50 | 6.00 | Unavailable |
| ckiv000001374 | euler | Unavailable | 5,582.57 | 6.00 | Unavailable |
| ckiv000001432 | bajaj | Unavailable | 0.00 | 3.00 | Unavailable |
| ckiv000001493 | montra | 1,390.07 | 0.00 | 4.00 | Unavailable |
| ckiv000001691 | mahindra | 1,744.38 | 248.43 | 4.00 | 0.00 |
| ckiv000001710 | piaggio | 0.00 | 5,667.68 | 6.00 | Unavailable |
| ckiv000001804 | bajaj | Unavailable | 0.00 | 2.00 | Unavailable |
| ckiv000001968 | euler | Unavailable | 5,586.35 | 8.00 | Unavailable |
| ckiv000002198 | montra | 337.98 | 0.00 | 1.00 | Unavailable |
| ckiv000002217 | bajaj | Unavailable | 0.00 | 5.00 | Unavailable |
| ckiv000002466 | mahindra | 1,995.88 | 25.77 | 6.00 | 0.00 |
| ckiv000002742 | bajaj | Unavailable | 0.00 | 1.00 | Unavailable |
| ckiv000003175 | mahindra | 4,017.72 | 0.00 | 13.00 | Unavailable |
| ckiv000003338 | euler | Unavailable | 4,859.92 | 3.00 | Unavailable |
| ckiv000003668 | jsa | Unavailable | 1,902.90 | 9.00 | Unavailable |
| ckiv000003677 | jsa | Unavailable | 2,837.92 | 12.00 | Unavailable |

## Validation checkpoint

- Baseline reused charging/history/waiting checks: 24 passed, one PostgreSQL-only check skipped. Focused new logic checks cover independent duration, waiting-only and charging-only cases, partial/no overlap, per-vehicle isolation, duplicate union, midnight clipping, invalid/incomplete timestamps, cancellation/revisions, historical cutoff, scenario exclusions, source bindings, incomplete data, true zero, no assumed benefit, all-false provider provenance and count-without-duration.
- Full backend suite: 461 passed and one disposable-PostgreSQL check skipped. After the last provider/application coverage correction, 50 focused evidence/history/charging checks passed. An initial missing-minutes report error was reproduced with the newer revision, fixed by preserving null activity coverage, and covered by regression tests.
- The complete local 20-vehicle metric response equals the sum of selected-vehicle responses. Provider-period starts reconcile with Charging Activity. Daily Impact and the standalone evidence endpoint use equal metric objects for the same vehicle/day. Foreign vehicle selection is rejected. All standard financial/day/battery rows equal the baseline release reader over the same database.
- No source inspection is claimed as deployed verification. No Google sign-in was repeated; an existing local QA actor was used. The SQLite connection enforces mode=ro, and browser API writes are blocked. Local SOC inference is disabled; no model accuracy or physical vehicle behavior is established.

## Limitations and review

- OEM dictionaries/flags without documented meanings remain unsupported. Gaps and source-clock quality limit complete physical session boundaries. GPS masking/place meaning and geographic tariff eligibility remain unconfirmed. No charging-status-derived electricity, payment, cost, charger type or recommendation compliance is asserted.
- Newer refill budgets without timing/power cannot establish modelled durations. Recorded order waiting and outcome evidence are absent in the selected dataset. Historical application timezone information uses the existing naive-UTC storage convention; original submitted offsets/independent clock validation are not retained. Records remain driver reported, not independently verified.
- The v3 private evidence bundle must be explicitly mounted through DATASET_EVIDENCE_DIR; missing or mismatched evidence returns an unavailable reason, never an older/synthetic replacement. No private bundle or credentials are added to Git.
- No production load claim or deployment is made. One disposable PostgreSQL fixture remains an external qualification gate. Initial local testing used a cached Next 16.5 tree; final build/render verification uses the recorded Next 16.3.3 version. Existing linked test dependencies require preserving module links plus their dependency search path; these are per-command QA settings, not repository/global configuration changes.
- Automatic approval review rejected removal of a temporary ignored local dependency link with “blocked by policy”. It is excluded from Git/application artifacts. The original dirty checkout, previous activity revisions and all stored financial records are preserved.

Core files: `activity_metrics.py`, `daily_impact_report.py`, `activity_ledger_views.py`, `fleet_dataset.py`, `charging_activity.py`, `decision_history.py`, Fleet router; `ActivityMetrics.tsx`, both Daily Impact entry points, Decisions/Reports/Fleet/vehicle pages, carousel, waiting chart, workspace adapter and assistant summary helper. Reused source/history modules and focused regression files are included in the local review diff.


## Final local qualification

- Runtime paths exercised: the unchanged read-only 20-account snapshot, and a separate disposable SQLite application-event fixture. No response mocks were used. Non-dataset fleets now keep their real application context instead of installing an empty dataset adapter. A scoped application-history GET supplies the same evidence tables without creating work allocations, example recommendations or modelled charging replacements.
- The isolated fixture contains one 40-minute driver-reported charge and one 30-minute driver-reported wait with 20 minutes overlap. Decisions, Daily Impact and Reports show 40/30/20; modelled duration and unsupported benefits remain unavailable. History shows the actual source row; keyboard disclosure exposes its reference. The downloaded report CSV matches these values and classifications. This is fixture verification, not evidence about actual fleet operations.
- The read-only snapshot walkthrough passed 13 checks across Decisions, Daily Impact, Reports, Fleet cards and GPS-missing Mahindra vehicle details. Montra 1493, Mahindra 1691 and Piaggio 518 were selected independently. Five real CSV downloads were parsed and compared to API amounts, dates, account scope and classifications. Provider-recorded zero, unknown modelled duration, partial coverage, keyboard disclosure and 390px layout were checked. No page errors, dataset API errors or unexpected writes occurred. The additional application-fixture walkthrough passed six checks across the three pages and its sixth CSV download, also without page errors or writes.
- All 20 vehicle financial/day/battery rows and totals equal the baseline release reader over the exact same database. Every duration/count portfolio metric reconciles to selected-vehicle responses; observed-period starts reconcile with Charging Activity. Independently unioning the immutable charging catalogue and stationary index reproduces the recorded/inferred totals for all 20. Foreign vehicle selection is rejected. Shared API objects reconcile across Daily Impact, metric endpoints and exports.
- Automated frontend checks: 78 general + 67 Fleet tests passed; TypeScript and targeted lint passed. Locked Next 16.3.3 production build passed. Backend: full suite 461 passed / 1 skipped; final evidence subset 50 passed, including the newly added application-vs-provider coverage regression. The skipped disposable PostgreSQL integration remains unexecuted; SQL compilation/cache projection checks passed. Existing datetime deprecation warnings and a local scaler-library version warning remain; local model inference was disabled and no model-quality claim is made.
- Read cost is bounded: at most ten source references per metric, history pages at most 50 rows, application-history windows at most 31 calendar days, chart scope at most 500 vehicles, batched application interval scans at most 50,000 records per source, and raw application evaluation scans at most 5,000 per group. Oversized requests return an explicit narrowing error instead of partial counts. No N+1 interval reads were added. This is not hosted-load or production latency testing.
- Auth/session, role, fleet, selected vehicle and period are part of response scope guards. Late results from a retired account/scope cannot populate the new selection. Application chart dates use IST calendar boundaries and filter the selected vehicle. Driver-reported sessions do not establish provider-status availability; unsupported OEM mappings stay unavailable even if a driver submitted a charging event.
- Existing operating-contribution comparison, financial cards, work breakdown, source coverage, chart controls and decision forms remain. Financial cards use the selected row; cash and battery calculations have not been changed. Physical dispatch/customer order completion, delivery, verified charger energy/payment and intervention outcomes remain unsupported unless separately recorded.

Review checkout: `C:/Users/AJEYA/.codex/worktrees/wait-order-evidence-1213/trickee-evify-production`, branch `codex/wait-order-evidence-1213`. No push/deployment is performed. Source and test commands: backend `python -m pytest tests -q`; frontend `npm test`, `npm run test:fleet`, `node node_modules/typescript/bin/tsc --noEmit`, and locked Next 16.3.3 `node node_modules/next/dist/bin/next build --webpack`. The local linked test dependencies required per-command `NODE_OPTIONS=--preserve-symlinks` and the existing dependency search path; no dependency/lockfile update was made.
