# Finance website leftovers implementation plan

> **For agentic workers:** Use superpowers:executing-plans inline. One fresh whole-change reviewer at the end; no implementation subagents.

**Goal:** Finish the controllable website implementation and verification gaps and establish concrete release/email blockers.

**Architecture:** Extend existing dealer scenarios, OEM projections, charging-cost engine and finance report ledger. Reuse scoped endpoints and lazy charts. Keep real evidence distinct from complete declared demo inputs. Profile before creating any paid hosted resources.

**Tech Stack:** Existing Python/FastAPI/SQLAlchemy, Next/React/TypeScript, Recharts, PostgreSQL/Redis qualification tooling.

**Spec:** docs/superpowers/specs/2026-12-10-website-leftovers.md; accepted requirement mapping in this chat; original OEM handoff.

## Global constraints

- Baseline78ff65b; work only in finance-partner. Mobile remains paused; preserve user handoff and original dirty checkout.
- Keep portfolio → OEM → vehicle cards, compact pages, clicked details and clear demo/source labels.
- No invented verified bills, settlements, telemetry, insurer benefits, carbon sale or driving authority.
- New chart inputs cannot expose private goals/wallets; current membership and account changes govern reads/exports/email.
- Decision p90≤100ms/p95≤200ms; ingestion p95≤200ms; capture-to-client p95≤1s remain unchanged. Failed or local tests cannot be labelled hosted qualification.
- Do not repeat the unavailable org-IAM request. Preserve its release gate. Real email needs authorised sender configuration.

## Review focus

- Delayed settlements, prior obligations, due-date boundaries, nonpositive contribution and currency mismatch must not create false cash coverage.
- Chart buckets must use original signal intervals, local-day allocation and historical cutoff; missing histogram data is not zero.
- Location estimates must match a reviewed retail source, region/operator/time; no cross-state false match or duplicated tax/service.
- Email preview/history must not send or leak across companies; retries and revocation must preserve the existing recipient/idempotency boundary.
- Load improvements must retain current-authority, fault, cancellation, freshness and subscription completeness checks.

## Tasks

- [x] 1. Complete declared demo finance charts. Add tested `cash_scenario(...)` in services/finance_dealer_charts.py, use existing day summaries and explicitly declared scenario inputs. Add efficiency/charging graphs to daily/usage views and cash path to FinancialGraphs; keep provider-only data states. Extend types and seeded mapping idempotently. Test arithmetic, dates, negative balance, no cash/energy double counting and demo scope.
- [x] 2. Add exact OEM signal-gap distributions. Extend project_history/portfolio_history cadence buckets, version projection, render histogram and coverage in QualityCharts. Test cutoff, duplicate clock, day boundaries and missing/older projections. Reproject only the isolated dataset if a bounded compatible recipe is available; otherwise record exact required command and evidence limit.
- [x] 3. Broaden the cited tariff catalogue. Research applicable primary retail sources/locations, add named supported areas/source metadata and source-discovery UI. Test unsupported geography/operator/time and unchanged existing snapshots. Keep manual amounts usable everywhere.
- [x] 4. Complete report-email implementation. Reuse finance_reports.py/subscription/delivery tables and worker. Add pure preview/current-member delivery history, readable readiness state and bounded scheduler/deployment recipe. Test preview does not send, member scope/revocation, duplicate/retry and schedule cadence. Inspect existing scoped sender/secrets; activate only when actual configuration and release gates permit.
- [x] 5. Diagnose load/release gaps. Read retained final load evidence; reproduce the limiting path locally before changing services. Implement justified contention fixes with failing regressions; run appropriate PG/Redis checks and bounded load. Recheck cloud/CI/security state without changing live production authority. Do not promote a failing release.
- [x] 6. Build, test and review the whole website change. Run meaningful suites/build/types/lint/API checks, browser responsive/keyboard/negative flows if transport works, then one fresh review. Fix Important/Critical findings once with RED→GREEN coverage. Update context/logs/requirement mapping and commit. Publish only if all release gates pass; otherwise finish local work and name concrete external blockers.

## Execution ledger

Current browser inventory fails with all native pipe instances busy. No email credentials are configured in the current process. Source reused; prior provider agreements and mobile work remain excluded. No new paid resources created.

Final execution: all implementation/diagnosis tasks completed locally, one fresh review and one regression fix pass. Task5 is diagnosis only; hosted performance qualification remains FAILED/pending. Task4 mail activation remains externally blocked by mailbox OAuth. Task6 publish condition is unmet, so branch/worktree retained locally. Final evidence: docs/analysis/2026-12-10-website-leftovers.md.

## Execution decisions and deferred polish

- Use per-mailbox gmail.send OAuth with GCP rather than domain-wide delegation; no inbox access is needed. Cost if wrong: one-time authorised mailbox consent and credentials remain necessary.
- Hold ambiguous/interrupted Gmail deliveries for review, since Gmail has no provider idempotency key. Cost if wrong: an unsent digest can wait for manual review.
- Defer a new paid hosted stack while the known release privacy gate cannot close. Local query regression is not load qualification. Cost if wrong: hosted performance proof remains outstanding.
- Require opening cash to match the date/currency and preserve unknown EMI; refreshed demo inputs remain declared. Cost if wrong: an old scenario needs a new declaration before display.
- Hold pre-snapshot and changed-transport retries for review and hide mail payloads from ordinary finance serving access. Cost if wrong: legacy retry recovery requires manual resolution.

Deferred minors: provisioning preview omits batch INSERT from its summary; catalogue may retain a recovered transient error; absent signal histogram wording may imply an older projection. See the evidence mapping for their impact.
