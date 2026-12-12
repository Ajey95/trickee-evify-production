# Fleet Vehicle Forecasts — 12 December 2026

The Fleet sidebar's Vehicle Forecasts screen now changes vehicle correctly and shows the canonical account's existing five-minute SOC model results. The dated trip-energy budget remains visible separately. The fix is live on www.trickee.co.in.

## Root causes and implementation

1. The vehicle dropdown changed local state, but its value was always taken from `/vehicle/{id}`. The URL therefore forced the old vehicle back into the control. Selection now navigates to the selected, in-scope vehicle with scroll retained. The entered trip distance remains in the same planner component. Other Fleet route comparisons continue to select locally.
2. The prior Fleet screen only displayed estimated battery inventory and a calculated trip budget. Its dataset adapter also intercepted operational API reads. The existing SOC service was enabled, and its Finance account forecasts were available, but Fleet did not display those results. Model reads now reach the real authorized gateway. The gateway resolves the linked canonical Finance account instead of looking for a model under the dataset vehicle shell identity.

The existing Finance SOC chart, source disclosure, model checksum, issue/target times and CSV presentation are reused. Existing Finance comparison permissions are preserved; the Fleet screen does not expose an unauthorized comparator. Deleted, cross-fleet, inactive-company and ambiguous account mappings are denied before model reads. Real operational vehicles without a dataset link retain their original fleet model identity.

The model results are **archived five-minute forecasts**, not fresh live telemetry or a learned full-trip range prediction. The trip budget is still calculated from the dated activity ledger because its battery state differs from the historical model input. No old model SOC is substituted into current inventory, earnings or battery carry. Neither result authorizes driving or charging. Piaggio remains unsupported because it has no compatible SOC model; an estimated trip budget is retained and never presented as model success.

## All 20 vehicle mappings

The candidate gateway returned successful archived model results for 16 vehicles and explicit unsupported responses for the four Piaggio vehicles. Fleet totals remained identical. Existing Finance model results for the Euler, Bajaj and Piaggio examples matched exactly after routing through Fleet.

| Vehicle | OEM | Fleet model output after fix | Original model target (UTC) |
| --- | --- | --- | --- |
| ckiv000000405 | euler | Archived model · 61.63% | 2026-11-29T05:05:13.604778+00:00 |
| ckiv000000518 | piaggio | Unsupported · trip budget retained | No model target |
| ckiv000000725 | piaggio | Unsupported · trip budget retained | No model target |
| ckiv000001287 | mahindra | Archived model · 99.0% | 2026-11-29T01:11:03.102702+00:00 |
| ckiv000001346 | piaggio | Unsupported · trip budget retained | No model target |
| ckiv000001374 | euler | Archived model · 99.45% | 2026-11-29T01:05:13.048132+00:00 |
| ckiv000001432 | bajaj | Archived model · 47.75% | 2026-11-30T15:46:47.705541+00:00 |
| ckiv000001493 | montra | Archived model · 96.96% | 2026-11-29T08:32:16.002950+00:00 |
| ckiv000001691 | mahindra | Archived model · 82.0% | 2026-11-29T09:45:00.548834+00:00 |
| ckiv000001710 | piaggio | Unsupported · trip budget retained | No model target |
| ckiv000001804 | bajaj | Archived model · 38.16% | 2026-12-02T13:47:50.173151+00:00 |
| ckiv000001968 | euler | Archived model · 100.0% | 2026-11-29T03:00:07.225721+00:00 |
| ckiv000002198 | montra | Archived model · 99.42% | 2026-11-29T04:45:16.191543+00:00 |
| ckiv000002217 | bajaj | Archived model · 78.58% | 2026-11-29T01:05:46.874887+00:00 |
| ckiv000002466 | mahindra | Archived model · 97.75% | 2026-11-29T04:41:14.267157+00:00 |
| ckiv000002742 | bajaj | Archived model · 87.48% | 2026-11-29T03:50:47.119016+00:00 |
| ckiv000003175 | mahindra | Archived model · 57.85% | 2026-11-29T01:06:15.859116+00:00 |
| ckiv000003338 | euler | Archived model · 93.55% | 2026-11-29T06:35:09.401134+00:00 |
| ckiv000003668 | jsa | Archived model · 55.07% | 2026-11-29T05:50:36.087189+00:00 |
| ckiv000003677 | jsa | Archived model · 92.77% | 2026-11-29T04:50:36.015393+00:00 |

Before this change every row on this Fleet screen showed only the dated battery/trip calculation; the model predictions were already available in the existing Finance forecast service. This change exposes that evidence and preserves its clock rather than generating new predictions or fresh evidence.

## Verification and release

- Reproduced the selection failure and model-identity failure before implementation. 28 focused backend tests and 30 frontend regression tests passed. TypeScript passed. Targeted lint had zero errors and one unused test-import warning. Full [Pilot CI113](https://github.com/Ajey95/trickee-evify-production/actions/runs/48944311654) passed on source head `51a6c238b5707b7bd684a6c4e0e58553256c7baa`.
- All 20 model mappings, all 180 API paths, unchanged Fleet totals, anonymous rejection, foreign-vehicle rejection and comparator-role denial passed against the production candidate.
- The actual www.trickee.co.in screen was checked without mocked responses: all 20 dropdown options, Euler 61.63% and Bajaj 78.58% model results, URL/vehicle changes with 25 km retained, Piaggio's unsupported-model explanation, and the actual Fleet sidebar link. Original archive wording remained visible. No uncaught page errors or unexpected writes occurred.
- Downloaded and parsed the actual model CSV. Its raw prediction and issue/target dates matched the API exactly. Screenshots and the downloaded CSV are saved in `C:/Users/AJEYA/.codex/qa/activity-revision-1211/`.
- Source [PR27](https://github.com/Ajey95/trickee-evify-production/pull/27) merged as `59e41b8256ef9c64b0d02e5353514227f841dfec`. Backend revision `trickee-backend-forecast1212a` serves 100% traffic. Its image overlays only `app/routers/soc5.py` on the verified speed1212c image. Production frontend deployment `dpl_GhSiyFs9D3KyfNRoYYQLdxrJAMjj` is READY.
- Existing resources, secrets, service identity, mounts, timeout and concurrency are unchanged. No schema migration, activity/payment revision, account assignment or model release occurred. Dataset reporting remains 11 December at 18:00 IST; provider evidence is still dated through at most 6 December, varying by vehicle. The 29 November model targets are shown with their original dates.

No training, email, held hosted-load suite or APK release was run. Fresh Google sign-in was not repeated; rendered verification used the existing approved Fleet actor in an isolated browser. Model accuracy and live-vehicle qualification limitations are unchanged. Detailed evidence is in [fleet-vehicle-forecast.json](../qualification/2026-12-12/fleet-vehicle-forecast.json).
