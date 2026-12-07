> Deployment update: the backend and website are now live. See `finance-website-release-2026-12-05.md` for verified revisions, migration, live checks and the transition incident. The internal Android APK is now built and startup-tested; see `driver-earnings-android-release-2026-12-07.md` for the artifact and public-release limitations. Real tariff setup remains pending. Earlier checkpoints below are history.

# Driver, finance and admin net earnings — 2026-12-05

## Implemented behavior

The driver app prompts after a successfully completed trip and also exposes **More → Daily earnings**. An enrolled driver classifies a trip as a reported paid ride/delivery, a locality-rate estimate, or unpaid work. Amount entry distinguishes payout after platform fees from gross fare before fees. An unknown fee leaves payout unavailable. Drivers can record work expenses, correct or void them, declare day completeness, and review daily totals, a seven-day trend, energy intensity, recovered energy and logged charging stops.

The finance website exposes **Finance → Daily earnings** with asset/currency/period selection, source counts, payout/net and cost charts, daily completeness, efficiency, tariff provenance and authenticated CSV export. Existing driving metrics and insurance review remain linked and unchanged.

Administrators use **Admin → Finance partner management** to publish reviewed locality/work/vehicle rate cards, assign them to assets, open **Review daily earnings, expenses and trip amounts**, record documented trip corrections, and review day costs/coverage. Financial revisions and action receipts are immutable. A documented income correction retains the saved energy/tariff snapshot. Repeating the same saved command returns its receipt; changing stale values requires refresh. The admin forms retain submission IDs after a failed response, preventing duplicate expenses on retry.

## Calculation and evidence

Operating take-home = payout after platform fees − consumed work-energy cost − other work expenses. This is before EMI and insurance. Charging cash paid is shown separately because it may supply later work; it is never deducted again from consumption-based take-home. Regeneration is included once in net energy; there is no arbitrary good/bad-driver fine or second regen credit.

Energy integration reuses accepted finance telemetry: voltage × signed current × time, excluding plugged-in charging, with explicit current polarity, bounded gaps, at least five samples and 90% interval coverage. Driver-reported energy/cost or a configured vehicle Wh/km model are explicitly labelled alternatives. Comparable efficiency requires observed distance/energy and a configured matching benchmark. Missing data remains unavailable, including Wh/km when any included trip lacks energy or distance.

Amounts remain separated by company-local day, driver owner, currency and source. Recorded bills supersede local estimates once, and corrections back to an older value create a new effective revision. Unclassified work, unknown money/energy or missing day declarations prevent a complete net total. The finance tag, company scopes, current enrollment and historical driver attribution are enforced server-side. Driver queues and cached views are isolated by account; failed or conflicting money submissions are retained for review.

## Configuration and release gates

- No real locality tariffs, electricity prices or vehicle benchmarks have been invented, scraped or published. Admin must supply a dated HTTPS source and publish/assign reviewed cards before local estimates can be used. Card validity covers at most 366 days; publication requires a source review within 90 days.
- Actual automatic provider bill retrieval remains blocked. Manual declarations, admin-reviewed amounts and locality estimates work independently; there is no newly enabled bill-fetching worker.
- At the original implementation checkpoint this branch had not yet been pushed or deployed; the subsequent website/backend release is recorded in the linked release document. Apply additive migration `0017_finance_economics` in the normal backend release before rolling out the updated website/app. Preserve existing secret references, flags and data; there is no production seed.
- SQLite upgrade/downgrade and PostgreSQL DDL/RLS compilation are checked locally. Live PostgreSQL application/concurrency/load qualification remains a release check.
- Company/driver/vehicle mapping and finance enrollment must be configured. Completion events apply to enrolled trips; no historical operational telemetry is automatically exposed to finance roles.
- Binary bill uploads, OCR, platform integrations and insurer premium decisions are outside these two input modes.

## Verification evidence

- Backend: **147 tests passed**, including calculation, migration, ownership, correction cycles, stale revisions, charging cash separation and partial energy coverage. Existing deprecation warnings remain.
- Website: **43 existing tests + 8 contracts + 1 timezone test passed**; typecheck, targeted ESLint and production webpack build passed. The default Turbopack build could not resolve dependencies from the relocated cross-drive temporary output; webpack verified the same source. No application configuration workaround was committed.
- Driver app: **18 tests passed** across queue/account isolation, public release configuration and trip form behavior; TypeScript passed.
- Independent whole-feature review reproduced two calculation defects, both fixed and independently retested; final admin retry changes reviewed without new findings.
- Isolated browser checks exercised actual local APIs for finance desktop/phone layout, charts, CSV, admin integrated review/correction, preserved energy costs and denied finance writes. The lost-response expense retry and duplicate admin-control regressions were reproduced RED and verified GREEN. Admin rate publishing/assignment also passed through the UI. The portable local-only harness is in `docs/qa/`.
- Logs: `C:/Users/AJEYA/.codex/tmp/finance-net-*`. Synthetic fixture, screenshots and browser result: `D:/codex-build/finance-net-qa/`. Build outputs are outside Git. No production identities, telemetry or customer financial records were seeded or changed.

### Final release qualification

The driver Android release JavaScript bundle passed, including its assets, from a matching source snapshot beside the locked dependencies on D:. TypeScript and all 18 app tests passed. No installable APK was produced: native Gradle resolution failed when Maven terminated TLS/HEAD requests, and offline retry could not use those missing repository entries (AGP 8.2.1 and Netty). JDK 17 and an isolated D: cache were used after an initial full-drive failure; dependency files fetched through PowerShell were checksum-verified, but the offline repository metadata gate remained. Logs: `finance-net-android-online.log`, `finance-net-android-final.log`, `finance-net-mobile-bundle.log`.

Retry the normal private Android `assembleRelease` with JDK 17, sufficient drive space and working Gradle repository access before distributing an APK. Physical-device behavior, production migration/deployment and real rate-card configuration remain unperformed. Automatic verified provider collection is still blocked. This is a completed local implementation with explicit release gates, not a claim of live rollout.

Known payout subtotals retain entered trip amounts even if another trip on that day is unclassified; the complete payout/net still stays unavailable. Driver enrollment is rechecked under the financial write lock so a concurrent revocation blocks trip, expense and coverage writes. Both changes have regression coverage.

The isolated browser fixture was cleared after validation: finance companies/assets/statements/expenses/users are all zero, and synthetic session tokens were removed. Proof: `D:/codex-build/finance-net-qa/cleanup-proof.json`. Both local QA servers were stopped; screenshots and result artifacts were retained.
