# Finance Partner Workspace Implementation Plan

**Execution record:** Implemented locally on `codex/finance-partner`; see `docs/finance-implementation-progress.md` for completed work, regression evidence and explicit external gates, and `docs/finance-pilot-runbook.md` for operation. The checklist below preserves the original planned sequence; it is not the current release-status ledger. No production deployment has been performed.

> **For agentic workers:** Use `superpowers:executing-plans` to implement this plan task by task in the current chat. Steps use checkbox (`- [ ]`) syntax for tracking. Delegation is optional only if explicitly authorized by the user or an applicable skill.

**Goal:** Give finance partners access to only their newly imported, finance-tagged asset data, twenty defined metric slots and explainable insurance recommendations in the existing Trickee website.

**Architecture:** Separate finance event, aggregate and insurance tables inside the current backend/database; one new `finance_partner` role and server-validated partner memberships. Reuse pure calculations from existing analytics, with finance-only inputs and no seeded/global driver history. Existing Next.js app hosts dedicated finance pages and administration controls.

**Tech Stack:** Existing Next.js 14 / React / TypeScript / Recharts frontend, FastAPI / Pydantic / SQLAlchemy / Alembic backend, PostgreSQL and existing authentication. No new model training or paid service is required for this scope.

**Spec:** `docs/superpowers/specs/2026-11-26-finance-partner-design.md` — proposed; review the design and this plan before product implementation.

## Global constraints

- Classification is exactly `finance`. A tag alone never grants access; every read also checks active partner membership and row ownership.
- Finance users see only their company's finance records; fleet operators and drivers cannot see finance data. Admin finance access requires an explicit partner context and audit event.
- Finance analytics may read only accepted observations from the authorized partner/asset/window. Never invoke a global driver history read or persist into shared driver statistics.
- Preserve raw payloads, field presence, source, mapping version, event time and receive time; missing numeric data remains null.
- Twenty metric slots are defined; unsupported metrics show unavailable with reasons. No fabricated inputs, driver attribution, insurance prices or insurer rules.
- Finance ingestion cannot enter operational telemetry, shared trips, live-map/Redis state, notifications or assistant context.
- Finance pilot refresh is 60 seconds; freshness default is 15 minutes. UTC storage and partner timezone bucketing; default partner timezone `Asia/Kolkata`.
- Finance endpoints return `Cache-Control: no-store`. Membership revocation and partner disablement must take effect on the next server request.
- All eleven finance tables are API-only: RLS enabled, direct `anon`/`authenticated` table and sequence grants revoked, no browser-readable policies/views/RPCs. Raw OEM payloads are admin-only; finance API responses use explicit field allowlists.
- Preserve unrelated working changes; create an isolated worktree after checking the intended branch and repository instructions. Commit only files belonging to this feature.
- Before implementing database/auth policies, refresh the installed Supabase skill's official changelog and relevant RLS guidance; test actual PostgreSQL policies with authenticated roles, not just privileged connections.

## Review focus

1. Identical external asset IDs across two partners must not collide or share derived results (Tasks 1–4).
2. A driver/vehicle with both operational and finance records must not carry seed data, cached averages or old observations into finance assessments (Tasks 3–4).
3. Sparse feeds must not turn missing current, voltage, regen or temperatures into valid behaviour evidence (Tasks 2–3, 5).
4. Corrected, late and duplicate observations must reconcile daily distance without double counting or changing recorded insurer decisions (Tasks 2–3, 5).
5. Role/membership changes while a page or export is open must block further access and clear stale client data (Tasks 4, 6–7).

## File and module map

All paths below are relative to `production/` unless explicitly prefixed with `docs/`.

