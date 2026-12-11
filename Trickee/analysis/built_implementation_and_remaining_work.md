## Dataset and demo evidence separated — 11 December 2026

Audited all20local finance accounts:2Montra suspect zero totals now need verification,4Piaggio distances remain unknown,14positive provider distances unchanged. Provider history(26Oct–6Dec) is separate from synthetic financial/driver/work/insurance examples; all forecast badges say Demo and calculations/CSVs identify synthetic inputs. Backend oem-analytics-v8 plus distance-evidence-v1 supports priorv6/v7projections without rewriting them. All20account pages,6OEMpages/CSVs, Karthik Usage/forecast/insurance and bell checked. Focused63backend and5frontend tests,20affected backend rechecks,TypeScript/lint passed. No financial/source DB mutation or reseed; JSA/Piaggio revision5retained. Only normal login/export audit additions. Existing local API and Next preview restarted; no deployment,email or mobile build. Details: docs/analysis/2026-12-11-finance-evidence-separation.md; receipt: docs/qualification/2026-12-11/finance-evidence-separation.json.

## JSA/Piaggio local repayment examples corrected — 11 December 2026

Appended isolated local dealer-finance-demo statement revision5, c5ad57f2-6eff-5341-bcb3-b5c00570d73c, as of11December2026/Asia-Kolkata. JSA1paid-history/1zero-paid and Piaggio2paid-history/2zero-paid in the recorded Oct–Jan schedules. Previous revisions, all14other accounts and original evidence dates preserved; full20accounts/80rows/no omissions. Existing model prices,23percent/36months/20percent down retained. Synthetic labels and receipts; known zero renders0, unknown Needs verification. Same-input repeat adds nothing. Focused45distinct backend tests,2frontend tests,TypeScript/lint,all6rendered account pages,OEM/portfolio/bell and actual repayment/account/forecast CSV checks passed. No deployment,email,real-lender or mobile change in this task. Full report: docs/analysis/2026-12-11-jsa-piaggio-repayments.md; receipt: docs/qualification/2026-12-11/jsa-piaggio-repayments.json. Private backup/audit: C:/Users/AJEYA/.codex/qa/emi-scenarios-1211.

## Driver Android upgrade qualified — 11 December 2026

Internal APK1.0.15/code16 is ready at E:/vab-downloads/trickeeomen/releases/Trickee-1.0.15-driver-preview.apk, SHA256 c8a1851dbbea408851b4ffd3606093494e0a9e1a9231b4785d12d8840921d6e5 (40914195bytes). Existing com.trickeeandroid/certificate feda02d5... retained; actual replacement preserved UID10130, original9December install time and private marker. Founder preview/production credentials use separate namespaces. Initial preview: Skip intro, Demo driver1, Sign in. Synthetic driver2 has another scoped vehicle. No uninstall/data clear.

Implemented native clean cards, urgent EMI/date bell, daily/trip/charging/expense glassbox, locations/source evidence, vehicle EMI23percent assumptions and editable previews, score/insurance/funding/renewal scenarios, battery explanation, zoom/pan, bill photo and CSVs. Existing Work Plan/Programmes/history/operational clients retained. Final source separates driving duration from charging duration; red/green regression plus hosted native read-back confirmed180driving/30charging minutes and100paid with supporting bill. Snapshot forecasts remain experimental archival replay; no live vehicle authority for demos.

Qualification: backend745passed/109skipped; mobile164passed/30suites; shared13passed; TypeScript/dependency checks/touched lint0errors and Android release/lint pass. Final signed Android walkthrough passed actual bill upload/save, native CSV save,65second refresh retention, offline withdrawal/reconnect and first-to-second account switch. Saved CSV222909bytes/1778rows, own asset only; charging CSV583bytes/two rows. Three final-package cold starts restored the second driver scope; native first draw736/737/832ms, full-card inspection12562/12593/12828ms includes UIAutomator overhead and5second splash. Compact900x1800/130percent font,48dp bell and scroll-reachable urgent card checked; no full TalkBack or physical-device claim.

Founder API00005-rg9; web00004-8p6/SOC00002-qkf unchanged. No original production promotion, main merge/push, real email or held100vehicle load run. Real arm64 phone/vehicle, public signing/Play/native16KB qualification and previous production release/privacy/security/email gates remain. Sources are dirty/unmerged in finance-partner; original checkout/AVD/data were preserved. Private emulator5590 is being stopped after receipts. Final mapping: docs/analysis/2026-12-11-mobile-glassbox-qualification.md; machine receipt: docs/qualification/2026-12-11/mobile-upgrade.json. Private technical evidence: C:/Users/AJEYA/.codex/qa/trickee-founder-1211 and trickee-mobile-1211. Earlier checkpoint notes remain historical, not current build instructions.

# Website qualification checkpoint - 2026-12-09

Website local implementation and walkthrough complete. See `docs/analysis/2026-12-09-website-handover.md` and execution ledger checkpoint C. Backend619passed/100skipped, web165passed, Next16.5.1 build/types and finance-component lint passed, actual restricted PostgreSQL4passed, browser9+7checks and source reconciliation passed (overlapping counts). Repayment glassbox priorities/dates, immutable CSV intake, scoped downloads, bells and opt-in digest implementation delivered. Provider tenant has no lender statements; isolated examples are explicitly declared. Email provider/schedule and production release gates remain held. Mobile builds/emulator work paused by the user; native functional acceptance is incomplete. No production deployment or real email.

# Trickee Implementation Status And Remaining Work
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

---

## 26. Selective Rohith UI Carry-Over

Status: implemented on 2026-07-01.

Decision:

- Keep `production/trickee-driver-mobile` as the canonical mobile app.
- Do not replace it with the standalone `rohith-trickee-android` folder because that copy is missing the newer production integrations.

Built/changed:

- Added:
  - `production/trickee-driver-mobile/src/components/BackgroundLogo.tsx`
- Wired the background logo into:
  - `production/trickee-driver-mobile/src/screens/home/HomeScreen.tsx`
- Removed the old unused local watermark styles from `HomeScreen`.

Preserved:

- Rohith dashboard UI structure.
- Mobile quick access buttons.
- Native quick settings/action bridge.
- Foreground GPS ping path.
- Background GPS service and local emulator gate.
- Offline queue.
- Live-map WebSocket support.
- Backend API integration and demo login behavior.

Verification:

- `npm.cmd run lint` passed with existing warnings only.
- `npx.cmd tsc --noEmit` passed.
- Emulator launch verified on `Trickee_API_34`.
- Signed in with `driver1@evify.in`.
- Home dashboard rendered successfully with the watermark behind the glass cards.

Remaining:

- No further code from `rohith-trickee-android` should be copied wholesale.
- Future UI imports from that branch should be reviewed file-by-file and must not remove production services/native integrations.

---

## 27. Mobile Invalid Icon Warning Fix

Status: implemented on 2026-07-01.

Issue:

- Android LogBox showed a prop warning for an unsupported MaterialCommunityIcons glyph.
- The invalid icon was used for "no charger recommendation / no chargers match" empty states.

Built/changed:

