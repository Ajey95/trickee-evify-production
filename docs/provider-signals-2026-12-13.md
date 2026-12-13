# Provider-backed Data Quality — 13 December 2026

## Follow-up — odometer coverage, 13 December 2026

Added an **Odometer coverage** card, per-vehicle coverage column and expandable counter-source details. The existing source-bound catalogue's `odometer_by_day` supplies counts; no GPS distance, planning kilometres or max-minus-min calculation is substituted for counter evidence. The existing manifest/archive/index revision checks run before exposing these statistics.

The card counts vehicles with source counter values. Date coverage counts selected Asia/Kolkata dates with at least one indexed counter value, divided by selected calendar dates; fleet date coverage uses selected vehicle-days. It is not continuous recording/uptime. Sample coverage uses provided indexed counter slots (`present` / `total`), not the larger raw telemetry count. Stuck/unchanged, reset and other counter checks remain separate from availability. Known zero counters are retained and can be flagged; counter min/max is a range, never travelled distance. Original units/assumptions, source fields/clocks, range, flagged dates and validation messages remain visible in the source panel.

Missing indices, malformed rows/counts and zero sample denominators withhold percentages. Where index counts are invalid, displayed counts are labelled as known subtotals. Counter flags also contribute to the general source-review count. All existing sensor fields, source clocks, account identities and financial calculations remain unchanged.

For **26 Oct–6 Dec 2026**: all **20/20** vehicles have counter readings, with coverage on **95.36%** of selected vehicle-days; **16** vehicles have counter checks to review. Per-vehicle date coverage ranges from **71.43% to 100%**. Montra `ckiv000001493` retains its zero counter range and 42 flagged dates; its GPS-derived distance does not make that counter usable. All 20 count/percentage/flag totals reconcile independently with the source catalogue. The original vehicle/day/financial payload and database checksum remain unchanged.

Validation: **59 affected backend tests**, final provider subset **13**; **89 Fleet frontend tests**, final display regression **1** (counts overlap), TypeScript/lint/optimized build and real read-only-backend desktop/390px checks passed. Actual coverage card, all 20 table percentages/counts, source inspection, zero/stuck handling, keyboard/tap/focus and page fit were exercised. No page/console errors or API writes. Self-review checked denominators, missing vs zero, corrupt indices, source binding, scope isolation, unit uncertainty, and no financial mutation; no unresolved high-severity finding.

Main changes: `provider_signal_quality.py`, its existing reader call, `ProviderDataQuality.tsx`, shared types and regression tests. Results including all 20 vehicles: `docs/qualification/2026-12-13/odometer-coverage.json`. Private QA: `C:/Users/AJEYA/.codex/qa/odometer-coverage-1213`.

No publication, source/DB rewrite, activity reseed/revision, training or notification. Historical/partial records and unit/geographic limitations remain; production rendering/authentication, hosted-load testing and PostgreSQL execution were not run.


Local branch `codex/alerts-evidence-1213`, extending unpublished `5f6a83a`. No deployment, source rewrite, database mutation, reseed, model training, message sending or APK release.

## Cause and change

Data Quality previously inspected the shared planning adapter's daily illustration row: fixed 30°C, 72 V and 95% SOH, calculated current, daily estimated SOC and an 18:00 stamp. The source-quality heading explicitly described seeded inputs. Those figures were assumptions, not provider measurements.

The authenticated shared dataset read now optionally enriches each vehicle with `source_signals` and a shared `signal_quality_summary`. The existing `recorded_stationary` reader validates manifest revision, source SHA/cutoff, archive digest and index binding before calling `provider_signal_quality.py`. No frontend financial calculation or new endpoint is introduced. Six signals (SOC, battery temperature, voltage, current, SOH and speed) preserve individual source fields, clocks, timestamps, raw values, qualifications, unit interpretation and selected-period statistics.

