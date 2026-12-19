# Trickee Implementation Status And Remaining Work

## PR #46 live administrator activity — 19 December 2026, deployed

Merged/live application `b47bc7b`; backend `trickee-backend-admin1219a` at 100%, frontend `dpl_9A4bSje1GxBRwEVqSWiSnkxxFioq` on both domains, migration 0021. Full-admin live roster, individual visit history, preserved aggregate totals and three correctness fixes are qualified by 231 frontend tests, pinned runtime, restored PostgreSQL migration/rollback/API checks and actual isolated full-app UI. Production Fleet Google login, Finance/Reports, logout and four individual/aggregate visit spans reconcile. All 24 protected fingerprints, nineteen Finance tables / 9,992 rows, financial code/data, permissions and original files are unchanged; all prior routes/settings retained. Remaining: live production full-admin browser check after the stalled Google chooser; unresolved first Finance navigation refresh and pre-existing archival latency. One backend full-suite rate-limit collision passed with unchanged assertions in a fresh process. Exact evidence, test counts, harness failures and rollback: `docs/admin-live-activity-release-2026-12-19.md`; receipt `docs/qualification/2026-12-19/admin-live-activity.json`.

## PR #45 sessions and admin usage — 17 December 2026

Merged and live: application `c7e0fe8`, backend `trickee-backend-sessions1217a` at 100%, Vercel `dpl_631RqurFNfyErsm9FcePMc9F1KmY` on both domains, migration `0020_workspace_sessions`. Browser-profile session replacement, revoked HTTP/WebSocket access, focused dashboard usage and full-admin history are qualified by backend, pinned-runtime, mounted frontend and restored PostgreSQL tests. Production Fleet login, tracked visits, logout and retained Fleet/Finance/Reports renders verified. All 24 protected table fingerprints, 19 Finance tables / 9,992 rows, financial calculations and source files preserved. 229 frontend tests pass against the hosted public pages. Remaining external check: live full-admin dialog after normal Google password reauthentication; initial archival Fleet load remains slow. Complete evidence and rollback: `docs/workspace-session-release-2026-12-17.md`.

## Fleet updates deployed and external Google Fleet access — 15 December 2026

All current forecast/archetype, dataset-backed trips/maps/charging and source-temperature updates are live on both production domains. Application `ea1715f`, Vercel `dpl_2s9r7p5HgYpTVmGsXa22rL7qNmnz` READY; backend `trickee-backend-fleet1215c` / digest `fcf998439bb0a5d32f5329c38999fc2b4843573ab01e628178a03d9352110925` at 100%. Runtime settings/60 env entries and 195 existing paths retained. The separately supplied account has active audited view-only Fleet access across the 20 dataset vehicles; owner completes normal Google sign-in. No notification, password/token manufacture or financial membership addition.

597 backend passed / one existing skip; 120 Fleet + 85 general frontend and 3 build-config checks, hosted production builds, pinned-image import, live auth/health/critical browser journeys, mobile layout and actual trip/forecast CSV reconciliation passed. All 19 production Finance tables/9,992 rows, six original file hashes/sizes/timestamps and Finance screen amounts match before/after. Production-compatible query validation and development-only webpack scoping fixed staged release failures before traffic switched. Forecast uncertainty, source geography/physical charger visits, initial archival latency and first owner Google sign-in remain bounded as documented. No migration/reseed, training, load test, email or APK. Full evidence/rollback: `docs/fleet-production-release-2026-12-15.md`; structured receipt under `docs/qualification/2026-12-15/production-release.json`. Earlier local-only checkpoints below are superseded by this release.

## 15 December 2026 — Remove constant Fleet temperature, ready for repository push

Removed the 30°C placeholder from the shared Fleet adapter. Latest temperature now uses the qualified provider value and its separate observation clock; historical rows use it only on the matching IST date, with unknown values retained elsewhere. The latest object is separate from the day rows, so an older observation is not copied into a newer day. Data Quality also exposes source-period min/max beside each temperature. No artificial variation, financial calculation change, database/source rewrite or production deployment.

Source reconciliation for 26 Oct–6 Dec: 16/20 vehicles have temperatures, 13 distinct latest readings, 20.5–33°C. Four Piaggio vehicles remain unknown. Recorded zero remains zero. Source outliers (including a -50°C historical range endpoint) are retained for review, not silently corrected. The existing range is a provider-index statistic, not independently verified measurement accuracy.

120 Fleet frontend tests, 23 provider/Finance dataset backend tests, source TypeScript and target ESLint passed. Actual signed-in local Data Quality table has all 20 vehicles and matches the source values/ranges/times; source inspection and close controls work, no console warnings/errors. Private screenshot `temperature-data-quality.jpg`; receipt `docs/qualification/2026-12-15/source-temperatures.json`. This branch includes the prior forecast and dataset-backed trip-map updates. User authorized repository push; no cloud release claimed.

## Dataset-backed trips and charging maps — 15 December 2026

Past Trips now projects the existing source movement groups with own-vehicle dataset coordinates, continuous route/SOC connections, inferred boundaries in expandable source details, charging-period pins/time/duration and separate nearby station listings. No planning-city/peer locations or confirmed station visits are invented. Existing allocation/history/map/detail features remain. Twenty immutable projections ingested twice into the disposable local preview without duplicates; all 22 Finance tables/16,026 rows and original snapshot checksum unchanged. 65 focused backend + 118 Fleet frontend checks passed, final affected chart checks/types/lint passed; signed-in desktop/mobile, date/vehicle/keyboard/zoom/large-view/charging detail and actual CSV reconciliation completed. Source-only gaps/unknown GPS and daily/segment distance residuals remain honest. Review only, no push/deploy or production changes. Detail: `docs/dataset-movement-trips-2026-12-15.md`; receipt: `docs/qualification/2026-12-15/dataset-movement-trips.json`.

## 15 December 2026 — Journey-first arrival and range forecast, local

Implemented a scoped read-only journey service and actual interactive Forecasts page: cards/curve/CSV share starting SOC, style, route and reserve; road-provider estimates remain distinct from explicitly seeded route budgets. Missing planning inputs use labelled repeatable estimates, preserving genuine zero and source clocks. Shared energy/charging arithmetic remains unchanged. Model service is consulted through the canonical mapping; only a valid fresh short prefix influences the journey, while archived model results stay reference-only. Journey / Next 24 hours / SOC history tabs retain the previous model comparison, exports, audits and supervision. 576 backend passed/one existing skip; 106 Fleet checks and source types/lint pass; all 20 source-context journeys reconcile and the financial snapshot/default seven-day outputs remain unchanged. Full signed-in browser/locked-build/live-provider gate remains outstanding as documented. No push/deploy, production changes, training, notifications or APK. Details: `docs/vehicle-journey-forecast-2026-12-15.md`.

## 15 December 2026 — Local 24-hour work-break charging

Added optional, time/power/headroom-bounded meal and late-work-gap charging to the rolling forecast. Default-on UI checkbox, visible conditional charging plan and existing calculation timeline explain future rises; no historical charging claim or decorative SOC waves. Existing seven-day default outputs, financial snapshot, source records and features remain unchanged. 562 backend passed / one existing skip; 99 Fleet frontend checks plus final five affected checks; source TypeScript/lint passed. All 20 source-context forecasts conserve stock and cover exactly 24 hours; desktop/mobile React curve hover/zoom rendered. Local review only, no push/deploy. Signed-in browser/locked-build gate remains open. Rules and evidence: `docs/fleet-hourly-line-2026-12-14.md`, private QA `soc-breaks-1215`.

## 14 December 2026 — Battery forecast consolidated in Fleet

Removed Finance's duplicate navigation/page and redirected old links to Fleet. Retained forecast, evidence, CSV, hourly activity and authorized administrator comparison/evaluation; added canonical read-only Fleet evaluation route and permission-withdrawal/missing-evidence handling. No financial/energy/model calculations, stored financial records or original data changed. Nine Finance fingerprints and all six original files match. Requested external account provisioned as an audited view-only fleet operator; owner must complete normal Google sign-in.

Live UI source f25c3ca / Vercel dpl_7hSraj9X2t8sZdoE5EwCuehZS9fv READY on both domains; backend trickee-backend-forecast1214 at 100%. 542 backend passed / one existing PG skip, 85 general + 93 Fleet tests, types/lint/hosted builds passed. Live redirect, missing Finance tab, comparison/evaluation/zoom and fresh Fleet navigation verified. Cold initial dataset/model delays remain (one retry needed), as does CSV save/parse blockage from full E:. No notifications, training, load test or APK. Details/rollback: `docs/forecast-consolidation-2026-12-14.md`.

## 13 December 2026 — Pending Fleet release deployed

All ten pending Fleet commits plus the existing five pure Finance commits are live on both production domains, runtime source `1608927` on `codex/fleet-production-1213`. Private authenticated OSRM provides real road routes, departure and rerouting; complete 24h plans, evidence-separated charging/activity, Reports SOC groups, sticky Scorecards, Impact metrics, detailed Alerts and provider Data Quality/odometer are deployed. Backend `trickee-backend-fleetfinal1213` receives 100% traffic. No features or financial revision removed; nine Finance fingerprints (9,991 rows) and six original dataset files exactly match before/after.

537 backend passed / one existing PG skip, 174 frontend checks as run, types/lint/hosted build passed. Actual read-only cloud checks reconcile all 20 vehicles / six OEMs / 840 days with no writes. Signed-in rendered checks and live routing/alternative/departure/reroute interactions passed; source and remaining limits are in `docs/fleet-production-release-2026-12-13.md`.

Remaining: exact cause of one initial UI timeout is unconfirmed; warm API capacity configured and subsequent checks pass. Full-history cold load remains ~15.2s, warm ~4.6s. Repeat actual CSV download/parse after full E: storage is restored. Traffic, closures, three-wheeler access and source geography are not confirmed by road geometry. Temporary build/test resources removed; serving infrastructure retained. Hosted load, emails/notifications, training and APK releases remain paused.

## 13 December 2026 — Odometer coverage in Data Quality

Added fleet counter availability, per-vehicle indexed date/sample coverage and source details using the existing source-bound odometer catalogue. Flagged/stuck/reset counters and original unit assumptions remain explicit; GPS distance is not counter evidence. Missing/corrupt indices withhold percentages, zero counters remain zero and counter checks contribute to source-review counts.

All 20 counts/percentages reconcile: 20/20 with counter values, 95.36% of selected vehicle-days, 16 with counter checks; per-vehicle date coverage 71.43–100%. Original vehicle/day/financial payload and DB checksum unchanged. 59 backend tests plus final 13-provider subset, 89 Fleet tests plus final display regression (overlap), types/lint/build and actual desktop/390px checks passed. No push/deploy, data rewrite, reseed, training, notification or hosted-load test. Details: `docs/provider-signals-2026-12-13.md`; results: `docs/qualification/2026-12-13/odometer-coverage.json`.

## 13 December 2026 — Provider-backed Data Quality, local review

Data Quality now uses source-bound per-field observations for SOC, temperature, voltage, current, SOH and speed; it no longer inspects the planning adapter's uniform 30°C/72 V/95% SOH rows. Cleaned seeded-input headings, retained separate provenance, added per-signal times/raw/unit/quality details and sticky scrolling with accessible source inspection. No source/financial mutation or prediction-model change.

Real-data reconciliation: 120 entries / all 20 vehicles; 16 qualified temperatures with 13 distinct values, four Piaggio temperatures unknown; 19 positions, 16 SOC, 8 SOC+voltage, 981,954 source samples. Original entire dataset payload compares equal after removing the additive quality fields; DB checksum unchanged. Backend full 525 passed/1 existing PG skip before final case; final affected 45 passed. Fleet 87 passed before final refinements; final affected 4 passed (overlap). Types/lint and actual desktop/390px, all signal cells, source/focus/scroll and date-window checks passed; final optimized build passed. No push/deploy, reseed, source rewrite, training, notification, APK or hosted-load test. Details: `docs/provider-signals-2026-12-13.md`; results: `docs/qualification/2026-12-13/provider-signals.json`.

## 13 December 2026 — Charging issue mock and per-vehicle charger candidates

User explicitly authorized a mock. Added a red, clearly labelled charging-issue example that follows the selected vehicle, is separate from source review counts and has no DB/notification side effect. Alerts reuse the published station catalogue with each vehicle's own qualified historical position and distance; fixed the recorded-distance-v3 GPS handoff without changing the original vehicle/day/financial payload. Coordinates/clocks/flags are screened; geography, compatibility and current availability remain unconfirmed. No GPS or no nearby catalogue match yields no invented station.

Real API/render checks: all 20 accounts; 12 candidate vehicles / 8 distinct stations; 7 no station within 25 km / 1 no GPS. Original 172 source reviews and financial payload unchanged; source period changes lookup positions for 19 vehicles. DB checksum unchanged. 72 backend / 85 Fleet tests, focused alert subset 6 (overlap), types/lint/optimized build and actual desktop/390px checks passed. No API writes, notifications, push/deploy, reseed, source rewrite, training or hosted-load test. Detail: `docs/fleet-alerts-2026-12-13.md`; results: `docs/qualification/2026-12-13/alerts-charging.json`.

## 13 December 2026 — Source-backed Fleet Alerts, local review

Branch `codex/alerts-evidence-1213` extends unpublished 5c9105f. Replaced one generic 18:00 warning/assumed charger per vehicle with a deterministic read-only source projection: qualified latest low SOC, grouped original quality checks, recording coverage, missing GPS and separate estimated inventory planning. Vehicle/evidence/priority filters, original IST times/windows, detailed values/reasons/actions, expandable provenance, missing/zero distinction and session-only review dismissal are implemented. Stored app alerts keep resolve/retry protection; bell titles/actions use the same rows. No financial calculation, source/revision or database mutation.

All 20 vehicles reconcile: 172 reviews, 67 distinct source times (3 Provider recorded / 167 Calculated / 1 Estimated / 1 Needs verification). Full vehicle/day/financial payload equality and unchanged DB checksum passed. Backend full 507 passed/1 existing PG skip before final cases; final affected 59 passed and final alert-only 11 passed (overlap). Fleet 83 passed plus an additional action-failure regression; general 79 passed. Types/lint/optimized build and real read-only backend desktop/390px, all vehicle filters, source details, keyboard/tap, filter-preserving refresh and no-write dismissal passed. No push/deploy, notifications, reseed, training, APK or hosted-load test. Detail/limits: `docs/fleet-alerts-2026-12-13.md`; results: `docs/qualification/2026-12-13/fleet-alerts.json`.

## 13 December 2026 — Realistic seven-day activity, local review

Implemented `fleet-week-plan-v2`: vehicle/day-specific driving, powered-on waiting, variable turnarounds, parking/standby, rest/checks and need-based tapered charging. Closing energy carries into tomorrow; overlap is counted once, zero work stays zero, reserve/time/energy shortfalls remain visible. Detailed graph points and CSV use identical server activity boundaries. Corrected context filtering that discarded incomplete days' estimated inventory, retaining positive covered distance with partial-coverage disclosure. All 20 accounts / 140 daily ledgers reconcile; actual Montra/Mahindra/Piaggio desktop/mobile and three parsed CSV checks passed. Backend 476 passed/1 PG skip plus final 14 weekly tests; Fleet 70 passed; types/lint/build passed. Original financial/source history and saved snapshots preserved; no deployment. See `docs/week-realistic-activity-2026-12-13.md`.


## 13 December 2026 — Route Intel road planning, local review

Replaced route trip substitution with scoped OSRM geometry/distance/ETA, shared battery recalculation, individual departure/deadline/buffer and real alternative rerouting. Kept map selection/search/coordinates, cards, energy graph, charging preparation, Prepare/Cancel and assumed-delay comparison. No physical driving authority or financial mutations. Actual API/provider desktop/390px walkthrough: eight checks passed, no page errors/unrelated writes. Backend 472 passed/1 existing PG skip; final road/energy subset 23 passed; frontend 79 + 69 passed, TypeScript/lint/build passed. Production provider configuration and publication remain held. See `docs/route-intel-road-planning-2026-12-13.md`.

**Last reconciled:** 2026-06-02
**Codebase checked:** `production/backend`, `production/trickee-frontend`, Alembic migrations, Evify Data 7.0 shape
**Purpose:** Current source-of-truth for what is actually built, what is partially built, and what remains before pilot.

