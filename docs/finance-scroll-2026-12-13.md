# Finance account prominence and scrolling — 13 December 2026

Objective: show account counts prominently, monetary amounts in smaller text, and replace Finance table pagination with continuous vertical scrolling and fixed column headings. Baseline: deployed application `b9f2d857aee77d385a219708a242f8e6a911e230`; implementation branch `codex/finance-scroll-cards-1213` starts at its documentation successor `84ef2a7`.

## Changes

- Portfolio and OEM summary cards place account counts in the primary 26–32 px figure and keep existing currency amounts in the secondary 12–13 px text. Count and amount retain the same status scope, cutoff and links.
- Payments-received account count is an additive `summary_counts.collected` response field. It counts distinct account IDs with a positive reconciled amount included in the existing collection calculation, using the same posted-date month and reporting cutoff. Multiple instalments do not count an account twice. Unsupported/missing collection evidence remains null, rather than an invented zero. Financial sums, evidence labels and source records are unchanged.
- Accounts, daily earnings (all 42 selected days), day-level account breakdowns, earnings by account, shared plans, insurance, chart values and data-review items expose every matching row without Next/Previous controls. OEM vehicle cards also scroll continuously.
- Shared table containers scroll vertically up to 65vh / 32rem; top column cells stay sticky with an opaque theme background. Wide tables retain horizontal scrolling. Activity heatmaps retain every date and a sticky vehicle-name column. Focusable containers support keyboard scrolling.
- Calculation/EMI tables and non-scenario earnings tables use the same scrolling/header behavior. Source explanations, chart zoom, account actions, CSV controls, filters, navigation and role boundaries remain.
- Charging cost cards render eight at a time and append another eight on scroll. Server-backed recorded-insurance reviews append 25-row API pages with cancellation, duplicate guards, retry, company/date isolation and in-place refresh of already-visible pages. This avoids rendering every detailed cost card at initial load.
- The initial release left the unused LegacyPortfolio component unchanged; the follow-up below removes its remaining pagination too. No dependencies, database schema, seeds, financial terms, payment histories or raw datasets are changed.

## Qualification

- 76 general frontend checks (including five new scroll/card cases), 56 Fleet checks, and 40 focused Finance/EMI/forecast backend checks pass.
- New checks cover account-first card values, all client rows/dates, searches, graph-value expansion, server scroll loading/retry/deduplication, company switching, refresh retention and preserved charging edit actions.
- Candidate PostgreSQL Finance response equals the previous production response after removing the one additive count field. Received-account count is eight for the retained reporting period. The complete 80-row repayment CSV downloaded from the rendered candidate equals the existing production export, including amounts, dates, provenance and scope.
- Rendered candidate checks pass for portfolio, all accounts, earnings, shared plans, insurance, Piaggio and Montra pages, charging cards and an account repayment schedule. Actual measurements show fixed headings at the scroll container top after scrolling to the bottom; heatmaps without vertical overflow retain their four-pixel cell spacing. Desktop widths 1440/1280 and mobile 390, light/dark layouts, and absence of page overflow were checked. All 20 account rows and all 42 daily rows remain reachable; charging cards append 8 → 16 on scroll. No page, console or API errors or unexpected writes occurred.

## Release checkpoint

Candidate backend: `trickee-backend-financescroll1213`, image `sha256:bae9ddd487293dd576a05fc878f7a2f41f386338af3bc0c0df4944977e56881b`, staged without production traffic. All 186 existing API paths/methods remain. Final production build, TypeScript and targeted ESLint checks pass. The complete Cloud Run runtime specification matches `trickee-backend-weekplan1212` except for the image. Desktop and mobile checks also confirm all 13 EMI explanation rows remain present and their column headings stay fixed. Live rollout verification follows below.

Existing held hosted load testing, email sending and mobile releases remain paused. Original source dates, financial reporting cutoff, assumed-payment provenance and geography uncertainty remain unchanged.

## Defect-focused review

Reviewed every active caller of the removed pagination helper, all replaced slices, null/zero count behavior, per-account deduplication and payment dates, source/tenant keys, cancellation and retry, stale background responses, long-list rendering, keyboard scrolling, light/dark heading contrast, chart state, calculation explanations, exports and preserved editing controls. No unresolved critical/high finding remains. Existing unrelated dependency/deprecation warnings and the pre-existing unused-variable lint warning in ChargingCosts remain; no dependency upgrade or unrelated cleanup was performed.

## Live production qualification