| Area | Files | Responsibility |
|---|---|---|
| Schema | `backend/app/models/finance.py` (new), `backend/app/models/__init__.py`, next Alembic revisions after verified head | Finance entities, indexes, constraints, RLS/grants |
| Scope | `backend/app/services/finance_access.py` (new), existing `auth.py`, `access.py`, `routers/admin.py`, `routers/auth.py`, `serializers.py` | Finance role, memberships, active partner resolution, session serialization |
| Contracts | `backend/app/schemas/finance.py` (new) | Validated import, metrics, assessment, insurance and API DTOs |
| Ingestion | `backend/app/services/finance_ingest.py`, `finance_adapter.py` (new) | Raw preservation, source mappings, validation, deduplication and import accounting |
| Calculations | `backend/app/services/profile_calculations.py`, `finance_metrics.py` (new), existing `live_driver_profile.py` | Pure existing formulas and finance-window aggregation |
| Insurance | `backend/app/services/finance_insurance.py` (new) | Evidence gates, versioned insurer criteria, premium/payment presentation |
| Routes | `backend/app/routers/finance.py`, `admin_finance.py` (new), `backend/app/main.py` | Scoped read/export API and audited admin writes |
| Web | existing `trickee-frontend/types/index.ts`, `lib/roles.ts`, `lib/api.ts`, dashboard layout/auth context, admin page | Role routing, API types, partner-aware state clearing |
| Finance UI | new `trickee-frontend/types/finance.ts`, `app/(dashboard)/finance/page.tsx`, `finance/assets/[assetId]/page.tsx`, `finance/recommendations/page.tsx`, `components/finance/*` | Portfolio, twenty metrics, quality context, evidence and payment views |
| Admin UI | new `trickee-frontend/components/admin/FinanceManagement.tsx` | Memberships, import preview/commit and documented insurer decisions |
| Verification | new `backend/tests/test_finance_*.py`, `backend/tests/fixtures/finance/*`, `docs/finance-pilot-runbook.md` | Scope, calculation, import and release acceptance |

Resolve the actual frontend authentication provider/context file during Task 1; modify the existing owner of session state instead of creating parallel authentication. Verify Alembic head before naming revisions; do not assume the last filename is the current deployed head.

## Task 1: Create the role, partner boundary and finance schema

**Interfaces:** `require_finance_scope(db: Session, user: User, partner_id: str) -> FinanceScope` validates role, active membership and active partner, including admin finance operations. `FinanceScope` is an immutable value with `user_id`, `partner_id`, `is_admin`, and `data_tag: Literal['finance']`. `assert_finance_asset(db, scope, asset_id) -> FinanceAsset` always checks partner/tag and returns 404 for another partner's ID. No scope defaults to “all partners”.

- [ ] Inspect branch, root/nested instructions and migration heads; create an isolated worktree for implementation. Establish existing role/auth test baseline without copying unrelated local edits.
- [ ] Write `tests/test_finance_access.py`: active partner A membership succeeds; B fails; missing/disabled/revoked membership fails; disabled partner with active membership fails; fleet and driver fail; inactive user fails; unknown role fails; explicit admin partner access is audited. Assert equal external IDs can exist for A and B.
- [ ] Add the eleven finance entities from the design, composite partner foreign keys, event idempotency keys and tag CHECK constraints. Expose model metadata to Alembic. Add backend finance schemas and shared `FinanceScope`.
- [ ] Implement access functions; add `finance_partner` to auth/admin role validation and session types. Require no fleet/driver assignment for finance users; admin membership grants are explicit and audited. Public signup cannot grant membership or select a trusted partner ID.
- [ ] Add additive migrations, enable PostgreSQL RLS on all eleven tables and revoke direct `anon`/`authenticated` table/sequence grants. All browser finance-table reads/writes are denied; use scoped backend APIs only. Verify existing broad fleet policies do not authorize finance metadata through accidental IDs.
- [ ] Run `python -m pytest tests/test_finance_access.py tests/test_auth_supabase.py -q` from `production/backend`; verify fresh and upgrade migrations in a scratch PostgreSQL database and read/write policies with real non-privileged roles. Expected: all scope tests pass, cross-partner reads return no data, writes are denied.
- [ ] Commit schema/scope/auth changes and their tests as one reviewable unit.

## Task 2: Add a finance-only import pipeline

**Interfaces:** `preview_finance_import(db, scope: FinanceScope, request: FinanceImportRequest) -> FinanceImportPreview`; `commit_finance_import(db, scope, request: FinanceImportRequest) -> FinanceImportResult`. Only audited admin scope may call them. Request contains source, mapping version/config and raw records; tag and partner are assigned from trusted scope. Preview returns available fields, validity and proposed asset resolution. Result returns batch ID, accepted, quarantined, duplicate and conflicting-revision counts.

