# Running costs, driving score and insurance estimates - 10 December 2026

## Authorised implementation

User requested clear operational costs, numeric driving scores out of100 and score-linked insurance/programme projections with the same expandable calculation experience as EMI. Existing finance pages/cards were extended. No new dependencies, migrations, tests executed, mobile builds, source push, deployment, real emails or insurance transactions.

## Running costs

Preserved the existing correct economics and clarified labels and export evidence. Gross charges minus platform fees equals payout. Payout minus consumed battery-energy acquisition cost and work expenses equals earnings before EMI, income tax and depreciation. Cash after work purchases instead subtracts charging purchases once, without also subtracting consumed energy. EMI funding targets, purchase-time costs and household spending remain separate. Purchase-time insurance already in the vehicle loan is not added to daily expenses or duplicated as another financed charge.

Daily detail/CSV now explicitly identify included fees, consumed energy and other running expenses, excluded financing/personal items and the cash/profit basis. Existing receipt categories and immutable values are preserved; an unitemised driver-declared expense is labelled as such rather than invented as a paid repair or bill. No new maintenance reserve is claimed as cash spent.

## Driving score v1

Shared pure calculator: app/services/driving_score.py, version driving-smoothness-v1. Score =100 - min(60,braking events per moving hour*12) - min(40,acceleration events per moving hour*8), rounded to one decimal after paise-like rounding of displayed penalties. Bands:80-100Smooth;60-79.9Normal;below60Harsh. This is a pilot smoothness indicator, not an accident probability or insurer-calibrated rating. Necessary emergency braking is not evidence of misconduct. Energy-use/archetype labels, current draw, temperature and manual style selections are not mapped into invented safety scores.

At least one hour of qualified moving exposure and a qualifying trip are needed. Non-finite/negative/incomplete evidence stays unscored. Existing driver programme aggregation supplies attributed qualified speed-event exposure, retaining scope, consent, pending-work and as-of boundaries. A score is withheld for unknown historical processing coverage, pending corrections or under80% qualified trip coverage. Existing supported insurer rules still control real programme proposed premiums; the new display score does not grant insurer approval or rewrite those rules. No operational hold is cleared by a score.

Finance demo: each existing declared programme profile supplies8-12 qualifying trips and explicit braking/acceleration counts. New labelled exposure assumptions:12 moving minutes per trip over3days. These are separate from the masked provider history and the Kochi business-trip examples. All20accounts receive a computed example without modifying provider mappings, trip postings, insurer decisions or wallets. Scores are visible on vehicle cards, Usage, insurance queue/details and qualified driver web programme evidence. Private rewards are not added to shared fields.

## Insurance calculator

Shared Decimal estimator: app/services/finance_insurance_estimate.py, rule demo-own-damage-score-v1. Declared defaults:90% of vehicle base price as insured value,3% annual own-damage rate,0%NCB without claim evidence; third-party allowance6500cargo/4500passenger; personal accident1000; add-ons1200cargo/800passenger; assumed tax18%. All policy amounts and dates are editable what-if assumptions, not insurer/statutory quotes. Seeded vehicle price references/limitations carry through from the EMI estimator.

At least10qualifying trips,3driving days and a qualified score:80+ gives10% own-damage discount,60+ gives5%,below60gets0%. No surcharge or actual reward is assigned. NCB is applied to base own damage first; driving discount applies to the remaining own damage only. Third-party/PA/add-ons are not discounted. Assumed tax is recalculated on the resulting subtotal. Annual/monthly-equivalent/renewal dates and saving vs the same terms without driving discount are explicit. Monthly equivalent is budgeting, not an insurer-approved instalment or an extra daily deduction.

Reference: IRDAI circular IRDAI/NL/CIR/Motor/136/07/2022,5July2022, mirrored by InvestIndia: https://static.investindia.gov.in/s3fs-public/2022-07/NL%20Circular%20signed.pdf . It introduces Pay How You Drive concepts for Motor Own Damage; it does not prove availability or pricing of a product for these commercial vehicles. All tiers/rates remain declared demo assumptions pending insurer agreement.

POST /finance/dealer/insurance-estimate checks finance scope/asset ownership, rejects client-supplied score or extra fields, validates bounded money/rates/dates and reuses the account score/evidence on the server. It changes no policy, dues, reward or operational decision. Insurer decisions remain separate. CSV includes terms, evidence, deductions, tiers, rule version, source/assumption limits and cost treatment. EMI and insurance reuse one CSV escaping/downloading helper.

## Local delivery and verification

Backend restarted with existing private environment preserved; source files synced to D:/codex-build/oem-showcase-web. Changes remain local/uncommitted above3026086. Final static Python AST, full frontend tsc --noEmit --incremental false, targeted ESLint and diff whitespace checks passed. The final typecheck caught a shared programme value-union issue; object filtering corrected it and the full no-emit check then passed. No test runner or build was executed. Regression cases authored for score/exposure/bounds, own-damage-only discounts, NCB sequencing, exposure gates, dates, scope and cost separation, but test execution remains paused.

Actual local login and browser view showed20insurance accounts,12eligible for programme review and examples across Smooth/Normal/Harsh. Example73.3/100Normal:9trips/108moving minutes,2braking+3acceleration events,13.33deduction each; no discount because10tripsrequired. Another Normal example:23264.88annual baseline ->22614.94illustrative annual premium. Smooth84example:20082.42->18817.58. The expanded calculation showed all editable terms, arithmetic, comparison chart and CSV control. Daily receipts showed1694.16earnings beforeEMI vs1675.11cash after charging purchases and the explicit exclusion/anti-duplication explanation.

No automated, load or mobile tests/builds resumed. What-if submission/download-file verification and broad responsive/accessibility acceptance remain unrun under the user's hold. Existing production release, hosted load, email consent and actual insurer-product/underwriting agreements remain external gates.
