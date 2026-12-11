# Finance role remake Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans inline. One fresh whole-change review at the end.

**Goal:** A clean working EMI dealer dashboard with portfolio → OEM cards → vehicle/account details, complete labelled demo records and voice-note coverage.

**Architecture:** Keep Next/FastAPI, existing finance identities, ledgers, projections and access checks. Add a bounded dealer summary over those records; seed a separate Finance demo company with copies of the20 actual historical vehicle projections and coherent synthetic finance/programme inputs. Never mix seeded money with provider tenant records. Finance-specific top navigation replaces the report-like shell. Details are tabs and clicked panels, not home-page paragraphs.

**Tech Stack:** Existing Next16.5.1/React19/Recharts/Lucide, FastAPI/SQLAlchemy and SQLite demonstration; no new dependency, cloud resource or mobile work.

**Spec:** User's10December remake instruction; card flow and R01–R08 in 2026-12-09-emi-oem-driver-showcase-handoff.md; WA0012–0015 transcript. Existing image concepts inform typography/spacing; user's card flow takes precedence over the table-first concept. User explicitly stopped additional reference generation.

## Global constraints

- Actual app, no screenshot gallery or standalone HTML report. Keep working demo login and Google Finance account.
- Portfolio first: four compact financial cards, urgent EMI preview, six dynamic OEM cards, two charts. OEM pages lead to vehicle cards; detail tabs cover finance, work/range, battery/service, insurance/rewards, carbon and evidence.
- Main UI contains labels, values and actions; formula/source panels open only on click. Internal instructions, hashes, role/provisioning implementation notes stay out of the product.
- Demo data gets one clear company badge. Actual financial unknowns stay unknown. Currency, snapshot and privacy boundaries remain intact.
- No sidebar for finance routes; compact top navigation, responsive cards, accessible tables/dialogs and pagination.
- Reuse authenticated exports, member email opt-in and existing consent scopes; do not send real emails or clear safety holds.

## Review focus

- Seed idempotency and separation: no borrower facts or manufactured telemetry in actual provider tenant.
- Monetary reconciliation: account/month/OEM totals, partial/disputed/future payments and current date must agree.
- New summary and downloads reject inactive/cross-company access and do not expose private driver budgets/wallets.
- Card links retain company/date/filter context, full totals do not depend on pagination, async changes do not expose stale company data.
- Voice-note estimates are calculated from labelled demo inputs; they are not default probabilities, insurance approval or issued carbon credits.

## Tasks

- [x] 1. Add bounded finance dealer projection and deterministic isolated seeder. Test totals, scope, idempotency and signed estimates.
- [x] 2. Remake finance shell/home/OEM/vehicle pages with reusable cards/charts/panels. Keep advanced raw evidence behind a click and normal product wording.
- [x] 3. Remake attention/accounts, shared summaries, earnings, recommendations and Reports/email surfaces to match. Preserve existing APIs and privacy controls.
- [x] 4. Seed local demo, sync locked web checkout, run appropriate backend/frontend checks, verify real login → OEM → vehicle plus alerts/calculations/email/CSV at desktop/mobile.
- [x] 5. Fresh whole-change review, fixes, durable source context and local commits. No production promotion.

## Execution ledger

BASE8c455f8. Existing isolated finance-partner worktree clean except supplied untracked handoff, preserved. Implement inline to control credit use. Native remains paused. Ruling: add a third explicitly allowed local dealer-demo tenant instead of overwriting the old private programme fixture or attaching fabricated money to actual provider records. All new20 vehicle entries are linked copies of imported history; financial/scenario data is separately declared.


### Added user requirements during implementation

- Restore the discussed graphs; preserve compact pages with graph views and lazy detail panels.
- Every displayed daily amount must trace through trips/fares/fees, charging between trips, other expenses and operating earnings. Show cash purchases separately from consumed energy to prevent double deduction.
- Explain the current EMI contribution target, remaining gap, estimated additional km/similar trips and declared capacity. Never equate operating earnings with a settled bank balance or guarantee repayment.
- Apply the same glassbox pattern to premium rules, service dates, range, carbon and payment notices. Keep notifications plain, dated and actionable.

Implementation uses the existing ledgers and installed chart stack. Receipt detail is a new immutable revision of explicitly isolated demo workdays; real provider telemetry and private driver budgets are unchanged. One fresh whole-change reviewer plus its focused follow-up found six issues (unknown obligations, account counts, ordinary asset fallback, missing energy, source-point evidence and forecast dates); all were fixed. The final browser check also identified and fixed nested-grid mobile overflow and same-account query-link reset.


Final verification:42 focused backend tests,165 frontend tests, production build/types and changed-component ESLint passed. Browser checked all Finance page categories, ordinary non-history assets/premium history, scoped company switching, the Paid2 queue, actual repayment/vehicle/day CSV and JSON downloads, receipt/goal source panels, premium-rule calculation, phone table/heatmap containment and keyboard tabs. Final same-account alert query opened Finance correctly; insurance review links opened Insurance directly. Left the actual Neha V.9December day breakdown open, including the244/17.4km/one-trip calculation and separate840/day EMI portion. All original production gates remain held; mail is unconfigured, mobile paused and supplied Dec9 handoff remains untracked/preserved.