`FinanceObservation` is a typed read DTO with partner/asset/event IDs, UTC `event_at`, `received_at`, optional normalized fields, field presence and validation issues. Unsupported fields are `None`, including explicit unknowns; source booleans remain optional rather than default false.

- [ ] Write `tests/test_finance_ingest.py` for three-field records, zero SOC, absent regen, timezone conversion, malformed time, km/miles mapping, odometer reset, tampered tag/partner, cross-partner asset references, duplicate batch/event and concurrent duplicate retries.
- [ ] Implement adapter mapping and raw event preservation; invalid time/identity is quarantined, invalid optional measurements become unavailable with issues. Keep originals and hashes. Configure feed gap and plausible speed bound in the source mapping.
- [ ] Implement preview and transactional commit with source asset namespaces and database-backed idempotency. Uniqueness includes payload hash even with a source event ID; lock each logical event and assign monotonic revision numbers. Resolve by highest accepted revision; invalidate old/new days for timestamp corrections and retain evidence. Test changed payload under the same source event ID as well as an identical retry. Do not call operational ingestion or its trip/notification hooks.
- [ ] Add admin routes `/admin/finance/imports/preview` and `/admin/finance/imports/commit`; register `admin_finance.router` in `main.py`. Finance viewers receive 403 on mutations.
- [ ] Run `python -m pytest tests/test_finance_ingest.py -q`. Assert imported events have literal `finance`, expected partner and raw payload; existing telemetry/trips/snapshots and operational publication mocks are unchanged.
- [ ] Commit import pipeline, routes and tests.

## Task 3: Reuse calculations and produce twenty metric slots

**Interfaces:** `calculate_profile(observations: list[FinanceObservation], *, allow_baseline: bool = False) -> FinanceProfileEvidence`; `build_asset_metrics(db, scope: FinanceScope, asset_id: str, start: datetime, end: datetime) -> FinanceAssetMetrics`; `recompute_finance_days(db, scope, asset_id, dates: list[date]) -> None`.

`FinanceAssetMetrics` contains twenty named slots from the design, coverage context and window. Every `MetricValue` has `value`, `unit`, `availability` (`available|partial|unavailable`), `source`, `reason`, `sample_count` and `calculator_version`. Profile evidence contains archetype, heuristic confidence, source, reasons, input event IDs/hash and attribution status. Insufficient classifier inputs yield `data_poor`.

- [ ] Write `tests/test_finance_metrics.py`: expected outputs from a small fully observed fixture; three-field sparse fixture; unrelated operational rows and partner B rows produce identical A output; baseline seeds never influence finance; same vehicle has distinct source histories.
- [ ] Extract pure live-profile calculations into `profile_calculations.py`; retain existing operational entry points and outputs. Extract the selected live-profile battery risk formula rather than using the different short-window behaviour score. Add known-input regression cases for the extracted calculations.
- [ ] Implement finance query input assembly, capability gates and twenty slots. Reuse classifier thresholds and SOC-rise logic on supplied observations. Derive finance trips only when ignition/speed/GPS support them; do not persist shared trips or driver averages.
- [ ] Implement distance/period aggregation. Test a configured 600-second gap, an interval longer than that, midnight allocation, impossible jump, reset, out-of-order correction, overlapping GPS/odometer coverage, duplicate timestamp and a month boundary. Assert the final distance and coverage provenance, not only response shape.
- [ ] Persist recomputable daily aggregates with input/calculator versions and immutable profile evidence. Mark affected assessments superseded after source correction; preserve insurer decisions.
- [ ] Run `python -m pytest tests/test_finance_metrics.py tests/test_future_roadmap.py -q`; use the existing trip inference tests discovered in the repository when extraction touches them. Expected: finance isolation and known formula outputs pass; existing feature tests remain passing.
- [ ] Commit calculation extraction and finance aggregation.

## Task 4: Expose scoped portfolio, detail, history and export APIs

