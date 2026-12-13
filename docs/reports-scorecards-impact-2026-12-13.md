# Reports, scorecards and daily impact — local review

13 December 2026, Asia/Kolkata. Branch `codex/reports-scorecards-impact-1213`, based on `ec93d73`. No push, deployment, migration, reseeding, model training, notification sending or APK publication. Earlier financial/activity revisions and supplied source files are retained.

## Delivered behavior

- Reports lead with closing low / medium / high **vehicle counts**, replacing average SOC / average speed cards. Missing closes are counted separately. Cards, SOC points and battery inventory bars open contributing vehicle rows for an IST date. Date/category controls provide a keyboard/touch alternative. The table shows each percentage, inventory quantity, source status and actual source time; driver links require a same-fleet, source-supported attribution. Missing driver evidence never selects an unrelated driver. Inventory remains an estimate, separate from a recorded SOC reading and from electricity purchases.
- SOC groups use the displayed two-decimal value: low `<25%`, medium `25–<60%`, high `≥60%`. A vehicle appears once per IST day. No value is carried over a missing day. Qualified source-bound provider SOC is preferred; otherwise a valid retained ledger close is explicitly estimated. Invalid/missing inventory or capacity does not become zero. Latest available observations do not imply a fresh day-end reading, driver fault or driving permission.
- Application closes use the latest timestamp per vehicle/IST date across the complete bounded period, independently of the older chart's 5,000-row sample. Same-time conflicts remain unknown; identical duplicates count once. Unassigned telemetry can establish vehicle SOC without establishing a driver. Other-fleet driver references are excluded. API detail rows are vehicle/fleet scoped, capped at 500 and protected by the existing roles.
- SOC and inventory charts have independent brush zoom; refresh retains the chosen zoom/date/category. Inventory plots available opening/closing **kWh**, with explicit contributing-vehicle coverage, rather than relabelled average SOC. Prediction accuracy, power, energy distribution, speed-power comparison, charging/waiting charts and source details remain available. Root application pages share the Fleet components to prevent presentation drift.
- Scorecards have a bounded vertical/horizontal scroll region, opaque sticky headings, keyboard-operated profile buttons and a contained, scrollable desktop detail panel. Harsh/Aggressive use red. Missing scores stay “Not scored”. Existing radar/profile illustrations remain labelled as assumptions; they are not substituted for qualified smoothness scores.
- The dataset's hardcoded personal factor `1` is replaced by `vehicle-pace-v1`: an **estimated vehicle pace comparison**, not a learned human-driver factor. It uses matching positive-distance/time intervals in the last up to seven selected days, divided by reference travel minutes at an assumed 22 km/h, bounded 0.6–1.8. Long gaps, excluded/uncertain timing and cross-midnight allocations are omitted. Source files/manifest/index digests are checked; compressed/decompressed interval reads and cached scalar summaries are bounded. The explanation includes period, source cutoff, quantities, formula and any clamp. Missing comparable exposure stays unknown. Stored Driver calibration, route outcome learning, financial calculations and models are unchanged.
- Daily Impact separates application message records from modelled charging, OEM-observed spans, inferred stationary time and driver-reported waits. Coverage counts replace the generic confidence badge. Unsupported “Useful charging”, “Wait captured”, saved-time, extra-order and avoided-incident claims are absent; explanatory source/outcome details remain expandable.
- Message counts reuse the reviewed lifecycle mapping. Current `created` rows support creation; current `sent` + `fcm` + positive persisted send result support sends; an acknowledgement requires its own timestamp. Each event/state is counted once on its own IST date, with same-fleet driver/vehicle checks. Scenario-tagged examples are excluded from action counts. Mutable status rows are not a complete historical funnel; missing delivery/acted-on records remain unknown. No acknowledgement is not evidence of an ignored message.
- All 20 selected accounts remain in Daily Impact, including missing-day accounts. Missing cash is not zero. When the full total is unknown, a labelled known subtotal shows how many vehicles contribute. Per-vehicle payout/cost/distance values continue to come from the same existing ledger. New closing-battery and coverage CSVs preserve dates, account scope, values, missingness and evidence types.

## Qualification

Tests, rendered checks and exact 20-vehicle source results are recorded in `docs/qualification/2026-12-13/reports-scorecards-impact.json`. Local QA artifacts live outside Git at `C:/Users/AJEYA/.codex/qa/reports-scorecards-impact-1213`. The real application was exercised against the existing SQLite snapshot opened read-only and the already source-bound evidence bundle, without API response mocks. Component tests separately exercise Harsh rows; the actual snapshot has no qualified smoothness scores, so no such rows were fabricated for screenshots.

