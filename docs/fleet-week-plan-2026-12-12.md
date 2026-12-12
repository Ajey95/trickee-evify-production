# Seven-day Fleet planning correction — 12–13 December 2026

Scope: replace the repeated route-score template on `/schedule` with a bounded shared-service planning projection. Preserve navigation, all other Fleet features, source telemetry, immutable Finance receipts, payment histories, EMI assumptions and insurance calculations. No migration or dataset activation is required.

## Implementation

- One vehicle selector: retained Finance model reference and canonical vehicle number. Model references retain their Assumed status and original source/check date.
- A small catalog loads all 20 linked vehicles; only the selected vehicle loads daily source summaries. It omits trip/GPS arrays at the database boundary and keeps the existing scoped Fleet adapter for the shared assistant.
- Seven full IST calendar days with editable shifts, work/rest flags and distance overrides. Weekday medians include known zero days; fewer than three same-weekday samples use the vehicle’s pooled daily median. A vehicle/date hash applies a documented 92–108% demand variation. Sunday is a default editable rest day.
- Driving blocks, 15-minute inspection, estimated 7-minute work turnarounds, a 45-minute powered-off rest break, assumed charging and parked/unallocated periods cover 00:00–24:00 without gaps or overlaps. Blocks are bounded to 48 driving allocations per day; they do not establish passenger trips or orders.
- The shared energy planner supplies capacity, retained net consumption, one 15% energy margin and 90% charging efficiency. Closing battery quantity carries to the next day; net consumption already includes regen. No additional regen deduction, daily reset or financial-ledger write occurs. Assumed endpoint location also carries between days.
- Charging targets at most 95% capacity, respects available time and selected power, and budgets driving/turnaround energy above the selected reserve. An infeasible work leg, short shift or disabled/unavailable charging leaves explicit unallocated work and review reasons. “Within planning budget” grants no dispatch authority.
- Charging budget uses the effective cash/wall-kWh rate from the same Finance history, or an explicit user rate. It remains a planning assumption without confirmed charger access, geographic tariff eligibility, purchase or payment evidence.
- Geography remains unconfirmed. The default energy budget uses own-history distance. Coordinate-distance mode requires explicit acceptance and uses straight-line distance × 1.30, capped at a 250 km leg. Manual leg distance takes precedence. Map circles and a dashed connector show selected endpoints, not a road route or historical trace.
- Results precede map/editing controls; responsive cards use three/two/one columns. Selected day, vehicle, inputs and battery-chart zoom survive a source refresh. Rebuild is explicit, cancellable and protected against late cross-vehicle results.
- CSV serializes the returned daily/hourly/activity rows without recalculating finance in the browser. Saved plans use immutable existing ToolCallLog snapshots, deterministic IDs and fresh user/fleet/vehicle authorization. Identical source/inputs do not duplicate snapshots. View-only users may preview/export, but cannot save.

## Source and revision boundaries

Published activity remains `dataset-activity-v2`, revision `2bc9c7a7-0c44-53b8-a9b4-58847d754439`. Provider evidence cutoff remains 6 December 2026; the existing financial reporting date remains 11 December 2026. Planning starts on an explicit selected IST date (server-supplied today by default). Calculation time is processing time, not fresh vehicle evidence. The new calculation version is `fleet-week-plan-v1`; its plan hash includes inputs and the source digest. No new telemetry/activity revision is seeded or activated.

Future work, waiting, charging, SOC curves, locations and costs are Estimated or User-entered. Source coordinates retain their recorded/estimated labels and original dates. The Mahindra vehicle without GPS has only estimated planning locations. Dated inventory is not a current SOC reading; activity between the evidence cutoff and planning start remains unknown.

## All-vehicle mapping

All canonical identities and existing account bindings are retained. Before: seven repetitions of a route template without battery carry. After: own-history full-day engineering projection using the same retained battery ledger. The following qualification used an isolated copy of published v2 history, not the unrelated unpublished v3 worktree.