**Interfaces:** routes in `routers/finance.py` match the design's `/finance/*` read endpoints. All asset/window queries take `FinanceScope`. `GET /partners` returns only active memberships (admin sees management choices); all other reads require explicit `partner_id`. Use existing `ok(...)` API envelope. Period queries enforce `start < end`, a maximum 366-day range, and pagination of 1–100 assets with default 25.

- [ ] Write `tests/test_finance_api.py` covering A/B access, guessed IDs, missing partner, mixed operational/finance data, pagination totals, aggregate counts and export rows. Inject forged client role/partner metadata and assert server-owned membership wins.
- [ ] Implement list/detail/metric/history endpoints and selected-partner overview. Use UTC instants for filtering and partner timezone labels. Prevent a shared global profile/history function from being called through these routes.
- [ ] Implement CSV export with identical scope/window and safe cell escaping; add no-store headers. Export must recheck authorization when the request executes, including after revocation.
- [ ] Audit existing generic endpoints, unknown-role fallbacks, `/auth/signup-options`, AI tools, notifications, WebSockets and Redis hydration. Explicitly deny finance/unknown roles before `routers/intelligence.py::_scoped_vehicle_ids` or `_scoped_driver_ids` can interpret `None` as unrestricted scope. Add regressions for generic intelligence, assistant, mobile and history endpoints. Ensure finance users cannot obtain operational records, and finance data never enters those operational sources. Keep finance updates on HTTP polling.
- [ ] Assert API/detail/export serializers never expose raw payload keys, importer-only data or foreign policy identifiers; include a fixture with unexpected customer fields to prove allowlisting.
- [ ] Run `python -m pytest tests/test_finance_api.py tests/test_ws_manager.py tests/test_bulk_ingest_api.py -q`. Assert totals cannot reveal foreign assets, finance updates trigger no operational broadcasts, and membership revocation denies the next request.
- [ ] Commit read API, export and access regressions.

## Task 5: Add insurer evidence and payment presentation

**Interfaces:** `build_insurance_assessment(metrics: FinanceAssetMetrics, policy: FinanceInsurancePlan | None, rules: InsurerRules | None) -> FinanceInsuranceAssessment`; `payment_summary(policy, decision, as_of: date) -> FinancePaymentSummary`. `InsurerRules` is a validated, versioned configuration defining observation window, required fields, minimum samples, attribution requirement, recommendation thresholds and optional discount/loading bounds; no production defaults are invented.

Assessment states: `insufficient_data|review_required|consider_discount|maintain|review_increase`. Output includes evidence hash, reasons, rule version and proposed price only if actual supplied pricing rules allow calculation. Payment summary has nullable loan installment, current premium, proposed premium, approved premium, currency/frequency, effective date and applicable total.

- [ ] Write `tests/test_finance_insurance.py`: no rules → review required; missing necessary evidence → insufficient data; configured fixture rules yield the expected direction; missing human attribution prevents a driver-specific decision; battery risk alone never becomes accident probability.
- [ ] Implement immutable evidence assessments and scoped recommendation list. Use clearly named fixture-only rules to test directional recommendations. With real insurer rules absent, the pilot remains an evidence/review workflow.
- [ ] Add audited admin policy/decision entry with document reference and cross-partner/assessment validation. Approved premium is separate from proposed premium; finance viewers cannot approve. A decision records its original evidence/rule version.
- [ ] Test fixed monthly loan 4,000 plus current monthly premium 600 = current total 4,600; approved premium 500 becomes total 4,500 only from its effective date. Test unknown component, annual premium, mismatched currency, corrected observations and revoked access. Assert no payable total is fabricated from missing values.
- [ ] Run `python -m pytest tests/test_finance_insurance.py tests/test_finance_api.py -q`. Expected: evidence gates, audit history, scope and arithmetic pass.
- [ ] Commit insurance evidence/payment functions and routes.

## Task 6: Build finance navigation and screens

**Interfaces:** new `types/finance.ts` mirrors backend response DTOs; add `api.finance.*` calls in the existing client with finance cache TTL zero. Finance home is `/finance`. Partner selection is presentation state, revalidated by every server call. Admin finance views always require a selected partner.