- Replaced `ev-station-off` with supported `power-plug-off` in:
  - `production/trickee-driver-mobile/src/screens/home/LiveMapScreen.tsx`
  - `production/trickee-driver-mobile/src/screens/detail/RouteIntelScreen.tsx`

Verification:

- Static scan confirmed literal `Icon` and `EmptyState` icon names are valid against the installed MaterialCommunityIcons glyph map.
- `npm.cmd run lint -- --quiet` passed.
- `npx.cmd tsc --noEmit` passed.

Remaining:

- If future LogBox icon warnings appear, validate the exact glyph name against `node_modules/react-native-vector-icons/glyphmaps/MaterialCommunityIcons.json` before adding it.

---

## 28. Mobile Voice Trip Start and Copilot Layer

Status: implemented on 2026-07-01.

Built/changed:

- Added Android `RECORD_AUDIO` permission.
- Added `production/trickee-driver-mobile/src/services/voiceInput.ts` for one-shot native speech capture.
- Added mobile service methods for:
  - `POST /api/v1/mobile/voice/resolve-destination`
  - `POST /api/v1/mobile/voice/copilot`
- Added response typing for voice destination resolution and voice Copilot replies.
- Added a mic button to the existing Copilot chat screen without changing the Rohith layout structure.
- Voice Copilot flow now sends captured speech to the backend voice endpoint and displays `voice_response`.
- Changed the Driver Actions trip button to `Start trip with voice` when no trip is active.
- Voice trip start flow now resolves the spoken destination and starts a trip with the resolved destination text.
- Added `patches/@react-native-voice+voice+3.2.4.patch` to keep the native voice module compatible with React Native `NativeEventEmitter`.
- Fixed the Copilot voice error path that previously referenced a stale `err` variable at runtime.
- Improved Driver Actions voice errors so drivers see the actual permission/device speech-service reason.

Verification:

- Backend voice endpoint smoke tests passed with seeded driver auth.
- `npx.cmd tsc --noEmit` passed.
- `npm.cmd run lint -- --quiet` passed.
- Android debug build passed from the short path:
  - `cmd.exe /c "cd /d T:\android && gradlew.bat :app:assembleDebug --no-daemon"`
- Debug APK installed on `emulator-5554`.
- Copilot screen opened and the mic button rendered.
- Tapping Copilot mic no longer produces a red LogBox render error.
- Driver Actions sheet renders the `Start trip with voice` primary action.
- On the current AOSP emulator, voice capture fails gracefully with:
  - `Speech recognition is not available on this device.`

Remaining:

- Validate real spoken regional-language capture on a Google Play Services emulator or physical Android phone.
- Decide whether production voice should rely on device speech recognition or move to backend/server-side ASR for more consistent multilingual support.
- If server-side ASR is chosen, add audio upload/streaming and transcript handoff before calling the current voice intent endpoints.

## 8 December 2026: Integrated voice pilot foundation, in progress

Work is isolated on codex/voice-pilot-integration. Real merge05a5275 joins finance maincbc60e8 with supervisor623bbca. Follow-up safety commits extend through c062bfb; independent scoped review is pending. The root checkout's unrelated work is preserved.

The full direct-pinned backend suite passed356tests at b4a6d24, including PostgreSQL fresh/populated finance/populated supervisor upgrades and concurrency. Later fixes passed covering suites of160,126and75tests; these overlap. Web61/mobile68/TypeScript checks preceded the new feature work. The direct-pinned V4.1 artifact canary loaded without scaler warnings. Deprecation warnings and dependency audit findings remain open.

New goals/target-kilometre planning, safety/rewards/maintenance/carbon programmes, moving road-evidence lifecycle, final UI,100vehicle mixed load and cloud release are still pending. The implementation plan now orders tasks1,6,2,3,7,4,5, adding runtime security hardening and a real moving-route preparation lifecycle. Historic50vehicle load reports are not pilot acceptance evidence. No new deployment/main push has occurred in this implementation phase. See PILOT_CONTEXT.md and docs/superpowers/plans/2026-12-08-voice-pilot-integration.md for the evidence map and remaining gates.

## 8December2026: Runtime and private planner accepted; release still pending

Supervisor Task1 and runtime Task6 cleared independent review. Private planning Task2 is accepted througha1115a5: immutable owner goals/workdays/revocable consent, bounded historical evidence, Decimal contribution/km targets and cash-by-due EMI scenarios, restricted PG LOGIN/pool and native RLS/readback/concurrency checks. Review fixed cross-midnight coverage, late-link historical identity, persistent uncertain-payment cash review, SQLiteWAL writers and precise/finite receipt pricing. Fullpre-review424passes and finalcovering138passes overlap; warnings remain. Migrationhead0021_financial_planning is forward-only. Separate runtime409suite and numericcanary establish compatibility, not physical accuracy.

Actual Linux runtime experiments passed HTTP/WS/model and isolatedCloudSQL TCP/TLS transport with source-linked current libpq/OpenSSL. Final productDocker/pins adoption and native scan disposition stillTask5:91scanrows include5HIGH, not a clean image claim. Tasks3/7/4/5,100vehicle/100WS qualification, finalreview/mainpush/cloudpromotion remain active. No serving deployment/mainpush yet. See PILOT_CONTEXT.md for exact scope/evidence/gates; preserve dirty originalcheckout and both sharedDBregion endpoints.

## 8 December 2026: Deployment identities and road-source gates verified

Read-only cloud catalogue checks found production at 0018_finance_charging_costs: the configured serving login owns all 47 tables, and 41 RLS tables have no policies. A restricted credential needs explicit scoped contexts and policies before cutover. Added focused Task 8 after programme review and before routing. It will qualify both region bridges and separate serving/worker/private-DDL identities. No production grants, migrations, credentials or serving images changed during inspection.

Stage uses the separate India instance trickee-pilot-postgres, not the Singapore production instance. Its ordinary login owns none of the 29 tables and has no elevated membership or CREATE rights. Both public schemas use pg_database_owner; the actual managed DB owner has a redundant explicit CREATE grant. Any normalization must prove the effective writer set unchanged, preserving the strict private schema check.

A licensed Surat OSM/Valhalla prototype built a 5.32 MB graph and solved six public-road routes off path. This is explicitly not qualified moving guidance or an HTTP/load result: admin/timezone, access, side, competing-road matching and current scope checks remain. Task 3's first remediation passed 467 tests; six Important regressions remain under fix round 2. Main push, serving promotion, final UI and 100-vehicle/100-WebSocket qualification are still pending.

### 2026-12-08 programme review and independent UI preparation
Task 3 second remediation passed 108 covering tests at fec473c, no failures/skips. Review accepted N1–N6 but found future-ended interval attribution before later reassignment; original implementer owns narrow round 3. Task 3 remains unaccepted. Task 9 splits planning/programme screens and client dependency work into an isolated checkout; Task 4 retains road integration and installed-device/end-to-end qualification. No serving or main push yet. Read-only Singapore image comparison proved older non-finance application code; workload IAM metadata found broad default-compute permissions. Restricted identities and a tested compatible bridge for both regions remain Task 8/5 gates. Exact evidence is in PILOT_CONTEXT and access preflight.

