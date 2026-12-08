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
### Task 8: Restricted serving identities and a tested migration bridge

**Execution:** after Task 3 clears review, before Task 7. Necessary because the actual production serving login owns all 47 tables and the 41 RLS tables have no policies. A credential swap alone breaks finance; retaining the owner credential defeats private-role separation.

**Files:** explicit PostgreSQL role/context/provisioning modules; authentication prelookup and current-user dependencies; ordinary HTTP, WebSocket and background session constructors; bounded worker capabilities; guarded bootstrap/release commands; an old-schema bridge or a reproducible bridge patch/image from verified CBC source; focused real PostgreSQL and HTTP/WS/migration tests. Read the source-backed task-8-access-preflight.md and accepted Task 3 contracts before implementation. Preserve the direct finance authorization and immutable accounting logic.

**Interfaces:** ordinary API LOGIN is a real non-owner without CREATE, elevated membership/SET, CREATEDB/CREATEROLE/BYPASSRLS, private-table/routine access or grant propagation. Requests assert a verified actor/intent/target transaction-locally; absence or stale scope fails closed. Authentication bootstrap and cross-user jobs use narrow named capabilities. Handle actual pre-auth registration/login/provider/refresh/logout flows, every fresh WS session and async charging/earnings worker session; a single post-auth hook is insufficient. Keep planner and programme viewer/materializer identities and their private pools separate. No DDL DSN in a request container or normal worker.

- [ ] Reproduce the actual old production shape (head0018_finance_charging_costs, 47 tables/41 RLS/no policies/no FORCE) and separate supervisor stage shape under real non-owner PostgreSQL LOGINS. Tests must demonstrate positive nonempty reads and durable permitted writes, not merely successful empty queries.
- [ ] Produce an idempotent, version-aware dry-run/apply role matrix with expected database/head/schema guards. Grant only required objects/columns/operations. Reconcile legacy broad stage grants deliberately, preserve unrelated ACLs, and retain current application scope/source checks. No generic all-tenant private/finance grant as a shortcut. Test per-request tenant isolation and named bootstrap/worker authority with commit/rollback/error/pool reuse and concurrency.
- [ ] Retain the strict private trusted-schema validator. The current extra CREATE grantee is exactly datdba, public.nspowner is pg_database_owner, and the live additional-writer count is zero in both environments. Implement a guarded transactional normalization that revokes only this redundant explicit owner CREATE grant after OID/owner closure verification. Require identical effective CREATE writer sets and owner authority before/after, roll back otherwise. No role-name exception or unrelated grant removal. Test actual managed-style ownership plus unexpected PUBLIC/group/default grants and role membership changes.
- [ ] Protect actor identity, role/admin status and relevant subject columns at the DB boundary. Test unauthorised tenant mutation, protected-column changes, private history/raw-source access, forbidden EXECUTE, ownership, membership, SET ROLE, DDL and destructive privilege denials, while permitted auth/finance/WS/jobs work with their real credentials. New programme roles remain subject to their own accepted controls.
- [ ] Keep critical decision and telemetry authentication free of synchronous provider/JWKS fetches. Inspect the actual current cache/rotation path: prewarm or refresh identity material outside those handlers, and fail closed with a bounded retryable state on an unprepared valid-key possibility. Preserve Task 6 issuer, audience, algorithm, purpose, expiry and key-rotation protections. Do not weaken verification or count only warm local-HS256 auth as proof for remote-provider requests.
- [ ] Implement an explicit old-schema-compatible serving bridge. Either use legacy-compatible projections/registration in a separate entrypoint, or build a separately attributed bridge from verified CBC finance source plus reviewed patches. Current combined ORM models select absent supervisor columns on0018; toggling new routers alone cannot fix that. Preserve deployed finance/payment/charging correction contracts and auth under restricted roles. Withdraw unsafe legacy decisions/nested approvals and block nullable/unsupported inputs on every single/bulk/import path before flush/vectorization; suppress incompatible background inference/jobs. Do not fabricate telemetry. Serving startup runs uvicorn only, without migration/create_all/seed.
- [ ] Prove the same bridge before and after one forward migration on populated synthetic finance fixtures, preserving ledger records/corrections/counts/constraints and private-role protections. Test late old WebSockets, complete and incomplete inputs, lost acknowledgements, faults and new nullable records. Rehearse fresh and populated-supervisor branches separately. A bridge may never become an incompatible rollback after new writes.
- [ ] Produce executable secure release commands for both production regions and the separate India stage. Inventory active revisions/tags/jobs and versioned secret references; keep owner secrets on a private DDL job identity only. Install old-head ACLs before switching each bridge to restricted credentials, verify each tagged URL, drain incompatible old consumers and replace old worker bindings before one locked shared production migration. Post-migration install current-head private routines/ACLs and verify real non-owner readback before new writes. No production seed or downgrade. Task 5 executes the reviewed cloud procedure; this implementation task changes no cloud resources.
- [ ] Run covering tests and one frozen canonical backend suite using the accepted release interpreter, real local PostgreSQL and unchanged 200 ms guard. Commit and write task-8-report.md with exact role/context/routine/bridge contracts, any separate bridge SHA/diff/build recipe, migration and credential commands using references only, tests/results/warnings and remaining hosted gates. Controller provides fresh independent review before Task 7.