## Finance release verification — 2026-11-29

Recording follow-up: finance vehicle details now read the dynamic asset ID with Next's client `useParams` hook. This corrects the undefined asset ID observed after the Next 16 integration. Production build/typecheck and 51 frontend checks passed; the real production-build local rehearsal loaded all 20 metric cards and completed earnings, insurance, export and fixture cleanup. The Google identity step in that rehearsal was explicitly simulated; no production demo records were created.

Finance partner access, admin approval/company assignment, finance-only imports, 20 metric slots/charts, insurance evidence review and earnings views are deployed to trickee.co.in. Release code is `1a780c3`; Cloud Run revision `trickee-backend-finance1129b` serves 100% traffic; Vercel application deployment `dpl_9AodavoF5wy51oNtyxnNqgEzYmBb` reached READY. The release preserves the current native Google session flow and production mobile controls.

Migration `0016_finance_workspace` is installed on PostgreSQL. A read-only check verified 11 finance tables with RLS enabled and no public/direct client-role grants. Verification: 113 backend tests, 51 frontend tests/contract checks, production build/typecheck, live desktop/mobile onboarding and unauthenticated API isolation checks passed.

Automatic bill collection remains BLOCKED: no provider connector or collection worker was deployed. Real incoming finance feeds, insurer rules/pricing and a chosen billing provider are still pending. Actual Google user consent and an Android declaration-screen release are not claimed. Full deployment evidence and rollback identifiers: `docs/finance-production-release-2026-11-29.md`. Older sections below retain their original verification dates.

---

## 0. Document Precedence

The latest planning files are newer than the older PRDs and override conflicting historical claims:

| Source | Last modified | How to treat it |
|---|---:|---|
| `latest_features_prd.md` | 2026-05-18 22:58 | Primary feature roadmap |
| `chatfindings/2026-05-17_ev_mobility_intelligence_decision_findings.md` | 2026-05-18 22:57 | Primary strategy and EV intelligence reasoning |
| `trickee_req.md` | 2026-05-01 11:24 | Original challenge brief only |
| `trickee_platform_prd.md` | 2026-05-01 11:24 | Historical platform PRD; current stack differs in auth and deployment details |
| `trickee_next_stage_analysis.md` | 2026-05-01 11:24 | Historical next-stage planning |
| `future_roadmapv2.md` | 2026-05-01 11:24 | Historical roadmap |
| `current_state_and_roadmap.md` | 2026-05-01 11:24 | Historical baseline; latest pilot architecture decisions supersede it |

Resolved conflicts:

- Current pilot architecture is **FastAPI REST ingest + GCP Cloud SQL Postgres + Redis live state + WebSocket**, not MQTT/TimescaleDB by default.
- MQTT/TimescaleDB/worker architecture remains a post-pilot scale path for 500-600 vehicles.
- Current production identity direction is **Supabase Auth plus backend workspace approval**, not NextAuth as the older PRD says.
- Firebase is currently used/planned mainly for FCM/browser push and optional Firebase auth support, not as the primary production workspace authorization source.
- Evify does not need to provide `trip_id`; Trickee should generate trips.
- Evify Data 7.0 has no real `driver_id`; pilot can use `RegNo` or `VehicleId` as a temporary behavior-profile proxy, but this is not a true human-driver identity.

---

## 1. Current Architecture

Current production/pilot architecture:

```text
Evify JSON telemetry
  -> FastAPI telemetry ingest
  -> Evify adapter normalization
  -> derived physics fields
  -> GCP Cloud SQL Postgres telemetry/history tables
  -> Redis live-state/cache/pub-sub/rate-limit layer
  -> dashboard APIs, WebSocket live map, predictions, alerts, intelligence services
```

Current scale architecture decision:

- Use current REST + GCP Cloud SQL Postgres + Redis stack for 50-100 vehicle pilot after hardening and load testing.
- Do not build MQTT/TimescaleDB before pilot unless load testing proves the current stack cannot handle pilot load.
- For 500-600 vehicles, upgrade to broker/queue ingestion, Redis latest state, partitioned Postgres or TimescaleDB, and worker-based inference/alerts.

---

## 2. Backend Current State

### 2.1 Framework And App Surface

Implemented:

- FastAPI app in `production/backend/app/main.py`.
- API prefix from config: `/api/v1`.
- Registered routers:
  - `auth`
  - `vehicles`
  - `drivers`
  - `intelligence`
  - `telemetry`
  - `predictions`
  - `routes`
  - `alerts`
  - `admin`
  - `notifications`
  - `assistant`
  - `battery`
  - `chargers`
  - `fleet`
  - `ws` without `/api/v1` prefix for WebSocket handshake compatibility

### 2.2 Auth And Authorization

Implemented:

- Supabase JWT validation with JWKS support for ES256 tokens.
- Legacy password auth supported only when `LEGACY_AUTH_ENABLED=true`.
- Production config refuses legacy auth when `ENVIRONMENT=production`.
- Backend workspace authorization remains separate from Supabase identity.
- New OAuth/password signups create a pending workspace access request; the requested role is treated as user intent only, not authorization.
- Unknown Supabase OAuth sessions default to a pending `driver` request unless the signup flow stored a selected role before OAuth redirect.
- 2026-05-25 auth flow update:
  - Email/password signup captures full name, company/fleet, and requested role.
  - Google OAuth signup also captures company/fleet and requested role before redirect, then writes the pending access request after Supabase returns the session.
  - Pending users are not allowed into the dashboard until backend workspace approval succeeds.
  - Login now shows a clear admin-approval dialog for pending accounts instead of a vague workspace-access error.
- 2026-05-26 auth flow update:
  - Signup now exposes active vehicle numbers as a driver-only vehicle hint for both email/password and Google OAuth.
  - Access requests persist `requested_vehicle_id` through migration `0012_access_request_vehicle_hint`.
  - Admin approval can verify or change the requested vehicle number before mapping the account to the final driver profile.
  - Admins can now edit already-approved user mappings after approval: role, fleet/team, driver profile, display name, and active status.
  - Approved-user remapping is server-validated and audited through `admin_user_mapping_updated` security events.
- User roles:
  - `trickee_admin`
  - `fleet_operator`
  - `driver`
- Admin access approval workflow:
  - `POST /api/v1/auth/access-request`
  - `GET /api/v1/admin/access-requests`
  - `POST /api/v1/admin/access-requests`
  - `PATCH /api/v1/admin/users/{user_id}/mapping`
  - `POST /api/v1/admin/access-requests/{request_id}/approve`
  - `POST /api/v1/admin/access-requests/{request_id}/reject`
- Server-side scope checks for fleet, driver, vehicle, and role-sensitive endpoints.
- Security event table and admin approval audit events.
- Admin approval is the path that activates a workspace user role; after approval, admins can still correct user role/team/driver mapping from the admin console.
- Driver account approval requires admin mapping from the login identity to an existing telemetry driver profile.
- Current mapping is semi-manual because Evify telemetry does not provide a guaranteed email/phone/employee/order-partner identity that can prove which Gmail belongs to which driver. The selected vehicle number is a hint, not proof.

Production requirements still open:

- Confirm Render has correct `SUPABASE_URL`, `SUPABASE_JWKS_URL`, `SUPABASE_JWT_SECRET`, and `SUPABASE_JWT_AUDIENCE=authenticated`.
- Keep `LEGACY_AUTH_ENABLED=false` in production.
- Seed/approve production admin through Supabase Auth plus internal `users` role mapping.
- For clean driver onboarding, add an invite-code or QR onboarding flow where an admin creates an invite against a specific existing driver profile and the driver signs up through that link. This makes driver-profile mapping deterministic instead of relying on manual Gmail-to-driver matching.

### 2.3 Telemetry Ingestion

Implemented:

- Single ingest: `POST /api/v1/telemetry/evify`.
- Bulk ingest: `POST /api/v1/telemetry/evify/bulk`.
- Bulk cap: `MAX_BULK_TELEMETRY_ROWS = 500`.
- Single and bulk ingest require `trickee_admin` or `fleet_operator`.
- Per-user rate limiting is applied.
- Duplicate vehicle/timestamp rows are skipped by lookup before insert.
- Database-level duplicate protection now exists through migration `0011_telemetry_ingest_scale_guards.py` / revision `0011_ingest_scale` on `(vehicle_id, recorded_at)`.
- Ingest computes derived physics fields and updates trip/wait/alert foundations.
- Pilot debug logs are emitted for single and bulk ingest with request ID, user ID, row count, vehicle/driver counts, alert flag, rejection reason, and elapsed milliseconds.
- Oversized bulk batches log `telemetry_bulk_rejected` before returning `413`.
- Empty bulk batches return `400`.
- Bulk ingest commits once and publishes only the latest live-map point per vehicle after commit, not every row.
- Single-row ingest schedules live-map publish after commit without waiting on WebSocket fanout in the request path.

Evify 7.0 vehicle-proxy driver support:

```text
if Evify driver_id is missing:
  driver_code = RegNo or VehicleId
  profile_source = vehicle_proxy
```

- Implemented in `telemetry_ingest.py`.
- Missing Evify driver IDs now create/use a proxy `Driver` based on `RegNo` or `VehicleId`.
- Proxy driver display name uses `Vehicle Profile <vehicle_code>`.
- Trip inference now works for these vehicle-proxy drivers.
- This is still vehicle-attached behavior, not a true human-driver identity.
- Regression tests cover single-row and bulk Evify 7.0 ingest with proxy driver/trip creation.

### 2.4 Evify Adapter Readiness

Implemented:

- `evify_adapter.py` normalizes Evify JSON/Mongo-style payloads into canonical telemetry fields.
- Handles `RegNo`, `eventTime`, `Latitude`, `Longitude`, `Speed`, `IgnitionOn`, `soc`, `soH`, and several CAN aliases.
- Caps unusable current spikes by falling back between pack current and MCU DC current.

Evify 7.0 aliases now covered:

- `BatteryPercentage`
- `BatteryVoltage`, `battery_voltage`
- `current`
- `vehicle_speed`
- `charge_plug_status`
- `cell_temperature_*`, `maximum_temperature`, `MCUTemperature`
- `bms_chargingcycles`
- `cellvoltage_mismatch`
- `throughput`
- `DateTimeOfLog`
- `VehicleId`

Regression coverage:

- `test_evify_7_adapter_aliases_are_normalized`
- `test_evify_7_ingest_creates_vehicle_proxy_driver_and_trip`
- `test_evify_7_bulk_ingest_creates_vehicle_proxy_driver_and_trip`

### 2.5 Database And Migrations

Implemented migrations:

- `0001_initial.py`
- `0002_v5_v6_foundations.py`
- `0003_wait_events.py`
- `0004_firebase_auth_fcm.py`
- `0005_timeseries_pilot_indexes.py`
- `0006_archetype_history.py`
- `0007_supabase_schema_hardening.py`
- `0008_security_events_and_supabase_rls.py`
- `0009_ai_feature_logs.py`
- `0010_access_requests.py`
- `0011_telemetry_ingest_scale_guards.py` / revision `0011_ingest_scale`
- `0012_access_request_vehicle_hint.py` / revision `0012_access_request_vehicle_hint`

Key tables/foundations:

- `fleets`
- `users`
- `access_requests`
- `device_push_tokens`
- `security_events`
- `vehicles`
- `drivers`
- `telemetry`
- `predictions`
- `trips`
- `driver_behavior_snapshots`
- `nudge_events`
- `order_assignment_decisions`
- `charging_decision_records`
- `wait_events`
- `alerts`
- `ai_interaction_logs`
- `tool_call_logs`
- `notification_personalization_logs`
- `assistant_messages`
- `driver_profile_snapshots`
- `driver_coaching_events`
- `fleet_summary_logs`

Pilot indexes already exist in migration `0005_timeseries_pilot_indexes.py`:

- `ix_telemetry_vehicle_recorded_at_desc`
- `ix_telemetry_driver_recorded_at_desc`
- `ix_telemetry_recorded_at_desc`
- `ix_telemetry_recorded_at_brin`
- `ux_telemetry_vehicle_recorded_at` from `0011_telemetry_ingest_scale_guards.py` / revision `0011_ingest_scale`

Production requirement:

- Run and verify `alembic upgrade head` on the deployed database before every pilot deployment.
- Cloud SQL target database was migrated from Supabase public schema and upgraded to `0011_ingest_scale` on 2026-05-22.
- 2026-05-27 verification: configured Postgres/Cloud SQL database is at `0012_access_request_vehicle_hint (head)`.
- Render still needs `DATABASE_URL` cutover to the Cloud SQL connection string before deployed traffic uses Cloud SQL.

Cloud SQL migration evidence - 2026-05-22:

| Check | Result |
|---|---|
| Cloud SQL DB | `trickee` |
| PostgreSQL version | 16.13 |
| Alembic current | `0012_access_request_vehicle_hint` after 2026-05-27 upgrade |
| `users` | 4 |
| `fleets` | 1 |
| `vehicles` | 7 |
| `drivers` | 9 |
| `trips` | 4 |
| `telemetry` | 98,982 deduplicated rows |
| Unique telemetry guard | `ux_telemetry_vehicle_recorded_at` present |

Migration note:

- Supabase had 100,492 telemetry rows but only 98,982 distinct `(vehicle_id, recorded_at)` pairs.
- Migration `0011_ingest_scale` intentionally removed duplicate vehicle/timestamp rows before enforcing the unique index.
- Supabase-only RLS policies were not restored on Cloud SQL; this is acceptable because Cloud SQL is backend-only and Supabase remains only the auth/session provider.

### 2.6 External Context

Implemented:

- `external_context.py` supports:
  - Google Places API (New) charger search with fallback chargers
  - Google Directions/traffic context with fallback travel time
  - Google Elevation with fallback
  - OpenWeather with fallback
- H3 spatial bucketing is implemented when `h3` is available.
- In-memory TTL caches exist.
- Optional Redis persistent cache exists when `REDIS_URL` is configured.
- Daily quota guards exist:
  - Google external daily limit
  - OpenWeather daily limit
- Config includes H3 resolution and weather H3 resolution.

Production requirements:

- Configure production API keys only on Render, not frontend.
- Verify cache hit rates under replay/load.
- Confirm external calls stay event-triggered, not per telemetry row.
- 2026-05-21 smoke test confirmed Directions and Elevation use Google sources, and charger lookup returns `google_places_new` after upgrading the backend call path from legacy Places nearby search to Places API (New).

### 2.7 WebSocket Live Map

Implemented:

- WebSocket endpoint: `/ws/live-map`.
- WebSocket ticket endpoint: `GET /api/v1/auth/ws-ticket`.
- Authenticated connection scopes by role/fleet/driver.
- Redis listener background task exists when `REDIS_URL` is configured.
- Frontend has WebSocket hook with reconnect and REST fallback.
- Single-row telemetry ingest now schedules live-map publish in the background after commit.
- Bulk telemetry ingest now publishes one latest live-map point per vehicle after commit, not one message per row.
- Redis latest live-state service exists in `app/services/live_state.py`.
- Live-map reads use Redis latest driver points first and fall back to Postgres latest rows when Redis is empty/unavailable.
- Live-state Redis keys are TTL-bound through `LIVE_STATE_TTL_SECONDS` and enabled through `LIVE_STATE_REDIS_ENABLED`.

Known risk:

- Need load test to confirm the scheduled publish path stays non-blocking with slow WebSocket clients.
- Redis should be enabled for pilot through `REDIS_URL` so live state, pub/sub, cache, and rate-limit paths are exercised before field testing.
- Operator confirmed `REDIS_URL` is set in Render. Local `.env` does not contain Redis, and this session does not have Render CLI/MCP access, so deployed Redis runtime proof still needs Render log/API verification without exposing the secret.
- `/health` now reports boolean `redis_configured` and `live_state_redis_enabled` flags so deployed verification can confirm Redis wiring without exposing the Redis URL.

Required pilot verification:

- Test single-row ingest with 10, 50, and 100 dashboard/WebSocket clients.
- Test bulk ingest with 50 concurrent 500-row batches and dashboards open.
- Confirm live-map point source reports Redis when live-state keys are warm and Postgres fallback when Redis is unavailable.

### 2.8 Evify 7.0 Replay And Load Evidence