### 2026-12-08 model switch and latency architecture evidence
All active Astra subagents were stopped at the user's instruction. GPT-6.1 Sol high replacements continue frozen Task3R4 verification and existing Task9 UI work without resetting code. Forward0026/ca2d956 fixes normal authenticated trip-end source timing; exact covering qualification and independent review remain pending. Prior completed test evidence remains valid, with counts tied to revisions. Both regional read-only timing jobs succeeded and were deleted: India pool/pre-ping/SELECT/commit p95 243.56ms versus Singapore12.01ms. Release must co-locate realtime authority with Singapore DB while preserving existing URLs and safety; these probes are not load acceptance. Complete same-vintage country/state admin source is archived on D with ODbL attribution; native road qualification remains pending. No serving service, production data, traffic or IAM policy changed.

### 2026-12-08 programmes accepted after independent Sol review
Task3 accepted through ca2d956: final39 covering passes,472warnings,184.60s, no failures/skips. Fresh Sol-high review closed normal authenticated server-time completion and found no fix-introduced Critical/Important issues. Earlier467/108/35 runs overlap and retain their own revisions. Forwardhead0026; immutable programme accounting/history and future-end denials preserved. Actual image seed, hosted roles and mixed-load remain Task5 gates. Task8 source access/bridge implementation can begin after controller's concrete architecture rulings and BASE; Task9 continues independently. No cloud or main promotion yet.

### 2026-12-08 independent offline road engine and native context evidence
Added Task10 to extract native dataset/index/pure moving-matcher work into an isolated checkout while Task8 handles roles/bridge. It cannot edit DB/API/session/CI/UI files. Task7 retains queue/API/current epoch/fault authority and provider cleanup, and consumes both accepted contracts. Native experiment27e8d62f succeeded with real IN/GJ polygons, timezones, six timed routes and strict traces, but remains decision_qualified=false: six terminal timezones need independent evidence plus class/access/conditional/corridor qualification. Trace response index0 legitimately resolves adminIN/GJ;330 edge observations are not distinct-edge or physical qualification. No serving/main/cloud-policy changes.

### 2026-12-08 accepted road engine and frozen UI
Task10 independently reviewed/accepted locally, runtime0dbf52b/docsf85ae94 integrated as be93473/d9e03f8. Real native final engineering coverage17/24 routes, three destinations per class,3.70–6.12km;9,920 synthetic fixes. Source expiry and engineering-only status preserved; Task7 current authority/queue/provider cleanup remains. Task9 frozenc775316 awaiting independentSol-high review: web70/mobile75/browser3 passed, productionweb/internalarm64 Androidassemble/full-lint green; actual backend/device/publicsigning remainTask4. Task8 firstfull4e83d67 had520passes/1callbackmockfailure, no acceptance claim; focused lifecycle/CORS/auth fixes ongoing before another combined freeze. No hosted featuremigration, promotion or mainpush yet. See PILOT_CONTEXT and task reports for exact revisions/dispositions; counts overlap and cannot be added.

### 2026-12-08 native packaging component accepted
Task11 source7eababd accepted after independentSol-highreview plus actualimmutableLinuxbuild747f44e1SUCCESS; source/archive/12artifacthashes andregistrydigest verified. Componentimageb3cd8ce3 usesnonrootUID10001, systemlibpq17.12/OpenSSL3.5.10, onepsycopg2-binary2.9.13; pipcheck/modelcanary/6contracttests pass. Notyetintegrated pendingTask8 coordination. Fullfeature/PG/nativeOSscan/glibcu5+libacl/load gates remainTask5; no serving/mainpromotion. Task9sourceacceptedthroughc279f78 afteroneI1fix; latestAPK/productionbrowserstillTask4.

### 2026-12-09 restricted backend accepted and reviewed sources integrated
Task8accepted017e5a9 afterfreshSolreview+twofixrounds: final593passed/0fail/error/skip/8367warnings1001.58s; exactsource/log/provenance frozen. Column/routine/sequencegrantoptions, actor/vehiclefaultscope races andworkerdefaultreadonlyDBplan/exacthead/applyguards closed. Owner-only historicalfaultcontinuity andlivecurrent-head latching retained. RootverifiedfinalCBCexport180hashes/provenance1552a64e...ac7f3. Thisislocal/sourcequalification; no hostedrole/migration/deploy/loadclaim. ReviewedUI9integrated0ac9355/5c96246, native11source3a67e09/2b80439; no conflicts or userworkloss. CurrentcentralproductHEAD2b80439 beforedocs. Task12activeisolatedsource has33focusedwrapperpasses, notfull/native/devicequalification. Next7durablelicensedroad/currentauthority/faultstream,4actualUI/device,5finalimages/PG/security/load/release. Main/cloudserving remainunchanged; allsubagentsSol6.1high.


### 9 December 2026 — client integration continuation
Closed Task7 destination-fix acceptance and Task12 shared-core Q1 controller review; integrated accepted UI. Added immediate durable fault/reconnect invalidation and revision fences on both clients. Focused web18/native41 and both type checks pass (local synthetic; evidence D:/codex-build/voice-pilot-final-20261209). Journeys/browser/device/hosted load/security/release remain; no deployment or physical qualification claimed. User requires no subagents and economical targeted checks.


### 9 December — journey and browser integration
Explicit journey previews/cancel/status, scoped fresh GNSS captures, current road-distance hints and reroute selectors connected. Both browser regressions fixed without removing reauthorization fences; map HTML injection regression fixed. Web163/native146/type checks and production Next build passed; all4 production-browser fixture journeys passed. Internal Android1.0.12/code13 assemble/lint underway. Actual-backend/device/hosted100-vehicle/security/backup/release gates remain; no push or deployment yet. Evidence: D:/codex-build/voice-pilot-final-20261209.

### Task4/5 checkpoint — installed release and actual API

Internal APK1.0.12/code13 assembleRelease+full lint passed7m24s/546tasks; arm64+x86_64,39807743bytes,SHA4be3168c23e1847637dde58f21306fa3d79f633a746ca21edd63f008e14d1540. Existing Android-debug certificate SHAfeda02d5ee0270c36eba28107c811e9a507eca1f29ce1d9e331ce42c0792c432, min24/target36. Installed on new isolated API30 emulator-5586, cold launch1284ms, actual auth UI visible with no AndroidRuntime/ReactNativeJS error.121/122 ELF libraries have <16KB PT_LOAD alignment: public/16KB qualification FAIL, not hidden. Public signing config absent. User asked asynchronously whether to keep current internal pilot scope or include a larger native migration; no answer yet, internal default stated while other work continues.

Actual committed Next UI forwarded unchanged to real loopback API over a dedicated synthetic SQLite DB:5checks/55requests passed. Real driver password authentication, assigned finance context, UI budget consent grant, independent admin finance projection and owner revocation clearing both workspaces, real service acknowledgement/new-entry isolation, and actual admin programme projection. Finance-partner password auth correctly403 because Google is required; no auth bypass added and Google onboarding remains excluded. This is actual HTTP/backend/data evidence, not PG/RLS/hosted or physical qualification. Receipts and screenshots: D:/codex-build/voice-pilot-final-20261209/actual-browser-receipt.json.

