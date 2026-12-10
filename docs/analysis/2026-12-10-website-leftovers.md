# Finance website leftovers — 10 December 2026

Website changes implemented and verified locally on branch `codex/voice-pilot-integration`, baseline `78ff65b`. Mobile remains paused. The actual website is running at http://localhost:3000; the signed-in Finance demo is open in the in-app browser. This is not production release approval.

## Requirement mapping

| Requirement | Implemented result | Remaining boundary |
|---|---|---|
| G05 efficiency | Vehicle Usage and expanded day detail show qualifying discharge-window Wh/km, net battery and wall equivalents, with 5 km / 5 SOC-point rules and a clicked values table. | Declared demo model; no unqualified OEM measurement is invented. |
| G07/G08 charging | Chronological trip/charging battery chart and AC/DC duration-by-stop bars on an IST numeric time axis. | Demo start/end, type, battery stock and losses are explicitly declared. Real provider histories retain input prerequisites. |
| G11 cash to due dates | Work & range → EMI plan & graphs: 31-day closing-cash path, dated opening cash, settlement delay, prior obligations, EMI due and cash reconciliation, plus authenticated CSV. | Opening cash must match date/currency. Unknown, missing or incomparable EMI propagates unknown cash. No bank settlement or driver household disclosure is claimed. |
| G20 exact gaps | Vehicle Data: six original-clock interval bins, field selector, exact counts and distribution-day coverage. | Within local days; duplicate clocks and overnight intervals excluded. Older v6 metrics remain readable, with no fabricated histogram. |
| Seeded graph examples | All 20 isolated dealer accounts have chart inputs and current v7 provider-history copies. The separate source company retains its 20 histories. | Existing immutable v6 records remain; no raw reingestion or invented borrower figures enter the provider company. |
| Location tariff discovery | Finance and driver costing forms expose a lazy catalogue with named central Kochi and Thiruvananthapuram reference areas, reviewed ANERT retail prices, source/date and links. | Bounded reference rectangles and ANERT only. No live station, connector, access or worldwide tariff guarantee. Driver-reported costs remain available elsewhere. |
| Automatic finance email | Previous closed day/week preview, current-member delivery history, frozen retry payload/recipient/provider, send-only Gmail adapter and tenant-scoped worker. | Preview sends nothing. Actual delivery awaits mailbox OAuth and qualified deployment. Provider acceptance is not proof of inbox delivery. |
| GCP operation | Gmail API enabled in existing project. Reviewable immutable-image Cloud Run job, scoped Secret Manager references, optional Cloud SQL attachment and hourly OAuth Scheduler commands. | No worker/scheduler deployed or activated. One-time mailbox consent, exact restricted DB role/connection, secrets and controlled release are still required. See the sender activation guide. |
| Prior load failure | Reproduced full ORM hydration in the live-map historical-zone query; selected only its five required columns, retaining scope/time/order/row cap and zone results. | Regression reduced 101 loaded Telemetry ORM objects to at most one. This is not a hosted latency or 100-subscriber qualification pass. |

Cash subtracts charging purchases and other work costs once. Operating earnings continue to subtract consumed energy instead. A negative projected balance is a funding gap, not available credit. The scenario repeats the seven most recent recorded days' average on calendar days, with that assumption visible on click. Paid foreign-currency obligations do not cause conversion; unpaid foreign-currency amounts cannot produce false coverage.

## Verification

- Final backend: **667 passed, 100 skipped** (`pytest -q`, 301 seconds). Skips remain explicitly unqualified; these are runner test cases, not production end-to-end passes.
- Actual isolated PostgreSQL: **3 passed**, including worker isolation, raw mail-payload invisibility to ordinary finance serving access, own-member delivery history, statement access and revoked driver-history assignment.
- Frontend core/contracts/public-page/new graph and company-switch tests: **180 passed**. Production Next build/type checking and all nine changed-component ESLint checks passed using Node24.
- One fresh whole-change reviewer. Eight focused regressions first failed; PostgreSQL independently demonstrated the raw mail-snapshot read leak before its ACL fix. The single fix pass closed important cash-date/currency/totals, v6 compatibility/seed sync, retry migration/privacy, readiness and subscriber fairness findings. Full suites passed afterward.
- Website-proxy API: 20 accounts; cash states 10 shortfall / 6 covered / 4 needs review (all labelled scenarios); 31-row cash CSV; selected day five trips/two charges; exact signal histograms; preview-only email; zero delivery-row changes; foreign company rejected403.
- Browser access initially failed, then recovered. Real demo sign-in, urgent cards, email preview with amounts/dates/actions, empty history, repayment and cash CSV downloads, clicked cash calculation, Usage energy charts and Data histogram verified. Bell expanded/collapsed. Keyboard focus reached the energy chart. At 390px, cash charts rendered with document width382px, without page overflow. Viewport reset and signed-in Portfolio left open. This was representative verification, not a complete WCAG audit.

Local evidence: `D:/codex-build/oem-showcase-20261209/leftovers-*.log` and JSON summaries. Browser downloads: `E:/C-Drive-Relocated/Downloads/repayments (1).csv` and `cash-scenario.csv`. Credentials, private demo database/backup and source archive remain outside Git. Current API session54832 and web16575 serve this code through the existing localhost3000 proxy.

## Activation and release gates

1. **Email:** the current Resend sender returned403 on its official simulated recipient. Gmail API is enabled, but it has no mailbox permission. A sender must grant `gmail.send` offline OAuth and its five scoped secrets must be provisioned. Then qualify a manually executed worker for one authorised test member before activating hourly scheduling. No real finance email or subscription activation occurred. [GCP activation guide](2026-12-10-gcp-finance-email.md).
2. **Hosted load:** original decision p90≤100ms/p95≤200ms, ingestion p95≤200ms and capture-to-client p95≤1s gates are unchanged. The retained100-vehicle run failed with latency, errors, missing updates and zero positive route coverage. No paid hosted stack was recreated in this task. Its qualification remains open.
3. **Privacy/release:** organisation153384967636 log-sink inventory remains blocked by unavailable admin access/export. Do not enable private query/sharing compatibility or bypass this gate. The controlled migration from legacy0018, runtime roles, deployment triggers, exact-digest security dispositions/scans and served-version checks remain required by the retained release review.
4. **Current readbacks:** GCP reports backend ready revision `trickee-backend-charging1208b`; this finance source was not deployed. PR12 remains OPEN against main; recorded Pilot CI checks are from9December and do not cover these unpublished changes. GitGuardian still reports FAILURE on that older PR state. No main merge/push/promotion was performed.

Minor review notes deferred: the provisioning preview omits the new batch INSERT in its displayed write summary (actual grants are tested); the tariff catalogue can retain a prior transient error after a successful reopen; a truly absent signal's distribution message can suggest an older projection. These do not change money, data authority or the qualified test results. They remain polish follow-ups rather than silently closed findings.

Primary tariff sources: [ANERT retail fee order](https://www.anert.gov.in/assets/web_user/images/notices/291094.pdf), [municipal ANERT location inventory](https://tmc.lsgkerala.gov.in/index.php/en/page/anert-charging-station). Gmail and Scheduler references are linked in the activation guide.
