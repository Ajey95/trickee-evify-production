## PR #46 live administrator activity deployed — 19 December 2026

Merged `b47bc7b` into the Fleet branch; live backend `trickee-backend-admin1219a` at 100%, Vercel `dpl_9A4bSje1GxBRwEVqSWiSnkxxFioq` READY on both domains, migration 0021. Corrected current-visit boundaries, legacy-session detail bootstrap and ordered privacy-safe pings. Cloud gate `a56ec8cb-1237-4e82-992f-dc1ed5a2eb1b` SUCCESS after fresh restore/migration repeat/rollback, permission and activity API checks as unchanged appuser. 231 frontend, twenty pinned-runtime and two PostgreSQL cases, source types/lint, isolated full-app admin/Fleet/readonly UI, actual production Fleet Google login/Finance/Reports/logout and four-visit reconciliation passed. Full backend run's single shared rate-limit failure passed on unchanged fresh-process recheck; exact counts/harness corrections documented. All 24 protected tables and nineteen Finance tables / 9,992 rows match; permissions, financial calculations, source data and features retained. Production full-admin Google chooser stalled; initial Finance navigation required one refresh and archival loads remain slow. No notifications, hosted load tests, training or APK. Details: `docs/admin-live-activity-release-2026-12-19.md`; receipt `docs/qualification/2026-12-19/admin-live-activity.json`.

## PR #45 session/activity release — 17 December 2026

Merged `c7e0fe8` into the Fleet branch and deployed backend `trickee-backend-sessions1217a` / Vercel `dpl_631RqurFNfyErsm9FcePMc9F1KmY`. Applied `0020_workspace_sessions` after cloud backup and PostgreSQL restore/migration qualification. All 24 protected table fingerprints, including 19 Finance tables / 9,992 rows, match. Retained all 200 API paths and runtime settings; added two tracking endpoints. Baseline backend 601 passed / one existing skip, pinned runtime 12 auth/migration tests, frontend 229, types/lint, actual Fleet Google login, production usage reconciliation/logout and Fleet/Finance/Reports renders passed. Live full-admin dialog awaits Google password reauthentication. Existing local work and financial/source data preserved; no notifications, load test or APK. Details: `docs/workspace-session-release-2026-12-17.md`.

## Fleet updates deployed and external Google Fleet access — 15 December 2026

All current forecast/archetype, dataset-backed trips/maps/charging and source-temperature updates are live on both production domains. Application `ea1715f`, Vercel `dpl_2s9r7p5HgYpTVmGsXa22rL7qNmnz` READY; backend `trickee-backend-fleet1215c` / digest `fcf998439bb0a5d32f5329c38999fc2b4843573ab01e628178a03d9352110925` at 100%. Runtime settings/60 env entries and 195 existing paths retained. The separately supplied account has active audited view-only Fleet access across the 20 dataset vehicles; owner completes normal Google sign-in. No notification, password/token manufacture or financial membership addition.

597 backend passed / one existing skip; 120 Fleet + 85 general frontend and 3 build-config checks, hosted production builds, pinned-image import, live auth/health/critical browser journeys, mobile layout and actual trip/forecast CSV reconciliation passed. All 19 production Finance tables/9,992 rows, six original file hashes/sizes/timestamps and Finance screen amounts match before/after. Production-compatible query validation and development-only webpack scoping fixed staged release failures before traffic switched. Forecast uncertainty, source geography/physical charger visits, initial archival latency and first owner Google sign-in remain bounded as documented. No migration/reseed, training, load test, email or APK. Full evidence/rollback: `docs/fleet-production-release-2026-12-15.md`; structured receipt under `docs/qualification/2026-12-15/production-release.json`. Earlier local-only checkpoints below are superseded by this release.

## 15 December 2026 — Remove constant Fleet temperature, ready for repository push

Removed the 30°C placeholder from the shared Fleet adapter. Latest temperature now uses the qualified provider value and its separate observation clock; historical rows use it only on the matching IST date, with unknown values retained elsewhere. The latest object is separate from the day rows, so an older observation is not copied into a newer day. Data Quality also exposes source-period min/max beside each temperature. No artificial variation, financial calculation change, database/source rewrite or production deployment.

