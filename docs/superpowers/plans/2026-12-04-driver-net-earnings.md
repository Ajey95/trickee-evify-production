# Driver and finance net earnings implementation plan

> **For agentic workers:** Use superpowers:executing-plans inline, with one fresh whole-branch review at the end. Follow the approved conversation requirements; no further user questions.

**Goal:** Complete driver-reported trip earnings and locality rate estimates, expense deductions and daily net/efficiency views in the driver app, finance website and administrator console.
**Architecture:** Extend the existing finance outbox, bill revision ledger and partner scopes. Immutable trip calculation snapshots and source-backed rate cards feed a shared daily calculation. Driver declarations and offline retries use the same APIs as finance reads; real automatic bill retrieval stays separate.
**Tech stack:** Existing FastAPI/SQLAlchemy/Alembic, Next 16/React, React Native/AsyncStorage/Jest.
**Spec:** User instruction of 2026-12-04 and the preceding accepted recommendation in this chat; decisions below make the implementation concrete.

## Global constraints and decisions

- Keep existing roles/auth and finance partner isolation; never broaden operational access for finance users.
- Use existing completed, enrolled mobile sessions only. Require explicit paid/manual, paid/local-rate or unpaid classification; a movement segment is not automatically a commercial ride.
- Rates are administrator-published, immutable and company/locality/work-type/vehicle-type/currency/date-specific, with HTTPS source URL and checked/effective dates. No invented live prices or web scraping on each trip. Missing rates mean unavailable, not zero.
- Preserve manual, estimated and documented evidence. Actual/reported bills replace estimates in effective totals, retaining snapshots; never double count or silently overwrite documented bills.
- Cost is work energy × configured charging price/loss allowance, or explicit driver cost. Measured power uses scoped finance voltage/current/time intervals only with configured current sign, unplugged samples and adequate coverage. Use an explicit rate-card Wh/km model as a labelled fallback; missing inputs remain unavailable.
- Regeneration is included in net energy once. Recharge count is descriptive. Efficiency comparisons require adequate telemetry, at least 1 km and a configured comparable benchmark; no good/bad safety label or arbitrary financial penalty.
- Charging cash paid and energy consumed remain separate. Other-expense completeness and day energy-cost override are explicit declarations. EMI/insurance are not operating expenses.
- Preserve historical driver attribution. Driver requests can never select another driver's trip or company. Account-isolated offline queues retain failed submissions; auth and conflict failures require review.
- No production fake seeds, authentication shortcuts or unverified provider adapter. No new dependency needed for pricing or accounting.

## Review focus

1. Retried/edited manual declarations, stale revisions and documented corrections must count one effective payout.
2. Tenant/driver changes, revoked membership/enrollment and disabled company must never expose another portfolio or driver's history.
3. Missing fares, fees, energy, expense coverage or currency must never produce a misleading complete net total.
4. Midnight/timezone, negative regen power, charging intervals and telemetry gaps must not overcharge or double credit energy.
5. Offline retries, account switching and concurrent queue changes must retain pending money records without cross-account replay.

### Task 1 — Calculation and persistence contracts

Files: create `app/models/finance_economics.py`, migration `0017_finance_economics.py`, `app/schemas/finance_economics.py`, `app/services/finance_energy.py`, `tests/test_finance_economics.py`.
Interfaces: `FinanceRateCard`, immutable `FinanceTripStatement`, revisioned `FinanceExpense`, `FinanceDayCoverage`; `energy_evidence(db, scope, asset, start, end, card)`; validated rate/trip/expense/coverage commands.
- [x] Write failing monetary, effective-date, energy sign/gap/regen and migration tests.
- [x] Add scoped tables, constraints/indexes, PostgreSQL RLS/revokes and pure energy/pricing functions.
- [x] Verify exact decimal rounding, missing inputs and reversible SQLite migration; compile PostgreSQL DDL.

### Task 2 — Trip statements, costs and daily summaries

Files: create `app/services/finance_economics.py`, `app/routers/finance_economics.py`; modify finance router registration/mobile completion as needed; extend tests.
Interfaces: `record_statement(db, scope, job_id, command, user, driver_id=None)`, `daily_summary(db, scope, asset_id, start_date, end_date, driver_id=None)`, scoped driver context/trips and finance summary endpoints, admin rate publishing, expense/coverage writes and scoped CSV export.
- [x] Write failing end-to-end API tests for manual→estimate replacement, fee handling, retries/conflicts, tenant/driver boundaries, energy/expense coverage and attribution.
- [x] Implement shared source-aware calculation, immutable snapshots, existing bill integration and explicit zero/unpaid handling.
- [x] Verify day/currency totals, expense corrections, stale writes and authenticated boundaries.

### Task 3 — Finance website and rate administration

Files: create typed economics client/types, `/finance/earnings`, shared daily analytics components, finance admin rate-card/expense controls; modify existing finance navigation and asset details.
- [x] Implement source labels, daily gross/payout/energy/other/net charts, completeness states, efficiency/regen breakdown, day coverage/cost entry, exports and rate provenance forms.
- [x] Verify production build/typecheck, existing frontend tests and desktop/mobile browser flow on synthetic isolated fixtures; never use production seed data.

### Task 4 — Driver post-trip entry, daily earnings and offline delivery

Files: create economics screen, trip declaration modal and account-scoped queue; modify API/types/action sheet/navigation.
- [x] Write failing queue tests for retry, duplicate commands, invalid responses, concurrent appends and account isolation; component tests for manual/estimate entry where practical.
- [x] Prompt after successful trip completion; retain pending entry on dismiss; make completed trips accessible later. Support payout/gross basis, commercial work/locality selection, expenses, completeness and daily net/efficiency.
- [x] Verify Jest/typecheck and the release JavaScript bundle; attempt the Android native build and report its repository-access blocker and device limits honestly.

### Task 5 — Integrated verification and handoff

- [x] Run the full backend suite, frontend production checks and mobile checks once after implementation.
- [x] Request one fresh whole-branch review, reproduce/fix important issues and rerun appropriate checks.
- [x] Update finance runbook, implementation status and daily logger with evidence and actual remaining configuration/release gates. Commit reviewable work on `codex/driver-net-earnings`.

Final evidence and explicit native/deployment gates: `docs/finance-net-earnings-2026-12-05.md`. All implementation tasks are complete locally; no native APK or live release is claimed.
