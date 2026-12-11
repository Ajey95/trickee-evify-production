# Finance dataset and synthetic evidence separation — 11 December 2026

The local finance website now distinguishes provider vehicle history from synthetic customer/financial examples across all20accounts and six manufacturers. The fix does not change the supplied dataset, seeded transactions or repayment statements.

## Findings and source boundaries

- Both Montra accounts had positive reported movement with a flat odometer. Some remaining stationary intervals produced aggregate0km even while the odometer was flagged suspect. That zero was not reliable evidence of no driving.
- Four Piaggio accounts have no qualified distance because source units/evidence remain unconfirmed. Their missing distance must not be replaced with seeded work kilometres.
- The other14accounts have positive qualified observed distance. Those totals are unchanged and remain partial interval evidence rather than complete trip histories.
- All20accounts use synthetic named customers, repayments, earnings, trips, driving exposure, insurance examples and EMI planning inputs. These were never supplied as actual driver income by the provider dataset.

Provider history is26October–6December2026. The forecast baseline is27synthetic workdays in the lookback13November–9December2026; current financial reporting date is11December2026. The two timelines remain explicit. No inferred connection or verified human attribution is fabricated.

## Implemented

- Shared history calculations reject a suspect zero while retaining a genuine healthy stationary zero. The same quality gate applies to account/OEM/portfolio totals, daily heatmaps, cumulative distance, charts and CSV exports. Positive qualified intervals remain available with a partial warning where relevant.
- Read-time interpretation handles previously stored projections without rewriting them. New projection calculation version is`oem-analytics-v8`; oldv6/v7records are supported. Interpretation version`distance-evidence-v1` is included in the scope fingerprint and CSV.
- Every synthetic forecast badge says`Demo:`including on-track, tight, projected-gap and needs-data outcomes. Its calculation identifies synthetic workdays, reserves and work assumptions; forecasts explicitly do not verify repayment capacity.
- Account data exposes per-domain evidence provenance and unverified driver attribution. The workspace source notice explains that dataset vehicle readings are separate from synthetic finances.
- Payment schedules identify synthetic demo payments on every account; payment alerts use a Demo prefix. Real lender-statement titles are unaffected and tested.
- Driving score and insurance illustrations identify synthetic exposure, separate from dataset driving. Forecast/insurance CSVs identify their synthetic inputs and approval limitations.
- An all-unknown distance distribution renders no eligible values rather than six zero-valued histogram bins. Montra heatmap cells and cumulative distances remain unknown, rather than invented zeroes.

## All20accounts

Dataset distance below refers to the provider period; synthetic work distance is the separate December demo subtotal. A difference between these periods/sources is not reconciled by overwriting either source.

| Account | Demo customer | Manufacturer / vehicle | Dataset before | Dataset after | Synthetic December work | EMI badge |
|---|---|---|---:|---:|---:|---|
| TF-1001 | Asha R. | euler / ckiv000000405 | 2,479.4 km | 2,479.4 km | 990.0 km | Demo: projected gap |
| TF-1002 | Ravi K. | piaggio / ckiv000000518 | Needs verification | Needs verification | 933.0 km | Demo: projected gap |
| TF-1003 | Meena S. | piaggio / ckiv000000725 | Needs verification | Needs verification | 876.0 km | Demo: on track |
| TF-1004 | Imran A. | mahindra / ckiv000001287 | 1,615.0 km | 1,615.0 km | 759.0 km | Demo: projected gap |
| TF-1005 | Priya M. | piaggio / ckiv000001346 | Needs verification | Needs verification | 702.0 km | Demo: projected gap |
| TF-1006 | Sandeep P. | euler / ckiv000001374 | 2,170.1 km | 2,170.1 km | 765.0 km | Demo: projected gap |
| TF-1007 | Neha V. | bajaj / ckiv000001432 | 1,041.0 km | 1,041.0 km | 828.0 km | Demo: projected gap |
| TF-1008 | Karthik R. | montra / ckiv000001493 | 0.0 km | Needs verification | 891.0 km | Demo: on track |
| TF-1009 | Lakshmi D. | mahindra / ckiv000001691 | 1,322.0 km | 1,322.0 km | 954.0 km | Demo: needs data |
| TF-1010 | Arjun N. | piaggio / ckiv000001710 | Needs verification | Needs verification | 957.0 km | Demo: projected gap |
| TF-1011 | Divya S. | bajaj / ckiv000001804 | 177.0 km | 177.0 km | 900.0 km | Demo: projected gap |
| TF-1012 | Rahul B. | euler / ckiv000001968 | 4,779.6 km | 4,779.6 km | 843.0 km | Demo: projected gap |
| TF-1013 | Anita J. | montra / ckiv000002198 | 0.0 km | Needs verification | 726.0 km | Demo: projected gap |
| TF-1014 | Farhan K. | bajaj / ckiv000002217 | 5,886.0 km | 5,886.0 km | 729.0 km | Demo: projected gap |
| TF-1015 | Kavya M. | mahindra / ckiv000002466 | 3,629.0 km | 3,629.0 km | 792.0 km | Demo: projected gap |
| TF-1016 | Naveen R. | bajaj / ckiv000002742 | 2,973.0 km | 2,973.0 km | 855.0 km | Demo: projected gap |
| TF-1017 | Pooja S. | mahindra / ckiv000003175 | 8,204.2 km | 8,204.2 km | 918.0 km | Demo: projected gap |
| TF-1018 | Vijay T. | euler / ckiv000003338 | 1,814.0 km | 1,814.0 km | 981.0 km | Demo: projected gap |
| TF-1019 | Rekha A. | jsa / ckiv000003668 | 6,130.2 km | 6,130.2 km | 924.0 km | Demo: on track |
| TF-1020 | Sanjay P. | jsa / ckiv000003677 | 6,013.5 km | 6,013.5 km | 867.0 km | Demo: projected gap |