Source reconciliation for 26 Oct–6 Dec: 16/20 vehicles have temperatures, 13 distinct latest readings, 20.5–33°C. Four Piaggio vehicles remain unknown. Recorded zero remains zero. Source outliers (including a -50°C historical range endpoint) are retained for review, not silently corrected. The existing range is a provider-index statistic, not independently verified measurement accuracy.

120 Fleet frontend tests, 23 provider/Finance dataset backend tests, source TypeScript and target ESLint passed. Actual signed-in local Data Quality table has all 20 vehicles and matches the source values/ranges/times; source inspection and close controls work, no console warnings/errors. Private screenshot `temperature-data-quality.jpg`; receipt `docs/qualification/2026-12-15/source-temperatures.json`. This branch includes the prior forecast and dataset-backed trip-map updates. User authorized repository push; no cloud release claimed.

## Dataset-backed trips and charging maps — 15 December 2026

Past Trips now projects the existing source movement groups with own-vehicle dataset coordinates, continuous route/SOC connections, inferred boundaries in expandable source details, charging-period pins/time/duration and separate nearby station listings. No planning-city/peer locations or confirmed station visits are invented. Existing allocation/history/map/detail features remain. Twenty immutable projections ingested twice into the disposable local preview without duplicates; all 22 Finance tables/16,026 rows and original snapshot checksum unchanged. 65 focused backend + 118 Fleet frontend checks passed, final affected chart checks/types/lint passed; signed-in desktop/mobile, date/vehicle/keyboard/zoom/large-view/charging detail and actual CSV reconciliation completed. Source-only gaps/unknown GPS and daily/segment distance residuals remain honest. Review only, no push/deploy or production changes. Detail: `docs/dataset-movement-trips-2026-12-15.md`; receipt: `docs/qualification/2026-12-15/dataset-movement-trips.json`.

# Trickee Daily Logger

## 14 December 2026 — Forecast consolidation and fleet viewer access

Deployed removal of Finance Battery forecast navigation/page, preserving old links by redirecting to Fleet Vehicle Forecasts. Moved authorized comparison/evaluation there; retained charts, evidence, exports, hourly activity and unchanged shared financial/energy/model services. Requested external user approved as view-only fleet operator via existing audited admin functions; no password/token or email generated, first owner Google sign-in pending.

UI f25c3ca, Vercel dpl_7hSraj9X2t8sZdoE5EwCuehZS9fv READY on both domains; backend trickee-backend-forecast1214 100%. 542 backend passed / one existing skip; 178 frontend checks, types/lint/hosted builds passed. Nine financial fingerprints and six source files match. Live redirect, navigation removal, retained forecast values/comparison/evaluation/zoom and fresh navigation passed. One cold-load retry and existing latency remain; actual CSV save/parse still blocked by E: storage. Details: `docs/forecast-consolidation-2026-12-14.md`.

## 13 December 2026 — Pending Fleet release deployed

Deployed all ten pending Fleet commits and production private road routing, preserving the five Finance commits. Runtime source `1608927`, branch `codex/fleet-production-1213`; Vercel `dpl_GiwCyuS6PYRRwAc6UFeRwFxb8ys9` READY on both domains and backend `trickee-backend-fleetfinal1213` at 100%. Real road polylines, alternatives, departure and reroutes passed signed-in live tests. Reports, Impact, Scorecards, categorized Decisions history, Alerts, provider Data Quality/odometer and seven-day planning are live. All nine Finance fingerprints and six original dataset files match before/after. No financial reseed or revision activation.

537 backend passed / one existing PG skip; 174 frontend checks as run, types, lint and hosted build passed. Read-only cloud ledger reconciled 20 vehicles / six OEMs / 840 days, zero writes. Initial route timeout did not recur but cause remains unconfirmed; warm API capacity configured. Full dataset cold ~15.2s / warm ~4.6s. CSV save/parse blocked by full E: drive. Temporary build/test resources removed. Load/email/training/APK actions remain paused. Full evidence and rollback: `docs/fleet-production-release-2026-12-13.md`.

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

