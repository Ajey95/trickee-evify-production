# Vehicle-based EMI estimates - 10 December 2026

## Authorised scope and design

User requested 23% interest and permitted other assumptions using the existing vehicles. Extended the current account cards/Finance tab: compact estimate, on-click terms and calculation, principal chart, amortisation table and estimate CSV. A shared Decimal calculator serves the demo seeder and scoped preview endpoint; no new dependencies or database migration. Separate arbitrary demo payments were replaced by coherent price-based synthetic examples; genuine lender schedules remain authoritative.

## Defaults and provenance

23% nominal annual interest with monthly reducing balance; 36 months; down payment 20% of the assumed on-road price. Processing allowance 2% of the resulting principal, paid upfront. No additional financed fees. Cargo insurance/body allowances: INR12000/5000; passenger: INR10000/3000. Registration/other allowance: INR3000 Delhi, INR4000 Kanpur. These are illustrative allowances, not statutory tax rates or insurer quotes. Base listings retain their published tax/offer basis; no extra subsidy deducted. Recorded operating region is explicitly only an assumed purchase city. Refinance-labelled vehicles are new-purchase illustrations, not reconstructions of their old loans.

Variant conflicts are retained. A labelled comparable/candidate is chosen for the estimate, without changing provider identity claims. Source URLs, checked date, historical/city mismatch limits and assumptions appear on click and in the estimate CSV. Some references are historical; no account has a verified current invoice.

| Assumed model | Assumed purchase city | On-road INR | Principal INR | EMI INR/month | Price reference |
|---|---|---:|---:|---:|---|
| Bajaj GoGo P7012 | Delhi | 399003.00 | 319202.40 | 12356.24 | [Reference](https://www.bajajauto.com/three-wheelers/gogo/gogo-P70) |
| Bajaj Maxima XL Cargo E-TEC 12.0 | Delhi | 465000.00 | 372000.00 | 14400.02 | [Reference](https://trucks.cardekho.com/en/trucks/bajaj/maxima-xl-cargo-e-tec-12-0/price-in-pune) |
| Euler HiLoad DV | Delhi | 440000.00 | 352000.00 | 13625.82 | [Reference](https://www.91trucks.com/auto-rickshaws/euler-motors/hi-load/price-in-new-delhi) |
| Euler HiLoad DV | Kanpur | 441000.00 | 352800.00 | 13656.79 | [Reference](https://www.91trucks.com/auto-rickshaws/euler-motors/hi-load/price-in-new-delhi) |
| Euler NEO HiCity | Kanpur | 378000.00 | 302400.00 | 11705.82 | [Reference](https://commercialbhp.com/three-wheeler/euler) |
| JSA NV Passenger Electric | Kanpur | 267000.00 | 213600.00 | 8268.40 | [Reference](https://www.91trucks.com/auto-rickshaws/jsa/electric) |
| Mahindra Treo Plus | Delhi | 385000.00 | 308000.00 | 11922.59 | [Reference](https://www.mahindradadamotors.com/new-trucks.html?type=Auto+Rickshaw%2C3+Wheeler) |
| Mahindra Treo Plus | Kanpur | 386000.00 | 308800.00 | 11953.56 | [Reference](https://www.mahindradadamotors.com/new-trucks.html?type=Auto+Rickshaw%2C3+Wheeler) |
| Mahindra Zor Grand | Delhi | 428000.00 | 342400.00 | 13254.21 | [Reference](https://www.mahindradadamotors.com/new-trucks.html?type=Auto+Rickshaw%2C3+Wheeler) |
| Montra Super Auto | Delhi | 413000.00 | 330400.00 | 12789.69 | [Reference](https://www.montraelectric.com/press-release/montra-electric-launches-new-super-auto-variant-redefining-performance-and-rider-confidence-in-indias-electric-three-wheeler-segment) |
| Montra Super Auto | Kanpur | 414000.00 | 331200.00 | 12820.66 | [Reference](https://www.montraelectric.com/press-release/montra-electric-launches-new-super-auto-variant-redefining-performance-and-rider-confidence-in-indias-electric-three-wheeler-segment) |
| Piaggio Ape E-City FX NE Max | Delhi | 362000.00 | 289600.00 | 11210.34 | [Reference](https://opinionexpress.in/epaper-upload/delhi-english-edition-2023-10-27.pdf) |
| Piaggio Ape E-Xtra FX Max | Delhi | 363000.00 | 290400.00 | 11241.30 | [Reference](https://trucks.tractorjunction.com/en/piaggio-truck/ape-e-xtra-fx-max/price/bhagalpur) |

Formula: EMI = P*r*(1+r)^n / ((1+r)^n-1), where r=annual percent/1200. At zero interest use P/n. Monthly interest rounds to paise; the final payment clears rounding residue. Total outlay = actual scheduled repayments + down payment + upfront fees. Financed fees are included in P once. This is not fee-inclusive APR. Calculation reference: https://www.hdfc.bank.in/car-loan/emi-calculator.

## Data boundaries and local delivery

Existing local demo was upgraded using scripts/seed_vehicle_emi.py: 20 accounts, 80 instalments; immutable statement revision 497253db-cf3d-541b-b4de-bfd785368aaa. Prior snapshots remain, with a private pre-change mapping/statement receipt at C:/Users/AJEYA/.codex/qa/trickee-load-1210/vehicle-emi-before.json. Only declared dealer-demo-history assets in dealer-finance-demo can be upgraded; real lender provenance is rejected. Synthetic payment fractions, dates and statuses retained, amounts rescaled and new provenance recorded. Workdays, vehicle telemetry/history and other companies untouched by the upgrade.

POST /finance/dealer/loan-estimate requires finance scope and asset ownership, validates money/rate/tenure and computes without saving or changing alerts. Editing is an explicit unsaved what-if. Estimate CSV includes all entered terms and reference limitations; formula-leading cells are escaped. Other reports/alerts/planning consume the revised synthetic statement automatically.

Changed frontend files copied to D:/codex-build/oem-showcase-web; existing local API restarted with its private environment preserved. Source changes remain local/uncommitted above 3026086; no push, deployment or automatic CI run. Local website: http://localhost:3000/emi-demo.

## Verification and remaining hold

Python AST syntax, relay JSON parse, full frontend tsc --noEmit --incremental false and git diff --check passed. Actual local login/portfolio/account view showed the new amounts, 23%/36-month card and expanded breakdown/chart/CSV control. No automated tests, load tests, mobile build or production build executed. Regression cases for amortisation, zero interest, fees, validation/conflicts and scoped read-only preview are written but intentionally unrun. Interactive what-if submission, CSV file contents and broad responsive/accessibility regressions await resumed tests. Source prices are illustrative references, not verified current local quotes. Hosted/release/email gates remain held as described in the paused checkpoint.
