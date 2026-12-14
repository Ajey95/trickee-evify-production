# Recorded SOC history and rolling battery forecasts — 14–15 December 2026

Status: implemented for local review on `codex/fleet-hourly-activity-1214`, based on 5923fd1. **Not pushed or deployed.** OTP work and all unrelated worktrees remain separate. No database migration, active dataset revision, payment, identity, membership or raw source file was changed.

## Result

Vehicle Forecasts now has a rolling **Next 24 hours** graph and a selected-day **SOC history** graph. Recorded SOC uses the existing immutable provider trace, not work-ledger battery inventory. OEM-recorded charging and SOC-rise inferences have distinct markers and source tables. The previous inventory/hourly calculations remain in an expandable section, along with all existing activity, five-minute model, comparison, trip-budget, zoom and CSV features. The chart is line-only; hover shows date/time and SOC. Missing-model wording is translated into a plain input/setup explanation; API status values and model evidence are retained.

## History rules and evidence

- The existing dataset/account/fleet identity checks remain mandatory. A bound provider catalogue and selected-day SOC shard reuse archive/revision bindings and SHA-256 checks; reads are bounded. No source files or analytical index were rewritten. Unbound legacy inventory projections are not substituted into the new recorded-history graph.
- Original values and aware observation timestamps are retained. Known SOC zero remains zero. Invalid/out-of-range/missing values, conflicting instants, stale clocks (>300 seconds behind packet) and future clocks (>5 seconds ahead) are excluded. Equal duplicate fixes collapse; times sort chronologically. The displayed trace is a retained subset, not every raw packet.
- Solid segments join nearby plausible readings. Longer intervals/rejected readings get dashed **Connected readings** links. Midpoints used to draw those links are internally `interpolated`, never recorded samples, charging evidence or training labels. Nothing is extrapolated before the first or after the last reading; no SOC is invented for a vehicle with no usable readings.
- **Recorded charging** reuses the existing validated OEM status periods, including source field/value, first/last observation, sample counts and incomplete boundaries. Montra and Mahindra positive statuses are supported; Piaggio false readings do not prove charging never happened. Unsupported ordinary-charging mappings remain unsupported.
- **Inferred charging** requires at least three nearby readings, at least two increases above 0.2 pp, a total gain of at least 2 pp, and a window no longer than 30 min. Adjacent inference gaps use the source continuity limit bounded to 60–600 seconds. Shared SOC transition plausibility rejects jumps. Inference never crosses invalid/gap boundaries and never duplicates an overlapping OEM period. A sustained rise is a possible charging cause, not proof of a complete physical session; SOC loss alone does not establish driving.
- No status/rise is converted into purchased kWh, payment, tariff eligibility, AC/DC type, driver compliance or a financial charging deduction.

## Next 24 hours

`GET /fleet/planning/day/preview` is an authenticated, scoped, read-only calculation and is available to existing view-only Fleet users without adding write privileges. It uses the shared weekly activity/energy service with an optional two-calendar-day, minute-aligned starting window and clips the result to exactly 24 hours. Existing seven-day defaults remain identical.

Source distance history is preferred when bound/qualified; partial coverage is retained and incomplete zero days do not become zero-work evidence. The forecast uses own weekday medians where enough days exist and pooled history otherwise. The 24-hour path disables decorative daily demand variation. Driving, waiting, parked standby, rest and need-based charging come from the shared bounded energy planner. Charger power, capacity, charging efficiency/taper, reserve and net consumption are explained in the disclosure; regen and charging losses apply once. This is a conditional engineering forecast, **not a newly trained or validated 24-hour ML model**.

The starting SOC prefers a qualified source reading using the same clock checks as history. Its original date and age remain visible; dated inputs are never renamed current telemetry. Starting SOC, charger power and reserve can be changed without saving financial data. Where source SOC is absent, the dated inventory basis is explicit. Current physical SOC, available chargers and work demand still need operator confirmation.

## Qualification