Added deterministic complete-day activity schedules with varied work/idle/rest/parking, declared standby/auxiliary loads, need-based charging and charge/rest overlap. Added boundary SOC points, bands, duration cards and reconciled CSV detail; retained existing planner controls, saved history, selection and zoom. Fixed partial-day context loss without turning unknown coverage into zero work. All 20 vehicles / 140 future days passed API reconciliation and unchanged-database hash check; three actual UI/CSV vehicle cases passed on desktop/390px. Full backend 476 passed/1 PG skip; final weekly 14 passed; Fleet 70 passed, types/lint/build passed. No production writes, push/deploy, training, notifications or APK release. Source/calc/limits: `docs/week-realistic-activity-2026-12-13.md`.

## 13 December 2026 — Route Intel road planning, local review

Implemented selected-point road previews and alternatives through OSRM; shared battery basis reused once per request; per-route IST departure calculation and explicit assumed-delay reroute comparison. Real rendered desktop/mobile checks passed with actual provider paths, changed endpoints, selected alternatives, zero SOC/charging preparation and cancellation. Full backend 472 passed/1 existing PG skip, final road/energy subset 23 passed; frontend 79 + 69 passed, TypeScript/lint/build passed. Original dataset/finance records and dirty checkout preserved. No push/deployment, training, notifications or APK work. Approved `ROAD_ROUTING_URL` remains a production prerequisite. Details: `docs/route-intel-road-planning-2026-12-13.md`.

Purpose: daily engineering log for implementation, deployed verification, pilot-readiness decisions, and remaining blockers.

## 2026-11-29 — Finance production release

- Demo rehearsal follow-up: reproduced a finance detail route failure under Next 16: synchronous `params.assetId` produced an undefined asset ID. Switched the client page to `useParams`. The production build/typecheck and 51 frontend tests/contracts passed. A production-build browser rehearsal now passes request → approval/company assignment → 20 metric cards → behaviour/earnings/insurance views → export. Its isolated fixture was removed and all 40 tables checked empty; real Google identity was simulated only in an external local recording harness.

- Integrated the finance branch with production main, preserving current Google Identity/refresh, operational access controls, backend proxy and mobile actions. Pushed application release `1a780c3` to `main`.
- Deployed Cloud Run `trickee-backend-finance1129b` at 100% traffic after a no-traffic migration/health rehearsal. Finance enabled; demo seeding disabled; existing secrets and Cloud SQL attachment preserved.
- Confirmed PostgreSQL migration `0016_finance_workspace`, 11 finance tables with RLS enabled, and no public/direct client grants through a temporary read-only job; deleted the job after verification.
- Vercel application release `dpl_9AodavoF5wy51oNtyxnNqgEzYmBb` reached READY for trickee.co.in and www.trickee.co.in. Both domains returned 200 for finance access and signup options, and 401 for unauthenticated finance reads.
- Passed 113 backend tests, 43 frontend tests plus 8 contracts, Node 24 production build/typecheck and live Chromium desktop/mobile finance onboarding smoke checks. No synthetic finance data was loaded into production.
- Automatic bill collection remains blocked; no collection worker or provider connector was deployed. Real data, insurer criteria/prices and the billing provider remain pending. Native Google approval/session behavior is test-verified; no real user consent or new Android release was performed.
- Evidence, initial environment-argument failure/correction and rollback instructions: `docs/finance-production-release-2026-11-29.md`.

---

## 2026-06-02

### Work Completed

- Verified deployed Render backend health:
  - `/health` returned 200 OK.
  - `model_ready = true`.
  - `redis_configured = true`.
  - `live_state_redis_enabled = true`.
- Verified deployed auth with a Supabase bearer token:
  - `/api/v1/auth/me` returned 200 OK.
  - Token mapped to `admin@trickee.ai` with role `trickee_admin`.
- Ran deployed API-level bulk ingest checks:
  - 501-row request rejected correctly with HTTP `413`.
  - Generated 500-row request accepted with 500 rows ingested.
  - After deployed ingest, `/api/v1/intelligence/live-map` returned the matching point with `source = redis_live_state`.
- Ran deployed concurrency checks:
  - 20 concurrent generated 500-row batches succeeded: 20/20 batches, 10,000 rows accepted.
  - Byte-aware Evify 7.0 deployed replay slice succeeded: 20/20 batches, 5,000 rows accepted.
- Ran deployed WebSocket fanout checks:
  - 50 active WebSocket clients were opened using fresh short-lived WS tickets per wave.
  - A 500-row bulk ingest during those 50 connections returned 200 OK.
