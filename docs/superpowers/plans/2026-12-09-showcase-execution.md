# Showcase execution ledger

Source: `2026-12-09-emi-oem-driver-showcase-handoff.md`; user additionally requests automatic EMI email, driver/partner reports, and collapsible notification bells. Ponytail Ultra, inline execution.

Baseline: 92e797c183a647d48d94caf7481ef58f819a2f09, branch codex/voice-pilot-integration, existing isolated finance-partner worktree. Migration head 0027_road_authority. Only pre-existing untracked file is the supplied handoff. Production remains held; no implicit deployment or production import.

- [x] 1. Source, identities, import and isolated dataset receipts.
- [x] 2. Generic quality and shared distance eligibility.
- [x] 3. Complete-scope aggregate/chart APIs and scoped reports.
- [x] 4. Finance OEM navigation, evidence and notification bell.
- [x] 5. Financial input/presentation improvements.
- [ ] 6. Native source implemented; builds and functional qualification PAUSED by user.
- [x] 7. Existing programme evidence/sharing integration.
- [x] 8. Controlled replay and actual-data meeting setup.
- [x] 9. Local website tests, walkthrough, performance and evidence; hosted release qualification remains held.
- [x] Additional: opt-in, tenant-scoped automatic EMI email with delivery deduplication.

Ruling: Use existing FastAPI/SQLAlchemy, finance tables, React/Recharts and native adapters; no new service/framework — matches the handoff and credit constraint — new dependencies require an actual missing capability.

Ruling: Build email automation with explicit partner/member configuration and the existing Resend transport; development uses a fake transport — the feature request does not supply recipients or authorize test emails to third parties — real sending stays unconfigured until a recipient opts in and a worker is scheduled.

Ruling: Retain current private/shared planning and programme field allowlists — vehicle visibility is not consent to household or wallet data — some partner charts must explain unavailable prerequisites.

Implementation and verification results will be appended at each milestone. Do not mark the handoff's acceptance checkboxes complete without matching evidence.

The checklist above describes the current website slice. Native acceptance, real provider financial inputs and production activation are separate, uncompleted gates. Checkpoints A/B below are historical; checkpoint C supersedes their running/pending-job statements.

## Implementation checkpoint A

Added canonical tenant/dataset archive, independent source clocks/identities, import runner, generic quality detector, daily materializer and complete-scope history APIs. Added opt-in self-email digest worker and 0028 migration (not applied to production), partner CSV/JSON reports, driver earnings CSV route and Android SAF save module, monthly earnings selection, collapsible web/native bell, OEM workspace/navigation and quality views. No real email sent, no cloud resource created, no push/deploy.

Evidence so far: import/quality/data/energy focused suite 20 passed; import/quality/aggregate/email suite 10 passed; existing finance API plus new aggregate/email 10 passed; driver CSV/alert role checks 2 passed; browser API client 12 passed; frontend TypeScript passed. Counts overlap and must not be summed. Native tests are being repaired for an existing missing local product dependency in the shared node_modules: test command explicitly maps shared source plus app React (including jsx-runtime) rather than installing packages. The first new alert fixture also lacked its required alert_type; corrected.

Actual provider staging is running in session 73604 after a safe checkpoint restart (original session 4060 was stopped). Artifact D:/codex-build/oem-showcase-20261209/history.sqlite; tenant showcase-isolated, dataset provider-20261209-v1. Bajaj 242081 and Euler 241793 rows reconciled. Enabled a bounded 64 MiB SQLite page cache and WAL for the rebuildable archive; resume skips registered deliveries. It does not alter original files. Await full 984459 / 20 reconciliation before publishing with scripts/publish_oem_history.py into a distinct local SQLite database. That publisher has not yet run or been qualified.

Ruling: Canonical source observations/raw-delivery references stay in a tenant-bound local SQLite archive; serving uses existing FinanceDailyMetric indexed projections — no million-row request and no new serving database relation for every signal — hosting/distributed archive storage remains a separate qualification step.

Ruling: Daily projections are explicit as-known-at-reporting-day-close snapshots, built from a bounded prior ten-minute lookback and event/packet cutoff — avoids future-confirmed anomalies changing earlier daily snapshots — sub-day replay and leakage-free backtesting cannot be claimed from these snapshots.

