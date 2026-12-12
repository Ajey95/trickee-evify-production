# Activity and Decision History — evidence audit and correction

Prepared 12 December 2026 for review. **Not deployed, pushed or submitted to a remote PR.** Isolated branch `codex/decision-history-review-1212` extends the reviewed Charging Activity commit `204e3e2`; its immutable grouping catalogue is reused unchanged. Existing unrelated main and Finance worktree edits were preserved.

## Deployed implementation inspected before editing

Read-only Vercel alias and deployment metadata confirm `www.trickee.co.in` still serves deployment `dpl_Dy8TFDeZ6DPKDFXe2QRtaeGHnGuq`, source `e1eab738e2f7803069096e7e2a969767e26e0775`. The exact published Decisions component and workspace adapter were inspected at that commit. Read-only Cloud Run metadata confirms `trickee-backend-waitingtime1212b` still serves 100% traffic. No publication was attempted. The existing approved hosted Fleet QA token expired and returned 401 for `/auth/me`; a fresh authenticated production-page walkthrough was therefore not repeated. This audit does not present local rendering as a hosted release.

The published “Nudge and Outcome History” calls four `api.intelligence` history functions with limit 20. In a dataset workspace, `fleet-workspace.ts` intercepts those requests and returns generated arrays; it does not call the similarly named database history endpoints. Each column then renders only 5 rows, choosing a generic field/outcome/“record” and a timestamp. The arrays were reversed rather than sorted globally by actual timestamp. The selected driver/vehicle did not filter the history. Graphs used their own default 7-day fleet window, while the workspace's dates could cover 42 days.

| Table | Actual deployed dataset source | Problem |
|---|---|---|
| Waits | `history.waits`, one assumed allowance per estimated trip; `between_trips`, default 3 min if absent | Presented as wait history without observational support or gap evidence |
| Orders | `history.orders`, generated from estimated ledger trips, decision `seeded`, assigned identifier copied from the dataset shell | No actual customer-order/dispatch record |
| Charging | `history.charging`, estimated battery/work-ledger charges | No OEM-status grouping; the rendered key `chosen_option` is absent on these rows |
| Nudges | One generated example per vehicle from inventory/source flags; `alert_type`, `acknowledged=false` | UI reads `nudge_type`, so it falls through to “record”; no delivery/acknowledgement proof |

Separately inspected application sources: `WaitEvent`, `OrderAssignmentDecision`, `ChargingDecisionRecord`, `NudgeEvent`, their serializers and persistence writers, the FCM send-result writer, and the mobile-alert acknowledgement writer. There is no confirmed dispatch/acceptance/delivery domain record in these tables. `outcome=pending` is not a measured outcome. FCM send counts are not device-delivery receipts.

## New source flow and evidence separation

Decisions now renders **Activity and Decision History**. The new read-only `/fleet/dataset/decision-history?start=&end=&vehicle_id=&fleet_id=` endpoint first uses `fleet_dataset.dataset_view` for fresh authorization, active account bindings and latest immutable receipt revisions. Shared `decision_history.py` then returns separately labelled groups, newest first by aware timestamp plus stable row identity. Each group pages independently (`group`, `offset`, `limit`; default 10, maximum 50). Every row includes canonical vehicle/OEM, evidence type, source field, original/estimated time, method/limitations and references. There is no recorded-to-example fallback branch. Read errors show an error, not manufactured history.

| Table | New groups and evidence | Checked fleet-wide count, 30 Nov–6 Dec |
|---|---|---:|
| Waits | Stationary activity — **Inferred**, from qualified immutable activity-state intervals | 4,566 |
| Waits | Estimated turnaround — **Estimated**, existing per-trip allowance, including known zero | 2,032 |
| Waits | Recording gaps — **Unknown**, never assigned a physical activity | 1,739 |
| Waits | Saved stationary-classifier records — **Inferred**, exact historical coverage/reason unconfirmed | 0 |
| Orders | Estimated work allocation — **Estimated**, not a dispatch/customer/payout record | 2,032 |
| Orders | Application assignment evaluations — **Application action**, a saved calculation only | 0 |
| Charging | OEM-observed charging periods — **Provider recorded** | 259 overlapping periods;256 starts |
| Charging | Estimated charging sessions — **Estimated**, unchanged ledger entries | 116 |
| Charging | Application charging evaluations — **Application action**, not charging compliance | 0 |
| Nudges | Example recommendation — **Estimated**, from dated planning inventory/source flags | 20 |
| Nudges | Application message events — **Application action** when supported by stored events | 0 |

These zeros describe the selected canonical dataset accounts and dates in the review snapshot. They do not establish that messages were ignored or that physical outcomes never occurred. Other companies' records are not included or modified.

## Wait and order rules

The immutable activity pipeline already qualifies timestamps, duplicate/conflicting signals, speed/odometer and ignition before inference. This change reuses those retained states; it does not reclassify raw telemetry or train a model. Qualified speed below 3 km/h or unchanged odometer supports stationary inference. Ignition on/off/unknown distinguishes the existing waiting/parked/stationary states. Observation gaps over 600 seconds remain unobserved under that existing pipeline. No traffic, restaurant, charging or customer-wait reason is asserted. Exact physical boundaries remain unconfirmed; original start/end and state values remain inspectable. Day-split intervals remain separate rather than being joined through midnight or recording gaps.

