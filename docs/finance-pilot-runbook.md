# Finance workspace: operation and handoff

Implementation branch: `codex/finance-partner`. This is an additive feature in the existing application. Finance records remain separate from operational telemetry. Existing mobile/voice edits in the original checkout have not been moved or overwritten.

## Deployment prerequisites

1. Apply the reviewed additive migration with `python -m alembic upgrade head` from `production/backend`. The new head is `0014_finance_workspace`. Test against staging PostgreSQL first. New finance tables have RLS enabled and no direct `anon`/`authenticated` table privileges; all finance access uses the scoped backend API.
2. Set `FINANCE_ENABLED=true` only in the environment where the migration is installed. Keep `LEGACY_AUTH_ENABLED=false` in production. Finance users must use verified Supabase Google OAuth sessions; password/legacy finance sessions are denied. Existing non-finance roles retain their existing authentication.
3. Use the existing Supabase project settings for Google provider/client credentials and allow the website's `/auth/callback` URL. See the [official Google OAuth guide](https://supabase.com/docs/guides/auth/social-sign-in/auth-google). No provider credentials are bundled with this change.
4. Frontend uses the existing `NEXT_PUBLIC_BACKEND_URL` and Supabase publishable client configuration. Never put a privileged database/service key into frontend configuration.
5. Start the optional durable collection worker with `python -m app.workers.finance_earnings` from `production/backend`, under the deployment's normal process supervisor. It shares the backend database and finance flag. No new hosted paid service is provisioned by this change.

## Google request and approval

- New finance staff open `/finance-access`, enter name/company and continue with Google.
- Authentication proves identity; it does not grant portfolio access. The server creates a pending request and stores only a verified identity binding, never an unsigned submitted identity ID.
- In Admin Console → Finance partner management, create/select a finance company, then approve a pending finance request for that selected company.
- The approved user signs in with Google again or refreshes workspace access; `/finance` shows only their active company memberships.
- Revoke a company membership to stop that user's next finance request. Disable a company to block all of its finance reads/writes. Administration is audited and always uses an explicit company selection.

## Import new finance data

Select company and source, paste a JSON record array and optional field mapping, preview, then commit. Batches accept 1–500 records; split larger sources into batches. Example input (illustrative, not real telemetry):

```json
[
  {"asset_id":"EXAMPLE-EV-1","event_id":"source-001","event_at":"2026-11-26T09:00:00+05:30","odometer_km":1200,"soc":75},
  {"asset_id":"EXAMPLE-EV-1","event_id":"source-002","event_at":"2026-11-26T09:05:00+05:30","odometer_km":1201,"soc":74}
]
```

Optional rich fields: `lat`, `lng`, `speed`, `current`, `battery_voltage`, `temp_max`, `soh`, `regen_status`, `charge_plug`, `ignition_on`. Missing inputs remain unavailable. A sparse feed is valid; it cannot support all behaviour metrics.

Mapping example:

```json
{"asset_id":"RegNo","event_at":"eventTime","odometer_km":"distanceReading","odometer_unit":"km","max_gap_seconds":600,"max_speed_kmph":120,"version":"source-v1"}
```

Tune maximum gap and speed bounds using the actual source cadence and vehicle class. Incoming raw `partner_id` or non-finance tags are rejected; the server assigns trusted ownership. Internal coverage, permissions and driver verification cannot be assigned through source mapping. Original payloads and quarantined rows stay in admin-only storage.

Identical input plus identical normalization is a duplicate. Corrected units/mapping create new immutable normalized revisions. Source timestamps need explicit offsets. Calendar cards anchor to the requested end in the finance company's timezone; missing days remain unknown. Distance charts use accepted intervals, exclude resets/jumps/gaps, and label GPS/midnight allocations as estimates.

Metrics are calculated from accepted revisions on request for this small pilot. The schema includes a daily-cache table, but current dashboards do not rely on it; this avoids stale cached values after correction. Query cost at larger feed volumes is the tradeoff. Assessment snapshots preserve evidence, input hashes and insurer rule versions.

## Trip-end earnings collection

Admin verifies an asset's operational vehicle/driver mapping and explicitly enrolls future trip completion. Ordinary unenrolled trips do not create finance jobs or expose operational history.