Application commit `2eeb4c984d762f1af9804a8320c2abaae0c02589` is deployed through Vercel `dpl_6gvTitdqkGKgJPMbiVH3m2mD5ipJ`, READY on both `www.trickee.co.in` and `trickee.co.in`. Cloud Run `trickee-backend-financescroll1213` receives 100% traffic from the qualified image. The original checkout, unrelated work, prior deployment revisions and stored records remain intact.

The live Finance API again equals the pre-change data except for the additive received-account count. Live card counts are 9 overdue, 2 due today, 4 next-seven-day and 8 with received payments, all using the retained reporting cutoff. Live browser checks pass across the portfolio, accounts, earnings, shared plans, insurance, Piaggio/Montra activity, charging cards and account repayment history. Thirteen table/layout measurements confirm fixed column headings, scrolling, complete rows and no viewport overflow. Desktop/mobile and light/dark checks pass; page, console and API errors and unexpected writes are zero. All 42 daily rows and all 20 account rows are reachable; charging cards append on scroll. The actual downloaded live repayment CSV matches the candidate and pre-change production export exactly: 80 rows, with unchanged monetary values, dates, scope and evidence fields.

First-ready observation in the live authenticated browser: 9.8 seconds including application/authentication/history loading. This is a single-user observation, not a hosted-load or no-lag guarantee. No held hosted load test, email sending, mobile release, seeding or migration was performed.

Rollback: restore Vercel `dpl_B9eaaCQXYVFpHhMR9Np1EWEK3A97` first, then return backend traffic to `trickee-backend-weekplan1212`. There is no schema or data rollback.

Checks run: `python -m pytest tests/test_finance_dealer.py tests/test_finance_emi.py tests/test_finance_forecast.py tests/test_finance_emi_explanation.py tests/test_demo_repayment_examples.py -q`; frontend `npm test` (76), `npm run test:fleet` (56), `tsc --noEmit`, targeted ESLint, and `next build --webpack` under Node 24. Existing unrelated deprecation warnings remain. Local QA servers were stopped after candidate checks.

Additional live mobile overview check: four summary cards and six OEM cards remain within a 390 px viewport. Primary count font is 26 px and secondary amount font is 13 px; no page overflow.

## Follow-up: every Finance table

A second source audit found no remaining pagination buttons on active Finance routes, but found Next/Previous controls in the retained legacy portfolio component. That table now uses the same focusable vertical scroll frame and fixed headings, appends API pages on scroll, keeps already-loaded rows during network failures, supports retry and refresh, deduplicates assets, and cancels old company/date requests. Graph summaries explicitly describe loaded assets. Export, source details, empty states and account links remain.

Seven focused scroll tests (including two new legacy cases) and all 78 general frontend tests pass; TypeScript and targeted lint pass. The new cases cover retained rows, retry, repeated scroll events, background refresh, pagination removal and a pending previous-company response. No financial service, API contract, stored record or calculation is changed by this follow-up.

### Follow-up production verification

Application commit `f85bdf8b715da3fa6551aaa1d14b55ec90e03ccd` is deployed through Vercel `dpl_EaKHDR5U9UwvgwGR76JfVwzKBqXW`, READY on both Trickee domains. The backend remains `trickee-backend-financescroll1213`; this release changes only the frontend. Production build, TypeScript, targeted lint, all 78 general frontend tests and seven focused scroll tests pass. A source audit finds no remaining Finance Next/Previous pagination controls. The legacy component is currently unrouted, so its API pagination behavior is covered by component checks rather than a claimed live route visit.

Fresh live browser checks pass across portfolio, accounts, earnings, shared plans, insurance, Piaggio/Montra activity, charging costs and an account repayment schedule. Thirteen scroll/header measurements pass, including 390 px mobile, desktop, and light/dark layouts. All 20 accounts and 42 daily rows remain available; charging cards append 8 → 16. The actual downloaded 80-row repayment CSV equals both the previous live and candidate exports, including amounts, dates and evidence fields. The completed run has zero page, console or API errors and zero unexpected writes. First-ready observation was 8.19 seconds; no load/performance guarantee is inferred. An initial browser attempt reached sign-in; the existing session was subsequently valid on both auth endpoints and the complete rerun passed without an authentication code or access change.

Rollback for this frontend-only follow-up: restore Vercel `dpl_6gvTitdqkGKgJPMbiVH3m2mD5ipJ`. No backend, database, source dataset, financial history, migration, mobile release, message sending or held hosted-load test was changed or run.
