# Voice Pilot Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement task-by-task. Use checkbox steps.

**Goal:** Integrate finance and supervisor, implement the voice requirements with honest provider boundaries, verify realtime/load behaviour and release to main/cloud.

**Architecture:** Merge tested branches, preserve finance ledger and supervisor safety, add bounded planning/programme services with typed UI consumers and public demo fixtures.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, PostgreSQL, Next.js, React Native, Cloud Run, Vercel.

**Spec:** docs/superpowers/specs/2026-12-08-voice-pilot-design.md

## Global Constraints

- Preserve financial history and forward-fix compatibility; never downgrade deployed finance schema or roll back to an incompatible pre-finance backend.
- Preserve supervisor fault priority, current safety recheck, BMS timestamp/cadence checks and informational-only GPS fallback. Unknown inputs must not become a positive decision.
- All money uses Decimal internally. No double subtraction of platform fees, regeneration, or charging cash plus consumed energy.
- Version policies, retain source/evidence references, deduplicate operations and enforce server driver/partner/admin ownership.
- Real provider credentials are unavailable; demo fixtures are isolated, explicitly labelled, and cannot issue real insurance, redeem provider money or mint/sell carbon credits.
- Decision SLO: p90 <=100 ms and p95 <=200 ms under a documented realistic mixed workload; deadline 200 ms withdraws stale/late positive approval. Report p99, errors, rejections, queue and event freshness separately.
- No secrets in repository, logs, reports, screenshots or final response.

## Review Focus

- Conflicting migration heads and nullable telemetry must preserve existing finance data and fail closed.
- Missing/revised/duplicate earnings, unpaid km and annual obligations must not yield invented surplus or repeat rewards.
- Driver remapping/role revocation must not leak budgets or transfer history.
- GPS or cached UI values must not authorize routes or hide latched faults.
- Mixed load failures/rejections and stale websocket events must appear in latency results, not disappear from percentiles.

### Task 1: Integrate supervisor into finance baseline

**Files:** Merge supervisor branch source into current worktree; reconcile app/config.py, app/main.py, entities, telemetry, ai_features, external_context, serializers and migration graph; tests/test_prediction_supervisor.py, test_guarded_decisions.py, test_finance_*.py, test_supervisor_migration.py; focused integration regression file.

**Interfaces:** Preserve existing finance API contracts; expose supervisor status and guarded decisions exactly as supervisor branch with input_quality and safety fields. Add merge revision reconciling distinct heads; no downgrade. Record resulting runtime contracts in report.

- [ ] Record baseline tests and merge supervisor 623bbca with real merge, preserving finance logic.
- [ ] Write failing tests for finance completion/costs coexisting with nullable telemetry and supervised decision withdrawal.
- [ ] Resolve conflicts with intentional schema/API compatibility, fix missing lowercase SOH alias, and prevent unobserved SOC from appearing verified.
- [ ] Run full backend suite and migration graph checks; investigate failures without weakening safety or finance tests.
- [ ] Commit merged source and focused fixes; report commits, exact contracts, commands/results and remaining concerns.

### Task 6: Harden the backend release runtime before new domain features

**Execution order:** after Task 1 review is clean, before Task 2. Added because the actual release dependency audit found vulnerable request parsing, JWT and model-runtime packages.

**Files:** requirements/constraints or lock artifacts, production/backend/Dockerfile and directly affected build/runtime scripts, app/services/auth.py and app/routers/ws.py if JWT library changes, focused authentication/model/runtime tests. Preserve all existing endpoint and token contracts.

**Interfaces:** Keep driver/admin/partner auth, issuer/audience/expiry/JWK validation, supervisor semantics, V4.1 feature order and model/scaler artifacts unchanged. Use a separate clean D:\codex-build release venv; retain baseline venv for comparison. No external deploy or main push during this task.

