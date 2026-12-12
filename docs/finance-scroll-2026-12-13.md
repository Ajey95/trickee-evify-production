# Finance account prominence and scrolling — 13 December 2026

Objective: show account counts prominently, monetary amounts in smaller text, and replace Finance table pagination with continuous vertical scrolling and fixed column headings. Baseline: deployed application `b9f2d857aee77d385a219708a242f8e6a911e230`; implementation branch `codex/finance-scroll-cards-1213` starts at its documentation successor `84ef2a7`.

## Changes

- Portfolio and OEM summary cards place account counts in the primary 26–32 px figure and keep existing currency amounts in the secondary 12–13 px text. Count and amount retain the same status scope, cutoff and links.
- Payments-received account count is an additive `summary_counts.collected` response field. It counts distinct account IDs with a positive reconciled amount included in the existing collection calculation, using the same posted-date month and reporting cutoff. Multiple instalments do not count an account twice. Unsupported/missing collection evidence remains null, rather than an invented zero. Financial sums, evidence labels and source records are unchanged.
- Accounts, daily earnings (all 42 selected days), day-level account breakdowns, earnings by account, shared plans, insurance, chart values and data-review items expose every matching row without Next/Previous controls. OEM vehicle cards also scroll continuously.
- Shared table containers scroll vertically up to 65vh / 32rem; top column cells stay sticky with an opaque theme background. Wide tables retain horizontal scrolling. Activity heatmaps retain every date and a sticky vehicle-name column. Focusable containers support keyboard scrolling.
- Calculation/EMI tables and non-scenario earnings tables use the same scrolling/header behavior. Source explanations, chart zoom, account actions, CSV controls, filters, navigation and role boundaries remain.
- Charging cost cards render eight at a time and append another eight on scroll. Server-backed recorded-insurance reviews append 25-row API pages with cancellation, duplicate guards, retry, company/date isolation and in-place refresh of already-visible pages. This avoids rendering every detailed cost card at initial load.
- The unused, unrouted LegacyPortfolio component remains unchanged. No dependencies, database schema, seeds, financial terms, payment histories or raw datasets are changed.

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