**Observed evidence:** D:/codex-build/voice-pilot-qualification-20261208/production-schema-closure-proof.json and stage-schema-closure-proof.json. Stage ordinary ev_supervisor_demo owns none of 29 tables, has no membership/CREATE/elevated flags, and is currently at0014_prediction_supervisor with no RLS. Stage instance is trickee-pilot-postgres in India (1 vCPU/3.75 GiB), separate from production trickee1 in Singapore (2 vCPU/8 GiB). Both advertise a supported16.16 maintenance build; no maintenance was performed. Assess/rehearse that separately before final release.

**Verified bridge source basis:** production India digest5f841bd11c29e1a849c87d42e37173b82788003c09dc7e69c1dc5acab6cec0f6 has 130 compared application/model files matching CBC60e8 after text newline normalization; binaries match strictly and every compared file comes after the uninspected large dependency layer. This is selected-source evidence, not dependency parity or a complete unknown-file inventory. Recheck both serving-region digests/configurations before rollout. Root dirty checkout is never the build source.


### Task 7: Qualified moving road evidence from the licensed Surat network

**Execution:** after Tasks 3 and 8 clear review, before UI Task 4. This corrects the original plan's assumption that reusable road evidence must be cached Google output. The source-agnostic design requires actual destination-specific roads; public Google terms do not establish reusable distance/duration rights here.

**Read:** docs/superpowers/specs/2026-12-08-road-evidence-preflight.md, 2026-12-08-road-provider-references.md, 2026-12-08-road-source-rulings.md and 2026-12-08-road-native-integration.md. These contain factual preparation and explicitly unqualified experiments, not implementation claims. Use the accepted Task 8 request/worker identities and Task 3's actual off-path patterns.

**Files:** focused journey models/schemas/API, durable coalesced preparation and purpose-scoped worker, versioned graph build/index/profile/manifest packaging, bounded moving matcher and guarded consumers, external_context/trip_outcome cleanup, forward migration if required, domain/native/PostgreSQL/privacy/provider/load fixtures. Keep serving and worker requirements/images explicit; do not import/build/download the PBF or graph during a serving cold start.

