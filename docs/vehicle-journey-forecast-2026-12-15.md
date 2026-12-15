# Vehicle forecasts: arrival charge and range — 15 December 2026

Status: local implementation on `codex/fleet-hourly-activity-1214`, following 9619322. Not pushed or deployed. No financial, telemetry, account, membership or active dataset revision was changed. The new read-only projection version is `journey-forecast-v1`; it does not append operational or financial seed rows.

## User flow

Vehicle Forecasts now opens **Journey forecast**. One selector shows model/reference and vehicle code. The main answers are expected arrival SOC, range above reserve, journey distance/travel time and charging kWh/minutes. Start/destination remain editable on the shared map, by saved planning location or coordinates. Road alternatives remain selectable. Desktop places the journey curve and map alongside each other; narrower screens stack them. One calculation feeds the cards, line, calculation table and downloadable CSV.

Separate keyboard-accessible tabs retain **Next 24 hours** and **SOC history**. Previously visited tabs remain mounted to retain chart/selection state. Starting SOC and the selected style are shared across the journey and 24-hour views; changing a draft SOC hides stale results until recalculated. Charger/reserve inputs are not reset by a shared-SOC edit. Five-minute model predictions, administrator comparison/evaluation, model CSV, history/activity CSV, inventory calculation and supervision remain available. The original distance-only range/charging-cost calculator and published tariff references remain in an on-demand History disclosure, with their separate dated starting condition explicit. The repetitive activity evidence cards moved into an expandable history section. Model tools/history fetch only after opened; no extra vehicle dropdown was added. Authentication/navigation and non-dataset pages remain unchanged.

## Dataset values first, estimated gaps second

- Qualified provider SOC is preferred, retaining its original date and clock checks. Known zero is retained. Otherwise use the existing dated battery inventory. If neither exists, use a repeatable vehicle-code-based 55–75% planning seed, without inventing an observation timestamp.
- Use the existing shared consumption/capacity references. Missing capacity/consumption fall back to retained profile references, then explicitly estimated 8.4 kWh / 45 Wh/km benchmarks. Existing references remain assumptions unless independently evidenced.
- Use source-bound movement pace when present, otherwise the own-work profile or retained 22 km/h reference; planning pace is bounded to 8–45 km/h. Partial source coverage remains partial.
- Use retained assumed braking/acceleration style where present; otherwise a stable vehicle-specific Smooth/Mixed/Harsh planning profile. This is an **Estimated vehicle behaviour profile**, not proof of a human driver's habits or assignment. Historical net consumption already contains its retained style: a user override adjusts by selected factor / retained factor, rather than multiplying the same style twice. Factors are 1 / 1.1 / 1.25. Regen is already present in net consumption.
- Preserve known zero-work history. Only completely missing usable work history gets a versioned, labelled short planning history, with 25–55 km/day selected deterministically by vehicle. No historical work or provider record is written.
- Provider coordinates may be masked or shifted. Default endpoints therefore remain explicit estimated planning points, not claimed live GPS. Users can change them. The approved OSRM-compatible provider supplies road geometry, distance and estimated duration when available. On provider/configuration **503 only**, the journey tool returns a clearly labelled distance estimate (selected-point great-circle × 1.30) and own pace, with **no fabricated road geometry**. Invalid/unroutable selections (422) remain validation errors. Route Intel's existing strict road-provider behavior is unchanged.
- Every forecast output is labelled Estimated. Its expandable inputs keep Provider recorded / Calculated / Estimated / User-entered evidence, original dates and assumptions. Access errors and malformed inputs never cause seeded account or application records to appear.

## Shared arithmetic and model boundary