History reads request all state boundaries through a compact `_history_intervals` projection. They do not use the map's first 24 stop samples, and do not transfer full GPS arrays on PostgreSQL. A dedicated `-history-v1` receipt-cache variant prevents an older compact projection from hiding intervals. Normal Finance/Fleet reads retain their existing variants and calculations. Original receipt JSON remains immutable. Missing interval arrays are unavailable; they are never replaced with trip turnaround assumptions.

Estimated turnaround uses the existing trip allowance. Missing duration stays unknown; a known zeroremains0. Its timestamp is the associated planned trip time, not a confirmed stop boundary. Work allocations retain ledger distance and estimated payout, clearly labelled as assumptions. GPS movement does not prove customer orders, acceptance, deliveries or paid revenue.

Saved assignment evaluations require both the scoped fleet and an explicit canonical historical vehicle in the saved result/request driver mapping. A current driver assignment is not substituted for missing historical attribution. Unattributed events are withheld. Even a saved evaluation is not a confirmed dispatch record.

## Charging rules reused without financial changes

History imports the same `charging_projection` used by Charging Activity, backed by immutable `charging-status-periods-v1`. Montra `vehicle_status`, Mahindra `state` and Piaggio boolean `battery_charging` use the already validated mapping and source clocks. JSA/Euler undocumented codes remain unavailable; Bajaj overcharge remains unsupported as ordinary charging evidence. All-false Piaggio records mean no charging observed in available records.

Per-vehicle maximum gap remains 3× median source cadence, rounded up and bounded 60–600 seconds. Duplicates collapse, conflicts/unknown clocks/statuses break continuity, excessive gaps split periods, and exact physical session boundaries remain unconfirmed. Charging Activity counts starts once on their first Asia/Kolkata observation date. History also shows periods starting earlier that overlap the selected range. Therefore 259 history records reconcile to256 starts plus 3 carry-ins; these are not competing totals. Tooltips/history reuse the same evidence-facts renderer and period IDs.

Estimated charging sessions read only the existing work/battery ledger. Recorded statuses do not create kWh, tariff eligibility, charging cash purchases, costs, payments, AC/DC types or followed recommendations. Application charging evaluations are another separate group. All financial/day/battery/charging rows and account/portfolio totals match the deployed baseline exactly; no EMI, insurance, payment history or financial assumption was rewritten.

## Nudge field mapping and lifecycle evidence

The legacy workspace adapter now supplies canonical `nudge_type` alongside its retained `alert_type`, plus explicit estimated/example provenance. Its legacy `acknowledged=false` field is retained only for compatibility and is never consumed as response evidence by the new history. New example rows expose no lifecycle proof: every state is unknown. Their 18:00 IST marker is explicitly an assumed workday time, not a generation/send timestamp. Example source flags have readable wording; original messages on actual application records are displayed unchanged.

Each actual message event displays its message, vehicle, source trigger, UTC-backed event timestamp rendered in IST, channel/source reference and supported lifecycle events:

- **Generated** requires a saved `status=created` event.
- **Sent** requires the persisted FCM send-result record with `status=sent`, `channel=fcm` and positive `payload.sent`; this is not device delivery.
- **Acknowledged** requires a stored `acknowledged_at`. An acknowledgement within the selected period remains visible even when the original message was created earlier.
- **Delivered / Acted on** remain unknown: these writers do not persist corresponding device receipts or action events. A raw status/outcome word alone is not promoted to verified evidence.
- Explicitly scenario-tagged message payloads remain Estimated and do not acquire real lifecycle states. Hardcoded booleans never establish ignoring or acknowledgement.

Lifecycle events are individually date-filtered in Asia/Kolkata. Application event columns use their established naive-UTC convention; provider charging clocks remain strict aware timestamps. No message, notification, acknowledgement or action is sent/created by this read-only task.

## Filters, ordering and UI verification

The page's chosen vehicle and existing Fleet date window now scope every history group, SOC/operating summaries, inferred waiting chart and Charging Activity. The charging graph uses the page selection instead of an independent competing dropdown. Charts do not make an unfiltered request before a vehicle is selected. The selected model card filters original forecast targets/issuance/measurement timestamps to the same dates; it never fills an empty period with a fallback prediction. This optional period prop does not change Finance users' existing default model views or any financial calculation.

Background refresh retains vehicle/date controls. Late responses from retired vehicle/account contexts are discarded. The history's readable row badges, source disclosures, bounded scroll areas and per-group paging work on desktop and 390 px mobile. Actual recorded source facts remain available without hover. Known zero, unavailable mapping, absent source rows and request failure have distinct presentations.

Validation performed:

- Full backend suite: **416 passed, 1 skipped**. The skipped case requires the pre-existing disposable PostgreSQL URL; none was available. New PostgreSQL projection SQL was compiled and cache separation tested, but no PostgreSQL test execution or production candidate was created.
- Focused final backend checks cover source separation, known zero, unchanged financial rows, lifecycle evidence/scenario flags, acknowledgements across date windows, fleet/vehicle isolation, missing historical attribution, paging/order, cache variants and identical charging period IDs/counts.
- Fleet frontend suite: **57 passed**, including history evidence/mapping, error-without-fallback, late-response/session retirement, selected-vehicle summaries, known zeroand model-date filtering. TypeScript and targeted ESLint passed.
- Independent original SQLite receipt JSON audit, separate from the history service, reconciled states/gaps, turnarounds, work allocations and charges for **all 20 vehicles**. Every selected-vehicle history read matched graph charging counts and preserved scope; the fleet aggregate equals the sum of all 20 vehicle aggregates. All financial/day/battery rows equal the deployed baseline.
- Actual local Next.js + actual FastAPI, **no response mocks**: Montra 1493 details, Mahindra 1691 without GPS, Piaggio 518 recorded zero, JSA 3668 unavailable mapping, seven-day/one-day scopes, matching graph/history counts, per-group paging, real background refresh and 390 px viewport. No uncaught page errors or unexpected API writes. An existing local QA admin session was used against the original QA snapshot opened with SQLite `mode=ro`; fresh Google sign-in was not repeated. The local SOC service was disabled, so model range behavior was exercised with deterministic component fixtures rather than a new inference or training run.

## All 20 vehicle reconciliation, 30 Nov–6 Dec

Charging records include overlapping carry-ins; starts are reconciled separately in the qualification JSON. Each vehicle has one explicitly Estimated example recommendation and no attributable application events in this snapshot/window.

| Vehicle | Inferred stationary intervals | Recording gaps | Estimated allocations / turnarounds | Observed charging records | Estimated charging sessions |
|---|---:|---:|---:|---:|---:|
| ckiv000000405 | 160 | 47 | 87 | Unavailable | 5 |
| ckiv000000518 | 87 | 35 | 59 | 0 | 4 |
| ckiv000000725 | 106 | 50 | 141 | 0 | 7 |
| ckiv000001287 | 146 | 49 | 41 | 77 | 3 |
| ckiv000001346 | 66 | 35 | 71 | 0 | 6 |
| ckiv000001374 | 187 | 45 | 96 | Unavailable | 6 |
| ckiv000001432 | 106 | 61 | 45 | Unavailable | 2 |
| ckiv000001493 | 296 | 26 | 91 | 8 | 5 |
| ckiv000001691 | 391 | 183 | 55 | 17 | 4 |
| ckiv000001710 | 186 | 30 | 104 | 0 | 5 |
| ckiv000001804 | 11 | 16 | 6 | Unavailable | 0 |
| ckiv000001968 | 256 | 14 | 134 | Unavailable | 8 |
| ckiv000002198 | 196 | 53 | 44 | 2 | 2 |
| ckiv000002217 | 524 | 326 | 182 | Unavailable | 11 |
| ckiv000002466 | 587 | 201 | 115 | 52 | 6 |
| ckiv000002742 | 243 | 206 | 98 | Unavailable | 6 |
| ckiv000003175 | 369 | 214 | 206 | 103 | 13 |
| ckiv000003338 | 188 | 87 | 51 | Unavailable | 3 |
| ckiv000003668 | 234 | 32 | 192 | Unavailable | 9 |
| ckiv000003677 | 227 | 29 | 214 | Unavailable | 11 |

## Review and remaining limits

Source evidence cutoff remains `2026-12-06T18:30:00+00:00`; the existing financial reporting time remains `2026-12-11T18:00:00+05:30`. Preparation on 12 December is not fresh vehicle evidence. No new activity revision, DB migration/reseed, source-file edit, production write, model training, email, hosted-load test, APK release, push or deployment occurred.

Observed charging periods are not complete physical sessions. Stationary states are inferred, not established stop reasons. Real dispatch/customer acceptance, device delivery and acted-on evidence remain unavailable. Unattributed events are intentionally excluded instead of borrowing today's driver/vehicle assignment. Missing OEM charging dictionaries and the expired production QA session remain external evidence limits. Original datasets and existing operational/financial history are preserved.

Changed implementation: `decision_history.py` plus read-only Fleet endpoint, optional history interval projection/cache and Fleet view; Decisions history component and page; shared API/workspace chart filters; Charging Activity facts/control reuse; optional waiting scope label and SOC forecast period filter; regression tests. Context, implementation and daily logs are updated. The earlier Charging Activity review remains a separate parent commit.

During local verification the C drive filled. Only generated cache files and the disposable duplicate QA DB copy were handled; that copy was archived with full SHA-256 round-trip verification at `E:/vab-downloads/trickeeomen/.codex-qa/decision-history-1212/charging-review.sqlite.gz`. The original QA snapshot used for verification remained read-only and unchanged. No production/raw dataset cleanup was performed.

[Qualification receipt](../qualification/2026-12-12/decision-history.json)

![Actual local history with separate evidence groups](../qualification/2026-12-12/decision-history-desktop.png)

![Actual 390 px mobile nudge evidence](../qualification/2026-12-12/decision-history-mobile.png)