- [ ] Read actual full baseline audit D:\codex-build\voice-pilot-qualification-20261208\backend-full-audit-before.json and exact runtime freeze; use official current package metadata to choose compatible patched pins. No blanket ignores, unsafe audit-force upgrade or unsupported transitive overrides.
- [ ] Preserve/add meaningful auth regressions before changes: expired/malformed/wrong algorithm/issuer/audience, valid local tokens and WebSocket purpose, supported asymmetric JWK and missing/rotated keys. If replacing jose with the existing PyJWT dependency removes unused vulnerable native ECDSA, verify equivalent protections and update all direct consumers/tests.
- [ ] Update runtime and CPU Torch Docker installation compatibly; pin release-critical transitive packages or produce a reproducible platform-aware lock/constraints artifact. Keep scikit-learn compatible with committed scalers. Upgrade vulnerable build installer separately from serving dependencies.
- [ ] Compare deterministic V4.1 model/scaler artifact hashes and synthetic numeric outputs against D:\codex-build\voice-pilot-qualification-20261208\model-parity-baseline222.json using D:\codex-build\voice-pilot-model-parity.py. Require absolute delta tolerance <=0.000001 for the same matrices and record results; this is runtime compatibility, not physical accuracy. Preserve the canary recipe and baseline as a reproducible repository check for future Linux builds, with explicit synthetic provenance.
- [ ] Run full backend suite including isolated PostgreSQL migration/concurrency tests under the chosen clean release runtime; exercise actual uvicorn startup, authenticated HTTP and a real WebSocket exchange/reconnect to catch protocol incompatibility. Keep temporary servers bound to loopback.
- [ ] Re-run full installed dependency audit and record resolved findings and any concrete unsupported/unreachable residual, never fabricate a clean scan. Commit source/pins and append exact commands, outcomes, release Python path, artifact parity and warnings to task-6-report.md; no secrets.

### Task 2: Financial goals, target kilometres and repayment forecast

**Files:** New models/planning.py, schemas/planning.py, services/financial_planner.py, routers/planning.py, appended Alembic migration, models/__init__.py and main.py registrations; tests/test_financial_planning.py and API/concurrency cases.

**Interfaces:** /mobile/finance/planning driver-owned goal read/write and forecast; /finance/planning partner/admin view only with consent. Integrate finance_daily/finance_metrics and supervisor for feasibility without network on decision paths. Document exact request/response contracts in report for Task 4.

- [ ] Test first goal revisions, authorization/privacy, monthly/annual obligations, negative margin, incomplete evidence, no workdays, corrections and paid/unpaid km.
- [ ] Implement Decimal financial goals, period/weekly/monthly targets, explicit unknown/infeasible states and cash-aware EMI red/amber/green rules per spec.
- [ ] Bind source hashes/as-of/current revisions so corrections change forecast once; supervisor unavailable/fault cannot produce positive feasibility.
- [ ] Test APIs, SQLite and applicable PostgreSQL concurrency/RLS; run full backend tests.
- [ ] Commit and publish exact UI contracts and evidence.

**Accepted Task 2 interface and calculation rulings**

The proposal in docs/superpowers/specs/2026-12-08-financial-planning-preflight.md is accepted as the implementation direction, with the clarifications below. Incorporate these requirements into Task2's plan/brief before dispatch; do not treat the proposal as a claim that code already exists.

1. Add explicit immutable owner workday revisions and explicit revisioned sharing writes. Total work km includes paid, unpaid and deadhead distance once, with worked/no-work/incomplete classification and full-work energy coverage. Existing day-coverage command hashes must remain compatible. Use immutable beneficiary user identity alongside driver/asset snapshots; all relevant dates in the calibration window require coverage so skipped loss days cannot inflate contribution.
2. Accept the bounded latest-as-known source reader and correction-key shortlist strategy. Resolve latest eligible revisions before date/currency/void filters. Use a consistent read snapshot or equivalent. Separate authorized viewer from beneficiary and exclude ambiguous ownership rather than treating it as zero. Reuse finite Decimal accounting components without daily full-history scans or charging/consumption double deduction.
3. Separate operating targets from dated cash affordability. Opening/current cash snapshot is a single anchor: money already included in it must not be added again from earlier earnings. Amounts paid and earmarks must not be subtracted twice alongside achieved contribution. Later receipts/outflows follow the snapshot once. Income billed is not deposited cash; absent settlement timing yields unknown cash affordability when projections need it. Annual funded reserves and actual premium payments must not both create a new obligation. Required km is not the expected driving used to predict EMI coverage.
4. Adopt explicit work dates, expected and maximum daily km, dated essentials/obligations, base/downside scenario and buffer inputs/policy. Publish source, assumptions and coverage reasons. Minimum calibration policy must be versioned and documented, consistent with existing finance evidence gates; do not invent statistical confidence or default/bounce probabilities. A zero outstanding gap needs zero extra km; capacity and supervised operational feasibility are distinct outputs. A historical as-of forecast or unknown/fault supervisor must never authorize a journey.
5. Partner and admin reads need current consent, active membership/enrollment and mapping even for historical forecasts. Grants must not revive after a remap away and back; preserve original-owner revocation. An opaque consent-bound share handle avoids beneficiary enumeration. Shared output excludes raw household notes/details by default and states exactly what was shared.
6. Qualify explicit non-owner server access with PostgreSQL RLS enabled and actual private source readback; default-deny empty results are not success. Private planner transaction context must deny absent/cross-owner scope and reset across commit/rollback/pool reuse. Preserve existing finance API behavior while provisioning only verified backend identities; no public grants, guessed cloud-role identities or owner escalation. Choose the smallest sound role/context implementation and document it, rather than expanding into an unrelated database rewrite.