- [ ] Extend role types/navigation and authentication state handling. Clear finance records on partner switch, logout and role change; suppress old in-flight responses using request identity/AbortController. On 401/403 after revocation, clear rendered records before showing the access message.
- [ ] Build portfolio cards/table with partner name, `Finance` badge, period/source filters, asset activity/coverage and recommendation queue. Count only permitted accepted records; show empty partner state with no fallback to fleet data.
- [ ] Build asset detail with twenty slots from the spec, available/partial/unavailable states, source/freshness, trends, supported inferred trips and attribution labels. Render evidence and premium history with proposed versus approved labels and effective dates.
- [ ] Build recommendation history and selected-partner CSV download. Add 60-second foreground refresh; stop polling when the session is invalid. Do not subscribe finance pages to operational WebSockets.
- [ ] Add `FinanceManagement.tsx` to existing admin page for partner/membership management, import preview/commit, reconciliation and documented insurer decisions. No finance user control grants administrative capability.
- [ ] Run `npx.cmd tsc --noEmit` and `npm.cmd run build` from `production/trickee-frontend`. Manually verify two finance sessions, fleet/driver denial, mobile-width layout, 20-slot rich and sparse states, mid-request partner switch and membership revocation in the browser.
- [ ] Commit finance UI and admin controls.

## Task 7: Rehearse with the incoming data

**Files:** source mapping fixtures, `tests/test_finance_pilot.py`, `docs/finance-pilot-runbook.md`. Keep actual customer/source data out of Git; fixtures are synthetic or explicitly anonymized.

- [ ] Inspect new sample and report real field names/units/cadence, missing fields, timezone and asset/driver mapping. Configure the source mapping and classify the new batch `finance` under its actual partner. Compare available cards to the twenty-slot capability list.
- [ ] Preview then import the agreed pilot assets (voice-note scale approximately 5–20). Reconcile source asset counts, date ranges, accepted/quarantined/duplicate rows and daily distance for representative assets. Preserve batch IDs and reconciliation evidence.
- [ ] Run a two-partner acceptance fixture: same external IDs, shared linked vehicle, untagged operational history, sparse assets, stale feed, corrections, revoked staff, direct API/export attempts. Assert A's outputs never include or depend on B or operational observations.
- [ ] Exercise admin import → scoped metrics → finance login → asset detail → recommendation evidence → documented insurer response if supplied. Check raw events remain in the finance pipeline and actual decisions retain their source references.
- [ ] Run the finance tests together: `python -m pytest tests/test_finance_access.py tests/test_finance_ingest.py tests/test_finance_metrics.py tests/test_finance_api.py tests/test_finance_insurance.py tests/test_finance_pilot.py -q`; then required existing auth/ingest/archetype regression tests and frontend build once on the integrated branch.
- [ ] Document supported/unavailable metrics for the actual feed, unresolved external inputs and reconciliation results. Commit fixtures, tests and runbook; actual raw data remains in authorized storage.

## Task 8: Stage and release

- [ ] Prepare a reviewable change summary and migration/import runbook. Add a server finance feature flag defaulting to disabled and corresponding navigation discovery; role alone cannot override the flag.
- [ ] Apply migrations to staging; verify finance table grants/RLS under an authenticated account and API denial under a privileged backend connection with an unauthorized user. Verify database indexes using the pilot query shapes.
- [ ] Create staging memberships, import actual tagged data and repeat the acceptance flow. Inspect logs for partner/batch/request IDs and counts; raw sensitive payloads must not appear in logs. Verify legacy operations still receive only their expected data.
- [ ] Prepare production migration and deployment commands through the existing project workflow; execute only within the deployment authorization in effect at implementation time. Enable the finance flag after source reconciliation and access checks pass.
- [ ] Observe ingestion errors, stale data, query latency and cross-scope denials. Rollback is flag/access disable plus deployment rollback where compatible; preserve finance events/decisions. Record exact released commit and migration version.

## Added task: Monthly ride earnings and projections

Execute after ingestion/metrics and before the final pilot rehearsal. Read the design's added monthly ride earnings requirement; it expands the schema from nine to ten API-only finance tables and adds earnings ingestion, APIs and UI alongside the twenty telemetry slots.

