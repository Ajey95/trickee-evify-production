# JSA and Piaggio synthetic repayment correction — 11 December 2026

Reporting date: **2026-12-11 (Asia/Kolkata)**. Evidence created at 2026-12-11T08:37:12.807670+00:00 (14:07:12 IST). Source: the current dirty `codex/voice-pilot-integration` worktree, HEAD `3026086`, in `.worktrees/finance-partner`. This is an isolated local demo correction only; hosted/cloud data was not changed.

## Statement and preserved data

Appended immutable **revision 5**, `c5ad57f2-6eff-5341-bcb3-b5c00570d73c`, parent `497253db-cf3d-541b-b4de-bfd785368aaa`. All four earlier revisions remain byte-for-byte unchanged. The complete snapshot contains **20 accounts / 80 instalments**, including 56 unchanged records for the other 14 vehicles, with no unresolved omissions. Their original 10 December evidence date and references are retained per record; this repair does not re-date their evidence.

The local SQLite backup is `C:/Users/AJEYA/.codex/qa/emi-scenarios-1211/before.sqlite`. Comparing all 72 application tables before browser sign-in found 70 unchanged tables, one appended statement, and one normal `finance_admin_access` audit event from the existing importer. All preceding security events and statement rows were unchanged. Of 160 pre-existing dirty/untracked files, 154 unrelated files retain their original SHA256; only the three intended dirty source files and three workspace handoff documents changed. No files were removed, and HEAD remains3026086. No asset mappings, telemetry, earnings, expenses, identities, memberships, other-company rows or loan assumptions changed. Normal subsequent demo login produces its own access audit entries.

## Before and after all six accounts

Each before value below is taken from revision4 at the same reporting cutoff. Before, every selected account had fully paid October and November; December was mixed. January had zero recorded paid. In the new revision every selected payment row is reconciled; no selected pending/disputed row remains. Payments and confirmation references explicitly say synthetic demo.

| Manufacturer / account / vehicle | EMI each month | December before | Corrected history | Current balance after | Overdue after | Due today after | January future, separate |
|---|---:|---|---|---:|---:|---:|---|
| JSA / TF-1019 / ckiv000003668 | INR 8,268.40 | 2026-12-09: paid Needs verification; pending; balance Needs verification | Recorded EMIs due to date fully paid | INR 0.00 | INR 0.00 | INR 0.00 | 2027-01-11: INR 8,268.40, upcoming |
| JSA / TF-1020 / ckiv000003677 | INR 8,268.40 | 2026-12-11: paid Needs verification; disputed; balance Needs verification | No payments in the recorded schedule | INR 24,805.20 | INR 16,536.80 | INR 8,268.40 | 2027-01-12: INR 8,268.40, upcoming |
| Piaggio / TF-1002 / ckiv000000518 | INR 11,241.30 | 2026-12-07: paid INR 0.00; reconciled; balance INR 11,241.30 | Recorded EMIs due to date fully paid | INR 0.00 | INR 0.00 | INR 0.00 | 2027-01-06: INR 11,241.30, upcoming |
| Piaggio / TF-1003 / ckiv000000725 | INR 11,241.30 | 2026-12-06: paid INR 3,747.11; reconciled; balance INR 7,494.19 | Recorded EMIs due to date fully paid | INR 0.00 | INR 0.00 | INR 0.00 | 2027-01-07: INR 11,241.30, upcoming |
| Piaggio / TF-1005 / ckiv000001346 | INR 11,241.30 | 2026-12-10: paid INR 0.00; reconciled; balance INR 11,241.30 | No payments in the recorded schedule | INR 33,723.90 | INR 33,723.90 | INR 0.00 | 2027-01-09: INR 11,241.30, upcoming |
| Piaggio / TF-1010 / ckiv000001710 | INR 11,210.34 | 2026-12-11: paid Needs verification; disputed; balance Needs verification | No payments in the recorded schedule | INR 33,631.02 | INR 22,420.68 | INR 11,210.34 | 2027-01-14: INR 11,210.34, upcoming |

### Exact recorded instalments

All dates are due dates, not invented lender-history dates. The paid scenario settles October–December, including December already due by 11 December. The never-paid scenario has confirmed zero against all four recorded instalments. Future January balances remain unpaid and upcoming.

