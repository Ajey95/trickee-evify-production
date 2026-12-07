# Finance workspace: operation and handoff

Release branch: `codex/finance-live-release`, integrated with production main (055c600). Original implementation branch: `codex/finance-partner`. Finance records remain separate from operational telemetry. Existing mobile/voice edits in the original checkout have not been moved or overwritten.

## Deployment prerequisites

1. Apply the additive migration with `python -m alembic upgrade head` from `production/backend`. The release head is `0016_finance_workspace`, following production `0015_account_access`. New finance tables enable RLS and deny direct public table access; company scope is enforced by the backend API.
2. Set `FINANCE_ENABLED=true` where the migration is installed. Keep `LEGACY_AUTH_ENABLED=false`. Finance sessions require the existing native Google Identity sign-in and rotating backend refresh tokens; admin approval and active company membership are mandatory.
3. Preserve the production Google client and allowed origins. `/finance-access` uses the existing Google button and backend verification; this release requires no new Supabase project or callback.
4. Frontend uses the existing backend proxy and public Google client configuration. Never put privileged credentials into frontend configuration.
5. Automatic bill collection stays BLOCKED. Do not deploy a collection worker or attach a provider connector. Trip-end outbox events and documented manual entry remain available; the billing source is undecided.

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
- Driver declarations exist in the original finance mobile branch but are not published in this website release; the production driver action sheet is preserved. The backend declaration API stores amounts as `driver_reported`, not verified payout.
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

Production release completed on 2026-11-29: application commit `1a780c3`, Cloud Run `trickee-backend-finance1129b` at 100% traffic and Vercel `dpl_9AodavoF5wy51oNtyxnNqgEzYmBb` READY on both custom domains. Integrated checks passed: 113 backend tests, 51 frontend tests/contracts, production build/typecheck and live desktop/mobile onboarding. PostgreSQL migration/RLS/grants were verified through a read-only job. Automatic bill collection remains blocked. See `finance-production-release-2026-11-29.md` for evidence, limits and rollback identifiers.

Final local verification on 2026-11-26: **94 backend tests passed**, website typecheck/production build passed (29 routes), driver-mobile typecheck passed, India datetime regression passed, and Playwright desktop/mobile acceptance passed with no page errors. Independent review findings were reproduced and fixed; see `finance-implementation-progress.md`.

- Finance access, import, calculation, earnings, mobile completion, approval and migration regressions are in `production/backend/tests/test_finance*.py`.
- Run the backend suite with `python -m pytest -q`.
- Frontend: `node --test tests/finance-time.test.mjs`, `npx tsc --noEmit`, `npm run build`.
- Driver mobile: install its own locked dependencies and run `node node_modules/typescript/bin/tsc --noEmit`. A production Android build/device test is a separate release check.
- Local browser verification uses an isolated synthetic SQLite database and test sessions, not production OAuth identities or customer telemetry. Evidence is outside Git under `C:/Users/AJEYA/.codex/tmp/finance-qa-20261126/`.
- The original local PostgreSQL test was unavailable because Docker's Linux engine was not running. The release subsequently verified the installed PostgreSQL migration, RLS and direct grants. Production concurrency/load testing remains separate.
- Real Google user consent and incoming-data reconciliation remain unperformed. No collection worker, messages to partners or insurer action was executed.

Rollback: disable the finance feature/access, or route traffic to the previous backend revision. No collector is deployed. Preserve raw events, outbox jobs, assessments and insurer decisions. Do not delete operational tables or relabel existing telemetry.


## 2026-12-05 local net-earnings implementation

The new driver, finance and admin implementation is on `codex/driver-net-earnings`; it is not included in the historical production release above. See `finance-net-earnings-2026-12-05.md` for behavior, admin setup, calculations and verification; `docs/qa/` contains optional local synthetic UI checks. Migration 0017 adds finance-scoped statements, expenses, day declarations and reviewed rate cards. Publish/assign real locality and energy rates before estimates are available. The two input modes do not enable automatic bill retrieval. Native APK packaging remains gated by Gradle repository access, alongside the normal production rollout and device checks.


## 2026-12-05 website/backend deployment

The net-earnings backend and website are live at main `9ad676d`. Migration 0017 and all 15 finance tables/RLS/grants were verified in production, and live desktop/phone/public/protected-API checks passed. Automatic bills remain blocked. See `finance-website-release-2026-12-05.md` for exact deployment IDs, the resolved old-revision startup incident and the important rollback limitation. Do not route to the old revision unchanged against schema 0017. Android packaging and reviewed real tariffs remain separate gates.
