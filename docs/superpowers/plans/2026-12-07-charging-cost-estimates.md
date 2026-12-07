# Charging Cost Estimates Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox syntax for tracking.

**Goal:** Automatically estimate recorded charging expenses by location and source-backed tariffs, with optional manual entry and audited human corrections across driver, finance and admin.
**Architecture:** Separate external tariff discovery from the finance ledger. Immutable finance-scoped charging receipts feed purchase-cost analytics and conservative consumption-cost fallback; existing human values remain authoritative.
**Tech Stack:** FastAPI, SQLAlchemy/Alembic, PostgreSQL/SQLite, httpx, existing Google Maps/Gemini settings, React Native and Next.js.
**Spec:** `docs/superpowers/specs/2026-12-07-charging-cost-estimates-design.md`.

## Global Constraints
- Use the exact shared API/type contract in the spec; additive/backward compatible existing APIs.
- No fabricated tariffs, provider-confirmed claims, live seeds or Google-key disclosure. No fake fallback chargers for financial pricing.
- One count per charging payment; preserve consumption-vs-purchase accounting and immutable human revisions.
- Keep source changes inside the existing isolated checkout; do not touch other worktrees or the active demo database.
- The user already opted out of questions. Execute with sensible documented rulings; only report hard external blockers.

## Review Focus
- Provider failure and partial energy evidence leave unknown costs unavailable.
- Concurrent automatic lookups cannot overwrite a human correction or bypass revocation.
- Asset reassignment never exposes another driver's charging records.
- Linked expense corrections/voids cannot count a purchase twice or change another session.
- Client account/asset/date changes cannot submit a stale charging edit or leak cached amounts.

### Task 1: External station and tariff discovery
**Files:** Create `production/backend/app/services/charging_price_lookup.py`, `production/backend/tests/test_charging_price_lookup.py`; modify only `production/backend/app/services/external_context.py`, `production/backend/app/config.py`, backend `.env.example` if necessary.
**Produces:** `lookup_charging_price` as specified. No DB or finance-scope logic here; another task owns that.
- [x] Write failing provider-contract tests, including missing credentials, fallback/ambiguous stations, no grounding, wrong units/currencies, numeric/source mismatch, timeout and safely bounded response handling.
- [x] Observe RED; implement bounded station investigation. Review ruling: generated Search citations cannot verify current operator tariffs, so pricing remains unavailable/ineligible; no billable Search requests.
- [x] Run focused and existing external-context tests; self-review. Return exact files and verification evidence; coordinator owns commits to avoid shared-index races.

### Task 2: Finance ledger, lifecycle and costing
**Files:** New charging models/schemas/service/router/worker test files under backend; migration `0018_finance_charging_costs.py`; modify model exports, `main.py`, `routers/mobile.py`, finance economics/daily services and router, existing expense schema/model/serializer for nullable `charging_session_id`. Do not modify Task 1-owned files.
**Consumes:** provider interface from Task 1 (mock boundary while independent work runs).
**Produces:** all APIs, ChargingCostView/ChargingTariffCommand and daily response fields defined in the spec.
- [x] Write behavior/migration tests for automatic queue/resolve, optional manual amounts, reviewed/geofence/station rate choice, energy evidence, source failures, sticky overrides/exclusion, idempotency/stale writes, ownership/revocation/history, duplicate expense links, voids, timezone and no double debit.
- [x] Observe RED; implement models/additive migration and shared services. Provider I/O outside financial locks; separate background DB sessions. Add pending-work retry entry point and charging-end hook.
- [x] Verify mixed old/new schemas migrate safely locally, RLS/constraints compile for PostgreSQL, focused regressions pass. Return evidence and remaining gates; no production DB writes.

### Task 3: Driver application
**Files:** Under `production/trickee-driver-mobile` only. Extend API/types, queue/cache as needed, Daily earnings charging component and optional charging-session link in expense controls, charging end's optional kWh input. No backend/website edits.
**Consumes:** shared spec API. Daily summary has root `charging_sessions`; use optional new totals for compatibility.
- [x] Write failing behavior tests for manual/estimate/exclude commands, stable retry IDs, account/asset switches and linked charging expense behavior.
- [x] Implement readable source-aware charging rows and correction forms, optional manual amounts, original estimate comparison and clear purchase-vs-consumed-energy totals.
- [x] Run meaningful mobile suites and TypeScript. Do not change hosted origin/signing or perform a native build; coordinator handles packaging after integration.

### Task 4: Finance/admin website
**Files:** Under `production/trickee-frontend` only. Read its AGENTS.md and local Next guide before edits. Extend finance API types, shared charging display, admin tariffs/corrections and finance read-only breakdown/chart.
**Consumes:** exact spec API/types; no backend/mobile edits.
- [x] Write failing behavior/contract checks for scoped read-only vs admin writes, incomplete totals, correction reasons/revisions, duplicate submission and company switches.
- [x] Add charging comparison analytics and source-aware detail; admin station/geofence rate publishing and audited corrections. Provide Maps/Search investigation links; do not frame/render or persist restricted grounding HTML under standard provider terms.
- [x] Run relevant tests, types, lint and production build once dependencies/paths permit. No production writes or deployment.

### Task 5: Integrate, review and demonstrate
**Files:** Project milestone logs, release/progress context, isolated QA scripts/data outside Git where appropriate.
- [ ] Review each task for spec compliance and code quality; fix actionable findings with regression evidence. Integrate exact contracts and run combined regression checks.
- [ ] Fresh whole-branch review including money, security, concurrency and provider evidence. Keep all material release limitations explicit.
- [ ] Copy the user's local demo DB before migration; exercise automatic estimate, human correction, linked expense deduplication and daily results in driver/finance/admin views. Preserve the old demo until replacement works.
- [ ] Check actual provider credential/capability availability without displaying secrets. Test only bounded authorized lookups; no invented live tariffs.
- [ ] Package/install the updated internal Android demo and preserve production-source configuration. Update project logs and durable handoff; commit reviewed changes. Publishing uses prior user authorization only after concrete verification; real credentials/unsupported price coverage remain explicit external gates.
