# Website handover - 9 December 2026

The website implementation is ready for local review. Mobile builds and emulator work are paused at the user's request. Production promotion remains held by the existing release gates; this handover does not claim a deployed release.

## Open and review

- Website: http://127.0.0.1:18897/finance
- Local backend: http://127.0.0.1:18896
- Source: `E:/vab-downloads/trickeeomen/trickee-evify-production/.worktrees/finance-partner`, branch `codex/voice-pilot-integration`.
- Source baseline before this work: `92e797c183a647d48d94caf7481ef58f819a2f09`. Use `git log -1` for the resulting local checkpoint.
- Locked frontend build/QA checkout: `D:/codex-build/oem-showcase-web`; Next 16.5.1, Node 24.22.3. Its source mirrors the canonical worktree; dependencies were installed from the lockfile.
- Evidence directory: `D:/codex-build/oem-showcase-20261209`.

Use the local administrator to review statement intake. Finance password login deliberately does not satisfy the existing Google-provider requirement. Finance browser QA used a local signed provider claim; actual Google SSO was not tested. Private local account/session configuration remains outside Git and is not reproduced here. Driver browser checks used actual local password logins. No production authentication rule was weakened.

## What is delivered

The finance start page shows repayment priorities before OEM charts. It separates recorded overdue instalments, today's due dates, verification cases and the next seven days. Each account exposes its scheduled amount, recorded payment, calculation, dated payment knowledge, source, rule/revision, owner, follow-up deadline and suggested human next action. Pending/disputed evidence and stale statements require verification. Missing schedules remain unknown. No default probability is manufactured from vehicle activity.

Administrators can download a company-scoped CSV template, preview a complete statement and append an immutable revision. Source time, reference and correction explanation are required. Concurrent corrections are rejected rather than overwritten. Previously unresolved omissions remain visible with unknown current balances until evidence resolves them. The current-input CSV has versioned, reversible spreadsheet-safe encoding; a financial report is a separate export.

Six OEM cards lead to OEM and vehicle views with dates, filters, full-scope aggregates, activity tables, aligned signal charts, source quality and eligible-distance explanations. Table pagination does not change totals or exports. Large source-issue lists scroll by keyboard. Unknown values remain distinct from zero, and gaps remain visible. Administrators can inspect raw point references; finance/driver responses withhold raw evidence. Driver vehicle-history and earnings CSVs use the current authorised scope.

The small notification bell expands, closes on Escape/outside click and restores keyboard focus. Payment cases come before source-quality cases. Finance receives finance notifications rather than operational alerts. Replay is an isolated historical display, with idempotent commands and an exit control; it cannot authorise current driving or override a safety hold.

Daily/weekly self-email preferences and a dedicated report worker are implemented. The digest includes payment-attention counts and source dates without account or borrower details. It rechecks active membership, records delivery attempts and uses provider idempotency keys. No real email was sent. The provider credentials and production schedule remain unconfigured.

## Data receipt and limitations

Provider archive: `history.sqlite`, tenant `showcase-isolated`, dataset `provider-20261209-v1`:

- 984,459 raw deliveries; 501,506 distinct snapshots; 482,953 redeliveries; 4,178,681 signal versions.
- 20 assets across Bajaj/Euler/JSA/Mahindra/Montra/Piaggio: 4/4/2/4/2/4.
- Seven unresolved profile-field conflicts across six vehicles are retained.
- All original file hashes and per-asset packet order checked in `history.sqlite.order.json`.
- Publication: `showcase.sqlite.publish.json`, projection `oem-v1:786d29b2cd0e80b39291bf9b`, calculation `oem-analytics-v6`, quality-v2; all 20 assets published.
- Complete-scope accepted observed distance: 48,233.9 km from 16 contributing assets. These are eligible intervals, not complete workdays or an OEM ranking.
- Piaggio distance is withheld because its source odometer unit is unconfirmed. Both Montra vehicles remain visible with motion/unchanged-odometer contradictions. Accepted stationary intervals do not prove zero work over excluded periods.
- This Mahindra export's dedicated last-connected field equals packet time in all 232,487 rows. Unknown JSA current and Mahindra energy semantics remain unresolved.
- Historical availability uses each signal time and its earliest export packet. Exact historical ingestion/knowledge timing is unverified; this is not a leakage-free backtest.