Verified on 2026-05-27 against the configured Postgres/Cloud SQL target:

| Check | Result |
|---|---|
| `alembic upgrade head` | completed |
| `alembic current` | `0012_access_request_vehicle_hint (head)` |
| Backend compile | passed |
| Backend tests | `51 passed` |
| Focused Evify 7.0 regression tests | `3 passed` |
| CORS PATCH support | implemented in `app/main.py` |
| 500-row Evify 7.0 bulk replay | inserted 500 rows successfully |
| Latest bounded replay throughput | 500 rows in 6.06s ingest time, about 82.55 rows/sec |
| Full Evify 7.0 replay | completed 205 batches / 90,833 raw rows |
| Full replay inserted delta | 88,833 new telemetry rows after prior bounded test inserts |
| Full replay elapsed | 1,170.25s, about 77.62 raw rows/sec |
| Evify 7.0 DB coverage after replay | 90,833 / 90,833 distinct Evify 7.0 keys present |
| Vehicle-proxy drivers after replay | 48 |
| Trip inference after replay | total trips increased to 7,066 |
| Deployed Redis health flags | `/health` shows `redis_configured=true`, `live_state_redis_enabled=true` |

Replay implementation detail:

- Bulk ingest is DB-bound for historical replay.
- Bulk trip inference does not call external Google ETA/personal-factor updates.
- Live single-row trip closure can still update `personal_factor`; historical replay avoids that external fan-out.
- Deployed Redis env wiring is verified through safe `/health` booleans. Actual Redis read/write proof still requires authenticated telemetry ingest followed by live-map source verification, or a local Redis roundtrip with `REDIS_URL` set in the shell.

### 2.9 AI/LLM Infrastructure

Implemented:

- Shared LLM client: `production/backend/app/services/ai/llm_client.py`.
- Shared tool registry: `production/backend/app/services/ai/tool_registry.py`.
- Shared safety helpers: `production/backend/app/services/ai/safety.py`.
- Feature orchestration service: `production/backend/app/services/ai_features.py`.
- Provider: Groq OpenAI-compatible API.
- Default model from config: `GROQ_MODEL=llama-3.1-8b-instant`.
- Runtime env key: `GROQ_API_KEY`.
- Fallback behavior when `GROQ_API_KEY` is missing, timeout occurs, or provider call fails.
- Timeout, retry cap, max input chars, max output tokens in `app/config.py`.
- Safe logging through `ai_interaction_logs`.
- Tool call logging through `tool_call_logs`.
- Prompt instruction in the LLM client: use only provided facts; do not invent numbers, places, availability, traffic, SOC, range, or safety claims.

Current AI config defaults:

```text
GROQ_MODEL=llama-3.1-8b-instant
AI_REQUEST_TIMEOUT_SECONDS=4
AI_MAX_RETRIES=1
AI_MAX_INPUT_CHARS=4000
AI_MAX_OUTPUT_TOKENS=220
ASSISTANT_RATE_LIMIT_PER_HOUR=20
NOTIFICATION_PERSONALIZATION_RATE_LIMIT_PER_HOUR=10
CHARGER_RECOMMENDATION_RATE_LIMIT_PER_HOUR=30
ROUTE_EXPLANATION_RATE_LIMIT_PER_HOUR=30
FLEET_SUMMARY_RATE_LIMIT_PER_HOUR=20
COACHING_RATE_LIMIT_PER_DAY=10
```

Prompt/template status:

- There is currently no dedicated `prompt_templates/` or `prompts/` folder.
- Prompts do exist, but they are inline near the feature code that calls the LLM:
  - `production/backend/app/services/ai_features.py` for battery insight, charger recommendation, fleet summary, driver coaching, and assistant responses.
  - `production/backend/app/routers/notifications.py` for notification personalization.
  - `production/backend/app/routers/routes.py` for route explanation.
  - `production/backend/app/services/ai/llm_client.py` for the shared provider wrapper and `prompt_version = "v1"`.
- Reason: the first AI layer was built as a fast grounded-wrapper MVP. Each feature kept a small system instruction near its backend facts/tools instead of introducing a separate prompt module too early.
- This is acceptable for pilot because prompts are short guardrails and the backend computes/validates facts before the LLM sees them.
- This is not the ideal long-term structure. Before wider production, extract prompts into a centralized module such as:

```txt
production/backend/app/services/ai/prompts/
  notification_personalization.py
  route_explanation.py
  battery_insight.py
  charger_recommendation.py
  fleet_summary.py
  driver_coaching.py
  assistant.py
```

Each prompt module should define:

- `PROMPT_VERSION`
- system prompt
- user/facts prompt builder
- fallback text
- output constraints such as sentence count or JSON shape
- linked eval cases

Current tool registry:

- `get_driver_profile`
- `get_vehicle_state`
- `get_battery_prediction`
- `get_nearest_charger`
- `get_route_score`
- `get_trip_history`
- `get_fleet_status`
- `get_driver_baseline`
- `get_environment_context`
- `risk_analyzer`

Important architecture detail:

- These are not autonomous free-running agents.
- The backend chooses the intent, allowed tool calls, deterministic scores, thresholds, severity, and final action.
- The LLM only receives sanitized backend/tool facts and produces wording, explanation, summary, or conversational text.
- The LLM cannot directly call arbitrary APIs or pick its own tools.
- Tool calls enforce backend permission checks through `assert_driver_access` and `assert_vehicle_access`.
- Tool inputs and outputs are sanitized before logging.
- Sensitive keys such as password, token, access token, refresh token, secret, API key, phone, and email are removed from AI/tool logs.

Production constraints and boundaries:

- LLM never decides send/no-send, route ranking, charging ranking, dispatch, fleet risk, or driver score.
- LLM is only for wording, explanation, summary, and conversational response after backend facts/tools.
- Safety-critical assistant prompts bypass normal LLM advice and return escalation copy.
- Prompt-injection strings are detected in assistant messages and routed to a safe generic response.
- Charger availability is never invented; when real slot data is unavailable the output must say availability is not confirmed.
- If no tool succeeds for assistant response generation, the answer is `I can't check that right now.`

Feature routing:

| Feature | Endpoint / file | Backend facts/tools first | LLM role |
|---|---|---:|---|
| Notification personalization | `POST /api/v1/notifications/personalize`, `routers/notifications.py` | Yes | rewrite action into max 2-sentence driver message |
| Alert-triggered FCM personalization | `services/alert_service.py` | Yes | personalize push text before FCM send |
| Conversational assistant | `POST /api/v1/assistant/message`, `routers/assistant.py` + `ai_features.py` | Yes | compose answer from successful tools only |
| Route explanation | `POST /api/v1/routes/explain`, `routers/routes.py` | Yes | explain the route scorer result without changing ranking |
| Battery insight | `POST /api/v1/battery/insight`, `routers/battery.py` + `ai_features.py` | Yes | explain range/drain using prediction and baseline facts |
| Charger recommendation | `POST /api/v1/chargers/recommend`, `routers/chargers.py` + `ai_features.py` | Yes | explain deterministic charger ranking |
| Fleet summary | `POST /api/v1/fleet/summary`, `routers/fleet.py` + `ai_features.py` | Yes | summarize backend-computed risks/actions |
| Driver coaching | `POST /api/v1/drivers/{driver_id}/coaching`, `routers/drivers.py` + `ai_features.py` | Yes | write encouraging coaching from real metrics |

Current limitations / risks:

- Current provider is Groq only; there is no multi-provider failover yet.
- AI calls are synchronous inside request/alert flows; heavy/daily summarization should eventually move to background workers.
- Prompt-injection detection is basic pattern matching, not a full classifier.
- Tool registry defines allowed tool names and auth checks, but does not yet expose full JSON schemas per tool.
- Cost tracking records token usage when provider returns usage, but no hard monthly budget enforcement exists yet.
- Tool outputs depend on telemetry/profile quality; Evify 7.0 vehicle-proxy drivers now unblock vehicle-grounded personalization, but true human-driver identity still requires Evify-provided mapping or admin invite/QR onboarding.

---

## 3. Frontend Current State

Implemented Next.js app routes:

- `/`
- `/login`
- `/signup`
- `/admin`
- `/ai`
- `/alerts`
- `/data-quality`
- `/decisions`
- `/driver`
- `/fleet`
- `/impact`
- `/map`
- `/model-drift`
- `/observability`
- `/reports`
- `/routes`
- `/schedule`
- `/scorecards`
- `/vehicle`
- `/vehicle/[id]`

Implemented frontend foundations:

- Supabase session token retrieval.
- Legacy token fallback only when configured.
- Request timeout handling.
- GET caching/stale-while-revalidate for selected API calls.
- Role-based route/sidebar access.
- Dashboard shell is mobile-responsive for pilot browser use: desktop keeps the left sidebar, mobile uses a bottom scrollable nav with role-filtered links.
- Premium public landing page.
- Auth pages and access-request flow. Signup supports both email/password and Google OAuth with a requested role selector.
- Driver signup includes a vehicle-number dropdown; admins can verify or override that vehicle hint during approval.
- Pending users are returned to login with a clear admin-approval dialog instead of seeing a vague workspace error.
- Admin workspace approval UI shows the requested role, allows final role override, and requires explicit driver-profile mapping only when approving a Driver account.
- Admin user management now allows correcting approved users after the fact, including role, team, driver profile, display name, and active/inactive status.
- FCM token registration helper.
- AI workspace for assistant/notification/route/battery/charger/fleet/coaching flows.
- Dashboard pages for live map, fleet, decisions, routes, reports, scorecards, alerts, impact, data quality, observability, and model health.
- Fleet carousel now shows a center-highlighted, side-faded vehicle carousel without duplicated vehicle-card stack below it.
- Daily Impact now supports selecting a driver and viewing a detailed driver panel with value, time, orders, top-ups, actions, telemetry count, confidence, and proportional bars.
- Driver trip history now supports click-to-view trip route reconstruction via `GET /api/v1/drivers/{driver_id}/trips/{trip_id}/trace`, plus a large trip-detail view with route path, source/destination, SOC, energy, speed, duration, route/nudge metrics, estimated trip energy cost, estimated cost per km, estimated savings, and future placeholders for order-linked wait/charging savings.
- Dedicated `/trips` page now exists for driver, fleet operator, and admin roles. It exposes past trips as a first-class navigation item instead of burying trip replay only inside the driver profile page.
- Data Quality now separates feed tags from issue text and checks GPS validity, battery validity, thermal validity, stale feed age, and current spikes.
- Live Map charger list shows all charger points returned by backend and explains that chargers are ranked from current visible driver/fleet GPS context.
- Route Intel and 7-Day Schedule no longer rely only on the original five demo places:
  - Map picker presets were expanded across more Surat pilot zones.
  - Route Intel and Schedule auto-seed origin from the selected vehicle's latest GPS when available.
  - 7-Day Schedule rotates pilot destinations by day while the default destination is unchanged; if the user chooses a custom destination, it uses that selected destination for all days.
- Driver mobile browser readiness is now implemented for pilot use:
  - Driver profile page prompts for geolocation on entry and keeps a `watchPosition` active while the page remains open.
  - Live Map auto-prompts driver accounts for location and keeps the current browser location marker updated while the map remains open.
  - Driver-accessible pages now have tighter mobile spacing, safe-area bottom navigation, full-width mobile controls, and mobile-safe alert cards.
  - FCM notification click-through now lands on `/alerts` by default, which is valid for driver accounts.
  - The app shell cache includes driver routes (`/driver`, `/map`, `/alerts`, `/ai`) for a better PWA browser experience.
- Browser limitation: mobile Chrome can receive background push through service worker/FCM after permission and token registration, but reliable always-on background GPS tracking is not guaranteed in a browser. Continuous ride GPS is active while the driver page/map is open; native Android/PWA platform behavior is required for stronger background tracking.
- Frontend `Permissions-Policy` now allows same-origin geolocation for the dashboard instead of blocking it globally.

Role route status:

- `trickee_admin`: full operational/admin access.
- `fleet_operator`: fleet, vehicle, map, assistant, decisions, routes, schedule, impact, scorecards, reports, alerts, data quality.
- `driver`: driver profile, map, assistant, route intel, schedule, impact, alerts.

Admin profile correction:

- `/driver` and "My Profile" are driver-only now. Admins should use fleet, impact, scorecards, reports, observability, model health, and admin pages instead of seeing a driver profile as their own profile.

---

## 4. Feature Status Against Latest PRD

| # | Feature | Current status | What is real now | Remaining / limitation |
|---|---|---|---|---|
| 1 | LLM-personalized push notifications | Built, live receipt still needs deployed verification | `POST /api/v1/notifications/personalize`, alert-to-FCM personalization wiring, FCM token store, foreground/background browser push handlers, `POST /api/v1/alerts/test-push` | FCM production receipt on Vercel still needs live browser verification; WhatsApp not implemented |
| 2 | Conversational EV Assistant | Initial backend + UI built | `POST /api/v1/assistant/message`, intent classifier, tool registry, safety-critical fallback | Destination/order questions need user input or order feed; WhatsApp delivery not built |
| 3 | Route Reasoning Agent | Built | `POST /api/v1/routes/explain`, route scorer wrapper, tool-grounded explanation | Needs real route/traffic calibration in production |
| 4 | Battery Insight Agent | Built | `POST /api/v1/battery/insight`, baseline/prediction/environment-aware fallback | Accuracy depends on clean telemetry and populated profiles |
| 5 | Charging Recommendation Agent | Built with deterministic ranking | `POST /api/v1/chargers/recommend`, Google/fallback charger context, "availability not confirmed" guard | Real slot availability requires Bolt/Pulse/UBC or partner API |
| 6 | Driver Profile Memory | Partially built | `GET/POST /api/v1/drivers/{id}/profile`, snapshots, rolling metrics, archetype logic, vehicle-proxy profiles for Evify 7.0 | True human-driver identity still requires Evify mapping/invite flow |
| 7 | Fleet Monitoring Agent | Built foundation | `POST /api/v1/fleet/summary`, fleet live overview, LLM summary with backend facts | Daily email/WhatsApp summary delivery not built |
| 8 | Driver Coaching Agent | Built foundation | `POST /api/v1/drivers/{id}/coaching`, metrics, coaching events | Needs better trip/session metrics and true driver identity for production-grade coaching |
| 9 | Smart Order Assignment | Backend built | `POST /api/v1/intelligence/orders/assign`, persistence/history | Needs real order feed and frontend operator workflow validation |
| 10 | True Wait Time Model | Backend built | `POST /api/v1/intelligence/wait-time`, travel/prep/buffer calculation | Needs restaurant location, prep time, order assignment timestamp |
| 11 | 3-Option Charging Decision | Backend built | `POST /api/v1/intelligence/charging/decision`, records/history | Needs real order feed and real charger availability for production claims |
| 12 | V5-A Driver Behavioral Model | Training foundation built | `app/ml/v5a_training.py`, 24-feature list, SOC-quality filtering | Not promoted to production inference; Evify 7.0 replay can now populate proxy behavior data |
| 13 | External APIs | Built foundation | Weather/elevation/directions/places service with H3/cache/quota/fallback; map charger points are ranked from current live driver/fleet GPS context and capped to relevant returned points | Needs production keys, quota monitoring, and real charger inventory/slot provider for full-city availability claims |
| 14 | Personalized Departure Nudge | Partial | route scoring and personal_factor foundations exist | No full ignition-triggered FCM/WhatsApp pipeline yet |
| 15 | Opportunistic Charging Alert | Partial | alert service, wait classifier, charger lookup, stop/SOC foundations | Needs context-aware stop engine and push verification |
| 16 | Trip Digital Twin | Partial | `trips` table, GPS trip inference, vehicle-proxy trip generation, and click-to-view trip trace endpoint/UI exist | Needs richer trip-twin metrics and true driver identity for production-grade coaching |
| 17 | Driver Scorecard & Fleet Intelligence | Partial | `/scorecards`, fleet live, driver behavior history | Formula is basic; needs trip-twin and profile confidence improvements |
| 18 | RL Nudge Optimizer | Future | `nudge_events` outcome fields exist | Needs months of A/B outcome data |
| 19 | V6 Driver Embedding Model | Future | Tables and outcome data path exist | Needs stable driver IDs and 3+ months/500+ trips per driver |
| 20 | Real-Time Streaming Architecture | Future scale path | Current pilot indexes and bulk ingest exist | Build after pilot success or load-test failure |
| 21 | Driver Archetype Classifier | Built | live driver profile archetype output, snapshot fields, and Evify 7.0 vehicle-proxy support | Needs true driver mapping for person-level coaching claims |
| 22 | Platform Integrations | Not built | Docs only | Swiggy/Zomato/Twilio/Bolt/Pulse/UBC access required |
| 23 | ETA Personalization | Built foundation | personal_factor update from trip outcome | Needs trip inference to populate reliably with proxy driver |
| 24 | Agent vs Backend Framework | Implemented in design | deterministic backend decisions + LLM wording/explanation only | Continue enforcing tool boundary |
| 25 | Pitch Demo Requirements | Partially supported | landing page, map, decisions, routes, reports, AI workspace | Demo recordings and FCM verification still needed |
| 26 | Context Signal Intelligence | Partial | ignition, speed, GPS, SOC, weather/traffic/elevation, H3 cache, wait classifier | Need persistent H3/area intelligence and stop reason confidence |