The Data Quality screen reads this source projection directly from the already-loaded Fleet workspace. It no longer requests planning telemetry, illustrated map points or generated weekly summaries to score the source feed. Root and Fleet screens share the implementation; the existing operational screen remains available for fleets without a dataset workspace. Source headings are cleaned up; the shared source explanation retains planning provenance without presenting universal hardware constants as observations. Date-only source boundaries display as dates, without an invented time.

The new table retains all 20 identities, adds actual field clocks, and scrolls vertically/horizontally with fixed column labels. Per-vehicle details show the original cutoff, processing time, raw values, source field/clock, period qualified-value count/range, unit assumptions and immutable source revision. Keyboard opening focuses the details below the fixed navigation header; closing restores the source button. Provider distance/status/checks remain available, with readable labels and contained scrolling. Coverage/operations cards now count qualified provider entries and known source samples, replacing unsupported driver-efficiency and planning-input claims.

## Evidence rules

- The selected inclusive Asia/Kolkata date window selects original source days. Each signal uses the latest source entry in that window. A flagged latest entry is not replaced with an earlier good value.
- Numeric values must be finite; missing/Boolean/invalid numbers remain unknown. SOC/SOH must lie in 0–100; negative voltage is flagged. Recorded zero temperature, SOC, voltage or speed remains zero when qualified.
- Measurement time must be timezone-aware, within the selected IST window and not after the original evidence cutoff. Existing stale/future/conflict/decoding reasons are preserved. The source's packet/ingestion clocks remain separate from observation time.
- A raw value with unresolved units/encoding is shown separately as raw, with its reason; it is not silently labelled as a usable measurement. No 30°C/72 V/95% SOH or zero fallback fills a missing source value.
- Qualified-value counts and ranges come from the source metadata for the selected period. Missing statistics/sample counts stay unknown; known subtotals are labelled where the full sample total cannot be established.
- GPS coverage uses the existing qualified source-position screen. Mahindra `ckiv000001691` remains unlocated. Numeric/time screening does not independently establish GPS accuracy, real places, battery health or current operating condition.
- Provider-recorded values retain the adapter's unit-confidence/basis. They are not relabelled Verified. OEM source clocks can legitimately coincide or differ; no random variation or fresh processing timestamp is introduced.

## 20-vehicle temperature comparison

Selected period: **26 October–6 December 2026**, Asia/Kolkata. Original source revision: `2dfe1441bc765cab1fca0e1911a7c68629a6a734fe25af2db751b7b4e20bf010`. This is a new read-only projection (`provider-signal-quality-v1`), not an activity/financial revision.

The real source projection has **16 qualified temperatures / 20 vehicles**, with **13 distinct values**. The four Piaggio vehicles lack qualified temperature observations in this period. Source summary: 19 qualified positions, 16 qualified SOC entries, 8 vehicles with SOC + voltage entries and 981,954 indexed source samples. Every vehicle needs some source clarification because not all six signals are provided/qualified; this is not a claim that all vehicles have faults. Dates/times below are original source-clock strings.

| Vehicle | OEM | Previous planning input °C | Latest qualified temperature °C | Original observation time |
|---|---|---:|---:|---|
| ckiv000000405 | euler | 30 | 24.8 | 2026-12-06T18:29:37+00:00 |
| ckiv000000518 | piaggio | 30 | Needs verification | 2026-12-06T18:26:47+00:00 |
| ckiv000000725 | piaggio | 30 | Needs verification | 2026-12-06T16:41:11+00:00 |
| ckiv000001287 | mahindra | 30 | 20.5 | 2026-12-03T23:59:21+00:00 |
| ckiv000001346 | piaggio | 30 | Needs verification | 2026-12-06T05:15:14+00:00 |
| ckiv000001374 | euler | 30 | 23 | 2026-12-06T18:19:13+00:00 |
| ckiv000001432 | bajaj | 30 | 25 | 2026-12-06T11:20:54.069000+00:00 |
| ckiv000001493 | montra | 30 | 28 | 2026-12-06T17:33:44+00:00 |
| ckiv000001691 | mahindra | 30 | 24.5 | 2026-12-06T18:29:58+00:00 |
| ckiv000001710 | piaggio | 30 | Needs verification | 2026-12-06T18:27:58+00:00 |
| ckiv000001804 | bajaj | 30 | 25 | 2026-12-06T13:52:16.387000+00:00 |
| ckiv000001968 | euler | 30 | 25 | 2026-12-06T18:09:15+00:00 |
| ckiv000002198 | montra | 30 | 25 | 2026-12-06T18:26:30+00:00 |
| ckiv000002217 | bajaj | 30 | 33 | 2026-12-06T16:20:45.737000+00:00 |
| ckiv000002466 | mahindra | 30 | 20.75 | 2026-12-06T18:29:11+00:00 |
| ckiv000002742 | bajaj | 30 | 26 | 2026-12-05T16:45:03.053000+00:00 |
| ckiv000003175 | mahindra | 30 | 29.5 | 2026-12-06T18:29:35+00:00 |
| ckiv000003338 | euler | 30 | 24.4 | 2026-12-06T18:29:53+00:00 |
| ckiv000003668 | jsa | 30 | 29 | 2026-12-06T12:51:58+00:00 |
| ckiv000003677 | jsa | 30 | 32 | 2026-12-06T14:35:23+00:00 |