Release fixes: addedmissing scripts/check_native_runtime.py to the attributed CBC export and release the CURRENT road job after a later native transport failure, closing deferredM1. New two regressions RED; both GREEN. One unchanged native-child startup control failed while Android build/QA installation overlapped, retained in voice-final-release-fixes-green.log. Quiet targeted rerun, unchanged deadlines:3passed18.40s in D:/codex-build/voice-final-release-fixes-quiet.log. Full final backend/PG/Linux/hosted/backup/load/release still open. Native QA debug build is isolated from retained production APK; missing uncached debug AARs need verified upstream retrieval. Metro8088, Next3199, local backend18097, emulator5586 are owned qualification processes.


### 9 December - release qualification in progress
Committed glibc u6 pin/validator (7 checks), empty-export protection and exact Git-byte export regression (9 focused checks). Linux candidate 4fdeaadb correctly failed frozen engine hashes because Git archive inherited Windows CRLF conversion; committed engine blobs match all seven accepted LF hashes. Export now explicitly disables conversion and engine checkout attributes require LF. No engine algorithm/hash policy changed. Old candidate was not promoted; worker build e4a39da4 cancellation requested to avoid repeating this known failure. Full backend/PG suite for ed1cf9d remains running; later changes are packaging/export only.
Fresh production backup1796791021311 restored successfully to owned isolated CloudSQL trickee-voice-restore-1209 (operation89f970b4); data/migration/ACL readback still pending. New QA-only private identity trickee-voice-qa-ddl has CloudSQL Client and source-DSN secret accessor for the private restore check only; remove its temporary binding/account and target after proof collection. Product/API/worker production credentials, traffic and schema unchanged. Runtime worker recipe added (7818f76): compile driver against Ubuntu system libpq/TLS, nonroot UID10001, frozen offline graph assembly, real-native startup/replay gates; actual build/scans pending. All evidence under D:/codex-build/voice-pilot-final-20261209. Hosted100-vehicle, native functional QA and final release gates remain.


### 9 December - Linux and browser release proofs
API/bridge build ba05dae7 succeeded from exact-byte bc8bf56 export: runtime/model canaries,7 native contract checks and frozen road load passed. Immutable API digest d0ed343f7086c92cf653b79efbfdffd884a56232033afdb50d5d1cc305b0818c; bridge0aa13155775614bb08a65647ba6940d63dac4d3754466bef1a2526cee387b4f9. Ubuntu worker fd95dc2 build1b872289 succeeded including actual native/replay qualification; digest5d7eeeabbb0dbe9da063399582451f7b0df1d7a395d8de22ebc94c41715654d9. Final vulnerability reports remain pending (scan tooling component installation corrected in separate temporary Linux job).
Backup1796791021311 restore readback:47tables/head0018, PostgreSQL16.16; one pinned locked forward migration reached0027 and retained finance counts (all17 existing finance tables were empty). This does not replace populated-finance tests. Production unchanged. Git fetch confirms origin/main still cbc60e8,74commits behind integration; old enabled main trigger uses defaultcompute identity and must be controlled before final push.
Backend full ed1cf9d run:600pass/3fail/12setup errors in1701.84s. Every failure was missing serving identity manifest because the external mixed runner set global DATABASE_URL to owner PG while HTTP fixtures overrode request sessions. New isolated mixed runner retains guarded VOICE_PILOT_QA_DATABASE_URL and uses global in-memory SQLite; all45 affected covering checks passed115.71s without production guard changes. Corrected full rerun pending.
Browser accessibility RED found route labels and light-theme contrast. Added explicit label bindings and separate contrast-safe accent text; retained brand fills. New production build/types/scoped lint passed; actual API/browser axe4.14.1 + keyboard/responsive checks:15page/width combinations,180keyboard samples,0violations/overflow/page errors. Paths work-plan/programmes/routes/scorecards/finance-shared at390/768/1280. Injected QA auth was limited to first-party top frame so sandbox maps retain their storage boundary. Receipt actual-a11y-receipt.json. Native QA debug is still building offline from a dedicated file repository of publisher-verified AARs; retained release APK unchanged. Hosted100-vehicle environment preparation continues on owned temporary restore instance, with separate QA accounts/secrets; cleanup required after measurement. No main push or production deployment.

### 9 December - final backend pass and isolated hosted setup
Final mixed backend suite: 615 passed, zero failures/errors/skips, 1283.02s (voice-final-backend-af4c5e5-mixed.log). The isolated runner keeps global SQLite for HTTP fixtures and the separately guarded real-PG QA URL; production identity checks unchanged. No application logic changed in the subsequent worker security packaging commit bc336dd.
Production backup restoration and forward migration were verified on the owned QA instance only. A separate ev_supervisor_demo database now contains 100 explicitly synthetic driver/vehicle/trip fixtures, dedicated nonowner API/private/programme/road roles, independent keys and seven scoped QA secrets. Numeric canonical Secret Manager project references are required. Fresh QA public-schema CREATE inherited from the provider template was explicitly revoked only after exact ACL verification; no production ACL changed. API service trickee-voice-qa-sg-1209 revision00002-8c5 serves the immutable qualified d0ed343 image; /health returns200/model_ready=true. PowerShell launch arguments must be quoted as one CLI --args value to preserve separate -m/scripts.serve arguments.
Final API and bridge scans each report five HIGH occurrences without published fixes. Reachability assessment is still open; neither is claimed scan-clean. The earlier worker scan found fixable distro Python HTTP dependencies. bc336dd removes the four inherited copies and installs pinned replacements with duplicate-metadata guards. First final replay failed native startup and is retained; diagnostic bounded-spawn reproduction with the same package delta passed in7.03s within the unchanged20s/2GiB limits. Exact-source final requalification ec487513 is running; this is not yet accepted as a released worker.
Native debug build and real local API sign-in work on the owned API30 emulator. Actual battery-fault UI withdraws approval; Work plan loads the real assigned synthetic asset. Device labels/touch-target fixes and shared private-workspace recovery remain uncommitted while full checks run. Shared controller extraction passes20 existing web authorization/consent/race tests and2 new native reconnect/pending-ticket/assignment-loss tests; native and web typechecks pass. Latest retained release APK predates these edits and must be rebuilt before final qualification.
Hosted arrival-paced load client is staged in asia-south1 with only a normal QA password, no SQL or API signing credential. It will measure100 driver sockets plus5 fleet sockets, status polling, native journey preparation, moving GPS, reconnect burst, faults and cancellation. No hosted SLO result exists yet. Owned cloud resource inventory and private immutable helper receipts: D:/codex-build/voice-pilot-final-20261209/owned-resources.json. Cleanup of the temporary HA SQL instance, QA services/jobs/secrets/accounts/bucket is required after evidence collection; expiry labels do not perform cleanup. Main, production traffic/schema/credentials and the user's original dirty checkout are unchanged.

