# Dataset-aligned finance demo — 11 December 2026

Implemented and reseeded only the isolated local dealer-finance-demo. All 20 vehicles now use one daily activity, trip, earnings, battery, charging and expense ledger. The raw provider dataset and existing price/loan/insurance inputs are preserved. No cloud deployment, mobile build, email or real lender mutation was performed.

## Dates and immutable revisions

Reporting timestamp: 2026-12-11T10:03:29.086018+00:00 (11 December 2026 IST). Provider evidence ends 6 December 2026; its original as-of remains visible, rather than being refreshed by the seed. The selected audit period is 26 October–6 December (42 days per vehicle). The full new work ledger covers 11 October–10 December (61 days per vehicle): 1,220 appended earnings revisions.

Alignment version `dataset-demo-work-v1`, immutable ingest manifest `d85af211-8767-56bf-99e7-4665b214f8a8`. Repayment statement revision 5 remains `c5ad57f2-6eff-5341-bcb3-b5c00570d73c`; all previous statements, payments and earnings revisions remain untouched. Repeating the same seed returned `already_present` with no new revisions.

## What stays fixed

The existing vehicle-model listing URLs, original check dates, assumed purchase cities and price components remain exact. Existing 23% annual reducing-balance interest, 36-month tenure and 20% down-payment assumptions and calculated EMI schedules are unchanged. Insurance insured values, base rates, cover amounts, tax, effective date, reference URLs and programme rules are unchanged. Source catalogue and loan calculator files were not edited. All 20 complete calculated loan results and policy terms were compared before/after.

Published references do not certify these vehicles’ actual purchase prices or insurance offers. Existing city/variant conflicts and assumed allowances remain visible. The IRDAI reference supports the possibility of driving-related add-ons; it does not approve these illustrative discount tiers or commercial-vehicle premiums. This task did not revalidate current internet prices or renew old source-check dates.

## One calculation flow

Qualified provider distance is retained to 0.01 km. Healthy stationary zero remains zero. Missing/invalid distance stays unknown in the dataset view and exports; its contribution to observed distance is not presented as a measured zero. Estimated distance fills missing activity using the same vehicle’s weekday median (where sufficient), own qualified-day median, sampled mean speed times observed span (capped at eight hours), class-peer median or an explicitly declared fallback. Positive days with very low signal coverage may be filled to a typical day; the added component is separate.

Illustrated trips partition each aligned day exactly. Existing demo fare assumptions remain ₹22/km gross, ₹3/km fees and ₹2/km other work allowances. Payout = gross − fees. Operating earnings = payout − consumed battery acquisition cost − other work allowances. Cash surplus = payout − charging purchases − other work allowances. EMI/insurance purchase costs are not deducted again. Trip and expense rounding uses an exact residual so the displayed totals reconcile.

The battery’s closing energy and acquisition value carry to the next day. Charging losses affect purchased wall energy; regen reduces trip energy once. Purchases add delivered energy and cost; weighted acquisition cost values consumption. No free daily battery reset, negative inventory, overcharging or day overflow is accepted. The existing 8.4 kWh demonstration capacity, engineering factors and regen assumptions remain illustrative rather than measured per-model calibration.

Kochi endpoints and charging hubs are explicitly illustrated locations chosen to use the existing applicable ANERT tariff catalogue. Masked provider GPS does not prove those trips, station visits, fares or named driver attribution. Original vehicle purchase-city references remain separate. No synthetic bill or receipt is represented as a genuine payment.

Account details, Earnings, Costs and both date-filtered CSV flows use the same latest daily revisions. Forecasts separately use the latest 28 days, including healthy zero-work days, and reserve earlier unpaid instalments once; settled instalments are excluded. Historical playback does not gain later alignment metadata. Current demo cash is explicitly a dated assumption, not a bank balance. Insurance uses aligned estimated exposure and original assumed event rates under the unchanged programme rules. Illustrative premiums may consequently change without changing policy inputs. Capacity and missing-evidence gates remain active.