| Account | Due date | Scheduled (unchanged EMI) | Before paid / evidence | Before outstanding | After paid | After outstanding | After status |
|---|---|---:|---|---:|---:|---:|---|
| TF-1019 | 2026-10-11 | INR 8,268.40 | INR 8,268.40 / reconciled | INR 0.00 | INR 8,268.40 | INR 0.00 | no_balance |
| TF-1019 | 2026-11-11 | INR 8,268.40 | INR 8,268.40 / reconciled | INR 0.00 | INR 8,268.40 | INR 0.00 | no_balance |
| TF-1019 | 2026-12-09 | INR 8,268.40 | Needs verification / pending | Needs verification | INR 8,268.40 | INR 0.00 | no_balance |
| TF-1019 | 2027-01-11 | INR 8,268.40 | INR 0.00 / reconciled | INR 8,268.40 | INR 0.00 | INR 8,268.40 | future |
| TF-1020 | 2026-10-12 | INR 8,268.40 | INR 8,268.40 / reconciled | INR 0.00 | INR 0.00 | INR 8,268.40 | overdue |
| TF-1020 | 2026-11-12 | INR 8,268.40 | INR 8,268.40 / reconciled | INR 0.00 | INR 0.00 | INR 8,268.40 | overdue |
| TF-1020 | 2026-12-11 | INR 8,268.40 | Needs verification / disputed | Needs verification | INR 0.00 | INR 8,268.40 | due_today |
| TF-1020 | 2027-01-12 | INR 8,268.40 | INR 0.00 / reconciled | INR 8,268.40 | INR 0.00 | INR 8,268.40 | future |
| TF-1002 | 2026-10-06 | INR 11,241.30 | INR 11,241.30 / reconciled | INR 0.00 | INR 11,241.30 | INR 0.00 | no_balance |
| TF-1002 | 2026-11-06 | INR 11,241.30 | INR 11,241.30 / reconciled | INR 0.00 | INR 11,241.30 | INR 0.00 | no_balance |
| TF-1002 | 2026-12-07 | INR 11,241.30 | INR 0.00 / reconciled | INR 11,241.30 | INR 11,241.30 | INR 0.00 | no_balance |
| TF-1002 | 2027-01-06 | INR 11,241.30 | INR 0.00 / reconciled | INR 11,241.30 | INR 0.00 | INR 11,241.30 | future |
| TF-1003 | 2026-10-07 | INR 11,241.30 | INR 11,241.30 / reconciled | INR 0.00 | INR 11,241.30 | INR 0.00 | no_balance |
| TF-1003 | 2026-11-07 | INR 11,241.30 | INR 11,241.30 / reconciled | INR 0.00 | INR 11,241.30 | INR 0.00 | no_balance |
| TF-1003 | 2026-12-06 | INR 11,241.30 | INR 3,747.11 / reconciled | INR 7,494.19 | INR 11,241.30 | INR 0.00 | no_balance |
| TF-1003 | 2027-01-07 | INR 11,241.30 | INR 0.00 / reconciled | INR 11,241.30 | INR 0.00 | INR 11,241.30 | future |
| TF-1005 | 2026-10-09 | INR 11,241.30 | INR 11,241.30 / reconciled | INR 0.00 | INR 0.00 | INR 11,241.30 | overdue |
| TF-1005 | 2026-11-09 | INR 11,241.30 | INR 11,241.30 / reconciled | INR 0.00 | INR 0.00 | INR 11,241.30 | overdue |
| TF-1005 | 2026-12-10 | INR 11,241.30 | INR 0.00 / reconciled | INR 11,241.30 | INR 0.00 | INR 11,241.30 | overdue |
| TF-1005 | 2027-01-09 | INR 11,241.30 | INR 0.00 / reconciled | INR 11,241.30 | INR 0.00 | INR 11,241.30 | future |
| TF-1010 | 2026-10-14 | INR 11,210.34 | INR 11,210.34 / reconciled | INR 0.00 | INR 0.00 | INR 11,210.34 | overdue |
| TF-1010 | 2026-11-14 | INR 11,210.34 | INR 11,210.34 / reconciled | INR 0.00 | INR 0.00 | INR 11,210.34 | overdue |
| TF-1010 | 2026-12-11 | INR 11,210.34 | Needs verification / disputed | Needs verification | INR 0.00 | INR 11,210.34 | due_today |
| TF-1010 | 2027-01-14 | INR 11,210.34 | INR 0.00 / reconciled | INR 11,210.34 | INR 0.00 | INR 11,210.34 | future |

## Calculation assumptions and forecast reserves

Existing model-based vehicle assumptions remain unchanged: JSA NV Passenger Electric / Kanpur on-road INR267,000, down INR53,400, principal INR213,600; Piaggio Ape E-Xtra FX Max / Delhi on-road INR363,000, down INR72,600, principal INR290,400; Piaggio Ape E-City FX NE Max / Delhi on-road INR362,000, down INR72,400, principal INR289,600. Each uses **23% annual reducing-balance interest, 36 months and 20% down**. The dedicated seeder recomputes and checks each stored EMI against these existing terms before updating synthetic payment rows. Model prices were preserved, not refreshed from the internet.