## Verification and review

- Independently reconciled all **120** API signal entries (six fields × 20 vehicles) with the immutable source metadata: raw/value, source field, original time, qualification, original SHA and revision. Date selection changes the source readings; all identities remain included.
- Removed only the additive source-signal fields/summary and compared the entire existing dataset response with the pre-change snapshot: original vehicles/days, distances, financial amounts, battery/charging ledgers, energy-planning context and alert data compare equal. Read-only SQLite checksum unchanged.
- Full backend suite: **525 passed / 1 existing PostgreSQL fixture skipped** before the final unit/decoding explanatory-text case. Final affected source-reader/provider subset: **45 passed**. These counts overlap.
- Fleet frontend suite: **87 passed** before final raw-value/date-only refinements. Final affected subset: **4 passed**. TypeScript, targeted ESLint and the final Next 16.3.3 webpack optimized build passed. No dependency changes.
- Actual Next-rendered page with the real read-only backend and no response mocks: all 120 displayed cells match API values/status and IST timestamps; no planning telemetry/map/weekly reads; keyboard source opening/focus return, sticky labels, 390px fit, keyboard horizontal scroll, tap details and real date-window reload passed. No page/console errors or API writes. Desktop/mobile screenshots reviewed. A pre-existing logo aspect-ratio warning remains.
- Defect-focused self-review checked source/tenant binding, latest-vs-earlier readings, clock boundaries, missing vs zero, raw/decoded separation, unit assumptions, partial counts, safe text rendering, no financial changes and responsive/focus behaviour. No unresolved high-severity finding.

Main files: `production/backend/app/services/provider_signal_quality.py`, the existing source reader/dataset/router, `fleet-release/components/fleet/ProviderDataQuality.tsx`, `FleetSourceQuality.tsx`, the shared source explanation and Data Quality pages/types/tests. Project context and implementation logs updated.

Reproduce backend focused checks: `python -m pytest tests/test_provider_signal_quality.py tests/test_activity_metrics.py tests/test_fleet_dataset.py -q` from `production/backend`. Frontend: `npm run test:fleet`, `node node_modules/typescript/bin/tsc --noEmit`, targeted ESLint and `node node_modules/next/dist/bin/next build --webpack` using the existing locked dependency environment.

Machine result: `docs/qualification/2026-12-13/provider-signals.json`. Private QA scripts/screenshots/logs: `C:/Users/AJEYA/.codex/qa/provider-signals-1213`; session/credential files must not be committed.

## Limits and rollout

The provider history remains dated/partial. Some fields, units/decoding and geographic meaning require provider confirmation. The original planning assumptions and financial calculations remain unchanged outside this source-quality screen; this task does not retune prediction models. Source-quality fields are additive to the shared API; backend and website changes should be published together with the matching evidence bundle available. Production authentication/rendering, PostgreSQL execution and hosted-load tests were not run. Publication and message sending remain held.
