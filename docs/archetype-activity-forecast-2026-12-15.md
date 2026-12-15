# Unified archetypes and activity forecast — 15 December 2026

Local review on `codex/fleet-hourly-activity-1214`, starting at `5a897de`. No push, deployment, migration, financial revision, training, notifications or APK release.

## Delivered behaviour

Vehicle Forecasts opens on **Next 24 hours**, rather than making a single journey's descending curve look like an entire day's activity. Journey, SOC history, editing/map/arrival/range controls, model comparison/evaluation, source explanations and exports remain. Each chart uses the same time domain for SOC and the activity strip. Teal = driving/discharging; green = charging; amber = waiting/idle; slate = parking/rest. There are no red bars or decorative random SOC oscillations. Hover retains time and SOC only. Zoom, Brush and weekly session zoom remain. Desktop/mobile real Recharts component rendering was inspected.

The full-day panel includes work-end SOC/range, next planned charge, 24-hour closing SOC, minimum SOC, optional archetype comparisons and a downloadable point/activity CSV. Comparisons load only when opened. Failed comparison reads retain the primary curve and expose a retryable error; late responses cannot replace another account or date range. Date/time labels use Asia/Kolkata. The weekly schedule uses the same activity-aware renderer without modifying its hourly values, cost calculations, save/load features or editable shifts.

## One archetype contract

`vehicle_archetypes.resolve` prefers existing `work_alignment.exposure`, then retained scenario exposure, using the existing unchanged driving score. It aliases source Normal to displayed **Mixed**. When exposure is missing/unscorable it uses the retained, explicitly Estimated 20-vehicle profile; unknown accounts get an Estimated Mixed planning default. It no longer hashes a vehicle into an unrelated style. Vehicle code/identity stays canonical.

Fleet projections/catalogue, overview, scorecards, Assistant, Journey, Next 24 hours, weekly planning/context and export presentation use this contract. Finance style labels use the same presentation alias, preserving raw source enums, numeric scores and premium/EMI calculations. The score CSV retains the raw source style alongside its display label. Financial histories are unchanged.

These are **Estimated vehicle-level planning profiles**, not verified human-driver classifications. All 20 retained exposure profiles independently reproduce the previously agreed **3 Smooth / 16 Mixed / 1 Harsh** list. Previous journey-only qualification in `vehicle-journey-forecast-2026-12-15.md` used an empty profile and hash fallback; its style column is superseded by this source-profile qualification. Those older results were local QA, not a deployed profile migration.

| Vehicle | OEM | Canonical archetype | Input/forecast evidence |
| --- | --- | --- | --- |
| ckiv000000405 | Euler | Mixed | Provider SOC + Estimated future activity |
| ckiv000000518 | Piaggio | Mixed | Estimated opening SOC + future activity |
| ckiv000000725 | Piaggio | Mixed | Estimated opening SOC + future activity |
| ckiv000001287 | Mahindra | Mixed | Provider SOC + Estimated future activity |
| ckiv000001346 | Piaggio | Smooth | Estimated opening SOC + future activity |
| ckiv000001374 | Euler | Mixed | Provider SOC + Estimated future activity |
| ckiv000001432 | Bajaj | Mixed | Provider SOC + Estimated future activity |
| ckiv000001493 | Montra | Mixed | Provider SOC + Estimated future activity |
| ckiv000001691 | Mahindra | Mixed | Provider SOC + Estimated future activity |
| ckiv000001710 | Piaggio | Smooth | Estimated opening SOC + future activity |
| ckiv000001804 | Bajaj | Mixed | Provider SOC + Estimated future activity |
| ckiv000001968 | Euler | Harsh | Provider SOC + Estimated future activity |
| ckiv000002198 | Montra | Smooth | Provider SOC + Estimated future activity |
| ckiv000002217 | Bajaj | Mixed | Provider SOC + Estimated future activity |
| ckiv000002466 | Mahindra | Mixed | Provider SOC + Estimated future activity |
| ckiv000002742 | Bajaj | Mixed | Provider SOC + Estimated future activity |
| ckiv000003175 | Mahindra | Mixed | Provider SOC + Estimated future activity |
| ckiv000003338 | Euler | Mixed | Provider SOC + Estimated future activity |
| ckiv000003668 | Jsa | Mixed | Provider SOC + Estimated future activity |
| ckiv000003677 | Jsa | Mixed | Provider SOC + Estimated future activity |

## Source priority and calculation rules

1. Qualified provider SOC and source-bound distance/pace are preferred. Original dates, evidence cutoff, invalid/missing signal behaviour and history gaps stay intact. Four Piaggio accounts lack usable SOC; their starting inventory remains Estimated. Mahindra ckiv000001691 lacks GPS but has SOC; this work does not invent recorded positions.
2. Missing planning inputs retain deterministic Estimated inventory/capacity/pace/work/profile references through the existing shared services. No new provider, passenger-trip, charging-status or financial records are manufactured. Future activity and charging access remain Estimated even when their starting values are recorded.
3. The unchanged shared activity/energy planner supplies driving, waiting, work stops, checks, breaks and parking. The 24-hour window starts at the issue minute and covers exactly 1,440 minutes across midnight. Known zero-work days receive no forced driving or decorative charging peaks.
4. Existing planned charging policy remains: need-based charging and optional up-to-30-minute meal/up-to-20-minute later work-gap charging toward 80%, conditional on plugging in and available charger access. Power, headroom and taper remain bounded. Net driving energy already includes regen; battery delivery versus wall energy applies charging loss once. No charging cash purchase, payment or recommendation compliance is inferred from this graph.
5. Archetype overrides change net driving consumption by the selected/retained factor, not by multiplying a style-adjusted baseline twice. Factors remain Smooth 1.00, Mixed 1.10, Harsh 1.25. The default retained profile is ratio 1. Existing financial/planning-rate references are preserved.
6. Optional comparisons share the same initial SOC and exact activity windows. Only driving consumption changes. Charging delivery is capped by 95% headroom; wall energy is delivered energy / 0.90. Energy never becomes negative. Unserved demand or a reserve breach is flagged as needing more charging/less work. These are planning scenarios, not 24-hour ML accuracy claims. Qualified trained-model short-prefix use in Journey remains unchanged.
7. Cards, curve, activity table and CSV use backend results. No frontend energy/finance formula was added. Boundary times and energy quantities are exported; INR financial calculations are not touched. Overlapping/unallocated render intervals show Unallocated instead of silently asserting an activity. Colour boundaries and the rail follow the same zoom domain and 50px-left/18px-right chart margins.