- Identified a real replay constraint:
  - The deployed API has both a row cap and a body-size cap.
  - Row cap: 500 rows per request.
  - Body cap: `MAX_REQUEST_BODY_BYTES = 2,000,000`.
  - Raw Evify 7.0 500-row batches can exceed body size.
- Hardened replay tooling:
  - Updated `production/backend/scripts/replay_evify_bulk.py` to batch by both row count and approximate JSON request bytes.
  - Default replay byte cap is now `1,800,000`.
  - Evify 7.0 dry run now produces 360 deploy-safe batches for 90,833 rows.
- Added backend API regression tests:
  - 500-row bulk accepted.
  - 501-row bulk rejected with HTTP `413`.
  - Duplicate vehicle/timestamp does not create duplicate telemetry rows.
- Updated pilot documentation:
  - `Trickee/analysis/pilot_testing_plan.md`
  - `Trickee/analysis/built_implementation_and_remaining_work.md`

### Verification Run

- Focused backend tests passed:
  - `tests/test_bulk_ingest_api.py`
  - Evify 7.0 adapter/bulk ingest regression tests
  - Redis live-map source preference test
  - WebSocket manager tests
- Byte-aware dry run passed:
  - 48 Evify files
  - 90,833 rows
  - 360 deploy-safe batches

### Commit / Push

- Pushed commit: `f8f4d38 Verify deployed ingest and harden replay batching`.

### Current Pilot Position

- Structurally ready for pilot load testing.
- Correctness is verified for deployed auth, row cap, byte-aware replay, Redis live-state proof, and WebSocket fanout correctness.
- Bulk replay latency is high and should be treated as backfill/replay behavior, not realtime UX behavior.
- Pilot live telemetry should use smaller frequent batches; 500-row batches are for replay/backfill.

### Remaining Blockers

1. FCM deployed verification on the Vercel URL.
2. Full 50-concurrency byte-aware raw Evify replay after temporarily raising staging `TELEMETRY_RATE_LIMIT_PER_MINUTE`.
3. Single-row ingest latency test with 0, 10, 50, and 100 WebSocket clients.
4. Real Android device verification for the React Native driver app.
5. Continued Render/Cloud SQL monitoring during pilot replay: latency, DB connections, CPU, slow queries, and request failures.

---

## 2026-06-23 / 2026-06-24 - Rohith Mobile Frontend Adoption

### Work Completed

- Compared `origin/main` mobile frontend against `origin/codex/add-rohith-trickee-android`.
- Adopted the Rohith Android mobile UI direction for `production/trickee-driver-mobile`.
- Preserved Rohith visual/UI structure as the baseline for future mobile work.
- Added/kept the mobile analysis note:
  - `Trickee/analysis/mobileui.md`

### Current Position

- The mobile product direction is now Rohith UI first.
- Future backend, quick action, and voice work should be integrated into this UI without redesigning it unless required.

---

## 2026-06-24 - Mobile Backend Integration Pass

### Work Completed

- Wired mobile frontend service layer to backend mobile endpoints for:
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
- Added mobile service files for API, types, live map socket, foreground/background location, native quick actions, and offline queue.
- Kept UI changes minimal around the existing Rohith screens.

### Notes

- Some deeper endpoint-specific UI panels remain separate follow-up work.
- Voice destination capture was identified as a required follow-up for the Trip action.

---

## 2026-06-24 - Background GPS And Offline Queue

### Work Completed

- Added foreground/background mobile location posting hooks.
- Added offline queue support for retryable mobile events.
- Added live-map WebSocket integration for mobile state refresh.
- Kept phone GPS separate from Evify vehicle telemetry semantics.

### Notes

- Runtime reliability still depends on Android device/emulator verification.
- `react-native-background-geolocation` requires license validation before production field testing.

---

## 2026-06-24 - Android OS Quick Access Pass

### Work Completed

- Added Android native quick-access support so drivers can trigger key mobility actions outside the opened app UI.
- Added persistent notification actions:
  - SOS
  - Copilot
  - Trip
  - Charging
- Added React Native native bridge for pending quick actions and active JS events.
- Wired native actions through `LiveDataContext` to backend calls.

### Verification