Task2 must publish exact goal/workday/sharing/forecast request and response contracts, all source/as-of semantics, fixture examples and covering tests for Task4. The concrete preflight test cases are acceptance examples. The implementation may refine suffixes and internal structure while preserving these business and privacy rules.

7. EMI follow-up is accepted: existing finance loan_monthly is a scheduled amount, collection jobs retrieve ride earnings, and manual payment snapshots are charging purchases. No installment receipt/due/payment ledger exists to auto-apply. Give each dated EMI a stable obligation ID. The pilot payment source is a revisioned driver-declared cumulative paid amount with observation date/reference and explicit unknown versus zero. A declaration decrease is not a refund. Pre-snapshot payments reduce outstanding only; later tracked payments reduce cash and liability once, with earmarks remaining part of cash until paid. Ambiguous funding/timing requires a refreshed cash snapshot before a definite affordability colour. Plan ID can prove scheduled amount only, not payment or bank settlement. The worked example and source anchors in docs/superpowers/specs/2026-12-08-financial-planning-preflight.md are accepted contract guidance.

### Task 3: Safety, rewards, maintenance and carbon programmes

**Files:** New models/programmes.py, schemas/programmes.py, services/driving_safety.py, services/rewards.py, services/maintenance.py, services/carbon_accounting.py, routers/programmes.py, appended migration, tests per domain. Fixture source data supplied by controller in docs/pilot-public-sources.json; seed script separate and gated.

**Interfaces:** /mobile/programmes scoped summary and permitted commands; /finance/programmes consented partner/admin summaries; rewards immutable/reversible and atomic redemption; carbon immutable/reversible and provider-blocked issuance; maintenance audited schedules/service records. Document exact contracts for Task 4.

- [ ] Test supported safety events/exposure quality and ensure energy archetype does not become crash probability.
- [ ] Test award replay/reversal, concurrent redemption, role revocation and partner isolation; implement configurable demo reward policy.
- [ ] Test maintenance overdue/date/odometer/unknown/fault priority and service record updates.
- [ ] Test sourced petrol/diesel baseline minus grid/losses, missing/negative energy, duplicate/revised trip accounting and blocked credit issuance/sales.
- [ ] Implement endpoints, migration/RLS and isolated public-source demo fixtures; no invented partner approval or credentials.
- [ ] Run domain/API/full backend suite, commit and report contracts/evidence.

**Accepted Task 3 source and programme rulings**

Accept docs/superpowers/specs/2026-12-08-programmes-preflight.md as the implementation direction, with these binding interfaces made explicit in the Task3 plan/brief before dispatch. Exact schema names can follow the actual completed Task2 contracts.

