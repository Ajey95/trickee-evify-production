# Trickee finance partner workspace — proposed design

Date: 2026-11-26. Status: proposed for review; product implementation has not started.

Follow-on design: [Trip completion to finance earnings](2026-11-26-trip-earnings-pipeline.md). It adds a durable completion event, bill collection worker, source/submission handling and `finance_earnings_outbox` as the eleventh finance table. Its event and earnings evidence rules apply alongside the monthly earnings section below.

## Intent and agreed scope

Add finance/EMI partner access to the existing Trickee website. New incoming data is explicitly tagged `finance`. Finance users see only their assigned finance data, with approximately 15–20 metrics per asset, driver archetypes, trends, and evidence supporting recommendations to an insurer. The insurer decides actual policy changes. The voice notes additionally request raw OEM/API consumption and an initial demonstration on approximately 5–20 assets; they do not define insurance pricing rules.

User requirement: “label it with finance tag and only show those data records to those roles”. This design interprets that in both directions: finance users cannot see existing operational data, and ordinary fleet/driver users cannot see finance records. Proposed administration exception: Trickee administrators can manage partner access and inspect finance data through an explicit partner context, with an audit event. This is a proposed operational choice, not an additional user-approved role.

## Current source findings

- `production/trickee-frontend/types/index.ts` and `lib/roles.ts` define only `trickee_admin`, `fleet_operator`, and `driver`.
- Backend `app/services/access.py` grants vehicle/driver access by role and fleet; it has no finance partner boundary.
- `app/services/evify_adapter.py` normalizes rich CAN data, supplies defaults for several missing values, and does not retain raw payloads or map odometer. `Telemetry` requires current, voltage, temperature, SOH, and speed, among other fields. It is unsuitable for an unchanged sparse location/odometer/SOC feed.
- `app/services/live_driver_profile.py` and `driver_behavior.py` query full driver histories. The former exposes archetype reasons, confidence, source, GPS coverage, battery risk, current, regeneration, temperatures, low SOC, and inferred charging. The latter persists shared driver averages/snapshots. Those query and persistence functions must not be called directly for finance assessments.
- Archetypes can use seeded baselines. Finance results must exclude seeds and unrelated historical rows.
- `trip_inference.py` derives trips using ignition, speed, GPS, and SOC. Sparse feeds do not automatically support these trip counts.
- `0011_telemetry_ingest_scale_guards.py` enforces one operational telemetry row per vehicle/timestamp. Importing a second source directly into that store risks collisions.
- Live points, Redis state, reports, and notifications have their own access paths. A frontend tag filter would not protect these paths.
- Supabase RLS migrations exist, but the API must enforce its own scope; privileged backend connections are not protected simply by enabling RLS.
- Existing unrelated working changes are present, including mobile/voice work. Implementation should start in an isolated worktree based on the verified intended branch.

## Approaches considered

| Approach | Benefit | Cost / risk |
|---|---|---|
| Add scope columns throughout existing telemetry and every downstream table | One unified event model | Every existing query, unique key, profile mutation, cache, and broadcast needs auditing; sparse feeds also require changing canonical assumptions |
| Dedicated finance storage and APIs in the same application, shared pure calculators | Explicit finance boundary, sparse/raw data support, existing UI/auth infrastructure | Additional finance tables and a small calculation adapter |
| Separate finance application and database | Strong infrastructure separation | Duplicated auth, deployment, UI, and operations for this pilot |

Recommended: dedicated finance storage and APIs inside the current application. This is a recommendation for this plan, not a recorded user selection. Reuse calculation functions after separating them from global database reads and side effects. Do not duplicate the existing classifier's thresholds or silently substitute a new insurance score.

## Access model

One new business role: `finance_partner`. Multiple staff users may belong to a finance company; a user may have several explicitly granted partner memberships. One active partner is selected in the UI; backend membership is checked on every request. Keep finance users' `fleet_id` and `driver_id` empty to avoid accidentally matching old policies. No insurer login is assumed in this first scope; insurers receive reviewed recommendation reports through the partner's existing workflow.

All finance data responses must satisfy:

`active user AND finance role AND active partner AND active membership in requested partner AND record.data_tag == "finance" AND record.partner_id == requested partner`.

For asset details, require the asset and all child rows to belong to the same partner. Use 404 for another partner's asset; use 403 for an authenticated role without workspace access. A valid company membership permits its company's portfolio; a future per-staff portfolio restriction would require another explicit assignment layer.

| Actor | Finance records | Existing fleet records | Import / access management |
|---|---|---|---|
| Finance partner user | Own active partner membership only | Denied | Read and export own permitted data; cannot import, retag, change memberships, or set actual insurer decisions |
| Existing fleet operator or driver | Denied | Existing permissions | Existing permissions |
| Trickee admin | Explicit selected partner, audited | Existing permissions | Create partner, invite/approve membership, import data, record documented insurer decisions |
| Anonymous / inactive / revoked user | Denied | Existing rules | Denied |

`finance` is a required classification, not proof of ownership. Never accept an uploaded `partner_id`, tag, external asset identifier, or token claim as authorization. Validate active membership and active partner from server-owned records. Apply the same policy to totals, charts, metadata, exports, and any future live delivery. Return `Cache-Control: no-store` for finance responses in the pilot; client data must clear on logout, role change, partner switch, and membership revocation response.

Database boundary: all eleven new tables are API-only in the pilot. Enable RLS and revoke direct table/sequence privileges from `anon` and `authenticated`; do not add browser-readable finance policies or expose views/RPCs. The backend performs authorized reads/writes and cannot rely on RLS to constrain its privileged connection. Test direct Data API/SQL access with authenticated finance A/B, standard and anonymous credentials: all finance-table access is denied. Only the scoped backend API returns permitted finance fields. Any later direct client access requires a separate policy/grant change and partner isolation tests.

Raw OEM JSON and import files are admin-only through an audited partner context. Finance users receive an allowlist of normalized metric, evidence and policy fields; never serialize arbitrary raw keys into detail responses, explanations or exports.

## Storage and ingestion

Proposed separate finance tables, implemented in `app/models/finance.py` and exported through the existing model package:

1. `finance_partners`: id, name, timezone (default `Asia/Kolkata`), active flag, timestamps.
2. `finance_partner_memberships`: partner_id, user_id, active flag, grant/revoke audit fields; unique partner/user.
3. `finance_assets`: partner_id, source, external_asset_id, display label, optional verified operational vehicle link, driver attribution status and reference. Unique `(partner_id, source, external_asset_id)`. A vehicle profile is not automatically a verified human driver.
4. `finance_ingest_batches`: partner_id, source, filename/reference, payload hash, mapping version, importer, received_at, counts and status.
5. `finance_telemetry_events`: id, immutable `data_tag='finance'`, partner_id, asset_id, batch_id, source event key, raw JSON, payload hash, event_at UTC, received_at UTC, nullable normalized location, odometer_km, SOC, speed, ignition, current, voltage, SOH, temperature, regen and charge flags; field presence, original units, and validation issues. Composite foreign keys keep partner/asset/batch consistent.
6. `finance_daily_metrics`: partner/asset/local date, metric payload, supporting input range and hash, calculator version, source and availability per metric, computed_at. Unique partner/asset/date/version; recomputation replaces the current version atomically.
7. `finance_assessments`: immutable partner/asset/window snapshot, archetype and confidence/source, observed metrics and evidence references, attribution status, recommendation state, explanation, rule version, computed_at and input hash.
8. `finance_insurance_plans`: partner/asset, policy reference, insurer, imported fixed loan installment, current insurer premium, billing frequency, currency, effective dates, source reference and entry audit. Financial fields are nullable; zero means an actual zero, never “unknown”.
9. `finance_insurance_decisions`: immutable partner/asset/assessment/policy references, insurer response, approved premium if supplied, currency/frequency, effective date, evidence reference, recorded_by and recorded_at. An admin records an insurer decision; a finance viewer cannot manufacture approval.