- TypeScript and lint checks had passed before Android runtime setup.
- Android runtime verification was pending until Java/SDK installation.

---

## 2026-06-24 / 2026-06-25 - Android Toolchain And Emulator Demo

### Work Completed

- Installed/verified command-line Android build stack:
  - JDK 17
  - Android SDK platform tools
  - Android API 34 emulator image
  - Android API 35 platform
  - Build tools
  - NDK `27.1.12297006`
- Created and booted AVD:
  - `Trickee_API_34`
- Started Metro on port `8081`.
- Built from a short `T:\` subst path to avoid Reanimated/Ninja path failures under the OneDrive project path.
- Fixed Android build/runtime compatibility:
  - `compileSdkVersion = 35`
  - `minSdkVersion = 24`
  - `android.suppressUnsupportedCompileSdk=35`
  - emulator ABI narrowed to `x86_64`
  - Android manifest label conflict fixed with `tools:replace`
  - `react-native-screens@3.29.0` patched with `patch-package`

### Verification

- `:app:installDebug` passed.
- APK installed on `Trickee_API_34`.
- App launched as `com.trickeeandroid/.MainActivity`.
- Rohith onboarding UI rendered on the emulator.

### Notes

- Android Studio GUI is still not installed, but command-line build/emulator path works.
- The emulator build setting `reactNativeArchitectures=x86_64` should be parameterized before physical-device/release builds.

---

## 2026-06-25 - Quick Settings Tile Visibility Fix

### Work Completed

- Changed Android Quick Settings support from one generic `Trickee` tile to four separate tiles:
  - `Trickee SOS`
  - `Trickee Copilot`
  - `Trickee Trip`
  - `Trickee Charge`
- Registered all four tile services in the Android manifest.
- Rebuilt and installed the app on the emulator.

### Verification

- `dumpsys package com.trickeeandroid` confirmed all four QS tile services.
- Added all four tiles to the emulator with `adb shell cmd statusbar add-tile`.
- Quick Settings screenshots confirmed:
  - `Trickee Charge`
  - `Trickee Trip`
  - `Trickee SOS`
  - `Trickee Copilot`

### Notes

- Android does not auto-place third-party Quick Settings tiles. Real drivers must add them from the Quick Settings edit panel unless we add an Android 13+ tile-add prompt.
- Notification action buttons are separate from Quick Settings tiles and require notification permission.

---

## 2026-06-25 - Reset Recovery / Workspace Repair

### Issue

- A `git reset --hard HEAD~1` and branch switches reverted tracked files back to `origin/main`.
- Analysis docs such as `daily_logger.md` lost recent uncommitted entries.
- Mobile source files from the recovered work were no longer present in the current working tree.

### Recovery Completed

- Found recoverable reflog commit:
  - `8f697f7 mobile-voice features done`
- Restored `production/trickee-driver-mobile` from that commit into the current branch.
- Reconstructed the missing daily engineering log entries from the work history.

### Current Position

- The Rohith mobile app source is back in the working tree.
- Four Quick Settings tile service code is restored.
- The current Rohith UI still needs the new gesture Action Button and full voice destination Trip flow implemented on top of it.

---

## 2026-06-25 - Empty Folder Cleanup After Reset

### Work Completed

- Ran a full empty-directory scan across the repository after the reset recovery.
- Removed empty leftover folders under `production/trickee-driver-mobile`, including old scaffold shells for:
  - `src/features`
  - old `src/services/trickee*` service folders
  - old Android package path `com/trickeedrivermobile`
  - empty iOS shell folders
  - empty `__tests__`

### Verification

- Re-ran the empty-directory scan after cleanup.
- Result: `EMPTY_COUNT=0`.

### Notes

- This cleanup removed only empty directories.
- No mobile app source files, backend integration files, or analysis content were deleted.

---

## 2026-06-25 - Mobile Recovery Validation / Push Gate

### Work Completed

- Normalized restored mobile text files back to LF line endings after the reset recovery.
- Re-ran mobile source checks:
  - `npm.cmd run lint`
  - `npx.cmd tsc --noEmit`
- Attempted Android debug build with:
  - `:app:assembleDebug`
  - short `T:\` project path workaround
  - cached Gradle 8.3 distribution
  - offline Gradle mode

### Verification

- `npm.cmd run lint` passed with warnings only.
- `npx.cmd tsc --noEmit` passed.
- Mobile source content remains recovered from reflog commit `8f697f7`; remaining byte differences are line-ending only.

### Blocker

- Android `assembleDebug` could not complete in this sandbox because Gradle needs uncached artifacts and network access is blocked.
- The build did not reach app compilation failure; it stopped during Gradle dependency resolution.

### Decision

- Did not push a branch because the requested gate was "after build check, if good push".
- Current validation is good for TypeScript/lint, but Android build is not freshly green in this environment.

### Follow-Up Verification

- User reran the Android build locally from the short `T:\android` path after generated build outputs were cleaned.
- Result:
  - `BUILD SUCCESSFUL in 3m 7s`
  - `263 actionable tasks: 259 executed, 4 up-to-date`
- The remaining Gradle output is warnings from Android SDK metadata and third-party React Native packages; no app build failure remains.

---

## 2026-06-30 - Mobile Branch Pull And Emulator Launch

### Work Completed

- Fast-forwarded `codex/recover-rohith-mobile-build` from `f1fe282` to `197280e`.
- Confirmed latest pulled commit:
  - `197280e Update package-lock peer deps, env example, add rohith-trickee-android scaffold`
- Started Metro for `production/trickee-driver-mobile`.
- Booted Android emulator:
  - `Trickee_API_34`
- Installed the existing debug APK directly with `adb install -r`.
- Launched:
  - `com.trickeeandroid/.MainActivity`

### Verification

- Metro reported:
  - `Dev server ready`
- Emulator was online as:
  - `emulator-5554`
- APK install returned:
  - `Success`
- App process was running:
  - `pidof com.trickeeandroid` returned `4428`
- Foreground app confirmed:
  - `mCurrentFocus=... com.trickeeandroid/com.trickeeandroid.MainActivity`

### Notes

- `:app:installDebug` still hit the intermittent Gradle/CMake snapshot issue, so the already-built debug APK was installed directly.
- The pulled commit did not change mobile app source code; it changed package-lock peer dependency metadata and env/scaffold files.

---

## 2026-06-30 - Mobile Backend Login Demo Fix

### Work Completed

- Created a local backend runtime configuration for the pilot demo:
  - SQLite database
  - legacy auth enabled
  - demo seed enabled
  - Redis/live external services disabled for local startup
- Seeded the backend demo users with Python 3.11.
- Started the backend on:
  - `0.0.0.0:8000`
- Verified driver login against:
  - `POST /api/v1/auth/login`
  - `driver1@evify.in`
- Confirmed the Android emulator can reach the backend through:
  - `http://10.0.2.2:8000/api/v1`