---

## 5. Evify Data 7.0 Readiness

Observed dataset:

- 48 JSON files.
- 90,833 telemetry rows.
- `RegNo` present.
- `VehicleId` present.
- `Latitude` and `Longitude` present.
- `eventTime` and `DateTimeOfLog` present.
- `soc` and `soH` mostly present.
- `Speed` and `IgnitionOn` present.
- CAN data includes current, voltage, regen, throttle, temperature, capacity, DTE, and charge-plug status.
- `charge_plug_status` is present but all observed values are `0`.

Missing from Evify 7.0:

- no real `driver_id`
- no `trip_id`
- no planned destination
- no order ID
- no restaurant/customer destination
- no prep time
- no charger slot availability

What Evify 7.0 can support now:

- pilot load testing
- vehicle-level live fleet monitoring
- vehicle-proxy behavior profiles after code fix
- generated trip/session IDs after code fix
- GPS trip reconstruction
- stop/wait window analysis
- battery drain baseline analysis
- H3 area clustering
- context-aware opportunistic charging
- scorecards/coaching using vehicle proxy

What Evify 7.0 cannot honestly support alone:

- true human-driver personalization
- full food-order assignment intelligence
- true restaurant wait-time intelligence
- customer destination planning
- real charger slot availability
- V6 driver embeddings
- RL nudge optimization

---

## 6. Pilot Intelligence Decision

### Trip IDs

Evify does not need to provide `trip_id`.

Trickee should generate trip/session IDs:

```text
trip starts = ignition ON + speed above movement threshold + valid GPS
trip continues = same vehicle session while moving or briefly stopped
trip ends = ignition OFF or stopped beyond configured timeout
trip_id = vehicle_or_regno + start_timestamp + short hash/sequence
```

Current code status:

- `trips.id` exists and defaults to UUID.
- `trip_inference.py` creates trip rows from ignition/speed/GPS.
- Evify 7.0 now gets a vehicle-proxy driver from `RegNo` or `VehicleId`, so trip inference can populate rows even without a real Evify driver ID.

Remaining pilot/production improvement:

- persist `trip_source = gps_inferred` or equivalent metadata later if schema is expanded
- preserve migration path to real driver IDs

### Driver Profiles

Pilot decision:

- Use `RegNo` or `VehicleId` as temporary profile key when no real driver ID exists.
- Label it as vehicle-attached behavior.
- Do not claim it is a true driver identity.

Production target:

```text
vehicle_behavior_profile
  -> driver_behavior_profile after Evify provides driver mapping
```

### Opportunistic Wait/Charging Intelligence

Use this product name for pilot:

```text
Context-aware opportunistic charging intelligence
```

Do not call it full order wait-time intelligence unless order feed data exists.

Inputs available now:

- ignition status
- ignition ON/OFF duration
- speed near zero
- SOC and SOC trend
- GPS stop location
- area/H3 zone
- nearby chargers
- traffic/road context
- historical stop pattern

Stop classification target:

```text
charging_wait
restaurant_or_pickup_wait
traffic_wait
crossroad_or_signal_wait
idle_wait
depot_wait
unknown_stop
```

Recommendation rule:

- recommend charging only when stop confidence and charging value are high
- do not recommend charging for short traffic/crossroad/signal stops
- do not invent restaurant/order wait time without order context
- always mark charger slot availability as unconfirmed unless a real slot API is connected

---

## 7. Current API Surface

Core:

- `POST /api/v1/auth/login`
- `POST /api/v1/auth/firebase-login`
- `GET /api/v1/auth/signup-options`
- `POST /api/v1/auth/access-request`
- `GET /api/v1/auth/me`
- `GET /api/v1/auth/ws-ticket`
- `POST /api/v1/auth/fcm-token`
- `DELETE /api/v1/auth/fcm-token`
- `POST /api/v1/auth/logout`

Telemetry:

- `POST /api/v1/telemetry/evify`
- `POST /api/v1/telemetry/evify/bulk`

Vehicles and drivers:

- `GET /api/v1/vehicles`
- `GET /api/v1/vehicles/me`
- `GET /api/v1/vehicles/{vehicle_id}`
- `GET /api/v1/vehicles/{vehicle_id}/telemetry`
- `GET /api/v1/drivers`
- `GET /api/v1/drivers/me`
- `GET /api/v1/drivers/{driver_id}`
- `GET /api/v1/drivers/{driver_id}/trips`
- `GET /api/v1/drivers/{driver_id}/profile`
- `POST /api/v1/drivers/{driver_id}/profile/update`
- `POST /api/v1/drivers/{driver_id}/coaching`

Prediction and routes:

- `POST /api/v1/predictions/infer/{vehicle_id}`
- `GET /api/v1/predictions/{vehicle_id}/history`
- `POST /api/v1/routes/score`
- `POST /api/v1/routes/reroute`
- `POST /api/v1/routes/explain`

Intelligence:

- `GET /api/v1/intelligence/drivers/{driver_id}/behavior`
- `GET /api/v1/intelligence/drivers/{driver_id}/live-profile`
- `GET /api/v1/intelligence/drivers/{driver_id}/live-decision`
- `POST /api/v1/intelligence/drivers/{driver_id}/live-decision`
- `GET /api/v1/intelligence/fleet/live`
- `GET /api/v1/intelligence/live-map`
- `GET /api/v1/intelligence/reports/weekly`
- `GET /api/v1/intelligence/reports/charts`
- `GET /api/v1/intelligence/reports/daily-impact`
- `POST /api/v1/intelligence/context`
- `POST /api/v1/intelligence/wait-time`
- `POST /api/v1/intelligence/orders/assign`
- `POST /api/v1/intelligence/charging/decision`
- `GET /api/v1/intelligence/history/driver-behavior`
- `GET /api/v1/intelligence/history/nudges`
- `GET /api/v1/intelligence/history/order-assignments`
- `GET /api/v1/intelligence/history/charging-decisions`
- `GET /api/v1/intelligence/history/waits`

AI features:

- `POST /api/v1/notifications/personalize`
- `POST /api/v1/assistant/message`
- `POST /api/v1/battery/insight`
- `POST /api/v1/chargers/recommend`
- `POST /api/v1/fleet/summary`

Admin and ops:

- `GET /api/v1/admin/metrics`
- `GET /api/v1/admin/users`
- `PATCH /api/v1/admin/users/{user_id}/mapping`
- `GET /api/v1/admin/fleets`
- `GET /api/v1/admin/drivers`
- `GET /api/v1/admin/access-requests`
- `POST /api/v1/admin/access-requests`
- `POST /api/v1/admin/access-requests/{request_id}/approve`
- `POST /api/v1/admin/access-requests/{request_id}/reject`
- `GET /api/v1/alerts`
- `POST /api/v1/alerts/{alert_id}/resolve`
- `/ws/live-map`

---

## 8. Production/Pilot Hardening Still Required

P0 before pilot:

1. Completed 2026-05-27: ran `alembic upgrade head` and verified revision `0012_access_request_vehicle_hint`.
2. Completed 2026-05-27: added Evify 7.0 aliases to `evify_adapter.py`.
3. Completed 2026-05-27: implemented vehicle-proxy driver creation from `RegNo` or `VehicleId` when no real driver ID exists.
4. Completed 2026-05-27: confirmed generated trip/session rows populate under Evify 7.0 replay.
5. Partially completed 2026-05-27: bounded 500-row bulk replay passed against configured Postgres/Cloud SQL at about 82.55 rows/sec after DB-bound bulk optimization.
6. Still required: full load test `/api/v1/telemetry/evify/bulk`:
   - 500 rows accepted
   - 501 rows rejected with 413
   - 50 concurrent 500-row batches tested
   - use `production/backend/scripts/replay_evify_bulk.py` to replay `Evify data 7.0` into the real bulk endpoint
   - temporarily raise `TELEMETRY_RATE_LIMIT_PER_MINUTE` in staging for capacity testing, or expected HTTP 429 responses will hide DB/API capacity
7. Confirm scheduled WebSocket fanout does not block ingest under dashboard load.
8. Configure/verify `REDIS_URL`, `LIVE_STATE_REDIS_ENABLED=true`, and `LIVE_STATE_TTL_SECONDS=300` for Redis live state, rate limits, cache, and pub/sub in pilot.
9. Verify external API cache/quota behavior under replay.
10. Verify FCM production push receipt on deployed Vercel URL.
11. Keep WhatsApp soft-locked until opt-in, templates, provider, and abuse limits are implemented.

P1 before wider pilot:

1. Persist or compute H3/area clusters for recurring stop zones.
2. Add context-aware stop classifier for traffic/crossroad/signal vs useful wait.
3. Add dashboard labeling that distinguishes vehicle-proxy profile from real driver profile.
4. Expand replay/load-test coverage using Evify Data 7.0.
5. Add telemetry adapter regression tests for Evify 7.0 payload keys.
6. Add performance checks for latest-vehicle/latest-driver queries.
7. Add data-quality dashboard cards for SOC jumps, missing driver IDs, missing charge plug, and GPS gaps.

Latest backend verification - 2026-05-27:

- Backend unit/eval suite: 51 tests passed.
- Backend compile: passed.
- Alembic single-head check: `0012_access_request_vehicle_hint`.
- Configured Postgres/Cloud SQL migration state: `0012_access_request_vehicle_hint (head)`.
- Focused Evify 7.0 adapter/proxy/trip regression tests: 3 passed.
- Bounded Evify 7.0 bulk replay: 500 rows inserted in 6.06s ingest time, about 82.55 rows/sec.

Latest frontend verification - 2026-05-26:

- Frontend lint: passed.
- Frontend production build: passed.
- Render `/health`: 200 OK, V4.1 model ready.
- Google external context smoke:
  - Directions: `google_directions`
  - Elevation: `google_elevation`
  - Chargers: `google_places_new`
- Source/docs secret-pattern scan excluding env files found no concrete exposed Google/API secret values.
- Pilot CI workflow added at `.github/workflows/pilot-ci.yml` for backend compile/tests/Alembic head sanity, frontend lint/build, and tracked env/service-account blocking. This is a CI gate only; production Render/Vercel deployments still require post-deploy smoke verification.

Open dependency findings:

- Frontend dependency audit still flags `next@14.2.35`; npm's available automated fix is a breaking Next 16 migration.
- Backend dependency audit flags `python-jose`, `python-multipart`, `starlette`, `torch`, `joblib`, `pytest`, and transitive `pyjwt`.
- Handle these in a dependency-hardening branch with compatibility testing rather than force-upgrading on the pilot branch.

---

## 9. Notification Layer

Current implemented notification surfaces:

- Dashboard alerts feed.
- Alert persistence in `alerts`.
- Nudge events in `nudge_events`.
- FCM token registration endpoints and `device_push_tokens`.
- Firebase FCM service exists behind config.
- LLM notification personalization endpoint exists.
- Alert-triggered FCM now calls the grounded personalization layer before sending.
- Browser foreground FCM messages now surface via the Notification API.
- Background FCM is served by `/firebase-messaging-sw.js`; notification clicks now default to `/alerts` unless a safe same-origin `data.url` is provided.
- `POST /api/v1/alerts/test-push` sends a test push to the current user's active browser tokens and records an FCM nudge event.

Not yet verified/implemented:

- End-to-end FCM receipt on deployed Vercel URL.
- Firebase browser permission and token registration must be confirmed in the deployed browser session.
- WhatsApp sending.
- WhatsApp opt-in management.
- WhatsApp template approval.
- WhatsApp cost/rate monitoring.

Recommended production shape:

```text
Backend alert/decision engine
  -> dashboard alert/feed
  -> FCM/browser push after deployed verification
  -> WhatsApp fallback/high-priority channel after opt-in and templates
```

---

## 10. Model And Data Quality Status

Current production inference:

- V4.1 model path in config:
  - `battery_model_v4_1.pth`
  - `scaler_v4_1.joblib`
  - `y_scaler_v4_1.joblib`
- AI engine uses latest telemetry window and SOC-quality guard.
- Inference is on demand, not per telemetry row.

V5-A status:

- Training script exists in `app/ml/v5a_training.py`.
- 24 features are defined: 20 physics + 4 behavior features.
- SOC delta quality filtering exists.
- V5-A is not promoted as the production inference model.

Evify Data 7.0 model implication:

- Data can support vehicle-proxy behavioral training after adapter/proxy fixes.
- It cannot support true per-human driver embeddings without driver mapping.
- Impossible SOC jumps must stay filtered from training/evaluation and charging detection.

---

## 11. What Is Safe To Demo

Safe if environment and data are loaded:

- public landing page
- workspace auth flow
- admin access approval
- fleet dashboard
- vehicle forecast page
- live map with REST/WebSocket fallback
- alerts feed
- route scoring and route explanation
- decisions page using controlled order/wait/charging inputs
- daily impact report
- reports/charts
- AI workspace demos with fallback-safe LLM
- battery insight
- charger recommendation with "availability not confirmed"
- fleet summary
- driver coaching from available telemetry

Must be framed carefully:

- driver profile is vehicle-proxy if real driver ID is missing
- trip ID is Trickee-inferred, not Evify-provided
- opportunistic charging is context-aware, not guaranteed order wait-time
- charger slot availability is unconfirmed unless real slot API is integrated
- order assignment and 3-option charging are backend-capable but need live order data for real production value

Do not claim as live production:

- full food-platform order intelligence
- real-time charger slot availability
- WhatsApp delivery
- RL nudge optimization
- V6 driver embeddings
- MQTT/Timescale streaming architecture

---

## 12. Final Pilot Position

Current codebase is stronger after the 2026-05-27 adapter/proxy/replay hardening, but full pilot sign-off still needs concurrency and live-state verification.

The most important blockers are not the AI features. They are:

1. Bulk ingest concurrency test.
2. WebSocket fanout load test.
3. Redis live-state runtime proof in deployed Render environment.
4. External API cache/quota behavior under replay.
5. FCM deployed verification.

After these are fixed and verified, Trickee can honestly pilot:

```text
vehicle-level EV intelligence
GPS trip reconstruction
context-aware charging opportunities
battery/range insights
fleet monitoring
driver/vehicle behavior profiles
fallback-safe AI explanations
```

The following remain post-pilot or integration-dependent:

```text
true driver identity
order-aware wait-time intelligence
live charger slot availability
WhatsApp delivery
V6 embeddings
RL nudge optimizer
MQTT/Timescale streaming stack
```

---

## 13. Future Backlog Summary

A long cross-source audit was moved to `future_backlog_cross_source_audit.md` so this file remains focused on current implementation status and pilot readiness.

Important backlog themes captured there:

- Auth future implementation: invite-code or QR onboarding for drivers. Admin should generate an invite linked to an existing driver profile/vehicle proxy; the driver signs up from that invite, so the backend can map `supabase_user_id` to the correct internal `driver_id` without guessing from Gmail/name alone.
- Android-first rider app for fleets without direct Evify telemetry API access.
- PostGIS geometry columns and persistent H3 cells for spatial intelligence.
- H3 aggregation tables for pickup/wait clusters, low-SOC hotspots, and charging opportunity zones.
- Formal probabilistic operational-state FSM beyond the current rule-based `wait_classifier.py`.
- Background worker infrastructure for heavy inference, aggregation, reports, notifications, and data-quality jobs.
- Real-time frontend charts with time-range filters and no static graph images.
- Completed PWA/offline/install/push-notification experience.
- Persistent range/SOC/risk badge across driver and fleet views.
- Past trip playback on map with GPS polyline, stops, SOC, and events.
- Driver rewards, incentive tiers, and fairness normalization.
- Profit/delivery-count impact estimates per driver.
- Confidence-scored opportunistic charging pipeline.
- Seven-day departure schedule and route plan.
- Learned restaurant wait-time intelligence from stop/H3 patterns.
- Harsh acceleration, braking, jerk, and missed-regen event detection.
- Peak-hour, holiday, and occasion-aware intelligence.
- Pitch/demo asset production requirements.
- Pricing tiers, feature soft-locks, and entitlement gating.
- Formal ABAC beyond current role/fleet/driver filters.
- Abzo/multi-fleet white-label support.
- AI/model eval tables and model-drift tracking.
- Swiggy, Zomato, Google Maps MCP, Twilio, Bolt.Earth, Pulse Energy, and UBC integrations.
- Wait/order/charging frontend workflow completion.
- ChargePlugStatus verification and CAN current artifact monitoring.
- Destination/place-intent confidence architecture.

Current interpretation:

- These are future or pilot-plus backlog items unless Section 2-12 above marks them as already implemented.
- They must not be represented as shipped functionality in pitch/demo material.
- Pilot-critical items from this backlog are already promoted into Section 8: Evify 7.0 adapter aliases, vehicle-proxy driver creation, generated trip/session inference, bulk ingest load testing, WebSocket fanout testing, and FCM deployed verification.

---

## 14. Latest Production Feature - Mobile Action Button Pilot Foundation

Status: implemented in production codebase on 2026-05-29.

Source:

- `Trickee/mobfeatures.md`
- `Trickee/analysis/mobfeatures.md`
- Extracted: 2026-05-29
- Confidence: High for implemented backend/app scaffold; Medium for field reliability until Android device testing is completed.

Implemented backend surface:

- Added dedicated mobile persistence tables for phone GPS, action-button trip sessions, waiting events, charging sessions, and issue events.
- Added Alembic migration `0013_mobile_action_button`.
- Added `GET /api/v1/mobile/me`.
- Added `POST /api/v1/mobile/location`.
- Added `POST /api/v1/mobile/voice/resolve-destination`.
- Added `POST /api/v1/mobile/trips/start` and `POST /api/v1/mobile/trips/end`.
- Added `POST /api/v1/mobile/charging/start` and `POST /api/v1/mobile/charging/end`.
- Added `POST /api/v1/mobile/waiting/start` and `POST /api/v1/mobile/waiting/end`.
- Added `POST /api/v1/mobile/issues`.
- Added driver-scoped `GET /api/v1/mobile/alerts` and `POST /api/v1/mobile/alerts/{alert_id}/ack`.

Implementation notes:

- Mobile phone GPS is stored separately from Evify vehicle telemetry in `mobile_location_points`.
- Location pings can update Redis live state with `source = android_app` when Redis live-state is enabled.
- Action endpoints accept idempotency keys so the mobile offline queue can retry without duplicating sessions.
- Voice destination handling is backend-owned and currently performs deterministic text cleanup only. External Google Places/Routes or LLM-backed place resolution remains a follow-up because privileged API keys must not live in the mobile app.
- Driver access requires an approved mapped `driver` user with `driver_id`.

Implemented mobile app foundation:

- Added standalone React Native CLI Android app at `production/trickee-driver-mobile`.
- Kept Trickee logic isolated under `src/features/trickee-driver`.
- Added isolated services for backend API, Supabase auth, location tracking, FCM registration, voice input, and offline queue.
- Added Android permissions for foreground/background location, foreground service, notifications, and internet.
- Implemented the MVP action-button gestures:
  - single tap starts voice destination trip flow
  - double tap starts charging
  - swipe right starts waiting
  - long press opens issue reporting
- Added basic trip end, waiting end, charging end, issue submit, and mobile state sync.

Remaining verification:

- Run the React Native app on an Android device/emulator with real Supabase and Firebase config.
- Verify `google-services.json` and FCM delivery through Firebase App Distribution setup.
- Verify background geolocation behavior on target Android versions and battery-optimization settings.
- Add production Google Places/Routes-backed destination resolver on the backend when map API keys and quota policy are finalized.

---

## 15. Latest Pilot Verification - Deployed Bulk Ingest, Redis Live State, And WebSocket Load

Status: verified and documented on 2026-06-02.

Code/doc changes:

- Added `production/backend/tests/test_bulk_ingest_api.py`.
- Updated `production/backend/scripts/replay_evify_bulk.py` so replay batching respects both:
  - max 500 rows per request
  - approximate request body byte cap, default `1,800,000` bytes
- Updated `Trickee/analysis/pilot_testing_plan.md` with deployed verification evidence.
- Pushed commit `f8f4d38` (`Verify deployed ingest and harden replay batching`).

Local regression coverage added:

- 500-row bulk ingest is accepted through the actual FastAPI route.
- 501-row bulk ingest is rejected with HTTP `413`.
- Duplicate `(vehicle_id, recorded_at)` payloads do not create duplicate telemetry rows.

Focused local verification:

- Bulk ingest API regression tests: passed.
- Evify 7.0 adapter/bulk ingest regression tests: passed.
- Redis/live-map fallback preference tests: passed.
- WebSocket manager tests: passed.
- Byte-aware Evify 7.0 replay dry run: 48 files, 90,833 rows, 360 deploy-safe batches.

Deployed Render verification:

| Check | Result |
|---|---|
| `GET /health` | 200 OK |
| `model_ready` | `true` |
| `redis_configured` | `true` |
| `live_state_redis_enabled` | `true` |
| `GET /api/v1/auth/me` | 200 OK as `trickee_admin` |
| 501-row bulk request | HTTP `413`, rejected correctly |
| Generated 500-row bulk request | 200 OK, 500 rows accepted |
| Live map after deployed ingest | Matching point returned `source = redis_live_state` |
| 20 concurrent generated 500-row batches | 20/20 succeeded, 10,000 rows accepted |
| Byte-aware Evify 7.0 deployed replay slice | 20/20 succeeded, 5,000 rows accepted |
| WebSocket fanout with 50 active sockets | Bulk 500-row ingest still returned 200 OK |

Important finding:

- The original 500-row replay assumption was incomplete because deployed middleware also enforces `MAX_REQUEST_BODY_BYTES = 2,000,000`.
- Raw Evify 7.0 records can exceed that byte cap even when row count is 500.
- The replay script now chunks by byte size as well as row count.

Performance interpretation:

- Correctness is verified for deployed auth, row cap, byte-aware replay, Redis live-state, and WebSocket fanout.
- Concurrent bulk replay latency is high and should be treated as backfill/replay behavior, not realtime UX behavior.
- Pilot live telemetry should use smaller frequent batches; 500-row batches are suitable for historical replay/backfill.

Still required before full pilot sign-off:

- FCM deployed verification on the Vercel URL.
- Full 50-concurrency byte-aware raw Evify replay after temporarily raising staging `TELEMETRY_RATE_LIMIT_PER_MINUTE`.
- Single-row ingest latency test with 0, 10, 50, and 100 WebSocket clients.
- Real Android device verification for the React Native driver app.

---

## 16. Rohith Android Mobile Frontend Adoption

Status: adopted as the mobile UI baseline.

What changed:

- Compared the original `origin/main` mobile app with the Rohith Android branch.
- Chose the Rohith mobile frontend as the go-forward driver app UI.
- Restored/kept the Rohith screen structure under:
  - `production/trickee-driver-mobile/src/screens`
  - `production/trickee-driver-mobile/src/components`
  - `production/trickee-driver-mobile/src/navigation`
  - `production/trickee-driver-mobile/src/constants`
  - `production/trickee-driver-mobile/src/theme`

Current interpretation:

- Future mobility features must be integrated into the Rohith UI rather than replacing it.
- UI changes should stay minimal unless the feature genuinely needs a new driver control surface.

---

## 17. Mobile Backend Endpoint Integration

Status: implemented in the recovered mobile source; runtime backend verification still depends on local backend/auth.

Mobile services added/restored:

- `src/services/api.ts`
- `src/services/types.ts`
- `src/services/mobileLocation.ts`
- `src/services/backgroundLocation.ts`
- `src/services/liveMapSocket.ts`
- `src/services/offlineQueue.ts`
- `src/services/nativeQuickActions.ts`

Backend endpoints covered by the mobile service layer:

- `GET /api/v1/mobile/me`
- `GET /api/v1/mobile/alerts`
- `POST /api/v1/mobile/alerts/{alert_id}/ack`
- `POST /api/v1/mobile/location`
- `POST /api/v1/mobile/trips/start`
- `POST /api/v1/mobile/trips/end`
- `POST /api/v1/mobile/charging/start`
- `POST /api/v1/mobile/charging/end`
- `POST /api/v1/mobile/waiting/start`
- `POST /api/v1/mobile/waiting/end`
- `POST /api/v1/mobile/issues`
- `POST /api/v1/assistant/message`

Remaining work:

- Add mobile API methods for:
  - `POST /api/v1/mobile/voice/resolve-destination`
  - `POST /api/v1/mobile/voice/copilot`
- Use those methods from the Trip voice destination flow and Copilot voice flow.

---

## 18. Background GPS, Offline Queue, And Live State

Status: implemented as app services; production reliability requires device validation.

Implemented:

- Foreground mobile location posting.
- Background location service wrapper.
- Offline queue for retryable mobile events.
- Live-map WebSocket connection and snapshot merge into mobile state.
- Tracking-state derivation for ready/trip/waiting/charging/emergency context.

Remaining work:

- Validate on physical Android hardware with battery optimization enabled/disabled.
- Resolve `react-native-background-geolocation` license status before production field testing.
- Confirm backend deduplication and offline replay behavior with real network interruptions.

---

## 19. Android OS Quick Access

Status: implemented and emulator-verified for tile visibility.

Implemented native Android bridge:

- `TrickeeActionModule.kt`
- `TrickeeActionPackage.kt`
- `TrickeeActionReceiver.kt`
- `TrickeeQuickActions.kt`
- `TrickeeQuickTileService.kt`

System surfaces:

- Persistent notification actions:
  - SOS
  - Copilot
  - Trip
  - Charging
- Quick Settings tiles:
  - `Trickee SOS`
  - `Trickee Copilot`
  - `Trickee Trip`
  - `Trickee Charge`

Current dispatch behavior:

- SOS -> `POST /api/v1/mobile/issues`
- Trip -> `POST /api/v1/mobile/trips/start` or `/end`
- Charging -> `POST /api/v1/mobile/charging/start` or `/end`
- Copilot -> `POST /api/v1/assistant/message`

Android behavior note:

- Quick Settings tiles are not auto-added by Android. Drivers must add them from the Quick Settings edit panel unless the app later uses Android 13+ `StatusBarManager.requestAddTileService`.

Remaining work:

- Add a `Trickee Wait` tile if waiting must be available from the top panel.
- Add distinct tile icons instead of the generic launcher icon.
- Validate tile taps end-to-end with a real authenticated backend session.

---

## 20. Android Build And Emulator Demo

Status: local command-line emulator demo was working before the reset; source has been restored.

Build/tooling changes:

- JDK 17 installed/configured.
- Android SDK command-line tooling installed.
- API 34 emulator image installed.
- API 35 platform installed for AndroidX Work compatibility.
- NDK `27.1.12297006` installed.
- AVD created:
  - `Trickee_API_34`
- Build compatibility updates:
  - `compileSdkVersion = 35`
  - `minSdkVersion = 24`
  - `android.suppressUnsupportedCompileSdk=35`
  - `reactNativeArchitectures=x86_64` for emulator demo builds
  - Android manifest label override with `tools:replace`

Important workaround:

- Reanimated/Ninja fails when building from the long OneDrive path.
- Building from a short `T:\` subst path allowed `:app:installDebug` to pass.

Verified before reset:

- Debug APK installed on emulator.
- App launched as `com.trickeeandroid/.MainActivity`.
- Metro served the bundle after `adb reverse tcp:8081 tcp:8081`.
- Rohith onboarding UI rendered.
- Quick Settings tiles were visible after adding them to the emulator.

Remaining work:

- Re-run `:app:installDebug` after the current recovery to confirm the restored tree still builds.
- Parameterize emulator-only ABI settings before physical-device/release builds.

---

## 21. Reset Recovery State

Status: repaired on 2026-06-25.

Problem:

- A local `git reset --hard HEAD~1` and branch switching reverted tracked files to `origin/main`.
- Recent analysis entries were uncommitted and disappeared from `daily_logger.md`.
- The current branch no longer contained the recovered mobile source until it was restored.

Recovery:

- Located reflog commit:
  - `8f697f7 mobile-voice features done`
- Restored:
  - `production/trickee-driver-mobile`
- Reconstructed missing analysis history in:
  - `Trickee/analysis/daily_logger.md`
  - `Trickee/analysis/built_implementation_and_remaining_work.md`

Current truth after recovery:

- Rohith mobile UI source is back in the working tree.
- Backend service layer and quick action native bridge are back.
- Four Quick Settings tiles are back in source.
- The current Rohith UI still does not contain the final gesture Action Button implementation.
- The current Rohith UI still does not contain the full `Trickee Trip` voice destination flow.

Next implementation target:

- Add the in-app driver Action Button gesture layer:
  - single tap -> start trip with voice destination
  - double tap -> start charging
  - swipe right -> start waiting
  - long press -> emergency/issue
  - swipe left -> end trip
- Add the voice layer for `Trickee Trip`:
  - request microphone permission
  - capture regional-language speech with `@react-native-voice/voice`
  - send transcript to backend `/mobile/voice/resolve-destination`
  - start trip with resolved destination text/confidence
  - keep raw audio off the mobile/backend MVP unless explicitly required

---

## 22. Post-Reset Empty Folder Cleanup

Status: completed on 2026-06-25.

Cleanup performed:

- Removed empty reset leftovers under `production/trickee-driver-mobile`.
- Removed only directories that were confirmed empty.
- Removed old scaffold shells including:
  - empty `src/features`
  - empty old `src/services/trickee*` folders
  - empty old Android package folder `android/app/src/main/java/com/trickeedrivermobile`
  - empty iOS shell folders
  - empty `__tests__`

Verification:

- Full repository empty-directory scan now returns:
  - `EMPTY_COUNT=0`

Current caution:

- The working tree still has a large diff against `origin/main` because the restored Rohith mobile state is intentionally different from main.
- This cleanup did not stage or commit the recovered mobile work.

---

## 23. Mobile Validation And Push Gate

Status: partially validated on 2026-06-25; not pushed.

Checks run:

- `npm.cmd run lint`
- `npx.cmd tsc --noEmit`
- Android `:app:assembleDebug` attempted with cached Gradle 8.3 and the short `T:\` path workaround.

Results:

- Lint passed with warnings only.
- TypeScript passed.
- Android build did not complete because Gradle dependency resolution needs artifacts that are not available offline in this sandbox.

Observed Android build blocker:

- Gradle wrapper download is blocked by sandbox network restrictions.
- Cached Gradle can run, but offline resolution fails for Android/Gradle/Kotlin artifacts such as:
  - `com.android.tools.build:gradle:8.2.1`
  - `org.jetbrains.kotlin:kotlin-gradle-plugin:1.9.22`
  - related transitive dependencies

Decision:

- No branch was pushed because the requested condition was to push only after a good build check.
- Next push attempt should happen after running `:app:assembleDebug` in an environment with normal Gradle network access or a complete Gradle cache.

Follow-up:

- User ran the Android build locally from the short `T:\android` path after cleanup.
- Result:
  - `BUILD SUCCESSFUL in 3m 7s`
  - `263 actionable tasks: 259 executed, 4 up-to-date`
- This clears the Android build gate for pushing the recovered mobile branch.

---

## 24. Latest Mobile Branch Pull And App Launch

Status: completed on 2026-06-30.

Branch state:

- Current branch:
  - `codex/recover-rohith-mobile-build`
- Pulled latest remote commit:
  - `197280e Update package-lock peer deps, env example, add rohith-trickee-android scaffold`
- Local branch is aligned with:
  - `origin/codex/recover-rohith-mobile-build`

Runtime start:

- Started Metro from:
  - `production/trickee-driver-mobile`
- Booted emulator:
  - `Trickee_API_34`
- Installed existing debug APK directly with:
  - `adb install -r`
- Launched:
  - `com.trickeeandroid/.MainActivity`

Verification:

- Metro dev server ready.
- Emulator online as `emulator-5554`.
- APK install returned `Success`.
- App process was running.
- Android foreground focus confirmed `com.trickeeandroid.MainActivity`.

Current caution:

- `:app:installDebug` still intermittently fails on Gradle/CMake output snapshotting.
- Direct APK install works after the successful `assembleDebug` artifact exists.
- The latest pulled commit did not change mobile source behavior; it updated lock/env/scaffold metadata.

---

## 25. Local Backend Login And Emulator Demo Stabilization

Status: implemented on 2026-06-30.

Built/changed:

- Local backend demo startup path:
  - `.env` configured locally for SQLite, legacy auth, and demo seed.
  - Demo seed run with Python 3.11.
  - Uvicorn backend started on `0.0.0.0:8000`.
- Mobile API path:
  - Android continues to use `http://10.0.2.2:8000/api/v1`.
  - Driver login verified with the seeded demo account.
