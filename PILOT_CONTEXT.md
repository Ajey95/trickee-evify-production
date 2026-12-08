# Voice requirements pilot context

Updated 8 December 2026. Implementation continues; this is not a deployment certificate.

## Scope and authority

Only trickee-evify-production is in scope. The user authorized supervisor and finance integration, missing voice features, comprehensive realtime tests, and release to main, GitHub and cloud. Public factual references and explicitly synthetic demo data are authorized. Physical feeds and insurer or registry arrangements are absent. Preserve the unrelated dirty original checkout.

Work branch: codex/voice-pilot-integration in .worktrees/finance-partner. Remote main was reverified at cbc60e8; supervisor source is 623bbca. The design and plan are under docs/superpowers. Execution order is 1, 6, 2, 3, 8, 7, 4, 5. No serving deployment or main push has occurred in this phase.

## Accepted implementation

- Task 1: real merge 05a5275 preserves both histories. Safety fixes through c062bfb cleared independent review. Unknown, faulted or stale evidence cannot approve. Fault identities, post-latch clearance, current ownership rechecks, bounded issuance and known-fault 503 bodies are preserved.
- Task 6: runtime through d9371b3 cleared independent review. Its full suite passed 409 tests, including eight native PostgreSQL cases, with no skips. Model, scaler and input hashes match; numeric drift is below 1e-6. Release interpreter: D:/codex-build/voice-pilot-release-task6/Scripts/python.exe. Torch 2.15 CPU, NumPy 1.26.4 and sklearn 1.6.1. This proves numeric compatibility, not physical accuracy.
- Task 2: private financial planning through a1115a5 cleared independent review after two fix rounds. The full pre-review suite passed 424 tests with 7,398 warnings; the final covering suite passed 138 with 2,872 warnings in 128.17 seconds. No failures or skips. These counts overlap. Immutable goals, workdays and sharing, bounded historical evidence, Decimal targets, cash-by-due EMI scenarios and private consent/epoch/RLS are implemented. PostgreSQL non-owner readback, signed HTTP, races and pool reset, plus SQLite WAL races, passed. Forward-only migration head: 0021_financial_planning, parent 0020.

Planning requires a separately provisioned restricted LOGIN and PLANNING_DATABASE_URL pool. Put PLANNER_DDL_DATABASE_URL only on the private provisioning runner. An earlier installation of the 0021 routines must rerun the provisioner for the corrected bounded SQL. No hosted 0021 migration has occurred. Exact contracts and procedures are in the SDD task-2-report.md.

## Linux runtime experiment

A source-linked native trial passed the non-root model canary, HTTP login, two WebSocket exchanges and reconnect, and a read-only isolated Cloud SQL TCP/TLS probe. The probe used psycopg2-binary 2.9.13, system libpq 17.12 and OpenSSL 3.5.10. Registry OCI labels, architecture and user were verified.

Trial digest: sha256:0fed23a00c246475cae813364d1845f4dcd37b525592ba8b81245a5bc35854ed. It uses d9371b3 plus labelled experimental Dockerfile and requirements inputs. It is not the final feature release, and product Docker/pins adoption is pending. Its native scan has 91 occurrences: 5 HIGH, 3 MEDIUM, 49 LOW, 34 MINIMAL, zero CRITICAL. Four affected CLI/module/plugin components were absent in the examined roots. The libacl library is present and requires a configured reachability disposition. Do not call the scan clean. The two temporary QA jobs were deleted after collecting evidence; serving services and existing demo jobs were untouched.

## Remaining work and release gates

User instruction: all subagents must use GPT-6.1 Sol with high reasoning. Active Astra subagents were stopped and replaced without resetting their code. This applies to implementation, review and any escalation; do not resume the old Astra agents.

Task 3 is accepted through ca2d956 after four fix rounds and fresh Sol-high independent review. Its first full fix run passed467; second covering run108; third35; final clock covering run39 with472warnings in184.60s, zero failures/skips. Counts overlap and belong to their respective revisions. Source-statement timing permits ordinary authenticated default-end completion while refusing future-ended entitlement after transfer. Forward head0026 preserves old ledger/denial history. Programme request/worker provisioning and actual immutable-image seed remain release gates. Tasks 8 (restricted serving identities and a tested migration bridge), 7 (moving road evidence), 4 (final UI and device integration), and 5 (qualification and release) remain. Independent Task9 planning/programme UI and client dependencies are being implemented in .worktrees/voice-pilot-product-ui, BASE4356294, then receive review before Task4. Its clean web61/mobile68 baselines passed; new feature/build qualification is pending. Framework and clock deprecation warnings remain visible.