## Selected-period portfolio totals

| Metric | Before | After |
|---|---:|---:|
| Estimated payout (₹) | 1509360.00 | 1251802.46 |
| Operating earnings (₹) | 1288304.43 | 1067061.45 |
| Qualified dataset km | preserved | 48233.90 |
| Explicit estimated km | reconciled | 17650.44 |
| Aligned total km | reconciled | 65884.34 |
| Illustrated trips | independently seeded before | 5887 |
| Charging cash estimate (₹) | independently seeded before | 52837.73 |

A zero in the qualified-distance contribution below can mean no usable observed distance; it is not a claim the vehicle drove zero. Account/day views and CSVs retain the availability flag and show missing observed evidence separately.

## All 20 accounts: distance and earnings

All money is INR, for 26 October–6 December 2026. Income remains estimated even where daily distance is observed.

| Account / customer / OEM | Dataset km | Estimated km | Aligned km | Payout before → after | Operating earnings before → after |
|---|---:|---:|---:|---:|---:|
| TF-1001 · Asha R. · euler | 2479.38 | 314.65 | 2794.03 | 75297.00 → 53086.57 | 64251.02 → 45690.74 |
| TF-1002 · Ravi K. · piaggio | 0.00 | 1051.36 | 1051.36 | 76323.00 → 19975.84 | 65201.74 → 17015.79 |
| TF-1003 · Meena S. · piaggio | 0.00 | 3430.10 | 3430.10 | 76209.00 → 65171.90 | 64762.40 → 55973.31 |
| TF-1004 · Imran A. · mahindra | 1615.00 | 100.00 | 1715.00 | 73815.00 → 32585.00 | 63429.08 → 27950.68 |
| TF-1005 · Priya M. · piaggio | 0.00 | 3665.07 | 3665.07 | 74841.00 → 69636.33 | 63875.20 → 59991.73 |
| TF-1006 · Sandeep P. · euler | 2170.10 | 803.23 | 2973.33 | 75867.00 → 56493.27 | 64160.76 → 48250.08 |
| TF-1007 · Neha V. · bajaj | 1041.00 | 187.50 | 1228.50 | 74613.00 → 23341.50 | 64064.68 → 19914.54 |
| TF-1008 · Karthik R. · montra | 0.00 | 2367.54 | 2367.54 | 75639.00 → 44983.26 | 64633.73 → 38577.83 |
| TF-1009 · Lakshmi D. · mahindra | 1322.00 | 0.00 | 1322.00 | 76665.00 → 25118.00 | 65012.71 → 21418.47 |
| TF-1010 · Arjun N. · piaggio | 0.00 | 1432.27 | 1432.27 | 75411.00 → 27213.13 | 64698.14 → 23295.59 |
| TF-1011 · Divya S. · bajaj | 177.00 | 81.00 | 258.00 | 76437.00 → 4902.00 | 65151.84 → 4179.85 |
| TF-1012 · Rahul B. · euler | 4779.56 | 0.00 | 4779.56 | 75183.00 → 90811.64 | 63952.83 → 77273.48 |
| TF-1013 · Anita J. · montra | 0.00 | 2069.36 | 2069.36 | 73929.00 → 39317.84 | 63374.69 → 33658.92 |
| TF-1014 · Farhan K. · bajaj | 5886.00 | 423.00 | 6309.00 | 74955.00 → 119871.00 | 64031.16 → 101693.27 |
| TF-1015 · Kavya M. · mahindra | 3629.00 | 0.00 | 3629.00 | 75981.00 → 68951.00 | 64446.25 → 59251.67 |
| TF-1016 · Naveen R. · bajaj | 2973.00 | 745.04 | 3718.04 | 74727.00 → 70642.76 | 64036.56 → 60296.60 |
| TF-1017 · Pooja S. · mahindra | 8204.20 | 0.00 | 8204.20 | 75753.00 → 155879.80 | 64655.18 → 131578.97 |
| TF-1018 · Vijay T. · euler | 1813.96 | 68.32 | 1882.28 | 76779.00 → 35763.32 | 65176.13 → 30623.93 |
| TF-1019 · Rekha A. · jsa | 6130.20 | 554.05 | 6684.25 | 75525.00 → 127000.75 | 64851.57 → 107682.18 |
| TF-1020 · Sanjay P. · jsa | 6013.50 | 357.95 | 6371.45 | 75411.00 → 121057.55 | 64538.76 → 102743.82 |

