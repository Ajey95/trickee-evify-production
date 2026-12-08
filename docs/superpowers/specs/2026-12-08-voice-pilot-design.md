# Integrated voice requirements and realtime pilot design

## Authorization and objective

User explicitly authorizes implementing all missing voice-note requirements, integrating supervisor and finance into main, testing broadly including realtime/load latency, pushing remote GitHub and updating cloud before a pilot in one day. User has no insurer contracts, approved carbon programme or physical BMS feed yet and authorizes public sourced demo data/credentials for testing. Do not represent simulated integrations as real partners or qualified physical telemetry.

## Approach

Continue in the existing clean finance linked worktree, branch codex/voice-pilot-integration from origin/main cbc60e8. Merge supervisor 623bbca using a real merge and reconcile conflicts/migration heads. Preserve original root checkout's unrelated uncommitted voice/mobile work. A fresh rewrite discards tested finance accounting; cherry-picking only the supervisor service misses guarded consumers and safety schema, so neither is appropriate.

Use the existing FastAPI/SQLAlchemy/PostgreSQL, Next.js and React Native applications. Backend is authoritative for money, evidence, rewards and carbon. Reuse finance ownership/revisions/idempotency and supervisor authorization. Add focused domain modules rather than more logic to large existing files.

## Binding constraints

- Preserve financial history and forward-fix compatibility; never downgrade deployed finance schema or roll back to an incompatible pre-finance backend.
- Preserve supervisor fault priority, current safety recheck, BMS timestamp/cadence checks and informational-only GPS fallback. Unknown inputs must not become a positive decision.
- All money uses Decimal internally. No double subtraction of platform fees, regeneration, or charging cash plus consumed energy.
- Version policies, retain source/evidence references, deduplicate operations and enforce server driver/partner/admin ownership.
- Real provider credentials are unavailable; demo fixtures are isolated, explicitly labelled, and cannot issue real insurance, redeem provider money or mint/sell carbon credits.
- Public source names/specifications are factual snapshots with retrieval dates; assumed premiums, efficiencies, thresholds, budgets and simulated telemetry are identified as demo assumptions.
- Decision SLO: p90 <=100 ms and p95 <=200 ms under a documented realistic mixed workload; deadline 200 ms withdraws stale/late positive approval. Report p99, errors, rejections, queue and event freshness separately.
- Do not place provider/LLM/model inference or full-history finance scans on realtime route/telemetry paths. Compute heavy summaries on demand with bounded windows; maintain push updates with offline/backoff recovery.
- No secrets in repository, logs, reports, screenshots or final response.

## Requirements and acceptance