The actual OEM tenant contains no lender repayment statement. Its overdue/affordability cards show **not established**. Three explicitly labelled repayment examples exist only in `isolated-programme-demo`, separate from the provider portfolio. They demonstrate an overdue balance of INR 1,000 minus INR 200 = INR 800, a due-today case and an upcoming case. They are not borrower history.

## Verification evidence

| Check | Result | Evidence under the evidence directory |
| --- | --- | --- |
| Full backend | 619 passed, 100 skipped; legacy deprecation warnings retained | `website-complete-backend.log` |
| Full website unit/contract suite | 165 passed | `website-final-tests.log` |
| Production website build and TypeScript | Passed; all 40 pages generated | `website-complete-build.log`, `website-final-types.log` |
| Scoped PostgreSQL migration/worker/driver/EMI access | 4 passed with actual restricted LOGIN roles | `website-complete-pg.log` |
| Financial CSV boundaries/revisions/omissions/round-trip safety | 15 passed; included in full backend count | `emi-roundtrip-tests.log` |
| Browser role journey, bell, opt-in preference, portfolio and own-driver CSV | 9 checks; no page errors or axe violations in inspected vehicle view | `interactive-qa.json` |
| Browser glassbox finance, declared scenarios, CSV intake preview and replay | 7 checks; no page errors; zero axe violations for checked desktop/mobile views | `website-finance-qa.json` |
| Source aggregates, unit exclusions and administrator raw-evidence boundary | Passed | `website-source-controls.json` |
| Independent review | Original findings repaired; final finance repair review approved with no new Important/Critical finding | Execution ledger checkpoint C |

Counts overlap and must not be added together. Skipped backend tests are not passing evidence for unavailable hosted/hardware services. Browser QA used real local APIs without product-response fixtures. The two earlier consent/revocation failures are covered by the passing browser-state/auth suites; source privacy and PostgreSQL revocation checks also pass. This is not an exhaustive WCAG certification.

The local single-client portfolio probe used 20 warm reads: median 397.89 ms, p90 432.85 ms, p95 491.36 ms, maximum 502.70 ms; maximum response 469,333 bytes. This is a large full-portfolio analytics response, not the operational decision or telemetry latency metric. It does not qualify the held hosted 100-vehicle/100-subscription load target.

Screenshots: `website-finance-home-desktop.png`, `website-emi-mobile.png`, `website-admin-statement-preview.png`, `finance-vehicle-mobile.png`, `driver-plan-mobile.png`. Sample exports: `finance-portfolio.csv`, `website-emi-example-report.csv`, `driver-history.csv`. They contain local showcase evidence, not production borrower records.

## Requirement mapping and prerequisite states

| Handoff requirement | Website entry / evidence | Boundary |
| --- | --- | --- |
| R01 range and route changes | Existing Routes/GPS journey; vehicle Operating and range/charging eligibility explanation | Masked historical coordinates cannot supply route alternatives; provider/runtime qualification is separate |
| R02 funding targets | Driver Work plan, daily/weekly required-work and obligation graphs; private workspace calculation evidence | Household goals and cash stay private; only permitted summaries reach finance |
| R03 revisions after actual work | Existing goal/cash-close editors and recalculation; immutable financial statements; historical replay tests | No actual lender payout history is inferred from OEM telemetry |
| R04 explainable EMI attention | Finance home and Needs attention; statement CSV preview/import; explicit dated formula and missing-input cases | No autonomous underwriting, SMA/NPA classification or borrower contact |
| R05 insurance/rewards | Programmes, insurance reviews and driver-consented summaries | Configured evidence/policy and external insurer/fulfilment are required |
| R06 condition/service | Vehicle battery/quality tabs, Programmes service history and source references | Sensor data fault differs from vehicle fault; acknowledgement cannot clear a hold |
| R07 carbon | Programme signed carbon components and calculation evidence | Versioned factors and eligible trips required; issuance/sale are external |
| R08 operational history | Finance home → OEM → vehicle; driver Vehicle history and scoped CSV | No verified real driver attribution is claimed for provider files |

Graph coverage: G01-G04/G14-G16/G19-G21 have direct activity/signal/quality views; G09-G13 use recorded earnings or private/shared planning views subject to the existing contract. G05-G08 explain missing qualified discharge, charging-session, battery-profile or route prerequisites. G17-G18 use the existing programme calculation and component view; no imported-fleet carbon result is invented. Cumulative carbon history requires dated eligible postings and factors rather than fabricated points. The supplied handoff remains the authority for broader pilot acceptance; mobile and external acceptance are not signed off here.