Finance child tables carry `data_tag` with a CHECK restricting it to `finance`; partner and membership management tables are protected by membership/admin policy. Index events on `(partner_id, asset_id, event_at)` and batches on partner/received time; index assessment and decision histories similarly. Idempotency uses `(partner, source, asset, source_event_id, payload_hash)` where the source ID is trustworthy, otherwise `(partner, source, asset, event_at, payload_hash)`. Identical retries are duplicates; changed payloads retain revisions. Assign a monotonic per-logical-event `revision_number` under a database lock/unique constraint. Latest accepted revision wins deterministically; conflicting revisions are flagged. If a source event ID has a corrected event timestamp, invalidate both the old and new affected days. Never overwrite an event's partner/tag after import.

Admin import flow: select partner and source → preview raw sample and detected fields → confirm mapping → validate → commit batch → compute finance-only metrics → show accepted/quarantined/duplicate counts. No finance records enter the existing `telemetry`, trips, shared driver snapshots, alert notifications, or live-map stream. A future automated source will use separately provisioned partner-bound ingestion credentials; that credential lifecycle is deferred until a feed requires it. For the pilot, admin API/JSON upload is sufficient; CSV may use the same pipeline once its schema is supplied.

Minimum calculations require asset identity, parseable timestamp and at least one usable observation. Preserve partial records but mark affected metrics unavailable. Reject/quarantine invalid identity/time and out-of-range fields, keeping raw evidence. Missing times must not become “now”. Store UTC; bucket by the partner timezone. Configure the new feed's odometer units and coordinate mapping explicitly. Detect odometer resets, negative deltas, impossible jumps, duplicate timestamps, out-of-order rows and long gaps. Never label a tag supplied inside the raw payload as a trusted classification.

On new data arrival, inspect a representative sample first. Confirm fields, units, cadence, source identity, coverage, timezone and driver mapping; publish a capability summary before enabling metrics. A corrected source or mapping version triggers affected-day recomputation and marks superseded assessments; it does not silently rewrite past insurer decisions.

## Twenty metric slots per asset

All metrics use only the selected partner's accepted finance observations in the requested window. Each value includes unit, window, observed/derived source, computation version, availability and missing-data reason. Freshness, valid sample count, GPS coverage, available fields, last reading time, raw source and driver verification status accompany the cards as quality context; they are not counted as extra performance metrics.

| # | Metric | Definition and prerequisite |
|---|---|---|
| 1 | Daily kilometres | Sum valid odometer deltas in the local day; GPS distance is an explicitly estimated fallback; never sum both |
| 2 | Last 7 days' kilometres | Sum metric 1 for the rolling seven local calendar days; expose partial coverage |
| 3 | Month-to-date kilometres | Sum metric 1 from local month start; expose partial coverage |
| 4 | Latest odometer | Last valid measured odometer, normalized to km |
| 5 | Active days | Days with valid positive observed distance in selected period; missing days remain unknown |
| 6 | Inferred trip count | Finance-only trip inference when speed, ignition and GPS coverage support it; label inferred |
| 7 | Observed moving minutes | Integrate intervals with measured speed above existing movement threshold; exclude unsupported gaps |
| 8 | Stop/wait sample share | Existing speed/charge-based stopped-row share; label sample share, not exact duration |
| 9 | Average observed speed | Mean valid measured speed; GPS-derived speed, if enabled later, gets a separate estimated source |
| 10 | Last reported location | Last valid location plus event time; historical location must not appear live |
| 11 | Latest SOC | Last valid measured SOC, 0–100% |
| 12 | Low SOC sample share | Existing profile low-SOC threshold, valid samples denominator; no missing SOC imputation |
| 13 | Inferred charging count | Existing SOC-rise detector with its gap/vehicle checks; charging indication, not verified sessions |
| 14 | Average pack current | Existing average over observed current; unavailable without pack-current data |
| 15 | Regeneration sample share | Existing regen-flag logic; unavailable without explicit regen observations |
| 16 | Average pack temperature | Existing mean over observed temperatures |
| 17 | Maximum pack temperature | Maximum observed temperature in selected window |
| 18 | Battery operating risk score | Existing live-profile formula, gated on its required observed inputs; keep its battery meaning |
| 19 | Driver/asset archetype | Existing `classify_driver_archetype`; no baseline seeds; show asset archetype unless human attribution is verified |
| 20 | Archetype confidence | Existing heuristic confidence plus source and input coverage; not a calibrated accident probability |