### 9 December - private recovery and hosted capacity checkpoint
Client commit45ac4a5 shares the tested private authorization/draft controller between web and Android, preserves the actual hidden native child tree, and labels/enlarges the header controls. Web163 tests and production build passed; native149 tests/24 suites passed, with current types and scoped lint showing zero errors (native style warnings retained). Actual device offline checks exposed a wrapper remount that controller-only tests missed; a native wrapper regression reproduced it and now passes. Device reconnect/export/account-switch runs are still pending after that fix; developer LogBox warnings interfered with one attempted normal sign-out. No device-flow pass is claimed from that failed attempt.
Final worker536541f1d77f0bd6cb3e3ed4a66787900daaa79ccabb4a5ca73247ff5e6baa24 passed real bounded native/replay checks and fresh scan: zero CRITICAL/HIGH,148 MEDIUM,8 LOW,2 MINIMAL. The sole scanner-marked fix is a libgcrypt FIPS-branch version mismatch; upstream says the affected implementation starts at1.12.0, while this standard Noble package is1.10.3. Exact API/bridge probes confirmed absent ACL/attribute utilities, Perl Archive::Tar and DIGEST-MD5 plugin; present libacl has a conditional restricted-runtime disposition, not a scan-clean claim. Full evidence/dispositions: voice_release_security_20261209.md.
Hosted runf6354d7ca4b14c7fac3b087e2bfacf50 FAILED before nominal measurement:0native-ready,2697 errors/timeouts/rejections. Raw samples/reports are retained. There is no passing100-vehicle SLO result. Found AI_RATE_LIMIT_PER_MINUTE remained20 for the operator although the other QA quotas were set; corrected QA profile is still to deploy. A reduced real SQLAlchemy pool/thread-budget test reproduced QueuePool timeout without admission. New bounded pre-dependency HTTP admission passes that burst, cancellation/queue bounds and decision-timing tests;129 focused safety/road/auth/telemetry checks passed66.22s. Final build/deployment and hosted remeasurement of this backend change are pending. Five idle QA API connections were observed after the failed run; no live-query/credential payload was recorded.
Guarded release CLI now supports the exact dedicated native worker key, finite1..100 batch,python3,2 bounded tasks/slots and explicit ROAD_WORKER_EXPECTED identity plus exact CloudSQL attachment;6 real PowerShell dry-run/negative tests passed48.03s. Main/production traffic/schema/credentials remain unchanged. QA load progress overwrite access is constrained to the single load-state.json object in the owned bucket. Resource inventory includes the India load job and Singapore capacity diagnostic. Clean up owned resources after qualification; do not leave the temporary HA SQL instance overnight.

9 December: Explicit trip inference ownership regression fixed (74 focused backend tests); independent native session withdrawal guard fixed (152 native tests). Real QA emulator account switching, reconnect/draft recovery and CSV chooser passed; current release APK rebuild and hosted100 qualification remain pending. Evidence under D:/codex-build/voice-pilot-final-20261209; production unchanged.

9 December release packaging: latest internal Android version1.0.13/code14 rebuild uses restored canonical production transport. The release CLI now pins one authority replica (main4CPU/4GiB, relay/bridge2CPU/2GiB; concurrency256), matching the isolated hosted topology;6 command qualification tests passed62.38s. Client-observed latency remains the accepted SLO gate; server timings are diagnostic only. No public Android/16KB qualification or hosted100 pass is claimed.

9 December qualification checkpoint: production-configured internal APK1.0.13/code14 built with assembleRelease+full lintRelease (637 tasks,3m29s), signature v2 verified, arm64/x86_64 and debuggable=false. SHA256 dcd905d6980b5a23f96baa08c36238fca72614d97ce008015e87f577ca5261cb. Owned emulator install and three cold launches passed (1585/1175/1173ms), no fatal runtime errors, authentication UI and offline cold authentication passed without Metro. The obsolete TTS4.1.1 local AGP1.3.1 bootstrap was patched to use root AGP8.2.1; a forced fresh library lint pass and full lint then passed. All152 native tests/25 suites passed28.341s. Independent token withdrawal resets the full root stack, including detail history. Public signing/16KB compatibility are still unqualified; functional QA transport versus production APK scope is recorded in android-1.0.13-artifact-receipt.json.
Hosted100 run677a1c3f18e249e7a496e3be4ef730a5 FAILED before subscription qualification:70 preparations202,17 capacity503,13 fresh-GPS409;8540 errors,0 native-ready,0 unsafe approvals. Request admission bounded overload but cannot make insufficient capacity pass. Current India-client relay warm health p90=92.595ms (11 warmed samples); direct Singapore=77.915ms. Read-only ordinary-role supervisor SQL was18.17/18.49ms warmed; recent server ingest p95=129.02ms over200 log samples, separate from client latency. Client100/200ms SLO gates remain unchanged. Temporary Mumbai-only QA backup/restore comparison is being prepared; production migration, main push and production traffic remain pending.

9 December authentication optimization: verified local JWT subjects now bind actor RLS before one explicit fresh user read; external provider mapping retains bootstrap. This deletes a redundant lookup, scope query and transaction per local-token request. Three regression cases first failed, then91 focused auth/key/JWT/guarded-decision/supervisor checks passed;36 auth/key/JWT cases including unknown/oversize subjects passed. Disabled/read-only account withdrawal remains database-authoritative; no claim or identity cache was introduced. Full backend regression and final-image hosted retest are pending. Mumbai-only role copies remain restricted and no production identity or traffic changed.

9 December event-loop finding: the inference route offloaded only the model call while synchronous access/supervision queries still ran on the ASGI loop. A loop-progress regression failed for all3 model outcomes. The entire sequential Session operation now runs in one worker call, preserving scope checks, output withholding and errors. Focused final safety results are pending collection. The auth-only100 run6727b8c95dda4d04956ddaf4eb2ce2db still failed before native preparation; no qualifying result is claimed. Temporary Mumbai QA SQL is being increased to4CPU/16GiB to leave capacity for the complete100-subscription workload. Production is unchanged.


###9 December2026 - bounded shared serving candidate
Full auth-source backend630passed,0fail/error/skip (1312.38s); inference-loop fix98focused passed. Latest100-vehicle Mumbai image still fails8312errors,74prepare202 and0native-ready. Added bounded1..4main processes, shared atomic rolling Redis limits, pooled clients, AUTH/TLS validation, subscription readiness/reconnect and database-scoped fault fanout. Actual isolated Redis6tests passed; initial focused48passed and CLI7passed. Hosted candidate remains unqualified. QA Redis is separately owned; existing shared Redis/VPC and production SQL/traffic are preserved. Resources inventoried for finite cleanup.

9 December TLS pool correction: hosted probe measured cold50ms connection timeout failure,1s setup success50.8ms,warmed quota3.38-4.21ms. Added bounded startup pool warming while preserving the short request budget;31focused tests passed. First shared load stopped at login503 and generated no fleet traffic. CI owns a Redis fixture; qualification nominal duration is300s and failed report exits nonzero. Organization log-sink inventory permission is denied and unavailable per user; production remains blocked and unchanged.