| Account | Next forecast target | Earlier balances reserved once |
|---|---|---:|
| TF-1019 | 2027-01-11 | INR 0.00 |
| TF-1020 | 2027-01-12 | INR 24,805.20 |
| TF-1002 | 2027-01-06 | INR 0.00 |
| TF-1003 | 2027-01-07 | INR 0.00 |
| TF-1005 | 2027-01-09 | INR 33,723.90 |
| TF-1010 | 2027-01-14 | INR 33,631.02 |

The JSA TF-1020 rendered explanation and forecast CSV show three earlier balances of INR8,268.40 each, totalling INR24,805.20 once. Its January target of INR8,268.40 is separate. Paid accounts reserve INR0 for earlier settled instalments. Current six-account overdue total is INR72,681.38; due today is INR19,478.74; current total is INR92,160.12. Their January future total is INR61,471.04, excluded from overdue.

## Portfolio and surface agreement

| December portfolio measure (20 vehicles) | Before | After |
|---|---:|---:|
| overdue | INR 90,095.68 | INR 144,041.57 |
| due_today | INR 0.00 | INR 19,478.74 |
| due_soon | INR 54,348.45 | INR 54,348.45 |
| collected | INR 43,809.08 | INR 70,812.97 |
| expected | INR 245,636.51 | INR 245,636.51 |

JSA OEM cards: overdue INR16,536.80, due today INR8,268.40, December received INR8,268.40. Piaggio: overdue INR56,144.58, due today INR11,210.34, December received INR22,482.60. Received is actual synthetic payment posting in December, not all historical payments. Historical paid dates from the existing demo were retained; newly settled December examples post on 11 December. These overrides belong to revision5, leaving historical cutoffs unchanged.

## Verification performed

- 45 distinct focused backend tests passed across EMI statements/access, dealer totals, forecasts, loan calculations and four new scenario regressions. The 44-test run plus the final four scenario tests overlap in three tests. Initial targeted tests failed before implementation, then passed.
- New frontend rendered-markup tests: 2 passed. TypeScript full-project no-emit check and ESLint for both touched frontend files passed.
- Tests cover full settlement, confirmed-zero arrears, future separation (including a December instalment not yet due), old evidence remaining stale, unknown amounts remaining unknown, immutable historical cutoffs, exact import retry and seed idempotency, unchanged other-OEM account payloads, and forecast reserves without settled/double-counted instalments.
- Seeded only local `dealer-finance-demo` in `D:/codex-build/oem-showcase-20261209/showcase.sqlite`, then immediately re-ran the same seeder: `already_present`, same revision, no extra statement/payment or audit event.
- The local API was restarted with its previous environment and command. Only the two changed frontend component files were copied to the existing local development mirror; no cloud service changed.
- Signed in through the existing isolated demo login and checked all six actual rendered account pages. Checked JSA/Piaggio OEM cards and the overall portfolio. The notification bell shows the three zero-paid accounts with exact per-instalment balances/dates and excludes the three settled accounts; January is not overdue.
- Actual browser downloads: the 80-row repayments CSV and four-row TF-1010 account CSV match the immutable statement in amounts, status, receipts, row evidence timestamps and revision. TF-1020 forecast CSV reserves INR24,805.20. JSA vehicle-history CSV remains separately scoped to its two vehicles.
- The unchanged TF-1009 unknown December amount renders **Needs verification** for recorded paid, instalment balance and total balance. Known zero renders **₹0**. Its CSV retains empty unknown amount fields, not zero.

## Repeat and limitations

Run the dedicated `production/backend/scripts/seed_demo_repayments.py --database <existing-local-demo.sqlite>` only with the existing local demo environment. It rejects non-SQLite or production environments, non-demo/lender heads, unexpected target coverage/counts, missing current schedule and changed loan assumptions. Identical inputs on the same explicit reporting date return the existing revision; a legitimately different reporting date is a new dated example, not silent evidence refresh. This correction is deliberately bounded to December2026. Do not use the broad dealer bootstrap to perform this repair.

Only the four recorded instalments are described. “No payments in the recorded schedule” does not assert a complete real loan history or all36 repayments. Existing freshness thresholds remain unchanged; the evidence is not made permanently current. No full build, concurrent load/mobile qualification or cloud deployment was performed. Existing local Google sign-in logs an origin configuration error; the isolated password demo login and requested rendered checks succeeded. No emails were sent and no real lender records were modified.

Machine receipt: `docs/qualification/2026-12-11/jsa-piaggio-repayments.json`. Private detailed evidence and snapshots: `C:/Users/AJEYA/.codex/qa/emi-scenarios-1211`.
