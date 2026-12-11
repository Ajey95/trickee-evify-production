# Finance website remake — 10 December 2026

## Working product

The actual application runs at http://localhost:3000/finance; demo entry is /emi-demo. Finance has a compact top navigation and no sidebar. The opening uses four financial cards, urgent accounts, six dynamically discovered OEM cards and portfolio graph views. OEM cards open vehicle cards, then an account with Finance, Work & range, Usage, Battery & service, Insurance & rewards, Carbon and Data tabs. Work has separate Daily earnings, EMI plan & graphs and Range by route views. Calculation and source panels open on click.

Source worktree: E:/vab-downloads/trickeeomen/trickee-evify-production/.worktrees/finance-partner, branch codex/voice-pilot-integration, baseline 8c455f8. The original dirty checkout is untouched. This is local website work, not a production promotion.

## Data and accounting

`dealer-finance-demo` / Trickee Finance Demo is separate from `showcase-isolated` (actual provider history without manufactured finances) and the older `isolated-programme-demo` fixture. It contains copies of the 20 qualified vehicle history projections, 80 declared instalments and 1,200 distinct example workdays. Each workday has five declared trip receipts and two charging receipts: 6,000 trips and 2,400 charging stops across the full 60-day seed. Earnings revisions are immutable; the new receipt revision does not overwrite old facts. Seeding is date/version-idempotent.

Daily flow: charged fare − fees = payout; payout − consumed-energy cost − other work costs = operating net. Cash after work purchases deducts charging purchases instead of consumed energy. It never deducts both in one basis. Costs are allocated to trips by distance and disclosed. Demo purchases include 1 kWh of additional stored energy, explaining the difference between consumed energy and purchased energy.

Live API example for 9 December: five trips, INR1,430 charged, fees195, payout1,235, consumed energy195, other costs130, operating net910. Charging purchases235 make work cash surplus870. The daily CSV has all five trip references, both charging receipts, expenses, totals and goal calculations. Neha V. independently reconciles 2,288 charges −312 fees −312 consumed energy −208 other costs =1,456 operating net; cash after352 charging purchases is1,416. The declared1,700 contribution goal leaves244,17.4km or1 similar trip within130km declared capacity; the separate EMI portion is840/day (4,200 over5days). Another observed account (Asha R.) reconciles 2,684 −366 fees −366 consumed energy −244 expenses =1,708; cash after406 charging purchases is1,668.

Daily target = larger of the declared company contribution goal and remaining EMI / remaining days (minimum divisor one). It is a current planning comparison against a completed day, not a reconstruction of the goal originally known on that day. Gap, contribution/km, average trip contribution and declared daily capacity explain the additional-work suggestion. Unknown repayments produce an unknown target. An excessive target calls for repayment-plan review; actual settled cash/earmarks are required to confirm payment ability. Private household budgets and wallets are not exposed.

Account total due stays unknown if any active obligation is unresolved. Selected-instalment scheduled/paid/balance are separate from the total due. Queue counts match account filters; KPI counts separately count accounts with each statement status. Money totals use Decimal on the server. Earnings revisions are selected as known at the cutoff, before currency/status/local-month filtering; cancelled/corrected rows do not resurrect old values. Forecast dates anchor to the planning cutoff, preserving the gap after last recorded work.

## Voice-note coverage

| Requirement | Finance website result |
|---|---|
| R01 Range/route | Three explicitly declared route scenarios; selection changes estimated range/arrival charge; numeric basis opens on click. No synthetic road map or current-driving authority. |
| R02 Funding km | Contribution/km, EMI balance, required work, daily receipt arithmetic and extra-work calculation; private driver goals remain private. |
| R03 Revised targets | Current recorded work/revisions drive weekly work, capacity, earnings and the daily target comparison. Forecast assumptions and cutoff are disclosed. |
| R04 Affordability | Covered/tight/shortfall/unknown planning states; plain due-date queue, uncertainty and capacity checks. No bounce probability. |
| R05 Insurance/rewards | Demo policy criteria and premium arithmetic, qualifying trips/events and programme history; actual insurer plans/reviews remain accessible for ordinary assets. No invented issued wallet money. |
| R06 Battery/service | Reported temperature, SOH/cycles, automatic source issues, separately declared service history and last-service + interval = due-date calculation. No service action clears safety holds. |
| R07 Carbon | Signed fuel comparator less electricity emissions, cumulative trend, component bars and clicked factors. Missing energy keeps totals/points unknown. No issued credits/sale proceeds. |
| R08 OEM analytics | Portfolio → OEM → vehicle/account cards, all authorised vehicles, complete-scope summaries, exports and source detail. |

## Graph location and qualification