9 December readiness review extended the same verified TLS setup policy to the synchronous live-snapshot pool: four connections are warmed off the event loop, alongside the async request pool, before multi-process readiness. Six actual Redis cases passed again in the CI-shaped environment. The prior async-only warm image305b98974af60cd0a0bd2a737fc807f764cb98d138db478d00b7b519526ead53 built successfully but was not deployed; final candidate includes both pools.

9 December candidatef35e58d/image0ae70ef526c7040567a508cf5d6b852ebefe3857707df0f9ab0ecc64bd4680f4 passed runtime/model/admission build45f86f6f-3c14-43b9-a2e2-14ffe6fa842d and exact scan9d0f50dc-5768-46b6-b9ee-3bb44831ba5d (87findings:5HIGH/3MEDIUM/45LOW/34MINIMAL,0fixable). Four worker startups confirmed. Profile24 rune236c8ba5b6349118cd95bb0907ce5c5:250errors,99prepare202,0native-ready; fail before subscriptions. Warmed decisionp90=140.958ms,p95=155.591ms,ingestp95=201.42ms are diagnostics only. Spare API/SQL CPU motivated bounded profile32 (8HTTP,3decision workers/6decision slots per process),same4CPU API/4CPU SQL. Recovery-continuing run6ae5f15bcfc546a2a48f9e4919307522 is pending; all503retries stay counted and cannot pass. Singapore owned service/SQL and9jobs deleted; temporary QA source-secret accessor removed. Production and shared Redis/VPC unchanged.

9 December real recovery finding: profile32 run6ae5f15bcfc546a2a48f9e4919307522 accepted100preparations but only1native-ready (82errors,0unsafe).99requests reused pending generations older than the worker two-minute claim window; the finite worker attempted only1job. Fixed coalescing to replace unclaimable/attempt-exhausted generations,while preserving an active in-window lease and ready geometry. Replacement now releases its old queue slot before global admission inside the same locked transaction. Four new cases failed before the fix; final six SQLite recovery cases plus ordinary PostgreSQL full-tenant replacement/worker claim and focused safety tests passed64tests,0fail/error/skip in73.26s. The isolated PostgreSQL runner cleans its own container. No worker deadline,global queue cap,source age or safety checks were relaxed. A final image/retest remains pending.

9 December GitHub: source pushed atdb04b2a,draftPR12opened (main unchanged). CI mobile types/tests/dependency checks and secret checks passed; web tests/lint/build passed but browser setup failed because ubuntu-latest became26.04,unsupported by pinned Playwright1.59. Browser job is now pinned to supported ubuntu24.04; this is an infrastructure fix,not an app-test waiver. The later hosted run22cfb2aca2724729baf00a4bb53638e6 stopped at99preparations after one fresh-GPS409 following overload. The client now retries bounded503/409preparation with fresh GPS and bounded503tickets,retaining every error; initial connection ramp3,one-second reconnect cohort unchanged. Final image0bdd4d8a6e64a5da4ff36452d87cd5fc9e5ff3bbd686bd69d089c9f622b9ed35 has passed runtime/model/admission and exact scan87findings (5HIGH,0fixable); no backend source change since that image.

9 December CI corrections: backend run61 had18failures/628passes;16were independent fixture identities sharing the process limiter and2were absent CBC history in shallow checkout. A two-case quota isolation regression reproduced429across cases; an autouse test-only reset preserves enforcement inside each case. Backend checkout now fetches the pinned CBC ancestor. Review also caught the bridge export missing the new Redis helper; an actual exported-child import failed,then the helper was added to the explicit overlay.39focused quota/finance/safety tests and the isolated real-PostgreSQL bridge/planning/interval-clock regressions passed (see voice-final-ci-bridge-backend.log for exact count). Production quotas/runtime image are unchanged. Full hosted rund6c507f890ac4c02a8749ca4b0ae92f8 reached100native-ready,100initial driver+5fleet sockets,but99reconnected. It failed with18107errors,zero positive-route coverage,353+6missing accepted updates;fault10/10p95=736.399ms, cancellation unconfirmed,0unsafeobserved. Nominal client decisionp90=2404.394ms/p95=12253.655ms,ingestp95=8131.266ms,updatesp95=1147.389ms. Qualification failed; no production promotion.73QAobjects (91790184bytes) archived with matching CRC/size in retained privateCloudBuild prefix; owned-resource cleanup is running.


###9 December2026 - held release checkpoint and verified cleanup
DraftPR12 is published. Full100 test d6c507f890ac4c02a8749ca4b0ae92f8 reached100native-ready and100driver+5fleet sockets but failed performance/completeness/positive coverage/cancellation:18107errors,9733missed arrivals,99reconnected,359missing accepted updates,0positive routes. Fault10/10 p95=736.399ms; cancellation503;0unsafeobserved is unavailable-only coverage. Exact API0bdd scan87findings/5HIGH/0fixable with conditional dispositions.73objects/91790184bytes privately archived with matching CRC/size; live cleanup readback found0owned QA services/jobs/SQL/Redis/secrets/SAs/bucket/IAM grants. Production/shared resources and backup preserved. CI fixes are test-only isolation,fullCBC history,supported browser runner and valid Google fixture under disabled legacy auth; targeted39+15+1 passed. Complete CI remains required and current on PRchecks. Main/backend/web promotion is held for hosted qualification and unavailable organization-level logging inventory. Detailed canonical state is rewritten in PILOT_CONTEXT.md and docs/qualification/2026-12-09.


## Live Google sign-in and finance walkthrough - 10 December 2026

Real user Google sign-in succeeded on http://localhost:3000. The earlier http://127.0.0.1:18897 origin is not registered with Google and returned origin_mismatch. The project's standard localhost:3000 origin is accepted. A loopback-only HTTP/WebSocket alias (D:/codex-build/oem-showcase-20261209/live-review-proxy.cjs) forwards3000 to the existing18897 development server. The local18896 backend now has GOOGLE_OAUTH_CLIENT_IDS set to the existing public frontend client ID. Token signature/audience/provider checks remain active; no production configuration changed and no synthetic sign-in token was used for this walkthrough. The user completed Google authentication directly, and the authenticated existing admin policy opened the live Finance workspace.

Browser walkthrough showed the3 declared payment cases, opened the notification bell and expanded source/calculation evidence:1000scheduled minus200recorded paid =800. On10December, the9December due-date example correctly becomes Needs verification because its last payment snapshot is9December, rather than inventing a later missed payment. The12December upcoming case remains visible. Real provider financial coverage is still0/20, explicitly unknown. Downloaded live trickee-repayment-attention.csv and trickee-portfolio.csv to E:/C-Drive-Relocated/Downloads; no screenshot gallery was used for this walkthrough.

Small website follow-up: administrators now see a read-only Automatic EMI email reports panel and provider readiness. Personal subscription controls remain restricted to finance members; the actual admin browser has no Save email preference button. Existing finance-member self-service is retained. Visible state: Email delivery awaits provider and scheduled worker setup. No subscription was enabled and no email was sent. Focused two-component ESLint and TypeScript checks passed (live-email-panel-lint.log and live-email-panel-types.log). Browser confirmed admin status visible and subscribe-button count0. Mobile remains paused; production release gates remain held.


## EMI demo login - 10 December 2026

