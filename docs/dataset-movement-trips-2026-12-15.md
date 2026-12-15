# Dataset-backed Past Trips — 15 December 2026

Local branch: `codex/fleet-hourly-activity-1214`. Review only: no push, deployment, original-file rewrite, financial revision, notifications or model training.

## What changed

Past Trips defaults to source-backed movement groups for the selected vehicle and IST day. A retained switch opens the existing work allocations and original historical reader. The day/selected-trip SOC chart reuses the existing chart with original values and continuous connections. Routes connect this vehicle’s qualified dataset samples in time order, without planning-city coordinates, road snapping, geocoding or public-router transmission of GPS. The trip table scrolls with a sticky header and supports Enter/Space selection. Large map/details and existing financial features remain.

Charging pins use charging activity from the existing evidence timeline (OEM observations or SOC-rise inference) and contemporaneous, geographically clustered source coordinates. Popups and keyboard-accessible detail cards show evidence, time windows and duration. Nearby public catalogue stations use a separate purple symbol, retain source links, and never become assumed visits. No tariff, purchase, connector, payment or recommendation compliance follows from a charging status. No invented location is used for a vehicle with missing GPS.

## Exact derivation and provenance

* Reuse immutable `recorded-distance-v3` journey indexes: adjacent accepted movement intervals; stops over five minutes and unresolved intervals/gaps split journeys. No new paid-trip allocator or financial calculations.
* Read only one source-bound day. Validate deployment/account/archive binding, manifest/index revisions, path shape, checksums and bounded expansion through the shared reader. Trips must have valid increasing aware times, positive qualified distance, complete selected-day windows and be within the original evidence cutoff. Cross-day journeys are not silently allocated to this day.
* Coordinates require valid OEM/index qualification, no invalid flag or rejection reason, finite in-range nonzero pairs, valid packet/location clocks and age -5 to 300 seconds. Future-after-cutoff locations are rejected. Sort by location time, collapse equal duplicates and reject conflicting fixes at one instant. Reject short-gap jumps beyond max(0.3 km, 150 km/h times elapsed), using the retained screening rule.
* Departure/arrival coordinates are the first/last eligible own-vehicle points **inside** the source journey window. No outside-day, peer or arbitrary-city endpoint fills a missing location. Fewer than two points yields a missing route, not a substitute.
* Continuous lines are a display connection between observations. Source details retain gap lengths beyond the OEM continuity threshold and state that the intervening road/activity and complete boundaries are unconfirmed. Geography/masking remains unconfirmed. The default map has concise labels; detailed provenance is expandable.
* SOC uses source values only. Boundary cards take the nearest source sample within that OEM continuity limit, otherwise remain unknown. No SOC is extrapolated at day/trip edges and no energy/payout is manufactured from movement. The line between SOC samples is interpolation, not an extra measurement.
* Charging time is the shared timeline’s exclusive evidence-supported span, not a proved complete physical session. A pin needs source fixes within the charging window and a cluster spread no larger than 200 metres from its median-time anchor. No fix or conflicting/moving location means no charging pin. Nearby station candidates are within 3 km of charging anchors (or first valid day point), capped at 20; geographic eligibility and visits stay unconfirmed.
* Source journey distances remain unchanged. Show their sum separately from the source daily distance and the residual outside mapped trip windows. Never force agreement by altering coordinates or financial rows.

GET `/api/v1/fleet/dataset/trip-replay/{vehicle_id}?report_date=YYYY-MM-DD` is read-only. POST to the same route explicitly saves a projection in `ToolCallLog`, using the existing persistence facility. Scope is the 20 linked accounts with the original fleet/admin authorization. Read-only members cannot ingest. A UUID derived from version, vehicle, day, immutable source, history/application inputs and station catalogue makes ingestion repeatable and revisions immutable. Financial and original activity tables are not updated. No automatic front-end ingestion occurs.

## Local source reconciliation

Reporting day: **6 December 2026 IST**. Original evidence cutoff: **6 December 2026 18:30 UTC** (7 December 00:00 IST). Twenty local projections saved, repeated ingestion created no duplicates. Revision identifiers are in `qualification/2026-12-15/dataset-movement-trips.json`. Before is the loaded legacy allocation array count in this disposable snapshot, not a claim of missing provider movement.