## Operator steps

1. Open Finance and select the actual OEM company. Verify 20 vehicles, six OEMs and financial status unknown. Navigate an OEM → vehicle → Operating/Data quality, and download the filtered report.
2. Select the isolated programme company for declared repayment examples. Expand **Why this appears** and download its report. Keep it separate from actual provider evidence.
3. As a full administrator, open **Import or correct a repayment statement**. Download the scoped template; fill masked account/instalment references, documented dates/amounts and payment verification; provide the statement source, UTC as-of and revision explanation. Preview the exact CSV before import. Use **Download current import CSV** for later complete corrections.
4. For historical OEM playback use Reset → Step/Start → Pause. **Exit replay** restores current review time. Import current statements outside replay. Historical clocks never clear current safety holds.
5. Email activation in a released environment requires migration `0028_finance_reports`, a dedicated tenant-bound PostgreSQL LOGIN provisioned with `scripts.provision_finance_reports` in preview then apply mode, verified sender/provider configuration and a scheduled hourly `python -m app.workers.finance_reports`. Bind `REPORT_WORKER_DATABASE_URL`, `REPORT_WORKER_TENANT` and the exact expected database/schema/login manifest through secret configuration. A current member opts into their own daily/weekly digest. Do not use an owner/API credential as the mail worker. No recurring cloud job was created during this work.

The API is currently running against the local showcase SQLite database. The website uses a dev server with its local `BACKEND_URL`; the production frontend configuration deliberately pins its deployed backend and is unchanged. Do not use `next start` against the local API without an explicit deployment configuration review.

## Remaining release gates

- Organisation 153384967636 logging sink inventory remains inaccessible. The user has already said no admin/export is available; do not repeat that request.
- Hosted realtime/load qualification failed in the preceding release work and must pass before promotion. This local analytics probe does not replace it.
- Container/dependency dispositions, full hosted CI, deployment/served-version verification and production privacy approval remain release work.
- No new production import, merge, GitHub push, deployment, cloud resource or real email occurred in this website phase.
- Android work is paused. Existing source/artifacts are retained; latest functional native walkthrough, SAF, account switching/reconnect and signing/16 KB acceptance are not completed by this handover.

Research rationale and primary-source links: [finance glassbox research](2026-12-09-finance-glassbox-research.md). Research informed the interface; it is not a certification of regulatory compliance.


## Live Google sign-in and finance walkthrough - 10 December 2026

Real user Google sign-in succeeded on http://localhost:3000. The earlier http://127.0.0.1:18897 origin is not registered with Google and returned origin_mismatch. The project's standard localhost:3000 origin is accepted. A loopback-only HTTP/WebSocket alias (D:/codex-build/oem-showcase-20261209/live-review-proxy.cjs) forwards3000 to the existing18897 development server. The local18896 backend now has GOOGLE_OAUTH_CLIENT_IDS set to the existing public frontend client ID. Token signature/audience/provider checks remain active; no production configuration changed and no synthetic sign-in token was used for this walkthrough. The user completed Google authentication directly, and the authenticated existing admin policy opened the live Finance workspace.

Browser walkthrough showed the3 declared payment cases, opened the notification bell and expanded source/calculation evidence:1000scheduled minus200recorded paid =800. On10December, the9December due-date example correctly becomes Needs verification because its last payment snapshot is9December, rather than inventing a later missed payment. The12December upcoming case remains visible. Real provider financial coverage is still0/20, explicitly unknown. Downloaded live trickee-repayment-attention.csv and trickee-portfolio.csv to E:/C-Drive-Relocated/Downloads; no screenshot gallery was used for this walkthrough.

Small website follow-up: administrators now see a read-only Automatic EMI email reports panel and provider readiness. Personal subscription controls remain restricted to finance members; the actual admin browser has no Save email preference button. Existing finance-member self-service is retained. Visible state: Email delivery awaits provider and scheduled worker setup. No subscription was enabled and no email was sent. Focused two-component ESLint and TypeScript checks passed (live-email-panel-lint.log and live-email-panel-types.log). Browser confirmed admin status visible and subscribe-button count0. Mobile remains paused; production release gates remain held.
