# Implementation ledger — finance workspace

## Production integration — 29 November 2026

- User authorized pushing and deploying the website, with automatic bill collection kept blocked.
- Release branch `codex/finance-live-release` integrates finance onto production main `055c600`, preserving current Google Identity/refresh sessions, operational access rules, backend proxy, landing motion and mobile action sheet.
- Migration is now `0016_finance_workspace`, following production `0015_account_access`; the old finance migration number below describes the original branch only.
- Finance access uses the existing native Google sign-in. New requests remain pending until an administrator assigns a finance company. The native approval/login/refresh/isolation regression passes.
- Integrated backend suite: 113 passed. Frontend tests: 43 passed plus 8 contract checks; Node 24 production build passed with all 34 pages generated. Staged Cloud Run deployment is in progress. The active backend is GCP Cloud Run `trickee-backend` in `asia-south1`; frontend is Vercel project `trickee-evify-live`.
- No collection worker or provider connector will be deployed. No synthetic finance records or insurer pricing rules will be imported into production.

The sections below record the original local implementation and its historical verification; release evidence above and in the deployment record supersedes its deployment/authentication status.

Plan: docs/superpowers/plans/2026-11-26-finance-partner-workspace.md

- Authorized: implement full finance workspace, Google identity and admin approval; no further questions.
- Blocker: ride/payment provider undecided. Implement durable collection/status/manual entry and connector contract; no invented production provider or amounts.
- Isolated branch: codex/finance-partner from 904dcd7. Existing mobile/voice edits stay in original checkout.
- Native worktree creation stalled without returning an operation ID; used Git worktree fallback in ignored .worktrees/finance-partner.
- Baseline: auth, bulk ingest and WebSocket suites: 10 passed in original checkout. Known model-version and datetime deprecation warnings.
- Ruling: use existing Supabase Google OAuth and approval identity flow; finance access additionally requires Google-verified provider and active server-owned membership. Existing roles retain their current sign-in methods.
- Ruling: earnings source remains explicitly blocked; real data and insurer pricing rules remain external inputs. Development fixtures will be synthetic, never shown as live results.
- Pre-flight: ingestion produces finance-only observations for metrics; metrics feed assessment and insurance views; accepted bills feed earnings totals. Finance asset/source enrollment gates completion events. All consumers receive server-resolved partner scope.

## Implementation status

- Task 1 complete locally: eleven finance tables, additive migration, active partner/membership boundary, Google-only finance session enforcement and admin approval/company assignment.
- Task 2 complete locally: admin import preview/commit, raw preservation, validation/quarantine, duplicate protection and mapping-aware normalization revisions.
- Task 3 complete locally: twenty metric slots, scoped existing classifier/formulas, calendar distance windows, quality/source metadata and behaviour series. Ruling: calculate from accepted revisions on demand for the pilot rather than depend on the optional daily-cache table — corrections remain current — cost is query load at larger feed volumes.
- Task 4 complete locally: portfolio/details, metric/history/insurance/driver earnings reads, scoped exports, operational endpoint denial and audited explicit admin reads.
- Task 5 complete locally: versioned supplied insurer criteria, supporting metric sample/day gates, immutable assessment snapshots, effective policies and documented approved premiums/payment totals. No insurer rules or prices were invented.
- Task 6 complete locally: finance navigation, portfolio/asset/insurance screens, charts, empty/sparse states, company selection, 60-second refresh, exports, admin import/approval/membership/policy controls.
- Earnings task complete locally: daily/monthly/cumulative gross and payout groups, coverage-gated projection, source/evidence distinction and preserved historical driver attribution.
- Trip collection task complete locally: atomic mobile completion/outbox, idempotent completion, ordered locks and worker leases/retry, explicit provider blocker, admin documented amounts and per-user offline driver declarations. Completion captures driver attribution before a delayed bill arrives.
- Task 7 local rehearsal complete with synthetic fixtures; actual new-data reconciliation is pending receipt of the real source files. No synthetic records have been represented as live customer data.
- Task 8 release preparation complete: migration, disabled-by-default flag, worker entry point, environment examples and runbook. Production deployment, live Google OAuth validation and staging PostgreSQL RLS/concurrency execution have not occurred.

## Independent review and fixes

Fresh reviewer found nine Important issues, all reproduced with failing regressions and fixed in this pass:

1. Corrected source mapping/units now create normalized revisions.
2. Calendar cards anchor to the requested end; stale October data cannot populate November MTD.
3. Scheduled future policies cannot hide the applicable current policy.
4. Workers and bill writers use partner → asset → job locking order.
5. Admin mapping reads populate saved operational links; partial patches preserve omitted fields.
6. Source mapping rejects reserved/internal keys; daily coverage has a typed admin-only contract.
7. UTC bill instants round-trip through India datetime-local controls without shifting totals.
8. Earnings and completion events retain driver attribution; later remapping cannot transfer past rides or delayed bills.
9. Insurance criteria enforce the samples and observed days supporting that specific metric.

Additional regressions cover same commercial ride under different assets, extracted live-profile boundary/peak-heat parity, and commit of explicit admin-read audit events. The existing optimistic cached-profile hydration mismatch was fixed by verifying the session before rendering a role shell.

No review minors were deferred. Ruling: keep the verified implementation on its attached isolated branch, without merging or publishing — preserves unrelated active work and respects the user's no-more-questions instruction — cost is a later integration/deployment step.

## Verification record

- Final full backend suite: **94 passed**. Existing datetime/model-version warnings remain; no test failures.
- Final frontend typecheck and production build passed, generating all 29 application routes. A Windows preview-server trace lock was cleared by stopping this task's preview processes before the successful build retry.
- Driver mobile typecheck passed against its own locked dependencies. No Android release/device claim is made.
- Finance migration upgrade/downgrade executed in SQLite; PostgreSQL DDL/RLS/revoke statements compiled and checked for every finance table. Docker's local Linux engine is unavailable; live PostgreSQL policy/concurrency testing remains a staging gate.
- Playwright final run passed desktop/mobile charts, 20 cards, export, operational-role denial and selected-company admin approval using a separate synthetic database; no page errors. Viewports were 1440×1000 and 390×844. Date-input regression passed under `Asia/Kolkata`.
- External blockers remain the chosen bill/payout provider, incoming real data, actual insurer rules/policy figures, and deployment environment verification. Amount/reference collection is implemented; binary bill uploads/OCR are deferred with the undecided evidence source.

Status: local implementation and verification complete; keep the attached feature branch for review/integration. Production release and real-source gates remain explicitly pending.