1. Attribute each completed trip to immutable beneficiary, driver, vehicle, tenant and unambiguous time interval. Use timed speed with established units and quality/exposure gates. No battery energy archetype, missing observations or absent speed-limit source becomes rash/crash probability or safe exposure. Enforce insurer metric purpose and evidence gates both when saving and executing stored rules; preserve labelled energy context and separate admin-recorded approvals from real underwriting.
2. Source updates must transactionally enqueue idempotent durable reconciliation. Include completion, late observations and relevant finance revisions/voids, including both sides of a changed interval. Process off ingest/decision paths, keep a monotonic generation/digest, and prevent late work from reinstating superseded evidence. Summary reads do not award/post/review. Publish pending/source-through and a finite reconciliation command for release orchestration.
3. A permanent immutable-beneficiary wallet serializes award, reversal, reservation/redemption and release. Pin policy by event time, reverse earlier entitlement exactly once on corrections and replace it (including zero). Signed deficits after spent awards freeze further spending. Reservation is one debit and consumption is not a second debit. Use isolated noncash demo benefits; no external money or commercial fulfilment.
4. Service history follows the physical asset, while private driver history does not transfer. Version corrections/voids and time/odometer schedules; unknown axes cannot produce an all-clear. Current supervisor faults have priority. A service entry cannot clear a safety hold. Generic demo schedules and observed health require explicit provenance/timestamps, not OEM approval or model-range substitution.
5. Carbon is signed kgCO2 per attributed trip under one comparable petrol or diesel baseline and one wall/battery metering boundary. Convert US gallons correctly, apply charging losses once, and do not infer kWh from a money payment or allocate whole-workday km/energy to trips without evidence. Negative valid benefit stays negative; invalid/negative-energy attribution is unavailable. Immutable corrections/reversals, local accounting period, posting cutoff, incomplete-trip coverage and scoped exports are required. Remove the mobile fixed0.04kg/km fallback in Task4. No CO2e/lifecycle/capture claim.
6. Credit case writes have explicit draft/submission/internal review/rejection/evidence-snapshot transitions and audit. Evidence correction invalidates an earlier reviewed snapshot. Every role remains blocked from issuance/sale without external approval; a registry text reference or internal review cannot mint units.
7. Programme consent is purpose-specific and independent of forecast sharing. Reuse actual accepted Task2 identity/epoch/RLS mechanisms, with current authorization for reads/exports and a separate scoped reconciliation capability. Verify source readback, non-owner role, absent context, cross-owner denial, revocation and pool reset.
8. Seed only explicit isolated demo scope, idempotently and coherently across finance/programmes. Published names/specs are reference data, not qualified physical telemetry. The existing1.824kWh synthetic fleet must not silently become an Ather/MG qualified fleet. Supplied45km/l and two-wheeler insurer identity fit only scooter/petrol demo; MG or diesel needs its own explicit comparable efficiency. Include complete/incomplete, negative carbon, fault/service and reversal cases; never invent working provider credentials, official rules or registry approvals.

The source-anchored preflight cases are acceptance examples. Task3 must publish exact command/summary/history/credit/export contracts, policy defaults and provenance, correction triggers and release reconciliation setup in task-3-report.md for Task4/5.

**Backend packaging:** The Docker context is production/backend; root docs/pilot-public-sources.json is absent in the image. Package/version the catalogue and factors in the backend or an explicit safe build input, preserve provenance, and prove the isolated seed from the built image. Seed complete planner calibration declarations only inside the explicit demo scope through Task 2's accepted contracts. Never fill missing customer history automatically.
### Task 7: Make road evidence usable for moving vehicles

**Execution order:** after backend domain tasks 2 and 3, before UI task 4. The controller confirmed an existing functional gap: the exact-coordinate decision cache expires after 30 seconds and misses whenever location changes; ordinary bucket-cache hits do not refill it, and provider geometry is discarded.

**Files:** Focused road-evidence preparation/cache/geometry service and schemas/router as needed, existing external_context and guarded route consumers, appended migration if durable journey context is required, focused domain/API/provider/privacy tests and benchmark fixtures.

**Interfaces:** Prepare actual driver destination and Google road evidence outside the realtime decision path. Expose bounded pending/ready/unavailable states for Task 4. Keep supervisor fault priority, current driver/vehicle ownership, input identities, energy reserve and the 200 ms issuance deadline authoritative. Preserve existing route APIs.

- [ ] Reproduce moving-origin and expired-context/bucket-hit failures before changes. Never pass qualification by returning only fast unavailable results or inserting synthetic geometry as real provider evidence.
- [ ] Capture validated provider road geometry, source origin/destination, fetch time, source distances and policy expiry. Implement a bounded, coalesced, quota-aware preparation lifecycle off the decision path; recover after restart, destination changes, provider failures, expiry and reconnect without unbounded tasks or repeated per-GPS provider calls.
- [ ] Bind evidence to the actual server-scoped current origin and requested destination. If reusing a route while moving, use validated road geometry and conservative distance/projection rules with explicit uncertainty; ambiguous, off-route, missing, malformed or expired evidence must withdraw positive guidance. Never authorize a straight-line fallback or merely relabel a bucket cache as exact evidence. Explain and test the versioned freshness policy; do not extend stale authority simply to pass latency.
- [ ] Preserve the distinction between energy feasibility, traffic/ETA freshness, charger availability and a driving permission. Keep all provider/model/LLM calls outside bounded decision handlers and test that invariant.
- [ ] Redact provider exceptions to stable non-secret error states; errors must not expose query-string API keys, credentials or raw secret-bearing URLs. Test failure bodies and logs.
- [ ] Test actual destination changes and matching, movement/loops/ambiguous geometry, expiry and clock boundaries, coalescing/quotas, ownership/revocation and fault races. Use synthetic provider fixtures only in explicitly synthetic tests, and separately record genuine provider coverage in staging qualification.
- [ ] Run focused/full backend checks appropriate to changes under the clean release runtime, PostgreSQL migration/access tests if needed, and a moving-route smoke. Commit and report exact UI contracts, source/freshness semantics, tests, provider cost bounds and remaining external gates in task-7-report.md.