1. Range: unify V4.1 and GPS supervisor status across backend APIs and web/mobile consumers. Show mode/source/observed time/expiry and never label unobserved future SOC as verified. Routes use actual destination and cached road-route evidence. Separate learned ETA from energy multipliers. Calibrated physical accuracy is a future qualification, never claimed from synthetic data.
2. Financial goals: store effective driver-owned goal/obligation revisions, household budget, savings target, EMI amount/due date, insurance/fixed-cost allocation, starting allocated funds and available workdays. Profile includes demo/driver-declared provenance; no secret bank account collection.
3. Forecast: consume effective finance day/trip/expense revisions. Estimate payout and net contribution per all work kilometres including unpaid/deadhead distance. Required remaining contribution / positive contribution per km yields remaining km and per-workday targets. Return insufficient_data/negative_margin/infeasible rather than inventing targets. Forecast household/EMI/savings gaps, weekly/monthly plan and scenarios; correct dynamically on source edits. Distinguish operating profit from cash purchase timing.
4. EMI colours: explicit affordability rules using funds by due date; red projected shortfall, amber fragile reserve/scenario, green covered with configured buffer. Unknown data -> unknown. These are budget estimates, not calibrated default probabilities or guarantees.
5. Driving/safety: derive supported acceleration/braking metrics from timed, plausible speed observations with exposure/data quality gates; speed limits only when configured/sourced. Battery style is not crash probability. Insurance retains supplied-rule/minimum-evidence gating and admin-recorded approvals, with demo insurer rules explicitly marked.
6. Rewards: immutable entries and explicit reversals tied to driver/source event and policy version; no repeat awards on retries. Configurable demo benefits, scoped balance/history, atomic redemption/reservation, and no public partner fulfilment without integration. Revised/void evidence reverses awards consistently.
7. Maintenance: versioned service records and schedule rules based on time/odometer plus supervisor faults and observed health. Show due/overdue/fault/unknown, action and evidence; admin/driver permitted service entry and immutable audit. Generic/demo schedules must not claim OEM approval.
8. Carbon: server calculation of comparable petrol/diesel emissions minus grid electricity including charging losses. Versioned sourced factors and method; missing energy/negative benefit remain honest. Immutable per-trip accounting/reversal/dedup and monthly totals/export. Credit workflow records evidence/review/registry reference, but sale/issuance remain blocked without external approval.
9. UI: usable driver mobile and web views for goals, plan, risk, safety/rewards, maintenance and carbon; empty/loading/error/cached states, readable units and accessible forms. Consistent demo vs real provenance. Keep operational UI concise. Existing navigation/features preserved.
10. Demo: curated official vehicle model names/capacity/certified range, insurer product identity, sourced emissions factors; separate seed command refusing production customer scope by default. No fake valid credentials. Permit local/sandbox accounts with generated secrets kept outside tracked files.
11. Release: SQLite/domain/API tests, pinned-runtime full backend suite, PostgreSQL migrations/RLS/concurrency, mobile Jest/typechecks/build, Next build/component/browser flows, security/authorization/replay tests, realistic mixed load and Cloud Run/remote verification. Do not claim all tests/all accuracy proven; list executed checks and unresolved external gates.

## API and data boundaries

Keep existing finance economics APIs backwards compatible. New planner endpoints under /mobile/finance/planning and /finance/planning; operational programme endpoints under /mobile/programmes and /finance/programmes (admin writes separately gated). Implementers may refine suffixes, but must write exact schema/contracts in report and update OpenAPI/types/tests. Domain models use own modules and an appended migration after reconciled heads. Driver budgets default private; partner sharing explicit.

Planner service accepts scoped driver/asset, target period and as-of. It produces goal revision, inputs hash/version, sources, data-through, forecast state, remaining money/km, workdays, scenario bands, repayment colour/reasons and supervised feasibility. Finance truth must remain intact if prediction service is unavailable.

Programme summary produces safety evidence/quality, reward balance/history, maintenance assessments and carbon totals with distinct availability. Credits and actual insurer/payout execution are explicit provider-blocked states.

## Failure and scale behaviour

DB writes atomic and retry-safe. API failure preserves pending input without cross-account data leakage. Stale cached forecast labelled; supervisor authority expires independently. Provider/cache misses return unavailable without blocking realtime paths. Push consumers refetch after reconnect and stop work while hidden/offline. Bounded admission and queue deadlines must report rejection rate.

## Verification and pilot qualification

Exercise normal, missing, malformed, stale, future, conflicting, duplicate and revised inputs. Test negative margin, no workdays, date/currency/timezone boundaries, annual insurance allocation, partial/unpaid trips, driver remapping, role revocation and concurrent edits/redemption.

Load fixtures emulate at least 100 vehicles at documented cadence and concurrent live clients; independently report telemetry ingest latency, decision p50/p90/p95/p99, throughput, 4xx/5xx, rejection/deadline counts, event age and push reconnect. Start with isolated staging and bounded load; production smoke is read-only or isolated test tenant. Increase only after observing capacity, never silently drop failed requests.

## Reality gates

No real insurer underwriting, carbon registry issuance/sale, commercial rewards fulfilment or physical BMS qualification can be established without external arrangements. Implement and test their boundaries and demo workflows, expose unavailable state, and list exact activation steps. Public internet data is not physical vehicle telemetry.