## All 20 accounts: unchanged EMI and recomputed outcomes

Insurance figures are illustrative annual premiums under unchanged terms, not issued policies. Forecast state changes are expected consequences of the reconciled work inputs.

| Account / source vehicle | Unchanged EMI (₹) | Next outlook due | Outlook before → after | Base funds after earlier obligations (₹) | Premium before → after (₹) |
|---|---:|---|---|---:|---:|
| TF-1001 · ckiv000000405 | 13625.82 | 2027-01-05 | projected_gap → projected_gap | -10166.96 | 23647.20 → 22309.08 |
| TF-1002 · ckiv000000518 | 11241.30 | 2027-01-06 | projected_gap → projected_gap | 3312.50 | 21193.98 → 20647.58 |
| TF-1003 · ckiv000000725 | 11241.30 | 2027-01-07 | on_track → on_track | 12196.29 | 20647.58 → 20647.58 |
| TF-1004 · ckiv000001287 | 13254.21 | 2027-01-08 | projected_gap → projected_gap | -4209.77 | 22614.94 → 22614.94 |
| TF-1005 · ckiv000001346 | 11241.30 | 2027-01-09 | projected_gap → projected_gap | -24861.66 | 20101.18 → 20101.18 |
| TF-1006 · ckiv000001374 | 13625.82 | 2027-01-10 | projected_gap → projected_gap | -4577.26 | 23647.20 → 22978.14 |
| TF-1007 · ckiv000001432 | 14400.02 | 2027-01-11 | projected_gap → projected_gap | -9718.30 | 24443.70 → 23734.82 |
| TF-1008 · ckiv000001493 | 12789.69 | 2027-01-12 | on_track → tight | 14733.49 | 19450.00 → 19450.00 |
| TF-1009 · ckiv000001691 | 13254.21 | 2027-01-13 | needs_data → needs_data | -8523.22 | 22614.94 → 22614.94 |
| TF-1010 · ckiv000001710 | 11210.34 | 2027-01-14 | projected_gap → projected_gap | -26832.19 | 17355.20 → 17355.20 |
| TF-1011 · ckiv000001804 | 14400.02 | 2027-01-15 | projected_gap → projected_gap | -8263.66 | 24443.70 → 23734.82 |
| TF-1012 · ckiv000001968 | 11705.82 | 2027-01-16 | projected_gap → on_track | 15238.68 | 18935.46 → 18935.46 |
| TF-1013 · ckiv000002198 | 12820.66 | 2027-01-05 | projected_gap → projected_gap | -4017.26 | 18817.58 → 18817.58 |
| TF-1014 · ckiv000002217 | 12356.24 | 2027-01-06 | projected_gap → needs_data | 2476.99 | 19026.36 → 19026.36 |
| TF-1015 · ckiv000002466 | 11953.56 | 2027-01-07 | projected_gap → projected_gap | 3430.49 | 18602.52 → 18602.52 |
| TF-1016 · ckiv000002742 | 14400.02 | 2027-01-08 | projected_gap → projected_gap | 2226.18 | 24443.70 → 23734.82 |
| TF-1017 · ckiv000003175 | 11922.59 | 2027-01-09 | projected_gap → needs_data | 3651.06 | 19190.34 → 18602.52 |
| TF-1018 · ckiv000003338 | 13656.79 | 2027-01-10 | projected_gap → projected_gap | 6988.34 | 22978.14 → 22978.14 |
| TF-1019 · ckiv000003668 | 8268.40 | 2027-01-11 | on_track → needs_data | 27548.53 | 15000.75 → 15000.75 |
| TF-1020 · ckiv000003677 | 8268.40 | 2027-01-12 | projected_gap → needs_data | 9474.80 | 15000.75 → 15000.75 |