New GET endpoints: `/fleet/planning/journey/context` and `/fleet/planning/journey/preview`. Existing Fleet/admin and canonical account scope are reused before provider/model calls. They remain available to view-only users without granting writes. Responses are no-store; preview is rate-limited to 60/user/hour. Query models reject unknown, nonfinite, out-of-range and inconsistent inputs. FastAPI 0.116.1 was checked against its [query-model documentation](https://fastapi.tiangolo.com/tutorial/query-param-models/); no dependency changed.

The unchanged `soc_energy_planning.calculate_plan` remains the range/arrival/reserve engine. The journey graph uses its exact rounded-distance/consumption arithmetic before display rounding, with an exact-quantity field for export reconciliation. This avoids a rounded-kWh graph disagreeing with arrival SOC. Required charging reuses the engine's upward-rounded target SOC, rather than its display-rounded kWh; the latter could leave a tiny second top-up. Shared charging steps limit power to 0.5C and taper above 80%, with 90% efficiency once. Optional charging occurs before driving; both departure/arrival include that delay once. A route beyond the charging/reserve budget is labelled as needing intermediate charging, not approved to proceed. No bill, tariff eligibility, payment or charging visit is inferred.

The journey reads the **existing trained-model service**, using the existing canonical account/tenant mapping, with a bounded 3-second model timeout (the original model endpoints keep their default 25 seconds). Only a successful, versioned/checksummed, verified-live five-minute output with matching recent starting SOC and departure can contribute. It replaces consumption only for the unexpired part of that short horizon. Remaining route consumption uses the vehicle-history budget; style is not applied a second time to the model prefix. Future-dated, stale, mismatched, malformed, fallback or driving-incompatible rising-SOC model responses use the Estimated history budget. Archived model results remain reference evidence in details and never become a fresh future SOC. The 24-hour view remains a conditional activity/energy forecast, not a validated day-long ML result. No recursive day-long extrapolation or training was added.

## Validation and preserved data

- Baseline routing/model/energy checks: 35 passed before edits.
- Full backend suite: **576 passed, one existing integration fixture skipped**. Additional focused malformed-model checks passed after boundary hardening. Existing dependency-version/deprecation warnings were not hidden or changed.
- Fleet frontend suite: **106 checks** cover the new journey, three-view flow, actual CSV blob download/save/parse, source/amount/date/scope reconciliation, known zero, editable endpoints, stale-response cancellation, authorization withdrawal, retained comparison/export features, keyboard focus/arrow/Home interaction, actual Recharts hover/zoom, map geometry and 390px chart behavior. Application-source TypeScript and targeted ESLint passed; no dependency/lockfile changes.
- Read-only source/snapshot qualification: all **20 vehicles / 840 source vehicle-days**, **29,722 retained eligible SOC readings**, four Piaggio vehicles without usable provider SOC. Every journey has numeric cards, bounded SOC and a curve ending at its exact displayed arrival SOC. Piaggio planning SOC uses the estimated inventory; Mahindra ckiv000001691 retains its provider SOC but gains no invented observed GPS. All default seven-day outputs still match source 5923fd1 for identical contexts.
- Financial snapshot SHA-256 remains `fa4cb12e0d5dcdae48d517bf4855730393d2aa6f30b4ef6759290acb24884220`. SQL fixture checks prove no new/dirty financial/tool rows and denial before foreign-fleet provider/model reads. This is local source/snapshot qualification, not a new live production database/CSV reconciliation.
- Actual chart SVG/PNG exports at 1100px and 390px, mouse hover and zoom checks are saved in private QA `C:/Users/AJEYA/.codex/qa/journey-forecast-1215/`. The sample issue is 15 December 2026, 07:30 IST; source dates are preserved. These are actual React component renders, not signed-in browser/deployed screenshots.

The full signed-in Next page/release-build check remains outstanding: earlier automatic approval review rejected temporary preview-cache cleanup/restart with only `blocked by policy`. That operation was not retried or bypassed. The source typecheck excludes stale generated references to the removed QA route, as previously documented. The cached Next package differs from the lockfile; no locked production build claim is made. Live road-provider/model release validation remains a deployment gate. No production publication was requested in this turn.

## Twenty-vehicle review example

All figures below are conditional **Estimated journey outputs**, using the same reproducible issue and explicit estimated planning endpoints. Starting SOC's evidence is separately identified. Consumption/capacity and style remain planning assumptions. No live model was applied to these historical-source examples. This table is not a list of actual trips or driver outcomes.

| Vehicle | Starting SOC | Input evidence | Estimated arrival SOC | Estimated range above reserve | Estimated style |
| --- | ---: | --- | ---: | ---: | --- |
| ckiv000000405 | 100.00% | Provider recorded | 95.35% | 119.65 km | Smooth |
| ckiv000000518 | 74.92% | Estimated | 69.69% | 76.26 km | Harsh |
| ckiv000000725 | 26.62% | Estimated | 22.68% | 15.54 km | Mixed |
| ckiv000001287 | 99.00% | Provider recorded | 95.06% | 112.12 km | Mixed |
| ckiv000001346 | 77.36% | Estimated | 71.59% | 88.74 km | Smooth |
| ckiv000001374 | 100.00% | Provider recorded | 95.73% | 110.81 km | Mixed |
| ckiv000001432 | 65.50% | Provider recorded | 59.22% | 65.96 km | Smooth |
| ckiv000001493 | 100.00% | Provider recorded | 95.08% | 115.03 km | Harsh |
| ckiv000001691 | 27.00% | Provider recorded | 21.69% | 15.05 km | Harsh |
| ckiv000001710 | 53.87% | Estimated | 48.84% | 51.58 km | Harsh |
| ckiv000001804 | 87.00% | Provider recorded | 82.74% | 94.06 km | Mixed |
| ckiv000001968 | 15.00% | Provider recorded | 10.43% | 0.00 km | Mixed |
| ckiv000002198 | 21.00% | Provider recorded | 16.62% | 7.62 km | Mixed |
| ckiv000002217 | 100.00% | Provider recorded | 94.89% | 109.05 km | Smooth |
| ckiv000002466 | 88.00% | Provider recorded | 82.98% | 95.30 km | Smooth |
| ckiv000002742 | 88.50% | Provider recorded | 82.35% | 98.04 km | Smooth |
| ckiv000003175 | 23.00% | Provider recorded | 20.70% | 10.08 km | Harsh |
| ckiv000003338 | 81.70% | Provider recorded | 79.41% | 84.43 km | Harsh |
| ckiv000003668 | 72.00% | Provider recorded | 67.11% | 77.57 km | Harsh |
| ckiv000003677 | 81.00% | Provider recorded | 76.29% | 91.80 km | Smooth |

External limitations: fresh BMS input and charger access are needed for a current physical journey; verified driver attribution/energy calibration is not established by the supplied telemetry. Seeded profile values do not become measured signals or proof of model accuracy. Existing historical/replayed model limitations remain. Original source files, existing financial scenarios/manual evidence, previous revisions, other fleets and held email/load/training/APK workflows are preserved.