Still required: finish import and publish/independent controls; complete native test/build/save picker qualification; role login/demo provisioning; scope/export/email SQL privilege and migration checks; browser walkthrough; shared planner/programme presentation and genuine qualified graph families; replay controls; source-derived screenshots/performance; final whole-branch review. Do not mark all nine handoff tasks complete: current implementation is an in-progress foundation, not full acceptance.


## Implementation checkpoint B - review repair and local qualification

Actual staging reconciles 984459 rows, 501506 distinct snapshots, 482953 redeliveries, 4178681 signal versions and 20 assets (OEM counts 4/4/2/4/2/4). Seven unresolved profile-field conflicts affect six vehicles. Original files remain outside Git. Raw receipts and private local serving DB live under D:/codex-build/oem-showcase-20261209. No production import, real email or deployment occurred.

Ponytail Ultra reused existing finance storage, worker transport and shared product components. Self-service daily/weekly EMI email settings, dedicated least-privilege mail worker, CSV/JSON partner exports, own-driver CSV/Android SAF save, web/native collapsible bells, OEM navigation, financial graphs, programme presentation and isolated day-close replay are implemented. Native full suite: 155/155 before review repair; native post-repair scope/save/product checks: 12/12. Locked Next16.5.1 build passed before final repair; current web suite 165/165 and current native/web TypeScript checks passed. Actual PostgreSQL0028 forward/worker tests passed; post-review restricted driver history positive/revocation and mail worker tests 2/2. Counts overlap.

One independent read-only review found import-order dependence, decimation bridging gaps, native picker completion permission weakness, missing ordinary-partner email settings, stale replay-export guard, replay polling state mismatch, restricted PG driver history denial, missing raw-reference display and missing forecast clock propagation. Repairs have been made with focused tests; final integrated walkthrough is still underway. Ordinary finance requires Google SSO; local finance browser QA uses a signed test session, and does not claim identity-provider qualification.

Superseding earlier day-snapshot ruling: calendar dates and event/packet cutoff are independent. Materializer appends changed daily revisions at subsequent day-close frames, preserving earlier interpretations, cross-midnight interval allocation and late conflict revisions. Earliest packet references are reconciled independent of file order. Exact historical knowledge timing remains unverified and is not leakage-free backtesting. A complete signal-index reconciliation is running after the review fix; final projection publication must follow it. v5 projections and final screenshots/performance are not yet qualified.

The first latest Android rebuild exhausted memory while Metro used many workers alongside the emulator. Metro is now bounded to two workers. A fresh final build is running. Emulator end-to-end/SAF checks, final source reconciliation/publication and final handover evidence remain open. Production release gates (org log-sink IAM, hosted load, signing/16KB and dependency issues) remain held and are separate from showcase implementation.


## Implementation checkpoint C - website finished locally, native paused

User steering: transparent financial outcomes with inputs/calculation/source, due-date priorities on home, finance research, then explicitly finish website and stop mobile builds. Emulator5590 was stopped; no later native builds/tests or UI work ran. Existing Android source/APKs are preserved and are not functionally signed off.

Final data: all984459 source rows/hash/order qualified; earliest-packet-v2 index,20 assets published at oem-v1:786d29b2cd0e80b39291bf9b / oem-analytics-v6. Final source controls reconcile sixOEMs/20assets/48233.9 eligible observed km. Piaggio unit qualification remains missing; Montra contradiction intervals remain excluded/visible. Exact historical knowledge timing remains unverified. An unused nullable availability column remains only in the rebuildable local archive; code derives availability and does not depend on it.

Added finance-emi-statement immutable snapshots in existing import storage: scoped exact asset/reference resolution, strict monetary/date/record limits, source/as-of/note, preview, expected-revision concurrency rejection, as-known replay cutoff and unresolved-omission carry. Finance home places recorded overdue/today/verification/7day items first, with explicit arithmetic, source knowledge date, owner/follow-up, suggested next step and unknown cases. Actual provider company has no lender statement;3 declared examples remain in the isolated programme company. Attention bell includes payment cases before data-quality cases. CSV template/current-input/report downloads are scoped; reversible versioned cell escaping preserves identifiers while preventing spreadsheet formula evaluation. Email digest contains aggregate payment counts/source date only, with current membership and tenant-bound worker ACLs.