- Rohith UI preservation:
  - No layout or visual redesign was made.
  - Invalid Copilot icon prop was changed from `microphone-message` to a supported MaterialCommunityIcons name, `account-voice`.
- Local emulator stability:
  - Native background GPS is gated off for the current local AOSP emulator.
  - The background GPS service code remains in the app for a Google Play Services emulator or physical device.

Verification:

- Backend is reachable on port 8000.
- `/api/v1/auth/login` returns a valid driver token for `driver1@evify.in`.
- App successfully moved past the sign-in screen and loaded the Rohith dashboard.

Remaining production requirement:

- Re-enable and validate `react-native-background-geolocation` on a real Google Play Services Android target.
- Configure the valid package/license path for `com.trickeeandroid`.
- Re-run Android build and device test after that native GPS configuration is ready.

## 2026-10-20 - Landing animation performance

The frontend performance changes are on `codex/landing-performance` from `origin/main` at `c12eeb6`. The animated intro, scroll chapters, Three.js route scene, magnetic controls, and moving field reel remain in place. Native browser scrolling replaces the perpetual Lenis frame loop. The scene now renders on a 30 fps demand schedule at a capped device pixel ratio, reuses sampled route points, and pauses when the tab is hidden. Scroll effects avoid animated blur, brightness, background position, and box shadow; the reel pauses outside the viewport. The intro sequence runs 1.8 times faster.

Verification: Next.js production build and TypeScript passed; targeted ESLint passed; 20 motion/API unit tests and 9 landing browser tests passed. Desktop and mobile rendered without page errors. The local same-origin backend proxy returned HTTP 200 for public signup options and expected HTTP 401 for unauthenticated account access. Sixty frontend API methods matched the deployed OpenAPI paths and methods after repairing the contract test harness. Backend routes and configuration were not changed.

Deployment: PR #7 passed all required CI and Vercel preview checks, then merged as `4a19aad10c1d7f4a8f873ded5938959aaebb7780`. Both Vercel production projects reached READY on that SHA; `www.trickee.co.in` and `trickee.co.in` point to the `trickee-evify-live` deployment. Live desktop (1280x800) and mobile (390x844) pages returned HTTP 200 with no browser page errors or horizontal overflow. Desktop still rendered the 3D canvas. The live same-origin `/api/backend/auth/signup-options` route returned HTTP 200 and unauthenticated `/api/backend/auth/me` returned the expected HTTP 401.

Remaining: profile scrolling on representative physical devices. Headless software-rendered frame timings are diagnostic only and cannot establish a universal no-lag guarantee.


## 2026-12-05 — Driver, finance and admin net earnings

Implemented manual/local-rate/unpaid trip classification, immutable rate/cost snapshots, daily operating take-home, work expenses, cash-versus-consumption separation and efficiency analytics in the driver app and finance website. Admin has reviewed rate publishing/assignment, integrated daily review, documented amount corrections and day expense/coverage controls. Source/provenance, finance/company/driver scope, offline account isolation and stable retries are preserved. Automatic verified bill retrieval remains blocked; no production seed or deployment was performed for this task.

Verification: 147 backend tests, 52 website tests/contracts/timezone checks, 18 mobile tests, website/mobile types, targeted website lint, production webpack build, isolated desktop/mobile finance/admin browser flow and fresh review. Driver release JS bundle and admin lost-response retry/rate UI checks passed. Native APK packaging is blocked by Gradle repository TLS/metadata access; details are recorded in `docs/finance-net-earnings-2026-12-05.md`. Real locality/energy rate cards require admin configuration; live database rollout and physical-device qualification remain release gates.


## 2026-12-05 — Finance earnings website deployed

Merged PR #9 as `9ad676d`; both Vercel production projects built, with `dpl_5e1EQcTSsUfAPrPmJmxCyHkE6ASq` serving trickee.co.in and www. Cloud Run `trickee-backend-earnings1205a` serves 100% with schema 0017. Read-only checks confirmed 15 finance tables/RLS/no public grants, valid constraints and no seeded new financial rows. Hosted CI passed; live desktop/phone onboarding, Google button, protected-page redirects and backend proxy checks passed. Automatic bill retrieval remains blocked.

The shared-schema upgrade briefly prevented old-revision cold starts; traffic was moved to the healthy new revision and live checks recovered. The old revision cannot be used unchanged as rollback against schema 0017. Full evidence and rollback constraints: `docs/finance-website-release-2026-12-05.md`. Temporary schema job removed; redundant build-only trigger execution cancelled. Real rate-card setup and Android APK/device qualification remain pending.

## 2026-12-07 — Driver earnings internal Android APK

Built the remaining driver earnings package, updated its API to the deployed South1 service and version to 1.0.10/code 11. Fixed an actual APK architecture mismatch; the runtime/ABI verifier failed before and passed after correction. Internal ARM64/x86_64 APK: `D:/Trickee-Releases/2026-12-07/Trickee-Driver-Earnings-1.0.10-arm64-x86_64.apk`, SHA-256 `26087c2c3e7662303319491af3352369872fcbc4f9f09e98120b99b0433bf368`.

Passed: 19 app tests, TypeScript, native release build/lint, APK signature/version/ABI/cleartext checks, 107-file source match and focused review. Disposable emulator installation, cold startup, intro/login rendering and Google account-entry launch checked. No authenticated driver flow was exercised. The existing native libraries run under Android's 16 KB compatibility mode; native 16 KB compliance, public signing and physical-device/account qualification remain public-release gates. Real reviewed rates/enrollment require configuration; automatic verified bill retrieval remains blocked. Website/backend preserved; no production seed. Owned helpers stopped. Evidence: `docs/driver-earnings-android-release-2026-12-07.md`.


## Location-based charging costs — released

Deployed reviewed station/area charging estimates, optional manual payments and audited corrections across driver, finance and admin. Charging purchase/cash analytics preserve consumption-based operating net; driver recovery and admin cancellation handle lost starts without inventing bills. PR11 feature merge5459b08; backend charging1208b100%, Vercel dpl_GvNUSnxB6Uq2AQGjdgSjXHtNn341 READY on both domains. Migration0018/RLS/ACL and real PostgreSQL lock races passed in private removable schemas; customer tables were not seeded. GitHub228 backend tests and frontend lint/build passed; local mobile68/web73/types/build passed.

Internal1.0.11/code12 APK and isolated native demo verified. Demo correction25 retains original22, day net968 and cash895. Original demo data preserved; emulator5584 left open. Automatic Google/operator tariff retrieval and bill collection remain unavailable; real reviewed coverage and public/native16KB/physical-device qualifications remain gates. Evidence, hashes, decisions and rollback constraints: docs/charging-cost-estimates-progress.md and D:/Trickee-Releases/2026-12-08/release-manifest.json.

### 12 December 2026 — production activity revision verified

Live: immutable revision 2bc9c7a7-0c44-53b8-a9b4-58847d754439, all20 accounts and1,220 daily rows; reporting11Dec18:00IST, provider cutoff6Dec. CloudRun activity1212e100%; website custom domains READY. Atomic activation preserved all prior rows across48 protected tables; repeat applied0 writes. All20 Finance/Fleet money and battery agree;25 actual CSVs reconcile, including704 charging rows totaling₹58,762.64. 141 focused backend and90 frontend plus3 new frontend cases and TypeScript passed. Actual rendered live-domain checks, source/calculation/chart controls and exports are documented in docs/analysis/2026-12-12-vehicle-activity-revision.md and the sanitized production receipt. Finance ledger reads now allow60seconds and Costs separately shows estimated purchases. No assigned approved production driver login exists for this cohort; identity/enrollment records remain untouched. Geography and passenger/payment assumptions stay explicit. Email, hosted-load, APK and model-training work remain paused.

### 12 December 2026 — final production capacity follow-up

Final serving revision activity1212f uses the identical activity1212e image with2Gi memory and concurrency4 (previous1Gi/80), after the log audit found one1024Mi memory-limit restart at1028Mi. Candidate health,20-account Finance/Fleet totals, API compatibility and role denials were rechecked before promotion. No data/schema/calculation/CPU/secret/service-account changes. Active-instance costs may increase; held hosted-load tests remain paused. Full receipt and limitations: docs/qualification/2026-12-12/vehicle-activity-production-release.json.

## 12 December 2026 — Finance/Fleet loading follow-up

Deployed PR25 source 5f3b9bddeeb134f152bd77927975819264cfebaf as backend trickee-backend-speed1212c, 100% traffic. Shared compact receipt projections plus hash-bound Redis reuse reduce repeated API reads to Finance 2.92 s / Fleet 6.92 s; first cache fill 7.75 s / 15.12 s. Latest actual rendered Finance/Fleet 9.48 s / 6.58 s; Trips, Reports, actual 20-row CSV and Mahindra missing-GPS details passed. All 20 accounts, money, trips/stops/locations and 180 API paths preserved. 56 focused tests and Pilot CI109 passed. No activity/payment/schema/role changes. Earlier browser runs were substantially slower; warm timings are not a first-load guarantee. Reporting/evidence dates and revision remain unchanged. Hosted-load testing, email, training and APK release remain paused. Evidence: docs/analysis/2026-12-12-dashboard-loading-speed.md and docs/qualification/2026-12-12/dashboard-loading-speed.json.

## 12 December 2026 — Fleet Vehicle Forecasts dropdown and model evidence

Fixed URL/local-state mismatch so selecting a vehicle navigates its forecast/details and retains entered trip distance. Fleet now reads existing canonical Finance-linked SOC results through the scoped model gateway instead of the dataset adapter/shell identity. Actual archived ML results for16 vehicles and explicit unsupported responses for4 Piaggio vehicles verified; trip inventory/range budgets remain separate and dated. PR27 head51a6c238b5707b7bd684a6c4e0e58553256c7baa, merge59e41b8256ef9c64b0d02e5353514227f841dfec; backend forecast1212a100%, frontend dpl_GhSiyFs9D3KyfNRoYYQLdxrJAMjjREADY. 28 backend/30 frontend checks, TypeScript and full CI113 passed. Actual live dropdown, predictions, retained25km, unsupported case and downloaded model CSV passed with no mocked responses. All20 totals/180API paths and original history unchanged; no model training, live-telemetry claim, data revision, emails, hosted-load tests or APK release. Details: docs/analysis/2026-12-12-fleet-vehicle-forecast.md.

## 12 December 2026 — Fleet hourly battery chart

Replaced the dataset Fleet vehicle's daily closing-inventory graph with a selectable00–24hIST battery view: estimated SOC line, hourly gain/drop bars, retained provider dots at original times, zoom and hourly values. Uses the shared timed trip/charging ledger, with regen/losses counted once. All840days/20vehicles reconcile; unknown/zero-work/provider-gap behavior and account isolation checked. Detailed reads now load full traces only in the selected day; all20 totals/sample counts unchanged.41backend/22frontend regressions, TypeScript and CI120 passed; frontend-only visual correction separately tested. Actual live SVG/date/vehicle/zoom/table/light/dark/390px mobile checks passed without mocks or unexpected writes. PR29+PR30, backend hourly1212b100%; no schema, data revision, model, payment or identity changes. Email/load/training/APK work stays paused. Evidence: docs/analysis/2026-12-12-fleet-hourly-battery.md.

## 12 December 2026 — Fleet map stop information

Live Fleet map now exposes waiting, parked and stationary intervals with vehicle, original start/end in IST, duration, location observation time and inference status. Filterable expandable list retains unlocated intervals; map areas open the same details by mouse/keyboard. Vehicle scope and refresh behavior checked. Default window retained counts: 3,180 waiting / 2,852 parked / 9,414 stationary, including 6,201 unlocated. Explicit limits: 24 retained intervals/vehicle/day, latest80 located map areas/list matches. Mahindra1691 has no invented GPS. All20 accounts and financial totals unchanged; no schema, dataset revision, identity or payment writes. 25backend/32frontend focused checks, TypeScript, targeted lint and live production browser checks passed. Backend mapstops1212a100%; PR32+PR33+PR34. Detailed evidence: docs/analysis/2026-12-12-fleet-map-stops.md and docs/qualification/2026-12-12/fleet-map-stops.json. Email/load/training/APK work stays paused.

## 12 December 2026 — Real Fleet charging station listings; publication blocked

PR36 implements sourced station markers/list instead of financial charging allowance locations, with5/10/25km controls, source/date/access/connector details and independent station loading. Published OpenChargeMap contributor India catalogue:1,812eligible listings, export8e3bedca dated22April2026, checked12December2026; source dates/CCBY4.0 retained and coverage explicitly partial. Default Fleet period finds12/22/63listings around19recorded coordinate histories. Older retained fixes keep their timestamps; Mahindra1691 gets no invented GPS or station proximity. All20accounts/financial totals unchanged.25backend/34frontend checks, TypeScript, targeted lint and fullCI137 passed. Actual local Next.js frontend against hosted candidate passed rendered popup/list/radius/scope/refresh/missingGPS/390px checks without mocks or unexpected writes. Backend realstations1212b remains candidate0%; existing mapstops1212a stays100%. Vercel blocked publication with402 api-deployments-free-per-day (>100), retry86400seconds; no installed/local-auth CLI fallback and no billing/plan change. Website is NOT updated yet; PR36 remains open for quota reset/owner resolution and final live verification. Evidence: docs/analysis/2026-12-12-fleet-real-charging-stations.md and matching qualification JSON. Dataset/schema/payments/raw telemetry unchanged; email/load/training/APK work remains paused.

## 12 December 2026 — Fleet vehicle review priorities and correct evidence labels

PR36 now also adds Critical/High/Medium/Low/Needsverification badges and filter, priority ordering and all20scrollable position cards. Shared backend priority uses dated planningSOC/reserve; no browser threshold calculation. Current period is2High/8Medium/10Low/0Critical; no fake Critical evidence. Position andSOC sources/clocks are separate; estimated inventory no longer says reportedSOC, estimated locations never receive a recordedGPS timestamp, and “Recorded heuristic” is replaced by explained review priority. Map/card/KPI levels agree.35backend/36frontend checks, TypeScript, targeted lint and fullCI138 passed. Actual local frontend against hosted vehiclepriority1212a candidate passed20cards/filter/order/refresh/marker/noGPS/390px checks without mocks or unexpected writes. All20financial totals and prior station/stop features are preserved. Candidate remains0%; production unchanged because trickee-evify-live still reports Vercel build/deployment limit failure. Detailed evidence: docs/analysis/2026-12-12-fleet-vehicle-review-priority.md and matching qualification JSON. No data revision, payments, raw telemetry, model training, email/load tests or APK publication.

## 12 December 2026 — AI single vehicle selector; backend released, website build blocked