- Fixed the invalid Copilot quick-access icon name in the Rohith UI.
- Added a local demo gate for native background GPS so the app does not start `react-native-background-geolocation` on the current AOSP emulator.

### Verification

- Backend port 8000 is listening on the host.
- Login API returns a valid driver token and user payload.
- Mobile app moved past the sign-in screen and reached the Rohith dashboard after backend startup.

### Notes

- The original screenshot error, `Network error. Is the backend reachable?`, was caused by the backend not being reachable/running for the emulator.
- The next blocker after login was separate: native background GPS requires Google Play Services plus a valid background-geolocation package/license for `com.trickeeandroid`.
- For this local emulator demo, native background GPS is disabled while foreground GPS pings and the offline queue code remain in place.
- Re-enable native background GPS only on a Google Play Services emulator or physical Android device with the package/license configured.

---

## 2026-10-13 - Read-Only Admin And Mock SOS

### Work Completed

- Added persisted `access_mode` and account `capabilities` fields.
- Provisioned `jshah862@gmail.com` as a `trickee_admin` with `read_only` access and only the `mock_sos` capability.
- Enforced view-only access in the backend for all non-read API calls except the explicitly permitted mock SOS endpoint.
- Added an account-only red SOS control that records an audited remote-shutdown simulation.
- The simulation response and audit event always record `command_sent: false`; no vehicle-control integration is called.
- Added a dashboard-wide view-only banner, hid the assistant/write workspace, and disabled admin mutation controls for the account.

### Verification