Actual app email/password login is available at http://localhost:3000/emi-demo and linked from Login. The dedicated Finance demo account opens the real dashboard with payment examples; it is limited to the two showcase companies, blocked outside explicit local SQLite demo mode, and has no admin/operational authority. Requested Google Finance account also provisioned locally. Browser verified real demo sign-in, member email controls, expanded calculation and CSV download. Backend18focused tests and frontend lint/types passed. See docs/analysis/2026-12-10-emi-demo-login.md. Credentials are outside Git. No live email, production deployment or mobile work.


## Finance website remake and receipt glassbox — 10 December 2026

Rebuilt the actual Finance role around portfolio → OEM → vehicle cards, compact top navigation/no sidebar, urgent EMI/due cards, lazy graphs and clicked evidence. Added the separate dealer-finance-demo with copied qualified20-vehicle history and declared80-instalment/1,200-workday finance examples. Immutable receipt revision adds5 trips and2 charging stops per workday, fares/fees, expense receipts, operating versus purchase-cash reconciliation and an authenticated day CSV. Current EMI goals/gaps/additional work use explicit contribution/capacity inputs, remain unknown with unresolved repayments and never assert available settled cash. Insurance/service/range/carbon calculations and clear payment-first notices follow the same pattern. Existing non-history finance assets, ledgers, access controls and private driver boundaries are retained.

One fresh whole-change reviewer and focused follow-up found six defects; fixed with targeted regression coverage. Latest focused backend42passed; frontend165passed; production build/types and changed-component ESLint passed. Actual browser verified login/card flow, trip/charging/expense/goal detail, CSV downloads, email state, notifications, account counts, responsive views and keyboard tabs. Technical coverage/evidence: docs/analysis/2026-12-10-finance-remake.md. Artifacts: D:/codex-build/oem-showcase-20261209. No new reference images, mobile builds, main merge, GitHub push, cloud deployment or real email. Sender remains unconfigured; prior hosted-load, log-sink IAM and release/security gates remain held.


## 10 December2026 - two-source charging costs

Added driver web manual/bill-photo reports and cited central-Kochi ANERT estimates, Finance Costs cards/chart/private evidence/CSV, trip maps and clicked energy/regen/loss calculations. V3 isolated dealer seed supplies20accounts/1200workdays/40latest-day costs/10watermarked demo bills. Cash purchases and consumed-energy operating costs reconcile separately; driver amounts are unverified. One reviewer found two Important issues; legacy-stop evidence and cross-state tariff rejection fixed with RED-to-GREEN regressions. Full backend645passed/100skipped, frontend180passed, production build/types/lint passed. Live website-proxy API checks passed. Current browser automation transport is unavailable; visual/responsive interaction on the new views is unverified. Evidence: docs/analysis/2026-12-10-charging-sources.md. Local implementation only; mobile remains paused, no push/main/cloud/email actions or release-gate changes.


## Finance website leftovers — 10 December2026

Completed declared energy/charging/cash graphs and cash CSV, v7 exact signal-gap distributions with all20 source/dealer histories refreshed, a two-area reviewed tariff catalogue, current-member email preview/history and GCP/Gmail transport/job recipe. Important final-review findings fixed with failing regressions: dated/currency-bound cash and missing totals, v6 compatibility/seed copying, private mail snapshots, retry-provider migration, honest worker readiness and fair paging. Final backend667passed/100skipped; real PostgreSQL3passed; frontend180passed; production build/types and changed-component lint passed. Actual browser recovered: signed-in Finance, email preview, repayment/cash CSVs, cash explanation, energy/gap charts, bell and390px layout verified. Website running locally; no real email or deployment. Gmail API enabled; authorised mailbox OAuth and qualified worker activation still absent. Prior hosted-load, organisation log-sink and controlled-release/security gates remain held. Full mapping/evidence and deferred minor polish: docs/analysis/2026-12-10-website-leftovers.md.


## 10 December2026 - load and release follow-up in progress

Closed three UI/provisioning polish findings, reduced RLS actor reads from2001 to1 per statement with next-statement revocation preserved, and made telemetry push handoff nonblocking. Native-worker provisioning now accepts explicitly pinned0027/0028. Latest restricted-PG batch20passed; road/guarded batch63passed. Real custom-format backup/restore at0028 preserved all74table hashes,11populated tables, corrections/due payload/report state and restricted access/revocation; temporary local backup DBs/login removed.

Owned synthetic GCP100-vehicle tests remain FAILED. Platform429 was corrected by allowing headroom for105WebSockets plus HTTP. The second run reached100native-ready/100reconnected, fault10/10p95194ms and cancellation200, but still had latency, missing updates and zero positive coverage. Long transport tracing reproduced seconds of client pre-send queueing. A smaller shared pool improved throughput but retained contention; control and operational HTTP cohorts are now isolated with bounded reusable pools, with a RED-to-GREEN starvation regression. Fresh identity and assignment queries are batched without cross-request authority caching. Eight-worker capacity is being qualified against the eight allocated CPUs; shared-state/TLS/proof/finite limits remain enforced. No final load pass or release claim.

Exact API/native scans and an Ubuntu package-channel check are retained; vendor-unpatched findings remain explicit. Email owner instructions now give Desktop OAuth, send-only Gmail consent and an explicit authorised test recipient. Mobile is paused. No live email, main merge or production promotion. Task-owned paid QA resources are temporary and require evidence archive/cleanup. Latest operational checkpoint: docs/qualification/2026-12-10/ACTIVE_CHECKPOINT.md.


## 10 December 2026 - local vehicle EMI estimates

Implemented the user-authorised 23% annual reducing-balance illustration with editable terms, default20% down/36months, vehicle/city assumptions, price links, principal chart, monthly interest breakdown and estimate CSV. Updated20declared demo accounts/80instalments via immutable revision, retaining synthetic payment fractions and provider history. Confirmed the local account UI displays the new breakdown; static types/syntax passed. Regression tests written, execution intentionally paused; mobile remains paused. No source push/deploy/real email. Details and remaining verification: docs/analysis/2026-12-10-vehicle-emi-estimates.md.


## 10 December 2026 - running costs and score-linked insurance

Clarified operating/cash earnings before EMI and prevented interpretation of purchase-time insurance as another daily deduction. Added an explainable driving score/100, qualified-exposure gates and demo score-linked own-damage premium/programme review. Insurance now has editable annual terms, dated assumptions, calculation/score disclosures, charts and CSV. Actual local dashboard showed20accounts,12review-eligible, all3style bands and premium changes. Static checks passed; authored regressions remain unrun under the test hold. Mobile/build/push/deployment/email/insurer transactions not resumed. Full provenance, formula, limits and remaining checks: docs/analysis/2026-12-10-driving-insurance-and-running-costs.md.


## 11 December 2026 - finance chart zoom and refresh retention

Added common chart zoom/range controls and retained same-scope views during finance refresh; company/asset/date/playback changes and failures still withdraw old facts. Account and work views now restore from URL parameters. Typecheck/lint passed; zoom and manual refresh observed locally. Tests/mobile/build/push/deployment remain paused. Details and final observation status: docs/analysis/2026-12-11-chart-zoom-and-refresh.md.