**Files:** create `backend/app/services/finance_earnings.py`, `backend/tests/test_finance_earnings.py`, `trickee-frontend/components/finance/EarningsCharts.tsx`; extend finance models/schemas, the next verified migration, admin import, finance routes/API types and asset/portfolio pages.

**Interfaces:** `build_earnings_summary(db, scope: FinanceScope, *, asset_id: str | None, driver_reference: str | None, start: datetime, end: datetime) -> FinanceEarningsSummary`. Exactly one asset/verified driver selector is required. Summary includes daily and monthly gross/payout totals by currency, ride count, fees/adjustments where known, source coverage, data-through time and nullable month-end payout projection with method/inputs. Driver queries require verified source attribution; all observations remain partner/tag scoped.

- [ ] Add `finance_ride_earnings` per design, composite partner references and revision-aware source/ride idempotency. Apply the same RLS and browser grant restrictions to all eleven tables. Extend preview/commit to accept documented fare/payout records; preserve raw source evidence admin-only.
- [ ] Write tests for multiple completed rides, duplicate imports, settlement reconciliation, same ride ID across partners, changed fares, refunds, canceled rides with explicit adjustments, unknown fees, mixed currencies and missing driver identity. Assert telemetry distance alone produces no earnings amount.
- [ ] Implement actual day/month totals using partner local time and accepted ride revisions. Show gross and recorded driver payout independently; do not invent take-home expenses or unobserved ride sources.
- [ ] Test projection with 7 fully covered completed days and 7,000 recorded payout in a 30-day month → projected 30,000. Confirmed zero-earning days count; current partial day is excluded. Six completed days, missing daily feed coverage, absent payout or unverified driver mapping produce no driver projection. Display source/method/data-through context.
- [ ] Add scoped asset/driver earnings APIs from the design and optional earnings CSV columns; test foreign partner and global driver-history exclusion and revocation. Extend portfolio earnings totals only within the same currency and reported basis.
- [ ] Build daily earnings bars, cumulative actual versus projected monthly chart and monthly comparison. Add month-to-date actual, last full-month actual and projected month-end cards; distinguish gross/payout, currency, partial feeds and unavailable estimates.
- [ ] Run `python -m pytest tests/test_finance_earnings.py tests/test_finance_api.py -q` plus frontend typecheck/build. Add new-data pilot reconciliation of source rides/payouts to displayed monthly totals; update runbook with ride-feed coverage.
- [ ] Commit earnings work before final integrated acceptance. The live earnings gate requires actual fare/payout data and verified attribution; telemetry-only fixtures do not satisfy it.

## Added task: Automatically collect earnings after trip completion

Execute after the monthly ride earnings storage/calculations task and before the pilot rehearsal. Spec: `docs/superpowers/specs/2026-11-26-trip-earnings-pipeline.md`. It adds an eleventh finance table, `finance_earnings_outbox`; apply the same API-only RLS/grant restrictions to every finance table. Product code is not part of the current planning change.

**Files:** new `backend/app/services/finance_completion.py`, `finance_bill_collection.py`, `backend/app/workers/finance_earnings.py`, `backend/app/routers/finance_integrations.py`, `backend/tests/test_finance_completion.py`, `test_finance_bill_collection.py`; extend finance models/schemas, migrations, mobile trip-end route/schemas, earnings service/admin routes, deployment worker configuration, and mobile trip-completion UI/API types.

**Interfaces:** `enqueue_trip_earnings(db, completion: TripCompletionEnvelope) -> FinanceEarningsOutbox | None`; `collect_due_earnings(db_factory, connector_registry, *, now: datetime, limit: int = 50) -> CollectionRunResult`; `accept_bill(db, scope: FinanceScope, bill: FinanceBillEvidence) -> FinanceRideEarnings`. Resolve trusted source enrollment before constructing scope. Connector contract: `fetch_bill(commercial_ride_id: str) -> FinanceBillEvidence | BillPending`, with typed transient/configuration/identity errors. Source credentials remain server-side.