| Family | Location / supported boundary |
|---|---|
| G01 | Portfolio/OEM Activity and vehicle Usage: vehicle-day heatmap, seven-day paging, day/vehicle links and unknown cells. |
| G02 | Vehicle Usage: weekday/hour moving-observation share, counts and denominator; not hours worked. |
| G03 | Activity/Usage: eligible partial-day distance distribution and vehicle comparison. Mixed/small samples are not OEM rankings; matched-peer statistics remain unqualified. |
| G04 | Usage: eligible distance and SOC on numeric local-time axes, shared window and gaps. |
| G05 | Usage input state: qualified aligned discharge windows/charging boundaries/profile required; no fabricated efficiency. |
| G06 | Work → Range: declared scenario rows and arrival-SOC comparison; actual verified road candidates remain in operational Routes. |
| G07/G08 | Usage input state: charging mode semantics and continuous start/end boundaries needed for timeline/session duration. |
| G09 | Daily earnings and EMI graphs: fare/fee/cost/operating-net waterfalls. |
| G10 | EMI graphs: recorded cumulative payouts/net and dashed declared earnings projection; not settled cash. |
| G11 | Explicit prerequisite state: settled opening/closing cash, prior obligations, settlements and permission needed. Company scheduled/received collection chart is separate. |
| G12 | EMI graphs and daily goal: required km versus available work, weekly actual work and additional-work estimate/capacity. |
| G13 | EMI graphs: 80/100/120 percent contribution sensitivity, same capacity; assumptions disclosed, no statistical confidence claim. |
| G14 | Usage: de-duplicated measured-speed observation histogram. No sparse-feed harsh-event inference. |
| G15 | Battery: reported temperature timeline; no unsourced OEM safety threshold. |
| G16 | Battery: reported SOH and charge-cycle histories, no residual-life model. |
| G17/G18 | Carbon: cumulative signed avoided estimate and fuel/grid/difference bars with factors. |
| G19 | Data and portfolio Data coverage: eligibility/presence matrix, source states and full signal table. |
| G20 | Data: largest within-day gap, gaps over ten minutes and clicked source clocks. Full interval gap distributions require a richer qualified projection. |
| G21 | Data/Usage: aligned odometer and independent speed with automatically detected source-issue drilldown. |

Chart values mount lazily in paged tables. Source-point metadata is retained in a clicked source reference when the API permits administrators to receive it. Finance viewers never receive admin-only raw evidence. Ordinary non-history assets retain their recorded telemetry/earnings/insurance path inside the new presentation.

## Notifications, reports and access

The small bell expands/collapses and closes with Escape/outside click. It prioritises dated payment notices (customer/account, unpaid amount, due date, next action); historical data reviews are grouped separately. The badge counts finance alerts instead of hundreds of historical quality rows.

Repayment CSV, vehicle CSV/JSON and receipt-level day CSV use authenticated company/asset scope. Server rechecks membership before export; browser scope/unmount guards prevent a late download after company/account changes. Email preferences are on Reports, daily/weekly opt-in to the approved account recipient. Live readback says sender not connected; no email was sent and no subscription enabled during verification.

## Verification and limits

Latest focused backend run:42 passed (dealer arithmetic/revisions/unknowns/seed/scope, EMI, demo auth, reports, OEM analytics and replay). Frontend:165 tests passed; production build/type checking and changed-component ESLint passed. Review fixes have regression coverage for unknown obligations, missing energy, status counts, as-known cancellation/currency/local dates, forecast anchors, receipt/cash reconciliation and foreign/revoked daily exports.

Browser verified actual sign-in, card flow, route recalculation, daily company → account → five trips/two charging stops/expense receipts, target explanation, actual CSV downloads, email controls, notification text, account Paid2 filter and keyboard ArrowRight tab navigation. Desktop and390px phone checks included card pages, graph views, receipt detail, reports and notifications. Tables/heatmaps scroll within their own containers. No screenshots are used as app navigation and no new reference images were generated.

Artifacts are outside Git at D:/codex-build/oem-showcase-20261209: remake-build.log, remake-web-tests.log, remake-lint.log, dealer-backend-tests-final.log, dealer-receipts-seed.log and daily-api-proof.json. Credentials stay in private files outside Git. Current historical source and seed records are not proof of actual borrower payments, driving eligibility or forecast accuracy.

Mobile builds remain paused. No merge, push, cloud deployment, real mail delivery or production load/security qualification happened here. Prior100-vehicle load failure, organisation-log-sink inventory denial and release/security gates remain held; do not ask again for currently unavailable organisation access.


## 10 December follow-up

The G05/G07/G08/G11 declared demo graphs and exact G20 signal-gap distributions are now implemented; the prior prerequisite states remain appropriate for unsupported real provider evidence. Email now has preview/history and a GCP/Gmail send-only worker path, still awaiting mailbox authorisation and qualified activation. Latest tests and browser evidence supersede the above counts: [website leftovers](2026-12-10-website-leftovers.md).