## Verification

- Baseline journey/day tests: 23 passed. Full updated backend: **582 passed, 1 existing disposable-PostgreSQL integration skip**. Final new-services focused check: 6 passed. Existing sklearn persisted-scaler version warning and framework/date deprecations remain; no model upgrade or training was attempted.
- New tests cover all 20 profile aliases/fallbacks, exposure priority, immutability, exact 24-hour coverage, activity signs, energy carry, same-clock comparison ordering, zero work, disabled charging, bounds and shortages.
- Full frontend: **110 Fleet + 85 general tests passed**. Additional coverage includes actual Recharts SVG, desktop/390px, unique gradient IDs, all activity colours, no bars, rail/line zoom, hover, midnight/clipping/conflicts, lazy comparison/error recovery and actual Blob/anchor CSV generation followed by parsing against API-shaped fixture values. Existing Journey CSV tests and weekly table/export checks remain.
- Application-source TypeScript and targeted ESLint passed. The default generated-cache type/build path is not claimed as qualified.
- Bound-source qualification covers **20 vehicles / 840 days**, **29,722 retained SOC readings**, **16 SOC-covered vehicles** and 23 charging-rise inferences. Original clocks and recorded/inferred history rules are unchanged. Each vehicle and all 60 comparison scenarios conserve battery stock, remain bounded and preserve the same event clocks. The 20 canonical profiles match retained exposure values.
- Default seven-day planner results exactly equal the original `5923fd1` implementation for all 20 contexts. Financial snapshot SHA256 is unchanged: `fa4cb12e0d5dcdae48d517bf4855730393d2aa6f30b4ef6759290acb24884220`. No Finance ledger/payment/account/receipt data was written. Qualification receipts: `docs/qualification/2026-12-15/archetype-activity.json`.
- Actual updated React/Recharts line + rail SVG/PNG: private local QA `C:/Users/AJEYA/.codex/qa/archetype-activity-1215/implemented-full-day.png`, `implemented-full-day-mobile.png`, `implemented-archetype-comparison.png`. These are component renders using source-qualified inputs, not signed-in browser screenshots and not the earlier illustration references.

## Review limits and operations

At the initial implementation handoff, full signed-in Next browser and locked production-build validation were unqualified. The full-browser preview capture is now completed in the follow-up below; locked production-build validation remains open. Automatic approval review previously rejected the temporary preview-cache cleanup/restart action with reason **“blocked by policy”**; no retry/bypass or authentication workaround was performed. The existing generated QA-route/cache and installed-vs-lock Next version differences remain documented. No production performance or deployment claim is made. This turn uses bounded source qualification and actual React/Recharts rendering plus API/role/isolation regression tests. Dependencies and lockfiles are unchanged.

Forecasts need a current SOC and charger access for useful current-day planning; archived source evidence does not become live BMS. Future routes/work/charge timings are planning assumptions, not confirmed dispatch/charging visits. Real driver attribution and OEM-specific long-horizon model validation remain external requirements.

Key files: `vehicle_archetypes.py`, `forecast_activity.py`, `day_soc_forecast.py`, `journey_forecast.py`, `fleet_dataset.py`, `fleet_week_data.py`, shared `BatteryCurve.tsx`/`battery-activity.ts`, `NextDayForecast.tsx`, weekly schedule, Fleet/Finance presentation adapters and their tests. Review the diff before any later deployment.

## 15 December 2026 — Full-page local forecast preview captured

User explicitly approved restarting the local preview and prohibited deployment. Automatic review rejected the combined cache-archive/restart action; a safer direct start without moving/deleting cache succeeded. Next dev is bound to 127.0.0.1:3000 and the API to 127.0.0.1:18431, using a disposable copy of the existing local QA dataset snapshot. Original snapshot hash is unchanged; no production connection, reseed, financial writes, email or notifications. Normal Google sign-in with the existing approved work account succeeded; no fabricated token/authentication bypass.

Full-browser rendering reproduced a development-only duplicate React failure: junctioned Recharts resolved Next's compiled React on D: while the application used the checkout on C:. A dev-only Webpack symlink-resolution setting keeps runtime resolution inside the checkout; production Webpack configuration remains unchanged. After restart/reload, the actual full Next page and its chart rendered successfully. Full-page JPEG saved at `C:/Users/AJEYA/.codex/qa/full-page-preview-1215/vehicle-forecast-full-page.jpg` (default browser viewport, approximately 848x1842 full document). The page shows the real local selected account, source period, four summary cards, all forecast tabs/controls, aligned chart/rail and preserved disclosures. This is an actual browser screenshot, replacing the earlier component-only evidence. The preview uses the retained local QA snapshot, not a newly refreshed production database. Locked production build/release validation remains open. Google emitted an origin warning in the embedded button, but normal popup sign-in completed successfully. No deployment or push.