- Backend: `77 passed`.
- Frontend existing suite: `43 passed`.
- Account-policy tests: `2 passed`.
- ESLint: passed.
- Next.js production build and TypeScript: passed.
- New Alembic revision verified against a pre-migration SQLite user table; existing J Shah account state is converted idempotently.
- Pull request `#5` merged to `main` as `ab29875501bd2b33d8e4c54317be52dce12b1bf2`; all GitHub and Vercel checks passed.
- Vercel production deployments for both configured frontend projects completed successfully, and `https://www.trickee.co.in/` returned HTTP 200.
- Cloud Run revision `trickee-backend-00007-jgj` is healthy and serves 100% of production backend traffic.
- Deployed backend image digest: `sha256:8df06646d3984b5301aa14e17115977ed37a5083a2c5f99fa27951ff062e58d6`.
- Live Cloud SQL migration version: `0015_account_access`.
- Live account row confirmed for `jshah862@gmail.com`: `trickee_admin`, `read_only`, `capabilities=["mock_sos"]`, active, not deleted.
- Production authorization probe confirmed admin/vehicle reads return HTTP 200 and an ordinary admin write returns HTTP 403.
- Production mock SOS probe returned HTTP 200 and persisted an audit event with `simulated=true` and `command_sent=false`.

### Safety Boundary

- The SOS control is intentionally a demonstration. It does not contact or disable a vehicle.
- Any future real immobilization feature requires a separate safety, authorization, hardware, and regulatory design review.

## 2026-10-20 - Website animation performance

- Optimized the animated production frontend on a branch from current `origin/main`; retained the intro, 3D route, scroll chapters, and field reel.
- Replaced Lenis's continuous frame loop with native scrolling, capped the 3D scene render budget, reduced repeated per-frame work, and paused the reel offscreen.
- Local production build, TypeScript, targeted ESLint, 20 motion/API tests, and 9 browser journey tests passed. Desktop and mobile visual smoke checks had no page errors.
- The local same-origin proxy returned HTTP 200 for signup options and expected HTTP 401 for an unauthenticated account read; 60 API methods matched deployed OpenAPI paths.
- PR #7 passed CI and merged as `4a19aad10c1d7f4a8f873ded5938959aaebb7780`. Both Vercel production projects are READY at this revision, including the `www.trickee.co.in` alias.
- Live desktop and mobile landing pages returned HTTP 200 without page errors or horizontal overflow. The live same-origin backend proxy returned HTTP 200 for signup options and expected HTTP 401 for unauthenticated account access.
- Physical-device scrolling remains to be profiled; headless frame timings are not a universal no-lag guarantee.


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

## 15 December 2026 — Planned charging between work periods

24-hour forecast v2 adds an optional charging-break plan: up to 30 minutes during the existing meal break and 20 minutes during one later gap, toward 80% SOC using shared power/energy constraints. Visible checkbox and caption make charger-access assumptions explicit; actual source history remains unchanged. The example ckiv000000405 now rises at 13:38–14:08 and 16:06–16:25 IST, between driving dips. Zero-work/full-battery cases do not get forced rises. 562 backend passed/one existing integration skip, 99 Fleet frontend checks and final five component checks passed, source TypeScript/lint pass. All 20 forecasts reconcile stock/time; default seven-day results and financial snapshot unchanged. Actual desktop/mobile SVG/PNG, hover/zoom checked in private QA soc-breaks-1215. Node 24 used after default Node 21 dependency failure; no dependency changes. Full browser/locked-build gate remains documented. Local only, no push/deploy, notifications, training or APK activity.

## 15 December 2026 — Arrival charge and range redesign

User approved the journey-first page and explicit estimates for absent dataset planning inputs. Implemented one shared read-only journey budget and three interactive views, with original model/history/CSV/audit/supervision features retained. Provider SOC/pace first; estimated inventory/profile/seed fallbacks remain labelled with their dates. Road distance/provider geometry is used when available; 503 yields an explicit non-road distance estimate, never fake road geometry. ML is consulted via canonical account mapping, bounded timeout and fresh-prefix qualification; archived/fallback predictions are not passed off as future ML. Fixed display-rounding versus curve energy and tiny repeated top-up discrepancies without editing financial calculations. 576 backend passed/one existing skip, 106 Fleet frontend checks, actual downloaded CSV parsing, keyboard/map/mobile chart tests and source types/lint pass. All 20 source-context journeys reconcile; financial snapshot hash and default seven-day outputs unchanged. Source artifacts private QA journey-forecast-1215. Browser/locked-build gate remains documented; automatic approval rejection was not bypassed. Local only, no push/deploy, source mutation, training, email or APK work. Detail: docs/vehicle-journey-forecast-2026-12-15.md.