Independent finance reviewer identified Exit→Step failure, physical CSV limit truncation with skipped scaffold rows, and changed identifiers on safe export/reimport. All repaired with focused regressions. Final read-only repair review: Approved for this scope; no new Important/Critical findings. Earlier full showcase review findings and repairs are recorded in checkpoint B. Last React checklist/lint fixed unescaped copy/unused imports; no dependency or framework added. Browser-found scroll focus and badge contrast issues fixed, then inspected views had zero axe violations. Long evidence lists now have bounded keyboard-scrollable regions.

Final evidence under D:/codex-build/oem-showcase-20261209: website-complete-backend.log619passed/100skipped; website-final-tests.log165passed; website-complete-build.log and website-final-types.log passed; website-components-lint.log clean; website-complete-pg.log4passed with real restricted LOGINs; emi-roundtrip-tests.log15passed included in full backend; interactive-qa.json9checks and website-finance-qa.json7checks with no page errors; website-source-controls.json reconciles source/privacy and records20warm reads median397.89/p95491.36ms/max469333bytes. These local analytics timings do not qualify hosted decision/telemetry/realtime thresholds. Counts overlap. Finance browser auth was a locally signed provider QA claim; actual Google SSO unverified.

No live email, production import, merge/push/deploy or new cloud resource. All email preferences exercised in browser QA were returned to disabled. Provider/sender configuration and restricted worker scheduling are still needed to activate digests. Production IAM/load/security/dependency gates remain held. Full supplied handoff/native acceptance is not claimed. Durable current operator guide, source/version receipts, screenshots, R01-R08/graph mapping, limitations and activation steps: docs/analysis/2026-12-09-website-handover.md. Research: docs/analysis/2026-12-09-finance-glassbox-research.md.


## Live Google sign-in and finance walkthrough - 10 December 2026

Real user Google sign-in succeeded on http://localhost:3000. The earlier http://127.0.0.1:18897 origin is not registered with Google and returned origin_mismatch. The project's standard localhost:3000 origin is accepted. A loopback-only HTTP/WebSocket alias (D:/codex-build/oem-showcase-20261209/live-review-proxy.cjs) forwards3000 to the existing18897 development server. The local18896 backend now has GOOGLE_OAUTH_CLIENT_IDS set to the existing public frontend client ID. Token signature/audience/provider checks remain active; no production configuration changed and no synthetic sign-in token was used for this walkthrough. The user completed Google authentication directly, and the authenticated existing admin policy opened the live Finance workspace.

Browser walkthrough showed the3 declared payment cases, opened the notification bell and expanded source/calculation evidence:1000scheduled minus200recorded paid =800. On10December, the9December due-date example correctly becomes Needs verification because its last payment snapshot is9December, rather than inventing a later missed payment. The12December upcoming case remains visible. Real provider financial coverage is still0/20, explicitly unknown. Downloaded live trickee-repayment-attention.csv and trickee-portfolio.csv to E:/C-Drive-Relocated/Downloads; no screenshot gallery was used for this walkthrough.

Small website follow-up: administrators now see a read-only Automatic EMI email reports panel and provider readiness. Personal subscription controls remain restricted to finance members; the actual admin browser has no Save email preference button. Existing finance-member self-service is retained. Visible state: Email delivery awaits provider and scheduled worker setup. No subscription was enabled and no email was sent. Focused two-component ESLint and TypeScript checks passed (live-email-panel-lint.log and live-email-panel-types.log). Browser confirmed admin status visible and subscribe-button count0. Mobile remains paused; production release gates remain held.


## EMI demo login - 10 December 2026

Actual app email/password login is available at http://localhost:3000/emi-demo and linked from Login. The dedicated Finance demo account opens the real dashboard with payment examples; it is limited to the two showcase companies, blocked outside explicit local SQLite demo mode, and has no admin/operational authority. Requested Google Finance account also provisioned locally. Browser verified real demo sign-in, member email controls, expanded calculation and CSV download. Backend18focused tests and frontend lint/types passed. See docs/analysis/2026-12-10-emi-demo-login.md. Credentials are outside Git. No live email, production deployment or mobile work.