| Vehicle | Retained model reference | Qualified source workdays | Full days / hourly values | Future evidence |
|---|---|---:|---:|---|
| ckiv000000405 | Euler HiLoad DV | 42 | 7 / 175 | Estimated |
| ckiv000000518 | Piaggio Ape E-Xtra FX Max | 42 | 7 / 175 | Estimated |
| ckiv000000725 | Piaggio Ape E-Xtra FX Max | 42 | 7 / 175 | Estimated |
| ckiv000001287 | Mahindra Zor Grand | 42 | 7 / 175 | Estimated |
| ckiv000001346 | Piaggio Ape E-Xtra FX Max | 42 | 7 / 175 | Estimated |
| ckiv000001374 | Euler HiLoad DV | 42 | 7 / 175 | Estimated |
| ckiv000001432 | Bajaj Maxima XL Cargo E-TEC 12.0 | 42 | 7 / 175 | Estimated |
| ckiv000001493 | Montra Super Auto | 42 | 7 / 175 | Estimated |
| ckiv000001691 | Mahindra Zor Grand | 42 | 7 / 175 | Estimated |
| ckiv000001710 | Piaggio Ape E-City FX NE Max | 42 | 7 / 175 | Estimated |
| ckiv000001804 | Bajaj Maxima XL Cargo E-TEC 12.0 | 42 | 7 / 175 | Estimated |
| ckiv000001968 | Euler NEO HiCity | 42 | 7 / 175 | Estimated |
| ckiv000002198 | Montra Super Auto | 42 | 7 / 175 | Estimated |
| ckiv000002217 | Bajaj GoGo P7012 | 42 | 7 / 175 | Estimated |
| ckiv000002466 | Mahindra Treo Plus | 42 | 7 / 175 | Estimated |
| ckiv000002742 | Bajaj Maxima XL Cargo E-TEC 12.0 | 42 | 7 / 175 | Estimated |
| ckiv000003175 | Mahindra Treo Plus | 42 | 7 / 175 | Estimated |
| ckiv000003338 | Euler HiLoad DV | 42 | 7 / 175 | Estimated |
| ckiv000003668 | JSA NV Passenger Electric | 42 | 7 / 175 | Estimated |
| ckiv000003677 | JSA NV Passenger Electric | 42 | 7 / 175 | Estimated |

## Verification checkpoint

- Pure/scoped tests cover time coverage, distance/energy/cash reconciliation, midnight IST boundaries, zero versus unknown, missing GPS, cancellations, repeatability, inactive/deleted bindings, saved-plan ownership and the narrow view-only preview exception.
- All 20 vehicles reconcile across 140 daily plans and 3,500 hourly values in the isolated database. No Finance or raw-source writes occur.
- Browser checks cover 1440/1280/1024/390 widths, a non-IST browser timezone, map SVG paths, single day/vehicle selection, compact source choices, refresh preservation, zero-work overrides, short-shift deficits, snapshot saving and actual downloaded CSV parsing.
- Initial local browser CSV: seven daily rows, 175 hourly rows and 236 activity rows match API values. No page errors or unexpected writes. The final hosted pass is recorded below when available.
- All 71 general and 56 Fleet frontend checks pass (127 total). Focused backend qualification passes 44 checks. TypeScript, targeted ESLint and the final production build pass. Existing dependency warnings about legacy UTC defaults/scikit-learn remain; no model is trained or changed.

## Limitations

This is an engineering projection, not a newly trained seven-day ML model. It does not establish live SOC, future demand, paid customer trips, accessible chargers or geographic validity. Shift windows currently stay within one calendar day; overnight work must be split across adjacent days. Powered-off parking depletion is not modelled. Held hosted-load testing, email/notification sending and mobile releases remain paused.

## Release checkpoint

Hosted candidate `trickee-backend-weekplan1212` passes all 20 vehicles / 140 days / 3,500 hourly values against PostgreSQL. Its Finance portfolio and complete Fleet dataset JSON equal the current production responses. All 181 existing API paths/methods remain; five additional planning paths bring the count to 186. Environment, secrets, resources, service account, concurrency, timeout and volumes are unchanged. Image: `sha256:ac3afa754b887808bdf892ca37aef1305f2ba65e319ee8051e6b50c9c6135961`.