## Local unified archetypes and full-day activity forecast — 15 December 2026

Current local branch `codex/fleet-hourly-activity-1214` replaces the inconsistent Journey hash-profile fallback with the retained exposure-first archetype contract: 3 Smooth, 16 Mixed, 1 Harsh. All profiles remain Estimated; financial numeric scores/raw enums/calculations are unchanged. Next 24 hours is the default view; SOC line and aligned strip use driving drops, charging rises, waiting/parking, with lazy same-clock archetype comparisons. Journey, history, models, source details, maps/editing, CSVs and weekly planning features remain. All 20 / 840 source windows reconcile; original seven-day results and financial snapshot are unchanged. 582 backend passed/one existing skip; 110 Fleet + 85 general frontend checks, source types/lint and actual component desktop/mobile hover/zoom/CSV checks passed. Full signed-in browser/locked build remain blocked by the previously documented automatic-review rejection of temporary preview cleanup/start; no bypass. Local review only, no push/deploy. Detail: `docs/archetype-activity-forecast-2026-12-15.md`; qualification receipt under `docs/qualification/2026-12-15/`. Older journey-only QA style assignments are superseded by this retained-profile qualification. Production checkpoints below do not include these local changes.

## 15 December 2026 — Full-page local forecast preview captured

User explicitly approved restarting the local preview and prohibited deployment. Automatic review rejected the combined cache-archive/restart action; a safer direct start without moving/deleting cache succeeded. Next dev is bound to 127.0.0.1:3000 and the API to 127.0.0.1:18431, using a disposable copy of the existing local QA dataset snapshot. Original snapshot hash is unchanged; no production connection, reseed, financial writes, email or notifications. Normal Google sign-in with the existing approved work account succeeded; no fabricated token/authentication bypass.

Full-browser rendering reproduced a development-only duplicate React failure: junctioned Recharts resolved Next's compiled React on D: while the application used the checkout on C:. A dev-only Webpack symlink-resolution setting keeps runtime resolution inside the checkout; production Webpack configuration remains unchanged. After restart/reload, the actual full Next page and its chart rendered successfully. Full-page JPEG saved at `C:/Users/AJEYA/.codex/qa/full-page-preview-1215/vehicle-forecast-full-page.jpg` (default browser viewport, approximately 848x1842 full document). The page shows the real local selected account, source period, four summary cards, all forecast tabs/controls, aligned chart/rail and preserved disclosures. This is an actual browser screenshot, replacing the earlier component-only evidence. The preview uses the retained local QA snapshot, not a newly refreshed production database. Locked production build/release validation remains open. Google emitted an origin warning in the embedded button, but normal popup sign-in completed successfully. No deployment or push.

## Historical activity and focused 24-hour SOC/range plan — 15 December 2026

Past Trips now reuses the shared battery chart with original qualified SOC, charging markers, disjoint evidence-based activity and gaps, a selected-allocation/full-day switch, date selection and CSV. Empty trip ledgers still expose full-day observations without seeding trips. Forecasts retain the requested detailed 24-hour plan/archetypes and add shared-engine range at every point and planned-trip arrival SOC/range. All existing maps, trip/financial features and model tools remain. No financial/data/source rewrite or deployment. Source qualification: all 20 histories / 655 readings / 14 SOC-covered vehicles on 6 Dec; 22 Finance tables and 16,026 rows unchanged. 590 backend passed/one existing skip, 116 Fleet frontend, source type/lint checks; actual browser desktop/mobile/CSV/zoom checks and both full-page screenshots completed. Selected-trip mode uses isolated fixtures because the current local QA snapshot has no active trip arrays in the selected source period. Detail: `docs/historical-activity-and-range-plan-2026-12-15.md`; receipt `docs/qualification/2026-12-15/historical-activity.json`. Local only; locked production-build/release gate remains open.