The source window inspected for trends is 30 November–6 December 2026, with vehicle-specific provider evidence periods retained. Closing 6 December: **3 low, 3 medium, 9 high, 5 unknown**; 12 provider-recorded SOC closes, 3 estimated closes. Known closing inventory is **69.021787 kWh**, across 15/20 vehicles, independently reconciled with detail rows. All 140 vehicle-day rows reconcile the count bands, classifications, quantities and missingness. Selected Montra, Piaggio and GPS-missing Mahindra `ckiv000001691` remain isolated. Scores/factors are not evidence of a verified driver or accident risk.

Important limits: no production publication or fresh hosted sign-in check; local rendered checks use development mode, with a separate production build. No disposable PostgreSQL execution or hosted-load test was performed. Provider freshness, decoding/units, masked geography and human-driver attribution remain subject to the existing source limits. The read-only snapshot cannot supply missing payment, delivered-message or intervention-outcome evidence. UI cleanup does not promote assumptions into verified records.

## Review / recovery

This is an additive read projection and presentation change, with no schema or financial term change. Prior API compatibility fields remain. No data rollback is required; a later approved release can roll back application code without modifying immutable activity/history records. Deployments remain held for review.

Repeatable repository checks: in `production/backend`, run `python -m pytest tests -q`; in `production/trickee-frontend`, run `npm test`, `npm run test:fleet`, `node node_modules/typescript/bin/tsc --noEmit` and `node node_modules/next/dist/bin/next build --webpack`. The private read-only API/rendered qualification scripts are in the QA directory above; authentication material is deliberately outside Git.

## Observed validation results

488 backend tests passed, one existing disposable-PostgreSQL fixture skipped. Final affected backend subset: 41 passed (overlapping the full run). Fleet frontend: 76 passed; general frontend: 79 passed. TypeScript, targeted lint and the Next 16.3.3 webpack production build passed. Real desktop/390px, keyboard, CSV, chart point/bar, selected vehicle/date, sticky header and 30-second background-refresh checks passed without mocked API responses or unexpected writes/browser errors. The source SQLite snapshot SHA256 is unchanged. This is self-review plus automated/interactive verification, not an independent reviewer sign-off.

## All 20 closing results (6 December 2026)

Inventory is estimated even where SOC is provider recorded. Factors are vehicle comparisons over 30 November–6 December, rounded to four decimals here; clamps and source limits are explained in the UI. A missing value is not zero.

| Vehicle | OEM | Closing SOC | Group | SOC evidence | Closing inventory kWh | Pace factor |
|---|---|---:|---|---|---:|---:|
| ckiv000000405 | euler | Unavailable | unknown | unavailable | Unavailable | 0.9875 |
| ckiv000000518 | piaggio | 41.58 | medium | estimated | 3.4929877 | 1.8 |
| ckiv000000725 | piaggio | 78.82 | high | estimated | 6.6206104 | 1.202 |
| ckiv000001287 | mahindra | Unavailable | unknown | unavailable | Unavailable | 0.6 |
| ckiv000001346 | piaggio | Unavailable | unknown | unavailable | Unavailable | 1.0372 |
| ckiv000001374 | euler | 100.0 | high | provider recorded | 5.2278594 | 1.0731 |
| ckiv000001432 | bajaj | 65.5 | high | provider recorded | 4.994698 | 0.6776 |
| ckiv000001493 | montra | 100.0 | high | provider recorded | 4.531827 | 1.108 |
| ckiv000001691 | mahindra | 27.0 | medium | provider recorded | 6.7448125 | 0.6 |
| ckiv000001710 | piaggio | 27.0 | medium | estimated | 2.2679071 | 1.8 |
| ckiv000001804 | bajaj | Unavailable | unknown | unavailable | Unavailable | 0.6322 |
| ckiv000001968 | euler | 15.0 | low | provider recorded | 5.5931247 | 1.632 |
| ckiv000002198 | montra | 21.0 | low | provider recorded | 1.5246534 | 1.4784 |
| ckiv000002217 | bajaj | 100.0 | high | provider recorded | 5.6157065 | 0.6 |
| ckiv000002466 | mahindra | 88.0 | high | provider recorded | 3.6397705 | 0.6 |
| ckiv000002742 | bajaj | Unavailable | unknown | unavailable | Unavailable | 0.6 |
| ckiv000003175 | mahindra | 23.0 | low | provider recorded | 4.6277398 | 0.9995 |
| ckiv000003338 | euler | 81.7 | high | provider recorded | 6.4032598 | 1.2761 |
| ckiv000003668 | jsa | 72.0 | high | provider recorded | 1.5283435 | 0.8366 |
| ckiv000003677 | jsa | 81.0 | high | provider recorded | 6.208487 | 0.7468 |