The catalog response is 54,311 decoded bytes instead of loading the 19,147,722-byte complete Fleet dataset on this page. Twenty sequential single-user preview checks took 0.843–1.453 seconds; this is not a load-test claim. Candidate-backed rendered checks pass at all four widths, including the IST date in a Los Angeles browser, one selected day, map SVG plotting, preserved selection/rotation/day on refresh, zero-work and short-shift cases, and GPS-less estimated locations. Its actual CSV has seven daily rows, 175 hourly rows and 242 activity rows matching the API. No page errors or unexpected writes occurred.

Release is prepared for production. Live rollout verification follows below; candidate checks alone do not establish production deployment.

## Defect-focused self-review

Reviewed date/Decimal boundaries, tenant ownership, deleted/inactive bindings, immutable saved-plan IDs and duplicate-save recovery, view-only enforcement, stale async responses, partial/unknown input behavior, map evidence, conservation and distance allocation, report serialization and compatibility. No unresolved critical/high finding remains in this scope. The documented engineering/geography/overnight limitations remain. The isolated QA database alone excluded unpublished v3 heads to match the published v2 baseline; original files, previous revisions and production history were preserved.

## Production release — 13 December 2026 (IST)

- Application commit: `b9f2d857aee77d385a219708a242f8e6a911e230`, branch `codex/fleet-week-plan-1212` (pushed; main and the original dirty worktree were preserved).
- Vercel production deployment `dpl_B9eaaCQXYVFpHhMR9Np1EWEK3A97` is READY and serves both `www.trickee.co.in` and `trickee.co.in` from that exact commit.
- Cloud Run `trickee-backend-weekplan1212` receives 100% traffic, using the qualified immutable image above. Four live API spot checks cover Euler, Piaggio, Montra and GPS-less Mahindra; catalog includes all 20 vehicles. Server-supplied planning date is 13 December in Asia/Kolkata. Provider cutoff and financial reporting dates remain unchanged.
- Actual live browser checks pass at 1440, 1280, 1024 and 390 px with no page overflow, three plotted map paths (two endpoints and a clearly labelled connector), one selected day, one model/number vehicle selector, preserved vehicle/rotation/day on refresh, known-zero work and short-shift deficits, and estimated-only locations for `ckiv000001691`. No page exceptions or unexpected application writes occurred.
- Actual live CSV download and parsing reconcile all seven daily rows, 175 hourly values and 242 activity rows to the API. Source identity, dates and evidence status are retained.
- First visit in a fresh authenticated browser took 9.66 seconds, including application/authentication/data loading. Catalog transfer was 6,239 encoded / 54,311 decoded bytes in 989 ms; selected context 961 ms and initial preview 1,330 ms. The complete 19 MB history was not downloaded. These are bounded single-user observations, not a load or no-lag guarantee for all pages.
- No production seeding, migration, original-file mutation, historical payment change, message/notification sending, hosted load test or APK release was performed.

Rollback: promote the previous Vercel production deployment `dpl_8w2hDa1TEWLZ77vm92pgw2S8PWjR` first, then return Cloud Run traffic to `trickee-backend-emiinfo1212b`. Previous revisions and immutable data remain available; no schema rollback is needed.

Commands run: `python -m pytest tests/test_fleet_week_plan.py tests/test_fleet_dataset.py tests/test_activity_projections.py tests/test_soc_energy_planning.py tests/test_finance_emi_explanation.py -q`; frontend `npm test`, `npm run test:fleet`, `tsc --noEmit`, targeted `eslint`, and `next build --webpack` under Node 24. Live API, rendered browser and CSV checks used the existing authorized Fleet actor; no users or roles were created in production.

Live navigation qualification also passes: keyboard Space selects only one day; battery zoom survives source refresh; Fleet Overview and Route Intel render (three plotted Route Intel map paths); returning to Schedule preserves vehicle/day and takes 2.98 seconds in the observed journey; Finance renders its priority-account region. Browser page exceptions, console errors and failed API responses: zero. Owned local QA servers were stopped.