Distance handling proposal: validate intervals per asset/source; split accepted odometer deltas across midnight in proportion to elapsed time, label that boundary allocation estimated, and exclude intervals spanning more than the configured feed gap. GPS fallback excludes impossible hops and gaps and does not overlap odometer-covered intervals. The importer sets a feed's `max_gap_seconds` and physically plausible speed bound from its actual cadence/vehicle class; require those settings in the mapping rather than invent universal values. Test with explicit configured values. Pilot freshness default is 15 minutes, displayed as a configurable product threshold.

Reuse one chosen formula consistently: finance metric 18 follows `live_driver_profile.py`, rather than mixing it with the different short-window formula in `driver_behavior.py`. Extract that formula without changing thresholds. Pure functions take only supplied finance observations; they may not fetch global driver averages, baselines, external context, or shared snapshots. Optional fields gate each calculation independently. The current classifier requires rich inputs for its decision branches; if those inputs are missing, output `data_poor` with low/insufficient confidence, not an apparently observed “moderate” classification.

With only location, odometer and SOC, distance/location/SOC and some charging insights can work. Rich behaviour cards depend on what the new feed actually includes. The UI offers twenty defined slots; delivery does not promise twenty valid values from three inputs.

## Monthly ride earnings — added requirement

Finance partners also need to see earnings across a driver's completed rides: daily earnings, month-to-date actual earnings, completed monthly totals and a clearly labeled month-end projection. Show daily earnings bars, cumulative monthly actual earnings with a distinct projected segment, and monthly comparisons. These are additional finance analytics, not replacements for the twenty telemetry/behaviour slots.

Telemetry and kilometres do not establish earnings. Import ride fares or settlement/payout records from the ride platform or another documented source. Add `finance_ride_earnings` as a tenth API-only finance table: immutable `data_tag='finance'`, partner_id, source, external_ride_id, revision/hash, asset_id when known, verified driver reference/attribution status, ride completion time, ride status, currency, gross fare, explicitly supplied driver fees/commission, refunds/adjustments, driver payout when supplied, source reference, batch_id and receive time. Apply the same partner foreign keys, revision/idempotency handling, admin-only raw access, RLS and direct browser privilege restrictions as finance telemetry. Multiple payout settlements must reconcile to a ride rather than count as extra rides.

Sum completed eligible ride amounts in the partner's local calendar month, deduplicated by partner/source/ride identity and accepted revision. Canceled rides contribute only an explicitly documented payment or cancellation adjustment. Report gross ride earnings and recorded payout/net-after-platform-fees separately; never label gross fares as take-home income. If only gross fares exist, net is unavailable. Expenses, tax, charging costs and EMI deductions require recorded inputs; do not infer them. Do not combine currencies. An unverified vehicle profile supports asset earnings only; driver earnings require verified ride/driver attribution. Aggregate all authorized imported ride sources, while labeling source coverage; do not claim all rides are covered when feeds are incomplete.

Projection proposal: only when daily source coverage is confirmed for every elapsed local day and there are at least seven completed calendar days, project recorded month-to-date driver payout divided by completed elapsed calendar days times days in the month. Include confirmed zero-earning days; exclude the current incomplete day from both numerator and denominator. Display the method, covered sources, observation dates and data-through time; this is an estimate, not guaranteed income. Without sufficient payout/coverage/identity evidence, projection is unavailable. Keep gross projections separately labeled if gross-only estimates are added later. Compare recorded earnings and monthly obligations descriptively; do not infer repayment/default probability from this estimate.

Earnings interfaces: `GET /finance/assets/{id}/earnings` and `GET /finance/drivers/{driver_reference}/earnings`, with explicit partner/window and verified driver checks. Responses contain actual daily/monthly totals, source coverage, currency, basis (`gross` or `recorded_payout`) and optional projection with method and inputs. Earnings export and portfolio totals obey the same membership, tag and partner boundary. Never join a driver's unrelated global ride history.

## Insurance recommendations and payment view

