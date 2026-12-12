# Fleet hourly battery view — 12 December 2026

The Fleet Vehicle Forecasts screen replaces its once-per-day closing-inventory chart with a selected-day hourly battery view. The existing five-minute ML outlook, route/trip budget, source coverage, navigation and vehicle selection remain.

## What the graph means

- The horizontal axis is time in IST for the selected day, 00:00–24:00. The left axis is battery percentage; the right axis is hourly change in percentage points. The line is estimated inventory, bars show gains/drops, and provider dots retain their original observation times.
- Hourly energy is allocated uniformly over each existing trip or charging interval. Trip energy is the difference between that trip's starting and ending battery inventory. Charging uses battery-delivered energy, rather than wall energy. Regen and charging losses are therefore included once. There is no new daily reset and no new activity added in gaps.
- This is a view of the same immutable daily ledger, not newly observed hourly telemetry. Provider points come from the existing screened, reduced OEM trace. The points are not connected or filled across gaps; the trace does not contain every original raw reading. Conflicting sample instants are excluded and known SOC zero remains zero.
- Known zero-work days remain flat. Missing inventory, bad intervals or non-reconciling daily balances suppress the estimated curve and expose a verification issue instead of forcing agreement. Recorded dots may still be shown if available.
- The existing activity-date control changes both the graph and its source evidence. Zoom buttons, a range control and an expandable 25-row table provide hourly SOC, change, net energy used, battery energy added and retained provider sample counts.

## Verification

All 840 days in the 26 October–6 December selected window reconcile across all20 vehicles. The final candidate checked one selected day per vehicle; every projected closing inventory matched the existing daily ledger and all Fleet financial totals remained unchanged.

| Vehicle | Checked day | Retained provider SOC samples | Closing difference (kWh) |
| --- | --- | ---: | ---: |
| ckiv000000405 | 2026-11-28 | 9 | 0.0 |
| ckiv000000518 | 2026-12-06 | 0 | 0.0 |
| ckiv000000725 | 2026-12-06 | 0 | 0.0 |
| ckiv000001287 | 2026-12-06 | 0 | 0.0 |
| ckiv000001346 | 2026-12-06 | 0 | 0.0 |
| ckiv000001374 | 2026-12-06 | 12 | 0.0 |
| ckiv000001432 | 2026-12-06 | 12 | 0.0 |
| ckiv000001493 | 2026-12-06 | 12 | 0.0 |
| ckiv000001691 | 2026-12-02 | 12 | 0.0 |
| ckiv000001710 | 2026-12-06 | 0 | 0.0 |
| ckiv000001804 | 2026-12-06 | 4 | 0.0 |
| ckiv000001968 | 2026-12-06 | 12 | 0.0 |
| ckiv000002198 | 2026-12-06 | 10 | 0.0 |
| ckiv000002217 | 2026-12-06 | 13 | 0.0 |
| ckiv000002466 | 2026-12-06 | 10 | 0.0 |
| ckiv000002742 | 2026-12-06 | 0 | 0.0 |
| ckiv000003175 | 2026-12-06 | 12 | 0.0 |
| ckiv000003338 | 2026-12-06 | 14 | 0.0 |
| ckiv000003668 | 2026-12-06 | 12 | 0.0 |
| ckiv000003677 | 2026-12-06 | 12 | 0.0 |

41 focused backend tests and 22 frontend regressions passed, with the two hourly-chart tests repeated after the visual correction. TypeScript passed; targeted lint has zero errors and one pre-existing hook warning. Full [Pilot CI120](https://github.com/Ajey95/trickee-evify-production/actions/runs/48946801193) passed on the main implementation. The frontend-only follow-up has the identical backend tree and full [Pilot CI122](https://github.com/Ajey95/trickee-evify-production/actions/runs/48947513260) also passed, along with targeted regressions.

Actual www.trickee.co.in browser checks used real responses and the existing approved Fleet actor. They checked the original inventory heading is absent, actual SVG line/bars/provider dots render, all25 hourly table rows exist, date and vehicle changes select the matching response, zero-work days remain flat, Piaggio retains an estimated curve without invented provider dots, and zoom works. The visual follow-up corrected Scatter overriding hour ticks and bar-cell colours using full-day indices during zoom; the final browser check verifies hourly tick labels and the gain/drop colours against the visible server rows. Recorded-sample timestamps are formatted as time, not as battery percentages.

The chart was checked in dark and light themes and at390px mobile portrait width. No uncaught page errors, mocked responses or unexpected API writes occurred. Screenshots and private QA receipts remain under `C:/Users/AJEYA/.codex/qa/activity-revision-1211/`.

## Loading and release

Detailed day reads previously loaded full traces for all earlier planning days. They now use the existing compact/hash-bound reads for earlier-day planning totals and load full traces only inside the requested day. Selected-day evidence and prior history remain intact. All20 sample counts and closing balances matched before/after this read change. A dense-history request decreased from about42.2 seconds to4.4 seconds in bounded checks; most final checks were about2–3 seconds. These are functional timings, not a hosted-load or percentile claim.

Implementation [PR29](https://github.com/Ajey95/trickee-evify-production/pull/29) merged as `9272db2357c426de7e9bc003f56ae2bdf73786f2`; visual [PR30](https://github.com/Ajey95/trickee-evify-production/pull/30) merged as `58fcb2e364fb6c21471261e9f9c49221c4c94ba4`. Backend `trickee-backend-hourly1212b` serves100% traffic. Final production frontend: `dpl_9vJPmvZLW2pWdKKR3vHnmRgeMqei`.

Runtime resources, secrets, service identity, mounts, timeout and concurrency are unchanged. No database/schema, activity/payment revision, identity, model weight or financial-term change occurred. Dataset revision remains `2bc9c7a7-0c44-53b8-a9b4-58847d754439`; reporting remains11December18:00IST. Provider evidence remains dated through at most6December, varying by vehicle. Existing archived ML results keep their own original times and are not relabelled as hourly observations.

Email, held hosted-load tests, model training and APK releases remain paused. Fresh Google OAuth and physical vehicle/BMS testing were not performed. Machine-readable evidence: [fleet-hourly-battery.json](../qualification/2026-12-12/fleet-hourly-battery.json).