## 11 December 2026 - EMI funding and insurance renewal outlooks

Added lightweight deterministic outlooks to the Finance website using the isolated dealer demo: due-date EMI funding positions, earlier obligations, settlement/work-calendar constraints, bounded extra-trip suggestions, qualified-data abstention, and conditional 30-day driving/annual-renewal scenarios. Compact cards, clicked formulas, zoomable charts, filters and both CSVs are implemented. Superseded the older contribution-only funding verdict on demo Work & range to avoid contradictory conclusions. Actual browser previews changed EMI gap and insurance scenarios; both CSV downloads succeeded. Current observed portfolio:15 projected gaps/1on track/4needing evidence. Source age, seeded assumptions and insurer approval boundary remain explicit. No ledger/provider reseed, LLM, paid forecast API, live transaction or background job. Details: docs/analysis/2026-12-11-emi-insurance-outlooks.md. Automated tests/mobile builds/push/deploy remain paused; monetary regressions authored but unrun. Forecast accuracy and real insurer terms remain unqualified.


## 11 December 2026 - frozen SOC integration and founder cloud demo

Implemented isolated frozen ensemble lead/guarded comparison, strict source/feature/runtime parity, causal immutable snapshots, bounded subprocess deadlines, default-off live profiles, controlled provenance, first-independent-BMS target matching, versioned late-label scoring, complete scoped metrics and the Finance battery forecast page/CSV. Both-policy archive audit passed5032cases/5OEMs/3338 with all2/3pp classifications preserved; original files unchanged. User's new request authorized focused tests and founder-only cloud publication. No mobile or hostedload qualification resumed. See docs/analysis/2026-12-11-soc5-founder-runbook.md, example response and private deployment receipts. Founder link https://trickee-founder-web-pylmkxap6a-el.a.run.app/emi-demo;20demoaccounts/16SOCreplays/fourunsupportedPiaggio. Hosted login/API/CSV, browser evidence/comparison/zoom, unsupported Piaggio and supported3338 checks passed. The cloud revision restored the same forecast ID from the private journal. Existing production backend remains charging1208b; production forecasting is off. Real-feed mapping and prospective evaluation remain release gates.


## 11 December 2026 - hosted dashboard performance and refresh

Measured all eight founder Finance pages in the signed-in browser; meaningful content displayed in 0.75-1.73 seconds including observation overhead, with no captured browser errors/warnings. Optimized scoped earnings receipt loading and enabled gzip: Finance accounts median improved from1399ms to616ms across three ordinary hosted samples;943KB decoded JSON transferred as156KB gzip. Fixed the remaining Costs refresh remount, preserving vehicle/chart zoom across104seconds and manual refresh. Background refresh remains60seconds while visible/online. Focused backend25passed, extended correction regression1passed, frontend4passed, TypeScript/targeted lint/compression/build passed. Deployed founder API00003-rp9/web00004-8p6; SOC00002-qkf unchanged. These are demo observations, not concurrent-load or universal zero-lag guarantees. Production/mobile/held load qualification unchanged. Details: docs/analysis/2026-12-11-founder-performance-and-refresh.md and docs/qualification/2026-12-11/founder-performance.json.


## 11 December 2026 — dataset-aligned local finance demo

Aligned all20 dealer-finance-demo vehicles through1220 appended daily earnings revisions (11Oct–10Dec), manifest d85af211-8767-56bf-99e7-4665b214f8a8. Qualified dataset distance plus explicit gaps feeds trips/earnings, continuous battery quantity/value, cost reports, forecasts, illustrative insurance exposure and CSV. Original vehicle-price references,23%/36month/20%down EMI inputs/results, insurance terms/rules, repayment revision5 and raw source projections remain unchanged. Selected26Oct–6Dec:48233.90 qualified km +17650.44 estimated km=65884.34; payout₹1251802.46; operating earnings₹1067061.45;656 charging estimates₹52837.73. Genuinely unknown observed evidence stays unknown; healthy zero stays zero. Karthik forecast nowTight under unchanged EMI; conservative capacity gates remain.

Focused backend63passed; final alignment6passed and affected19passed overlap prior suite; frontend8passed, types/lint passed. All1220days audited in probe/local and repeat seed adds nothing;68tables unchanged, old append-only rows and all other companies preserved. Rendered all20 work pages, aggregate Earnings/Costs, Karthik Finance;8actual browser dayCSVs and authenticated656-row costCSV reconciled. Localwebsite localhost3000 remains live. No deployment/email/mobile/real lender changes. Source reference dates and estimation limits preserved, not newly certified prices or policies. Full report: docs/analysis/2026-12-11-dataset-aligned-finance-demo.md; machine receipt docs/qualification/2026-12-11/dataset-aligned-finance-demo.json.


## 11 December 2026 — scrollable priority accounts

The dashboard Accounts needing attention list now shows every matching account in a bounded internal scroll region, with keyboard focus and stable scrollbar space. Heading, View all, forecast links and source timestamp remain outside the scrolling rows. Existing priority order/data are unchanged. Verified the local rendered15-row panel:324px viewport,1069px content; PageDown moved internal scrollTop from0 to283px. Local only; no deployment or mobile build.


## 11 December 2026 — Dashboard pilot documentation

Created two source-reviewed collaboration documents at `E:/vab-downloads/trickeeomen/outputs/six-month-pilot-20261211/`: `01-financial-dashboard.md` and `02-fleet-role-based-dashboard.md`, with standalone printable HTML copies and a README. Covers eight finance navigation pages, OEM/account drill-downs, showcase versus ordinary-account differences, all 23 role-configured routes, components, formulas, evidence boundaries, access, six-month milestones, partner responsibilities and proposed measures. Records fleet scorecard missing-input defaults and distinct scoring contracts as limitations; no implementation fix is claimed. Source snapshot is HEAD3026086 plus current dirty work. HTML structure/contents anchors and route coverage checked; no new visual/browser/cloud/application-test qualification, deployment, email, mobile work or application change. Existing held release/load/security gates remain.


## 11 December 2026 — finance source pushed and founder deployment completed

User authorized cloud publication. Pushed application809c916 and test-lint follow-up5102b8a to codex/voice-pilot-integration. Founder API trickee-founder-api-00006-tam and web trickee-founder-web-00006-rur now serve100%traffic at the same website URL. Deployed the audited20account/1220day aligned snapshot with repayment revision5 unchanged. Candidate and served-proxy checks matched all20work/loan/payment/balance/policy/premium records to local;656costCSV/JSON/day-ledger estimates agree at₹52837.73. Actual cloud-browser sign-in and15account internal scroll verified (324px viewport/1069px content/PageDown283px). Local70backend/12frontend passed; fullCI48768355033 passed all4jobs, including838backend tests with realPostgreSQL/Redis; frontend lint/build and secret/env checks passed. ExistingSOCservice, production backend, service identities/secrets/resource limits and unrelatedAndroid work preserved. No mobile build/email/main merge. Full evidence and rollback: docs/analysis/2026-12-11-finance-cloud-deployment.md and docs/qualification/2026-12-11/finance-cloud-deployment.json.