AI workspace now uses one `codename — vehicle name` dropdown and derives its matching driver from explicit assignments. No first-driver fallback for conflicting/ambiguous mappings. All eight panels/voice/profile/coaching features remain; failed new-account reads clear retired choices. Names reuse existing Assumed Finance model references with original URLs/check dates in collapsed details; no terms or evidence overwritten.10backend/39frontend checks, TypeScript, targeted lint and fullCI140 passed. Actual local pages against hosted API passed all20exact labels, selection/context, Assistant/Profile and390px checks without response mocks or unexpected writes. PR36 mergedmain07d024a5. Backend aiselector1212a now100%,1CPU/2Gi/concurrency4; production API totals and all20vehicle scopes reconcile. This also releases the additive station/review-priority API fields. Visible frontend remains olde1eab738: main and explicit Vercel production builds still402 daily limit (>100; retry86400s). READY preview6ev9gJM has different production-scoped auth/runtime settings, so was not promoted. Actual current production AI page remains compatible (20drivers/20vehicles, two selectors, no errors). No billing/env/domain/auth change. Retry latestmain in production after quota resolution, then repeat actual website checks. Evidence: docs/analysis/2026-12-12-ai-single-vehicle-selector.md and matching JSON. No DB/schema/revision/payment/raw telemetry changes; email/load/training/APK remain paused.

## 12 December 2026 — Multiple orders in Fleet Decisions

Order details retains Single order and adds Multiple orders: add/edit/update/remove ten independent drafts, choose individual rows or all, evaluate selected rows and stop after the current order. Shared original request builders/validation; per-row retry cache avoids duplicate successful calls, edits invalidate only the affected row, and account/context/evidence changes retire work. Existing charts/history/planner/role guards retained; planner applies to the editor, not a combined battery budget. Known zero preparation now remains zero.44 Fleet checks (five new), TypeScript, targeted lint and CI143 passed. Actual local hosted-API page and 390px checks passed without response mocks or unexpected writes. Application b55295b, PR38 merge e4e6b19062669d45e5f101ec8873aff62b7bd2c1. Publication status: production_publication_blocked. **The visible website update remains unpublished.** The existing Vercel project rejected production publication: Both the main Git production build and an explicit production deployment were blocked by the Vercel daily build limit (>100). Explicit request returned HTTP402 api-deployments-free-per-day, retryAfter86400seconds.. Production source remains `e1eab738e2f7803069096e7e2a969767e26e0775`. No preview with different environment configuration was substituted for production. No authentication/environment/billing/domain settings were changed. Retry latest main in the existing production environment once the external limit permits it, then repeat the hosted Decisions checks. Backend remains aiselector1212a; no backend rollout was needed. No backend/schema/payment/identity/telemetry/dataset revision changes; draft orders are local, not persisted dispatch records. Evidence: docs/analysis/2026-12-12-fleet-multiple-orders.md and matching qualification JSON. Email/load/training/APK remain paused.

## 12 December 2026 — Order Decisions predicted SOC plot restored

The portfolio report had an empty range_accuracy series, leaving Prediction Tracking without the selected model plot. Decisions now reuses the existing authorized SOC model component for the chosen vehicle, with actual measured/target timestamps, archived-source labels, calculations, zoom and CSV. Both order modes retain it; vehicle/account switches retire old readers. Other charts/history/planner retained. No model SOC substitution into trip inventory, no invented Piaggio model, no GPS invention for Mahindra ckiv000001691. 46 Fleet checks, TypeScript, targeted lint and CI146 passed. Actual local hosted-API page checks passed Euler/Bajaj/Mahindra ckiv000001691 model points, Piaggio's unsupported reason, all 20 options, mode retention, zoom and mobile. Three downloaded CSVs reconcile raw values/dates and all forecast rows with the API; no response mocks or unexpected writes. PR40 app dfd85f7 merge 8cf56d7aaf579d9d71b8cca9ef49a36b6496f55c. **The new plot is not published to the production website yet.** The application branch and merged-main production builds were rejected by Vercel's daily build limit. Both Git status checks link to the build-rate-limit gate. No production deployment was created for this source. Current production remains deployment `dpl_Dy8TFDeZ6DPKDFXe2QRtaeGHnGuq`, source `e1eab738e2f7803069096e7e2a969767e26e0775`. Retry latest main in the existing production environment after the quota resets or the account owner resolves the limit, then repeat the hosted Decisions checks. No different project, preview environment, billing, domain or authentication settings were substituted. No backend/schema/model/activity/payment/identity/raw-telemetry changes. Evidence: docs/analysis/2026-12-12-order-decisions-soc-plot.md and matching qualification JSON/screenshots/CSVs. Email/load/training/APK remain paused.

## 12 December 2026 — Waiting duration/frequency fixed on the live graph

Live Wait Events now groups actual inferred waiting intervals by <5/5–<15/15–<30/30–<60/60+ minutes, frequencies650/129/12/1/0 for30Nov–6Dec:792intervals,2248.01known minutes,2.84min average. The old2032bar was assumed paid-trip turnarounds; this count remains separate, not lost. All waiting boundaries feed shared day/window totals, independent of24map samples; compact SQL/cache variant3 prevents truncation/stale projections. Parked/unknown-ignition stationary/unobserved time excluded; zero/unknown preserved. New Decisions/Reports controls (counts/minutes, summaries, sources/table, CSV,38pxbars without opaque hover) tested but not yet published due Vercel daily build limit; current old frontend gets correct duration/frequency rows in the existing API shape. Actual www.trickee.co.in/decisions verified all five bands and no2032wait bar.51frontend/25backend checks, TypeScript/lint and CI151 passed; one disposable PG fixture skipped, independently checked actual hosted PostgreSQL source64waits vs24samples. Three actual CSVs reconcile; desktop/mobile, periods and refresh/modes checked without response mocks or unexpected writes. All20account revisions/financial totals unchanged. PR42 app1daf049b74fd69f45826a9e954eda38a3293c066 merge243782f57f46f2497d8c3b5bb8aacf482e0952be. Backend waitingtime1212b100%,1CPU/2Gi/concurrency4; full non-image configuration/secret references preserved. No DB/schema/reseed/payment/raw/model changes; prior revisions retained. Evidence: docs/analysis/2026-12-12-waiting-time-frequency.md and matching JSON/screenshots/CSVs. Retry latest-main production frontend after quota resolution; core chart fix is live, enhanced controls and earlier queued UI features remain unpublished. Email/load/training/APK remain paused.


## 12 December 2026 — EMI explanation and page performance release

User authorized production publication. Release branch codex/finance-emi-release-1212 starts from origin/main 318be3c and excludes the dirty development checkout and unpublished recorded-distance-v3 revision. Added accessible daily cash-to-EMI explanation using the existing forecast engine, exact dated allocations, selected day context and matching CSV rows. Financial terms and payment history unchanged. All 20 production account/Fleet payloads matched before versus API candidate. Route Intel previously rendered 11,215 location buttons; now pages 24 searchable locations without dropping coordinates. Map setup survives parent renders and cancels timers on navigation; unopened Fleet screens load separately.

Checks so far: 19 backend tests, 46 focused frontend tests, three map performance regressions, TypeScript and targeted ESLint. Initial browser timing: Finance14.94s, Fleet15.30s; several warm Fleet routes below1s. API baseline Fleet9.06s/19.1MB decoded, Finance2.69s/3.18MB. First page audit had invalid-route and selector issues and is diagnostic only; final checks pending. No production DB/seed/migration/payment/identity mutations. Backend candidate emiinfo1212a at zero traffic, further final qualification required before promotion.


## Production verification — 12 December 2026

Frontend application commit 0ab2c13ceb9eff4b5f8d0cb4713c802d68f9b452 is READY on both trickee.co.in and www.trickee.co.in, deployment dpl_5v2qpjXPDHm8BF8UA213tg8zhDHa. Cloud Run trickee-backend-emiinfo1212b receives100% of traffic, immutable image sha256:54c565f102052b3b71bb7ffdca0c7b0b78f6641e2aea605952967e92c352a922. Prior revisions remain available for rollback. Exact environment/secret references, identity, resources, concurrency and volumes match the previous production service. All181 previous API paths and methods remain present.

Validated19 backend and120 frontend/Fleet tests (69 general,51 Fleet), TypeScript, targeted ESLint and remote production build. Actual authenticated browser checked21 main navigation screens plus10 OEM/account/no-GPS screens, with no uncaught page errors. Both JSA and all four Piaggio account pages were included. All20 same-origin account outlooks reconcile their13-row explanation, exact daily allocations, target and prior reservations with the existing portfolio engine. Downloaded actual20-account portfolio CSV reconciles payout₹13,66,905.79; actual140-row EMI CSV reconciles every explanation amount and provenance. Desktop hover, focus, Tab, Escape/focus return, vehicle selection, planning preview persistence and390px mobile tap/scroll/Close passed. New backend error-log entries:0 during checks.

Performance: Route Intel now renders24 searchable coordinate presets per page instead of11,215 buttons; no coordinate was removed or relabelled. Unopened Fleet screens load separately. The final Finance fresh browser reached urgent cards in7.08s and history in7.11s; repeat full navigation5.09s/5.11s. Initial Fleet6.62s in the sequential rendered audit; most warm Fleet routes1.06–1.38s, with map5.62s, Route Intel4.51s and impact6.00s. These are single-user local-network observations, not load/capacity or guaranteed latency. A cold OEM read previously took24.17s and blocked the entire Finance page; the new page exposes financial accounts independently. With an explicitly injected15-second OEM request delay and real server responses, urgent accounts were usable at5.91s before that request was released. The earlier14.94s/33.47s exploratory Finance timings used different completion gates and are not a controlled speedup comparison. Detailed and initial history reads still take several seconds.

Production financial and Fleet payloads match the before snapshot for all20 accounts:71,942.41km, payout₹13,66,905.79, charging purchases₹58,762.64, work cash₹11,64,258.33. Dataset revision remains2bc9c7a7-0c44-53b8-a9b4-58847d754439; evidence cutoff remains6December2026, reporting date11December2026. No production database, seed, migration, payment, identity, original telemetry or source timestamp changes. The separately prepared recorded-distance-v3 data revision remains local-only; this release does not claim it was published. Hosted load tests, email, model training and APK publication remain paused.

Focused self-review resolved map lifetime/timer work after removal, preserved all saved positions through pagination, avoided introducing stale permission caches, retained tenant gates and confirmed no financial double deduction. No critical/high finding remains in this release scope. Full reproducible receipts are in docs/qualification/2026-12-12/finance-emi-performance-release.json; private QA inputs/tokens stay outside Git. Release source remains on codex/finance-emi-release-1212; main was not merged.


## 12 December 2026 — Route Intel and seven-day picker

Corrected shared Fleet point selection, missing map marker assets, departure result mapping and selected-vehicle schedule requests. Replaced the coordinate button wall with a searchable vehicle-scoped select; preserve every saved point and original uncertainty. Fixed destination is default; optional daily rotation remains explicit.70 general/54 Fleet tests and40 final affected checks, TypeScript, lint and real-API local browser checks passed. No financial/data/backend changes. Branch codex/route-picker-departure-1212; publishing frontend then verifying live. Details: docs/analysis/2026-12-12-route-picker-departure.md.


Route picker release complete: e7402a5 / dpl_8w2hDa1TEWLZ77vm92pgw2S8PWjR READY on both custom domains.125 automated checks, TypeScript/lint/build and6 live dark-mode plus local light-mode journeys passed. All20 financial payloads and backend traffic unchanged. No route/timing evidence is invented. Qualification: docs/qualification/2026-12-12/route-picker-departure.json.


## 12 December 2026 — seven-day Fleet plan correction

Branch `codex/fleet-week-plan-1212` replaces repeated route scenarios with the shared full-day planner, a small scoped catalog, one model/number selector, hourly battery carry, explicit charging assumptions and deficits, compact plotted maps, CSV and immutable saved snapshots. Existing Finance/EMI/payment inputs and published v2 activity remain unchanged. See `docs/fleet-week-plan-2026-12-12.md` for rules, all-20 mapping, checks and release status. Hosted candidate verification passes all 20 vehicles, unchanged Finance/Fleet financial responses and existing API contracts. Final build, TypeScript, ESLint, 44 backend and 127 frontend checks pass. The release is prepared; production traffic has not yet switched.


### 13 December 2026 — live release verified

Application `b9f2d857aee77d385a219708a242f8e6a911e230` is live on both Trickee domains via Vercel `dpl_B9eaaCQXYVFpHhMR9Np1EWEK3A97`. Cloud Run `trickee-backend-weekplan1212` serves 100% traffic. The qualified image preserves all prior API/Finance outputs. Live all-20 catalog, selected vehicle APIs, responsive page, map plotting, refresh preservation and downloaded CSV checks pass; 44 backend and 127 frontend checks plus build/type/lint checks pass. Fresh authenticated browser first-ready was 9.66 s; previews were about one second, with no full-history download on Schedule. Future plans remain Estimated; source geography and intervening activity remain uncertain. See the detailed release/rollback report in `docs/fleet-week-plan-2026-12-12.md`.

Final live navigation check passes Fleet Overview → Route Intel → Schedule and Finance, including keyboard day selection and preserved chart zoom. Return to Schedule: 2.98 s in this single-user check; page/console/API errors: zero. Local QA helpers stopped; release is complete.


## 13 December 2026 — Finance account-first cards and scrollable tables

Branch `codex/finance-scroll-cards-1213` makes account counts primary, amounts secondary, and active Finance tables vertically scrollable with sticky headings. All rows/dates are retained; large cost/review lists load in scroll batches. Existing financial values and the 80-row repayment export match production; only a shared-ledger distinct received-account count is added. 76 general + 56 Fleet frontend checks and 40 focused backend checks pass; rendered candidate checks pass on desktop/mobile in both themes. See `docs/finance-scroll-2026-12-13.md` for affected flows and release status. Production build, type/lint gates, complete runtime-spec comparison and 13-row EMI popup checks pass. The qualified release is ready for production rollout.


### Finance scroll/card release — live verified

Commit `2eeb4c984d762f1af9804a8320c2abaae0c02589` is live on both Trickee domains via Vercel `dpl_6gvTitdqkGKgJPMbiVH3m2mD5ipJ`; Cloud Run `trickee-backend-financescroll1213` serves 100%. Account-first summary/OEM cards and continuous Finance scrolling/sticky headers pass live checks across all affected routes, both themes and mobile/desktop. All 20 accounts / 42 daily rows remain accessible; the 80-row actual repayment CSV is unchanged. No page/console/API errors or unexpected writes. 40 backend and 132 frontend checks, production build/type/lint gates and complete runtime-spec comparison pass. Details and rollback are in `docs/finance-scroll-2026-12-13.md`.


### All-Finance table pagination follow-up

Branch `codex/finance-all-scroll-1213` removes the last legacy portfolio Next/Previous controls, while all active Finance routes already use scrolling and sticky headers. The legacy table appends scoped API pages, preserves rows on retry/refresh, and discards late previous-company results. Seven focused scroll tests and 78 general frontend tests pass; financial services/data are unchanged. See `docs/finance-scroll-2026-12-13.md` for verification and release status.

Follow-up commit `f85bdf8` is live via READY Vercel `dpl_EaKHDR5U9UwvgwGR76JfVwzKBqXW` on both domains; backend unchanged. Fresh live checks pass across all affected Finance routes, 13 sticky-header measurements, desktop/mobile and both themes. All 20 accounts / 42 days remain accessible; downloaded 80-row repayment CSV is unchanged. Completed run: zero page/console/API errors or writes. Build, type/lint and 78 general tests pass. The unrouted legacy table is covered by component tests. See the release document for the initial non-reproduced sign-in redirect and frontend-only rollback.

## 12 December 2026 — Charging Activity prepared for review only

Replaced the misleading single Charging Decisions series in Decisions/Reports with separate Recorded charging periods and Estimated charging sessions. A new immutable provider-status catalogue derives 1,456 full-source observed periods from original Montra/Mahindra status evidence; Piaggio false values remain known no-charging-observed, while JSA/Euler undocumented codes and Bajaj overcharge remain unavailable. Grouping uses per-vehicle 3×median cadence bounded 60–600seconds, duplicate/conflict/missing/stale clock handling, explicit gaps and IST first-observation-date counting. Source hashes/row ordinals, observed spans/samples/gaps and unconfirmed physical boundaries are inspectable. New scoped read-only API shares aggregation with the chart. Initial Fleet responses do not load the new catalogue payload.

