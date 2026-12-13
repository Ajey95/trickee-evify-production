# Battery forecast consolidation — 14 December 2026

Requested: remove the duplicate Finance battery forecast page, retain its features in Fleet Vehicle Forecasts, preserve financial calculations/data, deploy, and provision the separately supplied email for fleet access.

## Changes

- Finance navigation no longer lists Battery forecast. Existing `/finance/soc5` bookmarks redirect to `/vehicle` rather than a missing page.
- Shared forecast, evidence, zoom and CSV components remain. Fleet Vehicle Forecasts also exposes the former Finance guarded comparison and workspace evaluation to administrators with the existing permission. Evaluation explicitly describes the account-workspace scope; it is not a claim about only the selected vehicle.
- The new read-only `/soc5/vehicles/{vehicle_id}/metrics` route resolves the same canonical account workspace and model service as Finance. Existing comparison permission, fleet ownership, deleted-vehicle, inactive-company and ambiguous-link checks remain. Old Finance APIs are retained for compatibility.
- Comparison data is withdrawn if analysis permission is removed. Disabled/missing evaluation evidence is shown explicitly instead of crashing or inventing metrics. Evaluation remains collapsed/lazy-loaded.
- No energy, EMI, insurance, repayment, tariff or activity calculation changed. Models, original files, financial revision and histories remain unchanged.

## Account provisioning

The requested external account was created using the existing application admin create/approve functions in an atomic transaction, with an audit trail, the existing dataset fleet and `fleet_operator` / `read_only` access. It has no admin capability or financial membership addition. Re-running provisioning verified the same active account without duplicates. All 20 linked dataset account/vehicle access checks passed. This is the existing fleet permission model, not a newly introduced per-vehicle allowlist.

No password, Google identity, application access token or refresh token was manufactured; no email/notification was sent. The owner must complete normal Google sign-in using the supplied address. Their first authenticated sign-in has not been performed on their behalf. The private provisioning receipt contains the email; it is not committed here.

## Validation

- Full backend: **542 passed, one existing PostgreSQL fixture skipped**. New tests verify canonical evaluation scope and deny ordinary operators, missing vehicles, inactive companies and ambiguous account links before model access.
- Frontend: **85 general + 93 Fleet tests passed**, TypeScript passed, targeted ESLint passed. Hosted previews of the final source compiled successfully. Comparison, evaluation scope labels, comparison CSV columns, permission withdrawal and unavailable metrics are covered.
- Nine Finance table before/after fingerprints match exactly: 9,991 rows across assets, batches and daily/earnings records; the other checked tables remain empty. All six original Parquet hashes, sizes and modification timestamps match. Financial service/model/migration source has no diff from the prior release.
- Staged backend health 200; anonymous metrics read 401. All 60 environment entries, service identity, resources, SQL connection and other settings match the prior deployment. Production remained on the earlier revision until these checks passed.

## Versions and rollback

Backend source `01abde870e8bf7e48fff83d2097cac52df2dbf46`, image `asia-south1-docker.pkg.dev/trickee-jaswanth-pilot/trickee/activity-api@sha256:c047312d0a391ad8828f0f479c23debf850be43a2700bcc40b15fee85d7eaf8f`, revision `trickee-backend-forecast1214`. This image overlays only the read-only SOC router on the prior exact image. Build `c4b4cbc2-0185-48e1-91cb-ca5486c19941` succeeded.

Frontend source `f25c3ca052be3dc94b30f8bacc3435e9f70e167d` adds the unavailable-evaluation guard. Branch `codex/fleet-production-1213`. Final preview `dpl_6VeHUcYrwbfT3qADbBpHjpjgjFYn` and production deployment `dpl_7hSraj9X2t8sZdoE5EwCuehZS9fv` are READY; production has both apex and www aliases. Backend `trickee-backend-forecast1214` receives 100% traffic. Later documentation commits do not imply another runtime build.

## Rendered production result

Using the normal signed-in work-account browser, reloading the old Finance bookmark redirects to Fleet. Finance navigation now contains Portfolio, Accounts, Earnings, Costs, Shared plans, Insurance and Reports; Battery forecast link count is zero. Portfolio remains 20 vehicles / six OEMs, and the four summary amounts match the prior view.

Fleet Euler ckiv000000405 retains measured SOC 61.92%, five-minute prediction 61.63%, dated planning SOC 61.17%, range 65.06km and 10km arrival SOC 54.07%. Enabling comparison shows guarded SOC 61.48% and measured matched target 61.82%. The evaluation disclosure loads actual workspace results (16 scored forecasts), retains per-OEM metrics and residual chart, and states its workspace scope. Chart zoom changes 11 points to six and reset works. Forecast CSV control, hourly battery chart and activity details remain. Fresh Finance-to-Fleet navigation succeeded without retry; final browser errors were empty.

The first cold dataset request returned an invalid-response message and required one retry. Backend logs show HTTP 200 at 17.61s; retry was 5.73s. The initial SOC read was 28.87s before succeeding; subsequent comparison and fresh navigation worked. These existing cold-load/large-response delays were observed, not conclusively diagnosed or claimed fixed by this UI consolidation. No load qualification was performed.

Rollback application to Vercel `dpl_GiwCyuS6PYRRwAc6UFeRwFxb8ys9` and route backend traffic to `trickee-backend-fleetfinal1213`. Do not reseed/restore Finance tables. Account access is a separate authorized record and is not automatically revoked by application rollback.

Private QA receipts: `C:/Users/AJEYA/.codex/qa/forecast-consolidation-1214`. End-to-end owner sign-in and actual CSV file parsing remain unverified; E: has no free space for browser downloads. Hosted load, email sending, model training and APK publication remain paused.