### Task 4: Driver mobile and web product flows

**Files:** Existing navigation, services/types/api, finance views and operational screens; new focused planning/programme UI components/pages; mobile Jest and frontend tests/browser flows.

**Interfaces:** Consume the accepted Task 2, 3 and 7 contracts. Read docs/superpowers/specs/2026-12-08-product-flows-preflight.md for concrete current screen/cache/build gaps and the mobile security preflight for advisory reachability; verify dependency candidates at implementation time. All range displays consume supervisor mode/source/expiry; preserve existing finance screens/offline queue/account boundaries. Read Next-specific AGENTS docs and frontend skills before edits.

- [ ] Test existing screens against missing/expired/fault supervisor outputs and remove unverified range labels.
- [ ] Implement goal entry, weekly/monthly targets, EMI explanation, safety/rewards/history/redemption, maintenance records/assessment and carbon evidence/blocked-credit UI.
- [ ] Use real destination context rather than fixed distances; preserve all existing features/navigation and clear demo labels.
- [ ] Test loading/error/empty/offline/reconnect/account switching and keyboard/accessibility; run full Jest/frontend tests, types and production builds.
- [ ] Browser-test driver/admin flows and Android build/test where available; commit and record evidence.

### Task 5: Realtime mixed load, whole-branch qualification and release

**Files:** Extend existing benchmark/load harnesses, release scripts/config as needed, durable context/handoff and required analysis logs; CI and cloud deployments.

**Interfaces:** Combined main release, compatibility migration and explicit code revision/digest attribution. Preserve production finance history and isolated staging benchmark tenant.

- [ ] Run pinned dependency backend and full web/mobile suites; PostgreSQL migration upgrade/RLS/concurrency, API/OpenAPI, authorization/replay checks and production builds.
- [ ] Run bounded realistic mixed workload (100 vehicles, documented cadence and live clients); report latency percentiles and complete success/error/rejection/deadline/event-age denominators. Tune measured bottlenecks and retest until SLO achieved or identify hard blocker honestly.
- [ ] Obtain fresh independent whole-branch review; fix critical/important findings and rerun relevant qualification.
- [ ] Update PILOT_CONTEXT.md, built_implementation_and_remaining_work.md and daily_logger.md with implementation/provenance/test/cloud evidence and external gates.
- [ ] Fetch remote, resolve drift, push/merge integrated changes to main without force or losing concurrent changes. Deploy compatible backend/migration/web and verify live revision, health, protected routes and isolated demo flows.
- [ ] Deliver pilot entry points/accounts through existing secure mechanism, test matrix, deployed revision/digest, supported scope and exact remaining external activation steps.





**Additional Task 5 acceptance and preparation:** Read docs/superpowers/specs/2026-12-08-release-preflight.md and 2026-12-08-native-runtime-trial.md. They are source-backed proposals and labelled experiments, not deployed acceptance. Adopt and review the final source-built psycopg2-binary 2.9.13/system libpq/OpenSSL image changes, actual product pins and uvicorn-only startup; qualify PostgreSQL, image scans and the present-library reachability disposition on the final digest. Preserve TLS policy. Use normal disposable fixture logins and a scoped load identity, not database or application signing credentials. Narrow legacy bootstrap grants before private tables. Verify an actual compatibility bridge for both existing regions, serialized migration, current source/digest identities and real served flows.

Upfront nominal gates: decision client p90 <=100 ms and p95 <=200 ms, with the 200 ms issuance deadline unchanged; telemetry-ingest client p95 <=200 ms; source-capture-to-WebSocket-client delivery p95 <=1000 ms at 100 vehicles/five-second cadence, 100 driver subscriptions plus a small fleet cohort. Push is an engineering pilot target, not physical calibration. Report p50/p90/p95/p99/max, clock uncertainty, all failures/rejections/deadlines/missed arrivals/queue and coverage, plus missing deliverable updates and reconnect gaps. Separate deliberate overload/fault/provider-blocked scenarios from nominal clean coverage. Fast unavailable-only runs cannot qualify. Retain the initial global decision constraints and final whole-branch review.