Show an evidence panel with observation period, archetype changes, usage, data completeness, identity attribution, reasons and rule version. Reuse existing behaviour evidence; add a separately versioned recommendation layer. Allowed states: `insufficient_data`, `review_required`, `consider_discount`, `maintain`, `review_increase`. Directional states require configured insurer criteria and sufficient observed inputs; default is `review_required` when usable evidence exists but insurer rules are absent. `maintain` means a rule-supported recommendation, not a fallback for unknown data.

Do not map battery risk directly to accident risk or archetype labels directly to rupee changes. Thresholds, observation window, sample minimums, eligibility and discount/loading limits must come from the insurer's supplied rules. Until those arrive, show evidence and review state. No new ML training is necessary for this implementation.

Payment card shows loan installment, current insurance premium, proposed premium if a supplied pricing rule calculates one, insurer-approved premium, and applicable total separately. Sum only compatible currency, billing frequency and effective period. For a monthly plan: `current monthly total = monthly loan installment + current monthly insurance premium`; approved future total uses the approved premium from its effective date. If a component is unknown, total is unavailable. Annual policies retain their actual billing frequency; any monthly equivalent is explicitly an estimate, not a payable bill. Quotes and decisions retain their evidence/history. No payment collection or automatic insurer policy mutation is included in this scope.

## Screens and interfaces

- `/finance`: own partner portfolio, active data coverage, total observed daily km, archetype distribution and review queue; filters by period, asset and source; visible `Finance` badge and partner label.
- `/finance/assets/[assetId]`: twenty metric slots, trend charts, supported trip history, source/freshness, verified driver link or “asset profile”, assessment reasons and insurance/payment history.
- `/finance/recommendations`: reviewable evidence snapshots with recommendation and insurer response; export only the selected partner/window.
- Existing admin workspace: partner creation, finance membership approval/revocation, source mapping/import preview, reconciliation and documented insurer response entry.

Pilot read API under `/api/v1/finance`: `GET /partners`, `GET /portfolio`, `GET /assets/{id}`, `GET /assets/{id}/metrics`, `GET /assets/{id}/assessments`, `GET /assets/{id}/insurance`, `GET /recommendations`, and `GET /export.csv`. Except `/partners`, require `partner_id`; period endpoints require bounded start/end and pagination. Detail endpoints return 404 outside partner scope. Export applies exactly the same query scope and escapes spreadsheet formula prefixes.

Admin mutations under `/api/v1/admin/finance`: partners, memberships, import preview/commit, insurance plans and insurer decisions. Finance role is read-only except its ordinary session actions. New finance requests must not gain access through existing generic endpoint fallbacks.

Use normal authenticated HTTP polling with a 60-second refresh for the pilot. The voice notes require API consumption, not a new WebSocket stream. No finance event is published into operational WebSockets, Redis latest-driver state, push notifications or assistant context. If live finance delivery is added later, it must independently enforce partner membership and tag at delivery time.

## Delivery and acceptance

Order: scope/storage → import validation → shared calculations and finance aggregation → read API → insurance evidence/payment view → UI → new-data rehearsal → staged release.

Acceptance requires two finance partners, a standard fleet user, a driver and an admin. Partner A sees only A's tagged source records and calculations; partner B's records and existing operational history cannot affect A's totals, archetype or reports through broad queries. Fleet/driver users cannot discover finance assets or finance records through the API or UI. Revoking membership or disabling a partner denies the next server request. Duplicate import leaves totals unchanged. Sparse, stale or unverified data is visibly identified. Source totals reconcile to daily distance and calculation evidence. Insurer rules are required before directional pricing recommendations, and insurer approval is required before a premium is shown as approved.

Open external inputs, not blockers to writing the code: representative new data and field definitions, named partner/user list, driver mapping evidence, policy and loan figures if payment cards are needed, insurer recommendation/pricing rules. The demonstration can use clearly named synthetic finance fixtures during development, then import and label the actual new data through the same pipeline.

Release with finance access initially disabled. Apply additive migrations in staging, create explicit memberships, import new data without relabeling old records, reconcile the agreed 5–20 pilot assets and enable the role. Rollback disables finance routes and role access while preserving imported evidence; no destructive data rollback is part of the release procedure.