- [ ] Add outbox schema, claim/lease indexes and unique producer key from spec. Use canonical commercial ride identity for earnings; add source revision/adjustment fields and evidence level if absent. Add current enrollment validation with effective dates to the existing partner/asset mapping; implement explicit admin enrollment controls. No historical trip backfill occurs automatically.
- [ ] Test mobile trip completion and outbox insertion roll back together; repeated end returns the existing completed response/event. Modify `routers/mobile.py::end_trip` to use one transaction and typed optional commercial ride/fare fields. Unenrolled ordinary trips create no finance event.
- [ ] Test mobile sessions, operational inferred segments and source rides sharing one commercial ride result in one counted fare; a noncommercial stop creates no confirmed earnings. Capture known trip references before commit; inferred finance segments cannot call the operational global history pipeline. Historical batch replay does not enqueue live collection.
- [ ] Implement database worker claim/lease/recovery. Poll every 5 seconds, lease for 120 seconds, time out provider calls at 20 seconds and process at most 50 jobs per cycle. Claim only the next concurrent group of up to 5 jobs immediately before fetching, so later jobs remain unleased until capacity is free; check lease ownership before finalization, reclaim expired jobs and prevent a stale worker finalizing a newer lease. No provider network call holds the completion transaction open.
- [ ] Test crash before persistence and crash after earnings commit; assert retry does not duplicate amount. Test accepted bill plus job resolution plus aggregate dirty marker commit together. Read totals must include accepted revisions even before cached aggregate rebuild finishes.
- [ ] Implement `awaiting_reference`, `awaiting_bill`, retry/manual states and the spec's 1m/5m/15m/1h/6h/24h/72h retry schedule using an injected clock. Respect source retry-after/rate limit; stop invalid-credential loops. Test deterministic schedules, source disablement and manual replay under the same identity.
- [ ] Implement connector registry and a fake provider for development. Add the actual provider connector only after its supplied contract is inspected; do not guess endpoints or parse a third-party app without a supported source. Add authenticated webhook acceptance with provider-specific signature/replay checks when that connector exists. Test webhook-before-completion and fetch/webhook races through `accept_bill`.
- [ ] Add driver-owned earnings submission and optional private bill attachment flow with idempotent offline retry. Driver submissions are `driver_reported`; verified provider evidence is `provider_confirmed`. Finance viewers remain read-only. Test forged partner/driver/ride refs, zero amount, unknown payout, duplicate evidence, file size/type rejection and private attachment access. No OCR output becomes confirmed without review.
- [ ] Implement source/partner revocation rechecks before persistence, using a shared locking protocol with source/partner disable operations so no bill write can commit after disablement completes. Test mid-fetch disablement. Viewer revocation denies reads but does not erase partner ingestion jobs.
- [ ] Add trip-finish collecting/pending/submission states, bill collection queue in admin, finance missing-bill coverage and earnings evidence labels. Totals and projections do not silently combine unreviewed amounts with provider-confirmed payout. Add daily/monthly graph refresh after accepted earnings become available.
- [ ] Run `python -m pytest tests/test_finance_completion.py tests/test_finance_bill_collection.py tests/test_finance_earnings.py tests/test_mobile_action_button.py -q`; run affected mobile typecheck and frontend build using their existing commands. Verify source bill amount, accepted ride count and monthly totals reconcile in the pilot.
- [ ] Add a worker entry point `python -m app.workers.finance_earnings` and documented start/stop/health procedure to the existing deployment workflow. Check due queue depth, oldest pending bill, expired leases, collected count and manual-review count; log references/errors without bill content or secrets. Rollback stops worker/enrollment and preserves outbox and financial evidence. Commit this task before integrated release verification.

## Completion criteria and pending external material

Implementation is complete when finance users can sign in, see only their partner's finance data across all twenty defined metric slots and exports, inspect evidence/recommendations, and understand actual versus proposed monthly figures; scope/import/calculation tests and the new-data rehearsal pass. Unsupported metrics and missing insurer rules remain explicit data/product states, not hidden “completed” analytics.

Actual incoming files, partner names/accounts, feed mapping, driver attribution and insurer rules are required to complete the corresponding live-data/pricing gates. They are not reasons to invent values. Build/storage/API/UI can proceed using labeled synthetic fixtures before that handoff. Pricing integration or automated insurer policy changes would be a later separately scoped feature.
