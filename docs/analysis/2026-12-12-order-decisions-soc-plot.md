# Order Decisions predicted SOC plot — 12 December 2026

Order Decisions used the portfolio report's `range_accuracy` series for Prediction Tracking. That series contains no model predictions for this activity dataset, so the panel could not draw the selected vehicle's forecast. The model gateway already has the compatible vehicles' original forecasts; Vehicle Forecasts displays them correctly.

The Decisions panel now reuses that same `SocForecastCard`, reading the selected vehicle through the existing authorized `/soc5/vehicles/{id}?comparison=false` gateway. It plots measured SOC and five-minute model target points at their original timestamps. The selected vehicle code, source status, issue/target dates, source/calculation disclosure, chart zoom and actual forecast CSV remain available. Switching vehicle remounts the reader; account changes remount the chart group. Late old-vehicle responses are discarded. Both Single order and Multiple orders retain the plot without another dropdown. Other charts, order controls, history and the separate trip budget remain. Legacy chart callers retain their original prediction panel.

These are archived five-minute model results, not a whole-delivery or combined-order battery forecast. The trip budget continues to use its separate dated activity inventory; model SOC is not inserted into battery carry or earnings. Unsupported Piaggio accounts show the existing reason instead of fabricated predictions. Mahindra ckiv000001691's supported SOC output is independent of its missing GPS history; no GPS is manufactured. No model training, new inference issue request, backend rollout, database migration, activity revision, payment or raw-telemetry write was performed.

## Changes

- `production/trickee-frontend/fleet-release/app/(dashboard)/decisions/page.tsx`: selected-vehicle model panel with account/vehicle scope and a clear distinction from order battery budgeting.
- `production/trickee-frontend/fleet-release/components/intelligence/PitchTelemetryCharts.tsx`: optional prediction-panel content; existing callers and other charts preserved.
- `production/trickee-frontend/tests/fleet-release.test.mjs`: chart input/timestamp/known-zero checks, both order modes, late-vehicle rejection and unsupported-model behavior.

Application commit `dfd85f77f910ce076b452322fa08897706fe1e6c`, [PR40](https://github.com/Ajey95/trickee-evify-production/pull/40), merge `8cf56d7aaf579d9d71b8cca9ef49a36b6496f55c`. The isolated QA copy and separate Git index preserved unrelated local edits.

## Verification

46 Fleet frontend checks passed, including two new regression cases. TypeScript and targeted ESLint passed. Full [Pilot CI146](https://github.com/Ajey95/trickee-evify-production/actions/runs/48959227819) passed, including production frontend lint/build and backend regression checks. Unit tests use scoped fixture responses. Rendered checks below do not mock network responses.

Actual local Next.js against the hosted API passed all 20 selector options, real plotted model points, selection changes, chart zoom, both order modes and 390px layout. The existing approved Fleet QA actor was used without a fresh Google sign-in. No uncaught browser errors or unexpected API writes occurred. Screenshots were visually reviewed.

| Selected vehicle | Model result | Original target (UTC) | Exported plot rows |
| --- | --- | --- | --- |
| ckiv000000405 | 61.63% · archived | 2026-11-29T05:05:13.604778+00:00 | 11 |
| ckiv000002217 | 78.58% · archived | 2026-11-29T01:05:46.874887+00:00 | 49 |
| ckiv000001691 | 82.00% · archived | 2026-11-29T09:45:00.548834+00:00 | 13 |
| ckiv000000518 | No compatible model; reason retained | No model target | No model CSV claimed |

Downloaded and parsed the three actual model CSVs linked below. Forecast identity, raw prediction, issue time and target time match the selected account's API. Every exported prediction row also matches the API forecast rows. Known zero is separately covered by the automated plot test. The chart does not connect sparse observations into a measured trajectory.

## Publication

**The new plot is not published to the production website yet.** The application branch and merged-main production builds were rejected by Vercel's daily build limit. Both Git status checks link to the build-rate-limit gate. No production deployment was created for this source. Current production remains deployment `dpl_Dy8TFDeZ6DPKDFXe2QRtaeGHnGuq`, source `e1eab738e2f7803069096e7e2a969767e26e0775`. Retry latest main in the existing production environment after the quota resets or the account owner resolves the limit, then repeat the hosted Decisions checks. No different project, preview environment, billing, domain or authentication settings were substituted.

Backend remains aiselector1212a and activity revision remains `2bc9c7a7-0c44-53b8-a9b4-58847d754439`. Original evidence clocks and limitations are unchanged. Email sending, hosted-load testing, training and APK releases remain paused. [Qualification receipt](../qualification/2026-12-12/order-decisions-soc-plot.json).

![Selected vehicle SOC plot on desktop](../qualification/2026-12-12/decisions-soc-desktop.png)

![Selected vehicle SOC plot at 390px](../qualification/2026-12-12/decisions-soc-mobile.png)

[Actual forecast CSV: decisions-soc-ckiv000000405.csv](../qualification/2026-12-12/decisions-soc-ckiv000000405.csv)

[Actual forecast CSV: decisions-soc-ckiv000002217.csv](../qualification/2026-12-12/decisions-soc-ckiv000002217.csv)

[Actual forecast CSV: decisions-soc-ckiv000001691.csv](../qualification/2026-12-12/decisions-soc-ckiv000001691.csv)