## Karthik / Montra example

On 6 December, qualified odometer distance remains unavailable. The source mean speed 9.5792 km/h × capped eight hours gives an explicitly estimated 76.63 km, partitioned into seven illustrative trips. Gross ₹1,685.86 − fees ₹229.89 = payout ₹1,455.97. Consumed battery cost ₹48.07 and other allowances ₹153.26 yield operating earnings ₹1,254.64. Charging purchases ₹47.43 yield cash surplus ₹1,255.28; the difference is battery inventory valuation. The next EMI remains ₹12,789.69 due 12 January 2027. Base funds ₹14,733.49 exceed it, but the lower scenario does not, so the forecast now says Demo: Tight.

Some JSA examples now abstain (`needs_data`) because their high observed work exceeds the original declared daily capacity. The implementation preserves this guard rather than raising capacity to force a favourable conclusion. Unknown repayment evidence elsewhere remains unknown; only the previously reconciled JSA/Piaggio statement examples have their confirmed synthetic states.

## Verification performed

- Failing tests preceded the activity reconciliation, zero-work forecast and selected-date cost fixes. The focused backend suite passed 63 tests. Final affected rerun passed 19; final alignment suite passed six (overlapping earlier tests). Eight focused frontend regressions, full no-emit TypeScript and changed-component ESLint passed. These are focused checks, not a full release/load or mobile qualification.
- Disposable-copy audit passed before the actual local seed. Both audits checked all 1,220 days for trip sums, fees, payout, expenses, energy consumption, chronological battery quantity/value carry and cash. All 20 daily detail/CSV projections and latest-day charge summaries reconciled. Earlier unpaid balances were reserved once; repayment statements and calculated loans compared unchanged.
- Authenticated live HTTP checked all 20 accounts, loan/policy inputs, same selected date interval and all 656 charging records; cost JSON, CSV and the daily ledger each total ₹52,837.73. Eight actual browser-downloaded day CSVs were independently reconciled, including healthy zero and missing observed evidence.
- Rendered Work pages were inspected for all 20 accounts. Aggregate Earnings and the final Costs page showed matching selected dates/totals. Karthik’s rendered Finance page showed Tight, the unchanged EMI and the new funding range. Twenty rendered account text captures, eight browser CSVs and the authenticated cost CSV are retained privately. Bulk browser downloads hit an automation interruption after eight; remaining daily CSV arithmetic was verified server-side, not falsely reported as 20 browser downloads.
- Before/after database hashes: 68 of 72 tables unchanged. Only targeted asset work_alignment metadata, appended earnings, one ingest manifest and ordinary security/audit events changed. Existing rows in append-only tables are unchanged. All other companies, identities, memberships, telemetry and source projections remain untouched. Before documentation updates, 162 pre-existing dirty files were byte-for-byte preserved; only intended finance files changed. `git diff --check` passed.

## Evidence and use

Machine receipt: [dataset-aligned-finance-demo.json](../qualification/2026-12-11/dataset-aligned-finance-demo.json). Private audit directory: `C:/Users/AJEYA/.codex/qa/dataset-alignment-1211`; it contains a consistent before.sqlite backup, source/tree hashes, before/after JSON, preservation checks and logs. No credentials are included in this report or receipt.

Local website: http://localhost:3000/emi-demo. Reseed command, from production/backend with the existing local demo environment: `python scripts/seed_dataset_aligned_demo.py --help`; use the existing isolated demo SQLite database. The script rejects cloud/non-SQLite/non-demo execution and refuses to overwrite real charging reports. No live email, production lender decision or release-readiness claim follows from these synthetic demonstrations.