- Full backend suite: **560 passed, 1 existing integration fixture skipped**; final focused checks also passed.
- Frontend: **99 Fleet + 85 general checks passed**, including actual Recharts SVG, exact source-marker counts, no phantom empty-series markers, real hover text, no bars, zoom, late-result cancellation, date/vehicle selection, missing SOC and retained model/trip-budget controls.
- All application source TypeScript checks pass with generated QA metadata excluded; targeted ESLint passes. This is not a locked production build claim. The local dependency cache has Next 16.5.1 while the lockfile retains 16.3.3; no dependency version or lockfile was changed.
- **20 vehicles / 840 selected vehicle-days** qualified from the bound source bundle: **29,722 eligible retained SOC readings**, **16 vehicles with usable SOC**, **23 inferred rise periods**. All four Piaggio vehicles lack usable SOC in this trace; their inventory and forecast tools remain available.
- All 20 rolling forecasts stay within 0–100%, cover exactly 86,400 seconds, carry through midnight, and reconcile energy use/additions to their closing SOC. For identical inputs, all 20 default seven-day results exactly match the original production-context planner source at 5923fd1. The saved financial-ledger file hash before/after remains `fa4cb12e0d5dcdae48d517bf4855730393d2aa6f30b4ef6759290acb24884220`.
- SQL fixture tests cover authentication, scope isolation, read-only calculation, invalid/NaN inputs, source-clock qualification and absence of database/log writes. Production database mutation or a live API/CSV reconciliation is not claimed; financial export generators are unchanged.

| Vehicle | OEM | Eligible retained SOC readings | Inferred rise periods | 24-hour curve points |
| --- | --- | ---: | ---: | ---: |
| ckiv000000405 | euler | 2343 | 3 | 133 |
| ckiv000000518 | piaggio | 0 | 0 | 131 |
| ckiv000000725 | piaggio | 0 | 0 | 144 |
| ckiv000001287 | mahindra | 2253 | 0 | 132 |
| ckiv000001346 | piaggio | 0 | 0 | 137 |
| ckiv000001374 | euler | 1624 | 1 | 117 |
| ckiv000001432 | bajaj | 487 | 0 | 122 |
| ckiv000001493 | montra | 1961 | 0 | 130 |
| ckiv000001691 | mahindra | 2356 | 0 | 128 |
| ckiv000001710 | piaggio | 0 | 0 | 141 |
| ckiv000001804 | bajaj | 282 | 0 | 104 |
| ckiv000001968 | euler | 2551 | 0 | 142 |
| ckiv000002198 | montra | 1765 | 0 | 128 |
| ckiv000002217 | bajaj | 1554 | 0 | 136 |
| ckiv000002466 | mahindra | 2529 | 0 | 140 |
| ckiv000002742 | bajaj | 992 | 0 | 125 |
| ckiv000003175 | mahindra | 2875 | 0 | 136 |
| ckiv000003338 | euler | 2681 | 16 | 113 |
| ckiv000003668 | jsa | 1699 | 2 | 138 |
| ckiv000003677 | jsa | 1770 | 1 | 136 |

## Rendered artifacts and remaining release gates

The actual React/Recharts component was rendered under JSDOM with explicit viewport geometry at 1100px and 390px, then its SVG was exported to PNG. These are **component renders, not full-app/browser or deployed screenshots**. Source-marker counts, solid/dashed lines, charging colours, zoom-coordinate changes and actual mouse-move tooltips were checked. Images are `soc-history.png`, `soc-history-inferred.png`, `next-24-hours.png` and `soc-history-mobile.png` under the private QA folder.

Automatic approval review previously rejected temporary Next build-cache cleanup plus preview restart, giving only "blocked by policy". That operation was not retried through another method. The helper was stopped and its temporary QA route removed. Consequently signed-in Next navigation, a locked production build and release validation remain outstanding. The source-only typecheck excludes stale generated references to that removed QA route; the default generated-metadata check remains blocked. No browser authentication, deployment protection, permission or approval bypass occurred.

Financial calculations/data, original datasets, existing paid/unpaid repayment histories, source keys and held report mail, hosted-load, training and APK workflows are unchanged. Private detailed evidence/commands: `C:/Users/AJEYA/.codex/qa/soc-curves-1214/` (`qualification.json`, `qualify.py`, `rendered.json`, `render.mjs`, test/type/lint logs). Review-ready source is local; production publication was not requested in this turn.

Latest reproducible graph qualification issued at 2026-12-14T18:34:00+00:00 (Asia/Kolkata date 15 December 2026). The forecast example is ckiv000000405, selected because its source-based plan needs charging; no starting value or activity was changed to force a rise. Other vehicles legitimately need no charging in some windows.