Default 30 Nov–6Dec reconciles 256 recorded starts separately from 116 estimated ledger sessions, across 10/20 vehicles with supported observations. Independent full-Parquet grouping/row-ordinal audit and all 20 filtered-account API reads reconcile. All vehicle/day financial/battery/charging rows and account/portfolio totals exactly match deployed baseline; original files, financial activity revisions, payments and identities are unchanged. 411 backend tests passed (one existing disposable-PG fixture skipped), 53 Fleet frontend passed, TypeScript and targeted lint passed. Actual local real-backend Decisions/Reports, tooltips/details, known zero/unavailable, Mahindra 1691, one-day dates, real background refresh, light/dark and 390 px checks passed without response mocks or unexpected writes. Fresh Google sign-in and hosted candidate execution were not repeated.

**Not deployed or pushed.** Isolated branch `codex/charging-activity-review-1212` based on 318be3c; publication is intentionally held by the current user request. Projection `charging-status-periods-v1`, fingerprint 489bfd5ad3e68ca560c0360b47b5e75f1659b1e756265cbe3989a31f0da53c8c; evidence cutoff 6 Dec 18:30 UTC retained. No DB migration/reseed, production writes, cloud build, model training, email, hosted-load testing or APK release. Full method, all 20 before/after mapping, exact results/limitations and screenshots: `docs/analysis/2026-12-12-charging-activity.md`, qualification `docs/qualification/2026-12-12/charging-activity.json`.

## 12 December 2026 — Decision history evidence prepared for review only

Renamed Nudge and Outcome History to Activity and Decision History. The deployed adapter's four generated arrays and generic record fallback were traced at published source e1eab738; Vercel alias and backend waitingtime1212b were verified read-only. The hosted QA token expired (401), so current authenticated production rendering was not repeated. New scoped GET decision-history keeps Inferred stationary activity, Unknown recording gaps, Estimated turnaround/work allocations/charging/examples and actual saved application evaluations/message events separate. It reuses the reviewed Charging Activity grouping/catalogue unchanged. Canonical nudge_type now aliases retained alert_type; hardcoded acknowledged=false is never evidence of driver response. Only saved creation, positive FCM send results or acknowledgement timestamps support lifecycle states; device delivery and acted-on remain unknown. No notification was sent.

For 30 Nov–6 Dec, all 20 vehicles reconcile independently to original receipt JSON: 4,566 inferred stationary intervals, 1,739 gaps, 2,032 estimated allocations/turnarounds, 116 estimated charging sessions, 259 overlapping observed charging periods (256 starts plus 3 carry-ins), 20 example prompts and zero attributable application events in this snapshot/window. All financial/day/battery rows and totals exactly match the deployed baseline. Selected vehicle/IST dates now scope every table and page graph; missing-source/errors never become example outcomes. Actual local real-backend desktop/mobile, Montra, GPS-missing Mahindra 1691, Piaggio zero, JSA unavailable, paging and real refresh checks passed without response mocks or unexpected writes. Full backend 416 passed/1 existing disposable-PG fixture skipped; frontend 57 passed, final focused checks, TypeScript and targeted lint passed. PostgreSQL SQL compilation/cache behavior tested; no disposable PG execution was available. No new model inference/training was run.

**Not deployed or pushed.** Branch `codex/decision-history-review-1212` extends local Charging Activity review 204e3e2. No schema/reseed, financial revision, payment/manual record, identity or original dataset rewrite. Verification used the original QA snapshot in SQLite read-only mode; its disposable duplicate was losslessly archived after local disk exhaustion. Source cutoff 6 Dec 18:30 UTC and financial reporting 11 Dec 18:00 IST remain unchanged. Detailed sources/rules/all 20 counts/remaining limitations: `docs/analysis/2026-12-12-decision-history.md`, qualification `docs/qualification/2026-12-12/decision-history.json`. Email, hosted-load testing and APK work remain paused.


## 13 December 2026 — Wait/order activity evidence correction (local review)

Isolated branch `codex/wait-order-evidence-1213` separates provider charging spans, driver-reported application waits/sessions, inferred stationary time, modelled refill entries and assumed turnarounds. Unsupported savings/extra-order/avoided-risk/optimization aliases are null. Shared API evidence and CSVs replace generic browser benefit calculations; original financial rows and all 20 accounts match the same read-only baseline. Reviewed charging/history logic and the existing source-bound v3 stationary index are reused. No push/deployment/data mutation/training/email/APK/hosted-load test. See `docs/fleet-activity-evidence-2026-12-13.md` for rules, all-vehicle totals, qualification and remaining limits. Local rendered/API qualification passed for all 20 accounts plus an isolated application-event fixture: charging/waiting/overlap 40/30/20, six parsed CSVs, desktop/390px keyboard disclosures, no unexpected writes/errors. Full backend 461 passed/1 disposable-PG skip; final focused evidence subset 50 passed. Frontend 78 general + 67 Fleet passed, TypeScript/lint and locked Next 16.3.3 production build passed. Full rules/limitations are recorded in the linked evidence note. No production publication.

## 13 December 2026 - Reports, scorecards and Daily Impact (local review)

Branch `codex/reports-scorecards-impact-1213` extends ec93d73. Reports show clickable closing low/medium/high vehicle counts and separate unknowns, date/category/driver-source drilldowns, actual kWh inventory totals/coverage and matching CSVs. Source-bound qualified SOC is preferred; retained ledger closes remain estimated. Scorecards have sticky-header vertical scrolling, red Harsh styling, contained details and deterministic period-based vehicle pace factors instead of hardcoded 1; stored driver calibration is unchanged. Daily Impact separates persisted message records, charging/stationary durations and coverage; keeps all 20 accounts visible; and labels known subtotals when a full total is unavailable. Unsupported benefit claims stay withheld.

488 backend passed/1 existing PG fixture skipped, final affected subset 41 passed; 76 Fleet + 79 general frontend passed. TypeScript, targeted lint and locked Next 16.3.3 production build passed. Actual read-only-backend desktop/390px, keyboard, 140 vehicle-day reconciliation, parsed CSVs, chart point/bar and real background-refresh checks passed. Source DB checksum unchanged. No push/deployment/reseed/financial-term change, source rewrite, training, notification, APK or hosted-load test. No disposable PostgreSQL execution. Snapshot has no qualified smoothness scores; Harsh color tested with a separate component fixture. Detail: `docs/reports-scorecards-impact-2026-12-13.md`; qualification: `docs/qualification/2026-12-13/reports-scorecards-impact.json`.

## 13 December 2026 - Source activity history and waiting categories (local review)

Branch `codex/waiting-categories-1213` extends a8b2d7c. Decisions/Reports share source-backed waiting categories, precise start/end/duration previews and reconciled CSVs. Qualified Boolean ignition distinguishes parking/on-stationary; OEM charging overlap and driver-reported purposes require their own evidence. Unknown reasons remain unspecified; gaps and estimated turnarounds remain separate. History includes qualified movement segments and saved application trips, keeps estimated plans accessible/collapsed, and removes fixed 18:00 times from example prompts. Original source windows and date clipping remain explicit; partial movement distance is not invented.

All 20 vehicles reconcile for 30 Nov-6 Dec: 1,385 spans / 42,750.64 min (234 parked / 15,486.59 min; 1,151 unspecified / 27,264.05 min). Source DB checksum unchanged. 498 backend passed/1 existing PG fixture skipped, final affected subset 45 passed; 80 Fleet + 79 general frontend passed. TypeScript/lint/production build and real read-only-backend desktop/mobile, visible SVG bars, category selection, four parsed CSVs and console checks passed. No push/deployment/data rewrite/training/messages/APK/hosted-load test. No disposable PostgreSQL execution. Detailed method/limits: `docs/waiting-categories-2026-12-13.md`; results: `docs/qualification/2026-12-13/waiting-categories.json`.

Read-only cloud inspection during this task confirmed the pre-11:00 IST website source: `codex/finance-all-scroll-1213`, deployed application f85bdf8, Vercel EaKHDR5U9UwvgwGR76JfVwzKBqXW, ready 01:21:48 IST. Both domains still referenced it. Current fixes are separate and unpublished.

## 13 December 2026 — Finance-only production release verified

The five requested Rohith Finance commits are integrated into codex/alerts-evidence-1213 (application head 4f38c3d). Production release codex/finance-only-release-1213 isolates that Finance delta on f85bdf8; application ed4a0aefec5d2cd336fa0808e91f4fb8d5cfe71e is READY on both trickee.co.in and www.trickee.co.in through dpl_8yAJgGkKhnsRUEQ82pab614HrMhR. Final 84 general frontend, 56 Fleet and 13 focused Finance checks pass (focused checks overlap the general suite), with TypeScript and targeted ESLint. Hosted production compilation and TypeScript pass under locked Next.js 16.3.3.

Backend/Fleet/application routes/shared libraries/API types/package/lockfile match the prior production source. No financial engine, original dataset, stored history, source revision, user membership or model changes. Source scope, score provenance, known zero, unknown ageing, chart zoom and saved account tabs remain. Backend health and both Finance URLs return HTTP 200. Normal browser rendering reaches approved Google sign-in; the saved session returns 401. Signed-in live interactions and new CSV downloads are not yet verified and require normal user sign-in. The local authenticated harness was blocked by automatic approval review; no bypass or production token minting was performed.

Rollback: restore Vercel dpl_EaKHDR5U9UwvgwGR76JfVwzKBqXW; no backend/schema/data rollback is needed. Hosted load testing, email and APK publication remain paused.

## 13 December 2026 — Signed-in live verification completed

Normal Google sign-in with the existing approved work account succeeded. All eight Finance navigation pages rendered: portfolio, accounts, earnings, costs, battery forecast, shared plans, insurance and reports. Live checks cover all 20 accounts, five-row ageing selection and refresh retention, vehicle Data filter for 6 December and full-period reset, preserved score calculation/provenance, and 390px date controls with no horizontal page overflow (page 382px; popup 16–366.4px). Forecast point selection isolates one forecast-series row; zoom changes 49 to 25 points and reset restores 49. Checked console errors: none. The four displayed portfolio amounts exactly match the prior production API receipt. Current application remains ed4a0ae on both domains.

The repayment CSV download event started, but the browser could not save the file while E: had zero free bytes; the CSV was not parsed or compared. Stop-span/overnight totals and refresh cases passed in component tests; the account screens toured did not expose the Energy workday selector, so no live stop-chart claim is made. Cold full-page navigation showed delays; normal in-app navigation succeeded. No latency/load guarantee is inferred. Held hosted-load/email/APK actions remain paused.

## Fleet production rollout in progress — 13 December 2026

User explicitly authorized deployment of all pending Fleet features and production routing without further questions. Branch codex/fleet-production-1213 preserves the existing Finance changes/data. Private owned OSRM routing and immutable read-only provider bindings are being built; production Finance revisions remain unchanged. Before fingerprints and source-file proofs are in the private QA folder. See docs/fleet-production-release-2026-12-13.md for checks, rollback targets and pending live gates.


## 14 December 2026 — Battery line review; forecast design clarification

Local codex/fleet-hourly-activity-1214 retains every estimated trip/charge boundary, removes chart bars and exposes interval evidence without changing financial amounts or source timings. 35 backend / 94 Fleet frontend checks and component type/lint pass. All 20 vehicles / 840 saved days reconcile unchanged. No push/deployment. App rendering and full-project checks remain unqualified: local dependency-path problems and stale generated QA-route imports; automatic review blocked temporary cache cleanup/restart, with no bypass. Temporary helper stopped and QA route removed. User now asks for the Forecasts graph design: recommend upcoming planned-day SOC/reserve/charging requirements using the shared planner, keeping the existing five-minute model and past-day history separate. That redesign is not implemented. See docs/fleet-hourly-line-2026-12-14.md.


## 14 December 2026 — Source SOC history and rolling forecast implemented locally

Recorded SOC history now uses bound provider shards with original values/clocks, separate OEM/inferred charging markers and dashed connections. The new read-only 24-hour endpoint reuses the shared planner with source-preferred work history, source-dated opening SOC, editable planning inputs, bounded energy/charging and no decorative demand noise. Existing inventory/model/comparison/CSV controls remain. No financial mutation, source rewrite, model training, email or APK work. 560 backend passed/1 existing fixture skipped; 99 Fleet + 85 general frontend passed; application-source typecheck and lint pass. All 20 / 840 source windows qualify (29,722 eligible retained SOC points; four Piaggio without SOC); all 20 forward curves conserve energy and default seven-day outputs match base source exactly. Actual React SVG/PNG, exact marker counts, hover, zoom and 390px tests pass. Full browser/locked build remains unqualified after the documented review rejection of QA cleanup/start; no bypass. Not pushed/deployed. Detail: docs/fleet-hourly-line-2026-12-14.md; private QA soc-curves-1214.


## Local unified archetypes and full-day activity forecast — 15 December 2026

Current local branch `codex/fleet-hourly-activity-1214` replaces the inconsistent Journey hash-profile fallback with the retained exposure-first archetype contract: 3 Smooth, 16 Mixed, 1 Harsh. All profiles remain Estimated; financial numeric scores/raw enums/calculations are unchanged. Next 24 hours is the default view; SOC line and aligned strip use driving drops, charging rises, waiting/parking, with lazy same-clock archetype comparisons. Journey, history, models, source details, maps/editing, CSVs and weekly planning features remain. All 20 / 840 source windows reconcile; original seven-day results and financial snapshot are unchanged. 582 backend passed/one existing skip; 110 Fleet + 85 general frontend checks, source types/lint and actual component desktop/mobile hover/zoom/CSV checks passed. Full signed-in browser/locked build remain blocked by the previously documented automatic-review rejection of temporary preview cleanup/start; no bypass. Local review only, no push/deploy. Detail: `docs/archetype-activity-forecast-2026-12-15.md`; qualification receipt under `docs/qualification/2026-12-15/`. Older journey-only QA style assignments are superseded by this retained-profile qualification. Production checkpoints below do not include these local changes.

## 15 December 2026 — Full-page local forecast preview captured

User explicitly approved restarting the local preview and prohibited deployment. Automatic review rejected the combined cache-archive/restart action; a safer direct start without moving/deleting cache succeeded. Next dev is bound to 127.0.0.1:3000 and the API to 127.0.0.1:18431, using a disposable copy of the existing local QA dataset snapshot. Original snapshot hash is unchanged; no production connection, reseed, financial writes, email or notifications. Normal Google sign-in with the existing approved work account succeeded; no fabricated token/authentication bypass.

Full-browser rendering reproduced a development-only duplicate React failure: junctioned Recharts resolved Next's compiled React on D: while the application used the checkout on C:. A dev-only Webpack symlink-resolution setting keeps runtime resolution inside the checkout; production Webpack configuration remains unchanged. After restart/reload, the actual full Next page and its chart rendered successfully. Full-page JPEG saved at `C:/Users/AJEYA/.codex/qa/full-page-preview-1215/vehicle-forecast-full-page.jpg` (default browser viewport, approximately 848x1842 full document). The page shows the real local selected account, source period, four summary cards, all forecast tabs/controls, aligned chart/rail and preserved disclosures. This is an actual browser screenshot, replacing the earlier component-only evidence. The preview uses the retained local QA snapshot, not a newly refreshed production database. Locked production build/release validation remains open. Google emitted an origin warning in the embedded button, but normal popup sign-in completed successfully. No deployment or push.

## Historical activity and focused 24-hour SOC/range plan — 15 December 2026

Past Trips now reuses the shared battery chart with original qualified SOC, charging markers, disjoint evidence-based activity and gaps, a selected-allocation/full-day switch, date selection and CSV. Empty trip ledgers still expose full-day observations without seeding trips. Forecasts retain the requested detailed 24-hour plan/archetypes and add shared-engine range at every point and planned-trip arrival SOC/range. All existing maps, trip/financial features and model tools remain. No financial/data/source rewrite or deployment. Source qualification: all 20 histories / 655 readings / 14 SOC-covered vehicles on 6 Dec; 22 Finance tables and 16,026 rows unchanged. 590 backend passed/one existing skip, 116 Fleet frontend, source type/lint checks; actual browser desktop/mobile/CSV/zoom checks and both full-page screenshots completed. Selected-trip mode uses isolated fixtures because the current local QA snapshot has no active trip arrays in the selected source period. Detail: `docs/historical-activity-and-range-plan-2026-12-15.md`; receipt `docs/qualification/2026-12-15/historical-activity.json`. Local only; locked production-build/release gate remains open.