- Mobile trip completion and the durable finance outbox event commit together. Repeated trip-end requests return the completed trip and do not duplicate the event.
- Commercial ride identity is required for automatic bill matching. A movement stop alone is not proof of a paid ride. Historical telemetry replay does not trigger collection.
- The worker currently marks automatic retrieval `manual_required / provider_not_selected`. This is intentional: the user deferred selecting who pays drivers and which billing API/data feed provides amounts.
- Drivers may submit a ride reference and gross amount after an enrolled trip. It is saved as `driver_reported`, not verified payout. Offline declarations are stored per signed-in user on that device and retry when the driver opens actions with connectivity. Keep the app/device data until pending submissions sync.
- Administrators can record a documented fare/payout through Finance management, or select a pending collection row and record its bill reference/amount. A ride can have revisions but one effective counted amount per partner/source/commercial ride.
- Provider connector injection is implemented and tested with a fake connector. A production provider adapter and authenticated webhook must be implemented against the selected provider contract before automated fetching is enabled. No fabricated endpoint, automatic scraping, OCR approval or platform connection is included.
- Financial evidence records retain the driver attribution captured for that ride. Later changes to an asset's driver do not reassign historical earnings.

Only an amount/reference is collected in the current manual flow; binary bill attachments and OCR are deferred until the source/evidence workflow is chosen. Gross fare, recorded driver payout and insurance/loan amounts stay separate. Missing money is null, not zero. A documented refund uses a corrected payout amount (including an explicit zero where appropriate); this pilot does not implement a multi-line settlement accounting ledger.

## Earnings and insurance analytics

Earnings charts show daily, monthly and cumulative recorded amounts, separated by currency/evidence level. Twenty telemetry/behaviour metric slots are available independently. Finance viewers have read/export access and cannot approve insurance changes or alter records.

Month-end payout projection requires a verified driver plus documented coverage of every elapsed completed local day and at least seven completed days. Supply coverage explicitly in the admin mapping form with its supporting source reference; do not assert complete coverage merely because some rides were imported. Source coverage includes confirmed zero-earning days and excludes the incomplete current day. Reassigning a driver clears prior coverage.

Insurance starts with `review_required` or `insufficient_data`. Configure only insurer-supplied versioned rules, minimum supporting metric samples/days and any pricing multiplier. Archetype confidence is a heuristic, and battery operating risk is not an accident probability. Example rule shape (illustrative configuration only; not a production pricing recommendation):

```json
{"version":"insurer-supplied-version","min_samples":100,"min_days":7,"require_verified_driver":true,"conditions":[{"metric":"average_speed","op":"gte","threshold":60,"outcome":"review_increase","reason":"Replace with supplied insurer criterion"}]}
```

An administrator records actual insurer decisions using the insurer's documentary reference and effective date. A future policy does not replace an applicable current policy. Monthly loan and insurance amounts are summed only when frequency/currency/effective period permit; annual policies are not presented as monthly payable bills.

## Verification and release status

Final local verification on 2026-11-26: **94 backend tests passed**, website typecheck/production build passed (29 routes), driver-mobile typecheck passed, India datetime regression passed, and Playwright desktop/mobile acceptance passed with no page errors. Independent review findings were reproduced and fixed; see `finance-implementation-progress.md`.

- Finance access, import, calculation, earnings, mobile completion, approval and migration regressions are in `production/backend/tests/test_finance*.py`.
- Run the backend suite with `python -m pytest -q`.
- Frontend: `node --test tests/finance-time.test.cjs`, `npx tsc --noEmit`, `npm run build`.
- Driver mobile: install its own locked dependencies and run `node node_modules/typescript/bin/tsc --noEmit`. A production Android build/device test is a separate release check.
- Local browser verification uses an isolated synthetic SQLite database and test sessions, not production OAuth identities or customer telemetry. Evidence is outside Git under `C:/Users/AJEYA/.codex/tmp/finance-qa-20261126/`.
- Local PostgreSQL execution was unavailable because Docker's Linux engine is not running. The finance migration upgrade/downgrade was executed against SQLite and its PostgreSQL RLS/revoke SQL was compiled and checked. Live PostgreSQL RLS/concurrency execution is still a staging gate.
- Live Google consent/redirect validation, real incoming-data reconciliation and production deployment remain unperformed. No remote deployment, production migration, paid worker, messages to partners or insurer action has been executed.

Rollback: disable the finance feature/access and stop its worker. Preserve raw events, outbox jobs, assessments and insurer decisions. Do not delete operational tables or relabel existing telemetry.