## Karthik example

TF-1008/ckiv000001493now shows **Dataset distance: Needs verification**, **Demo driving66/100**, and **Demo: On track**. The Usage screen explains that the distance sensor is unchanged during reported movement.

His12January2027target stays INR12,789.69. The synthetic calculation remains reserve INR1,500 + projected allocation INR19,488.58 − earlier obligations INR0 − other commitments INR250 = INR20,738.58; lower/base/higher INR18,914.80/20,738.58/22,258.95. Those assumptions support an illustrative on-track outcome; they do not establish real earnings or actual repayment ability. The expanded UI and downloaded forecast show27synthetic demo workdays, not dataset-observed paid trips.

## Preserved records and verification

Repayment revision remains5,`c5ad57f2-6eff-5341-bcb3-b5c00570d73c`. No new statement or payment was created. All20payment schedules, balances, loan assumptions, earnings and forecast arithmetic match the same-cutoff before snapshot. The JSA1paid/1never-paid and Piaggio2paid/2never-paid recorded-schedule examples remain intact. Prices,23percent reducing balance,36months and20percent down remain unchanged.

Before browser sign-in, all72database tables matched the snapshot. After browser qualification,71business/source tables still match; the security-event table contains9normal demo login/export audit additions, with every prior event preserved. Telemetry, stored projections, receipts, expenses, identities, memberships and all other companies were not mutated.

- Final focused backend run:63passed. After versioning the corrected interpreter and refining source metadata,20affected backend tests passed again; these overlap with the63and are not83distinct tests.
- Frontend regressions:5passed. TypeScript no-emit and ESLint for all touched frontend components/types passed. Tests cover synthetic versus real forecast labels, genuine zero versus suspect zero, daily/trace/CSV agreement, an unknown histogram, immutable prior projections, repayment revisions/idempotency and forecast earlier-obligation reserves.
- Actual browser: all20account pages and all6OEMportfolios checked. Every account identifies synthetic payments and qualifies its forecast. Karthik’s Usage, expanded forecast, insurance score and notification bell were inspected.
- Six actual OEM history downloads cover20accounts. The6unknown distances remain empty with explicit status/reason/version; the other14match their original dataset amounts. Karthik forecast and insurance CSVs identify synthetic source evidence. The final Montra download confirms the servedv8/v1interpretation.
- Only existing local API and Next development preview were restarted with their prior environment/command. The development server stalled during HMR; its restart restored the working preview. No source-package install, cache deletion or cloud deployment was required.

## Remaining limits

The provider needs to clarify Montra odometer behaviour, Piaggio distance units and other pre-existing quality findings before those become trustworthy distance evidence. Actual earnings, payment confirmations, driving exposure and driver identity require real attributed sources; synthetic examples remain useful only as demonstrations. The existing Google localhost origin error remains; isolated password demo sign-in works. No mobile APK, public build, cloud deployment, email sending, load qualification or model retraining was part of this correction.

Private before/after snapshots and rendered/download evidence: `C:/Users/AJEYA/.codex/qa/evidence-clashes-1211`. Machine receipt: `docs/qualification/2026-12-11/finance-evidence-separation.json`. Local Montra page: http://localhost:3000/finance/oems/montra?partner_id=dealer-finance-demo .