Nominal workload: 100 vehicles at five-second cadence, 100 driver WebSockets and a small fleet cohort. Decision client p90 must be at most 100 ms and p95 at most 200 ms; issuance expires at 200 ms. Telemetry ingest p95 must be at most 200 ms; source-to-client push p95 at most one second. Push is an engineering pilot target, not physical cadence qualification. Report p99/max, errors, rejections, deadlines, missed arrivals, queue time, coverage, clock uncertainty and missing deliveries. Separate startup, surge and reconnect. Fast unavailable-only runs cannot qualify; historical 50-vehicle tests are not acceptance.

India and Singapore production services share Singapore Cloud SQL. Both need a proven old-schema-compatible bridge and drained incompatible readers before ONE locked forward migration. Serving startup must run uvicorn without migration or seed. Preserve financial history and fix forward. Verify backend APIs before the main push triggers new web UI. Staging needs narrow grants, the actual planner role, finance enabled, isolated cross-instance Redis, sufficient WebSocket slots/timeouts and region/pool profiling. Do not rerun the old broad-grant, fresh-database-only bootstrap unchanged.

Physical BMS cadence/accuracy, insurer underwriting, commercial reward fulfilment and carbon registry issuance/sales remain external activation gates. Demo assumptions must be labelled. Road-provider retention, vehicle class and quota require a permitted implementation; a broader Google cache licence is not assumed.

## Evidence map

Recovery ledger, briefs, reports and reviews: .superpowers/sdd/2026-12-08-voice-pilot-integration. Public facts: docs/pilot-public-sources.json. Source-backed preflights: docs/superpowers/specs. Qualification artifacts: D:/codex-build/voice-pilot-qualification-20261208. No secrets belong in these documents.


## New deployment evidence and routing preparation

Read-only catalogue probes identified production head0018_finance_charging_costs: its configured trickee1 login owns all47 tables and all41 RLS tables have no policies. Stage is a separate India instance, trickee-pilot-postgres, at0014_prediction_supervisor with29 tables/no RLS; its ordinary login owns none and has no elevated rights. Both schemas belong to pg_database_owner, the actual database owner is cloudsqlsuperuser, and the observed extra CREATE grant introduces no non-owner writers. Task8 will test scoped non-owner contexts and guarded redundant-grant normalization, preserving the strict private validator. No grants, migrations or serving credentials were changed by these probes; temporary inspection jobs were deleted.

Selected deployed production application/model files match CBC60e8 after text newline normalization and strict binary comparison, with OCI whiteouts handled and every compared file from layers after the large dependency layer. This proves the selected source basis, not dependency parity or a full unknown-file inventory. Both region configurations still need rollout verification.

That CBC match applies to India. A separate read-only comparison proved the Singapore digest is older: 34 CBC files are absent, including finance modules and migrations, and 13 text files differ, including auth and mobile. Its broad default-compute workload identity also needs replacement. Task 8/5 must account for this older client/API generation while moving both regions to the compatible bridge. No serving, database or IAM change accompanied these inspections.

Read-only regional timing diagnosed a hard constraint: existing-connection SELECT1 p95 was 63.63ms from India versus 3.06ms from Singapore; full checkout/pre-ping/SELECT/commit p95 was 243.56ms versus12.01ms (50/25 sequential samples). These are diagnostic, not application/client acceptance. Both temporary jobs were deleted after proof collection. Release ruling: co-locate realtime authority with the existing Singapore database, preserve both public URLs/clients through reviewed routing/compatibility, retain all safety checks, and qualify the actual client region/path. India-only staging cannot establish cross-region production performance. Details and proofs are in the release preflight.

Routing will use an explicitly bounded, licensed OSM Surat network prepared off path. A public-data Valhalla3.9.3 experiment built a5.32MB graph and solved six routes. It is explicitly unqualified for decisions until Indian admin/timezone, class/access/conditional, side, competing-road/GPS and current-journey checks pass. It supplies no live traffic/closures or physical range accuracy. Actual100-vehicle mixed-load qualification is still pending.

The missing country-boundary source is now archived, not inferred from the incomplete Western extract. D:/codex-build/voice-road-trial-20261208/admin-acquisition contains the exact graph-timestamp India/Gujarat boundary geometry (2.998MB compressed), full root definitions, hashes, ODbL attribution and offline/acquisition verifiers. Two roots, 2213ways and184425nodes resolve. Native polygon validity, containment/admin metadata and rebuild qualification remain Task7 work. See docs/superpowers/specs/2026-12-08-road-admin-acquisition.md.

Native-context-v2 experiment subsequently succeeded: actual valid IN/GJ polygons contain the control and service corners; six timed native routes/strict traces expose left-driving and native IDs/admins.324 intermediate trace nodes report Asia/Kolkata; six terminal nodes omit timezone. Manifest remains unqualified; Task10 must resolve terminal evidence and qualify direction/access/conditionals/competing corridors. Trace admin_index0 is valid when its response admins entry resolves IN/GJ. Task10 extracts this offline engine/index/pure matcher work into an isolated checkout in parallel with Task8; Task7 later combines both reviewed results with durable jobs and current authority. See native-integration preflight for exact experiment hashes and remaining gates.
