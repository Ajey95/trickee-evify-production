# Load and release follow-up implementation plan

> Execute inline using superpowers:executing-plans. One fresh whole-change review at the end, no implementation agents.

**Goal:** Finish the pending work that existing access permits, repair load/UI defects, prepare exact mailbox authorisation instructions; mobile stays paused.
**Architecture:** Reproduce the accepted load on isolated synthetic resources, profile ordinary restricted PostgreSQL queries and HTTP/WS contention, fix shared roots without authority caches or weaker thresholds. Reuse report sender/worker and qualification tools.
**Tech Stack:** FastAPI/SQLAlchemy/PostgreSQL/Redis, Next/React, existing GCP/CI tools.
**Spec:** Latest user instruction and docs/qualification/2026-12-09/README.md; existing finance requirements and docs/analysis/2026-12-10-website-leftovers.md.

## Constraints and review focus

Baseline c727822. Preserve user handoff and original dirty checkout. Mobile paused. Synthetic QA only; no production schema/traffic changes behind failed release gates. No raw token/secret output. Fresh role/assignment/fault/journey checks remain; do not cache authority or omit positive-route coverage. Decision p90<=100ms/p95<=200ms, ingestion p95<=200ms, capture-client p95<=1s; count errors/missing/reconnect completeness. Keep owned infrastructure bounded and clean up only newly owned resources.

- [x] Reproduce/profile ordinary-role SQL and mixed HTTP/WS workload; identify limiting paths before edits.
- [ ] Add failing regressions and fix measured load roots; validate 100 subscriptions, reconnect, fault/cancel and stale/foreign access. Retain any hosted qualification limit explicitly.
- [x] Fix catalogue recovered-error state, absent histogram wording and provisioning grant preview; use focused behavioral checks for stateful changes.
- [x] Prepare exact Gmail authorisation and secure credential handoff steps, avoiding user-supplied secrets in chat. Complete remaining accessible migration/restore/security checks; deploy only if gates permit.
- [ ] Run full applicable suites/build/browser, one fresh whole-change review, one regression fix pass, document evidence and remaining access-only gates, commit locally.