- [ ] Reproduce moving-origin and expired-context failures. Retire Google authority caches and source-string shortcuts; expired/old Redis/process entries must not regain authority. Keep optional Google preview separately attributed and request scoped, off critical handlers, with actual class support, a global atomic call budget and no restricted content retention or use on OSM maps/training/speech.
- [ ] Use pinned Valhalla 3.9.3 and an immutable, attributed public OSM Surat network. Proposed service rectangle [72.735,21.125,72.910,21.245] has buffered import rectangle [72.706,21.098,72.939,21.272]. Qualify the actual built region/profile; expose coverage explicitly. Solve actual new destinations within the area off path; six directed control legs are tests/fallback only, not arbitrary-destination coverage. Source-age limit is seven days from replication timestamp, independent of build/solve/cache times. Rebuilds from old data cannot extend it.
- [ ] Explicitly verify route class/access, connected directed paths, entry/arrival side, Indian country/admin and timezone evidence, conditional-way/node/turn handling and cut-boundary exclusions. Unknown/ambiguous evidence withholds positives. Verify native versus absent/default fields against pinned code, not response shape guesses. Preserve independent source, graph, calculation and expiry identities. Preserve ODbL/source offer and required attributions without publishing customer coordinates or private journey layers.
- [ ] Build the competing-road spatial index off path across the network/PBF, including parallel roads, branches, decks and layer-tag presence. Require a verified edge walk or native path identities. Bind a journey generation to server-resolved actor/driver/vehicle/trip or explicit preview, actual current position, ordered waypoints/destination, assignment and graph/profile version. New destination/remap/cancellation invalidates the previous generation immediately.
- [ ] Persist bounded pending/leased/ready/failed/superseded states with expiry, lease recovery, coalescing, per-tenant fairness, bounded queue/retry/solve deadlines and at most two active workers fleetwide initially. Keep heavy work in the worker image. Cold-start/restart/reconnect must recover through durable scoped state. Finish with generation compare-and-swap and current scope checks; no stale worker can reinstall withdrawn evidence. Status GET is read-only. Expose queue age and preparation latency separately.
- [ ] Use GPS-specific captured time, accuracy and monotonic fix identity; fresh BMS alone is not GPS freshness. Require consecutive consistent fixes and a uniquely supported current corridor/direction, earliest plausible progress and full-current-step plus subsequent model-distance bound. Loops, reverse/off-route movement, nearby different destinations, jitter, parallel/flyover ambiguity, future/stale/out-of-order points or missing accuracy withdraw authority. No straight-line permission, nearest-advanced-step shortcut or synthetic geometry relabelled as real roads. Keep current supervisor/fault/scope and 200 ms final issuance rechecks.
- [ ] Keep V4.1 next-SOC, supervised range engineering reserve and informational GPS fallback distinct from route-distance comparison. The model is not calibrated for future grade/load/route/individual-driver energy; do not invent that calibration. OSM lane supplies no live traffic, closure or charger-availability assertion. Separate static/learned ETA, and learn only from qualified first-party outcomes with supported route identity. Remove provider/fallback ETA learning and telemetry-triggered provider queries.
- [ ] Redact provider exceptions and transport logs to stable non-secret states, including related elevation/charger helpers. No raw key-bearing URLs, query values, bodies or chains in API/log/cache. Test a sentinel credential on failures and success logging.
- [ ] Test actual selected and non-preset destinations, directed two-leg pickup progression, supported classes/restrictions, cold/cross-replica state, expiry and clock boundaries, coalescing/quotas, ownership/revocation/fault races and every ambiguous GPS case above. Native graph/profile tests must distinguish real OSM computation from synthetic BMS/driver observations and physical road trials. No provider/model/LLM/network route preparation runs on decision, telemetry, reconnect or status handlers.
- [ ] Run covering/full backend checks, real non-owner PostgreSQL migration/access tests and native Linux moving-route qualification. A missing graph or unavailable-only run cannot qualify. Commit source and publish exact Task 4 contracts, manifest/profile/coverage/freshness semantics, reproducible build and worker commands, tests/results/costs and external limits in task-7-report.md. No serving/main/cloud promotion in this task.

**Experiment boundary:** root successfully built a 5.32 MB compressed public graph and solved six native routes at 13–130 ms outside HTTP. The prototype manifest explicitly says decision_qualified=false and lacks admin/timezone/side/conditional/corridor/current-journey qualification. Do not reuse it as positive production evidence until those are resolved and independently tested. The prototype is not the decision or mixed-load SLO result.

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