| Vehicle | Before UI allocations | Movement groups | Qualified points | Groups without route | Charging pins | Segment km |
|---|---:|---:|---:|---:|---:|---:|
| ckiv000000405 | 0 | 0 | 642 | 0 | 0 | 0.00 |
| ckiv000000518 | 0 | 9 | 233 | 1 | 0 | 46.40 |
| ckiv000000725 | 0 | 4 | 97 | 0 | 0 | 55.60 |
| ckiv000001287 | 0 | 0 | 0 | 0 | 0 | 0.00 |
| ckiv000001346 | 0 | 0 | 1 | 0 | 0 | 0.00 |
| ckiv000001374 | 0 | 9 | 1157 | 0 | 0 | 33.77 |
| ckiv000001432 | 0 | 23 | 96 | 14 | 0 | 34.00 |
| ckiv000001493 | 0 | 44 | 712 | 0 | 2 | 76.20 |
| ckiv000001691 | 0 | 46 | 0 | 46 | 0 | 74.00 |
| ckiv000001710 | 0 | 6 | 165 | 0 | 0 | 44.40 |
| ckiv000001804 | 0 | 0 | 0 | 0 | 0 | 0.00 |
| ckiv000001968 | 0 | 21 | 1341 | 0 | 0 | 127.40 |
| ckiv000002198 | 0 | 41 | 560 | 0 | 1 | 71.65 |
| ckiv000002217 | 0 | 47 | 258 | 34 | 0 | 56.00 |
| ckiv000002466 | 0 | 8 | 478 | 0 | 9 | 9.00 |
| ckiv000002742 | 0 | 0 | 0 | 0 | 0 | 0.00 |
| ckiv000003175 | 0 | 51 | 962 | 0 | 14 | 117.90 |
| ckiv000003338 | 0 | 11 | 959 | 0 | 0 | 23.00 |
| ckiv000003668 | 0 | 18 | 403 | 0 | 0 | 128.30 |
| ckiv000003677 | 0 | 20 | 513 | 0 | 0 | 124.00 |

Montra ckiv000001493: 44 groups, 76.198894217504 km, 712 coordinates, 2 OEM charging spans totalling 261.083333 minutes. Actual downloaded CSV matches API IDs, coordinates, UTC instants, IST date scope, distance, evidence labels and charging durations. Its daily source distance differs only below printed precision. Other vehicles retain material daily/segment residuals (e.g. ckiv000003175: 154.5 daily vs 117.9 segmented km); these remain visible and do not alter Finance.

## Verification and remaining limits

65 focused backend tests and 118 Fleet frontend tests passed. Final affected chart/UI tests, source TypeScript and targeted ESLint passed. Tests cover own-location endpoints, conflicts/duplicates/staleness/order/cutoff/midnight, retained gaps, missing GPS, charging association, deterministic revisions, repeat ingestion, fleet isolation, read-only permissions, unknown versus zero, stale frontend request retirement and exports. Original disposable source DB checksum and all 22 Finance tables/16,026 rows are unchanged.

Actual signed-in local browser: Montra trips/routes/day and selected-trip SOC, keyboard row selection, zoom/reset, date switch to 5 December, retained work-allocation view, large map, charging popup and detail cards, vehicle switching to no-GPS Mahindra, actual CSV download/parse, desktop 856×732 and mobile 390×844 with no document overflow. Console contained no application errors/warnings. Screenshots retained privately with the QA receipt. Source-bound day reads warmed at roughly 0.1–0.7 seconds in the local audit, cold first read roughly 2.8 seconds; this is not a hosted performance claim.

The masked/shifted status of coordinates is unresolved. A connected line is not a measured road path; station visits, actual customer journeys, fares, energy delivery and payments remain unconfirmed without separate evidence. Source coverage varies; a day with no supported movement does not prove zero work. Original source files and previous revisions remain. Full locked production-build/release qualification remains outstanding; do not deploy this change without the subsequent release instruction.
