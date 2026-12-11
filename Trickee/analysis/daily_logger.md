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

# Trickee Daily Logger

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

## 2026-07-01 - Selective Rohith UI Carry-Over

### Work Completed

- Compared the standalone `rohith-trickee-android` app with the canonical mobile app at:
  - `production/trickee-driver-mobile`
- Brought over only the safe reusable visual piece:
  - `src/components/BackgroundLogo.tsx`
- Wired the background logo into the Home dashboard behind existing content.
- Kept all current mobile integrations intact:
  - quick access buttons
  - native quick settings/action bridge
  - foreground GPS pings
  - background GPS service code
  - offline queue
  - live-map WebSocket support
  - backend login/demo stabilization

### Verification

- `npm.cmd run lint` passed with existing warnings only.
- `npx.cmd tsc --noEmit` passed.
- Local backend was running on port 8000.
- Metro was available on port 8081.
- Emulator `Trickee_API_34` launched the app successfully.
- Signed in with the seeded driver account and verified the Home dashboard renders with the watermark behind the glass cards.

### Notes

- Did not copy the standalone backend from `rohith-trickee-android`.
- Did not replace `production/trickee-driver-mobile`.
- Did not remove or weaken any of the mobile backend/native integration work already added.

---

## 2026-07-01 - Mobile Invalid Icon Warning Fix

### Work Completed

- Fixed the LogBox warning caused by unsupported MaterialCommunityIcons names.
- Replaced invalid `ev-station-off` usage with supported `power-plug-off` in:
  - `src/screens/home/LiveMapScreen.tsx`
  - `src/screens/detail/RouteIntelScreen.tsx`

### Verification

- Static icon validation passed for literal `Icon` and `EmptyState` icon names.
- `npm.cmd run lint -- --quiet` passed.
- `npx.cmd tsc --noEmit` passed.

### Notes

- The fix preserves the same "charger unavailable" UI meaning without relying on a glyph missing from the installed icon font.

---

## 2026-07-01 - Mobile Voice Trip Start and Copilot Layer

### Work Completed

- Added Android microphone permission for the driver mobile app.
- Added a reusable native voice capture service around `@react-native-voice/voice`.
- Wired the Copilot screen mic button to:
  - capture driver speech
  - send the transcript to `/api/v1/mobile/voice/copilot`
  - render the backend `voice_response` in the existing assistant chat UI
- Wired the Driver Actions sheet primary trip button to:
  - capture speech
  - resolve destination through `/api/v1/mobile/voice/resolve-destination`
  - start a trip with the resolved destination through the existing start-trip API
- Added typed mobile service support for voice destination resolution and voice Copilot replies.
- Added a `patch-package` patch for `@react-native-voice/voice` so React Native's `NativeEventEmitter` warning is removed by providing listener stubs.
- Fixed the Copilot mic runtime crash caused by a stale `err` reference after the catch parameter was renamed.
- Improved Driver Actions voice failure alerts so native speech-service errors are shown instead of a generic retry message.

### Verification

- Backend voice endpoints were tested with seeded driver auth:
  - `/api/v1/mobile/voice/resolve-destination`
  - `/api/v1/mobile/voice/copilot`
- `npx.cmd tsc --noEmit` passed.
- `npm.cmd run lint -- --quiet` passed.
- `cmd.exe /c "cd /d T:\android && gradlew.bat :app:assembleDebug --no-daemon"` passed.
- Reinstalled the debug APK on `emulator-5554`.
- Verified Copilot mic no longer shows a red render error.
- Verified Driver Actions shows `Start trip with voice`.
- Verified Driver Actions voice unavailable path now displays the real native reason: `Speech recognition is not available on this device.`

### Notes

- The current AOSP emulator does not provide Android speech recognition services, so real voice capture cannot complete there.
- Real speech transcription should be validated on a Google Play Services emulator or physical Android device.
- Backend voice integration is wired; production-quality regional language accuracy depends on the device speech recognizer or a future server-side ASR provider.

### 2026-12-08: Voice pilot integration milestone

- Merged finance and supervisor with preserved histories and forward-only migration head0020_supervisor_safety_hardening. Independent safety review/fixes in progress through c062bfb.
- Verified full pinned backend356tests on b4a6d24 and subsequent targeted suites160/126/75, plus isolated PostgreSQL upgrades/races and numeric V4.1 artifact compatibility. Counts overlap; final release verification remains pending.
- Audits found backend/web/mobile dependency vulnerabilities. Added pre-feature runtime hardening. Source inspection found exact-coordinate route-cache lifecycle gaps; added moving-route evidence preparation before UI/load qualification.
- Remaining voice features,100vehicle arrival-paced mixed load, independent whole-branch review, main push and cloud deployment remain active work. Public data is factual reference; premiums, telemetry and provider fulfilment remain explicitly demo/blocked as applicable.

### 2026-12-08: Accepted financial planning milestone

- Task2 independently approved througha1115a5 after two scopedfixrounds. ActualPG/nonowner signedHTTP/RLS/poolreset/races and SQLiteWAL covered. Fullpre-review424passes; finalfocused138passes(0fail/0skip),2872warnings,128.17s. Counts overlap; final integrated suite later.
- Task1supervisor and Task6runtime alreadyreviewclean; newplannerhead0021 is forward-only. NativeLinuxexperiment proved patchedsystemlibpq17.12/OpenSSL3.5.10/TLS againstisolateddemoDB; no customerrowsread/written. NativeHIGHscanfindings remain qualified/visible, finaladoption later. TemporaryQAjobsonlydeletedafterproof.
- Continuingprogrammebackend, movingroad lifecycle, completeUI/dependency/build/deviceflows,100vehicle/100WSload, finalreview and remote/cloudrelease. No serving/mainpush in this phase. ExpandedupfrontSLOs: decisions100msp90/200msp95,ingest200msp95,push1sp95 at5scadence; allfailure/coverage/freshnessdenominatorsrequired. Externalphysical/provideractivation gates unchanged.

### 2026-12-08: Release foundation and source-data preparation

- Verified actual production/stage migration heads, schema ownership, login capabilities and RLS catalogue using read-only metadata transactions; no customer rows queried or permissions changed. Cleaned up only the temporary inspection jobs after retaining allowlisted proofs.
- Added Task 8 for non-owner HTTP/WS/worker contexts, guarded managed-schema normalization and an old-schema two-region bridge. Canonical order: 1,6,2,3,8,7,4,5. Private-image and load gates remain.
- Verified selected production image application/model files against CBC60e8, handling OCI whiteouts and newline differences. This is source evidence, not dependency parity or complete image inventory.
- Bounded real OSM graph experiment succeeded; six solves are not performance or physical qualification. Task 7 will build the actual scoped moving-route lifecycle. No live traffic/closure claims.
- Programme first remediation: 467 passed, zero failures/skips, 8,119 warnings. All eleven original findings addressed; six new Important regressions remain in fix round 2. No release-readiness claim or main push.

### 2026-12-08 interval proof review and UI scheduling
Task3 R2: frozenfec473c 108 covering passes, 2260 warnings, 250.02s, zero failures/skips; overlapping priorfull467 belongs fad9fdb. Six findings accepted; new future-ended proof gap under R3. Added independentTask9 UI/dependency work in isolated checkout to shorten critical path; final road/device flows stayTask4. Singapore source/allowlistedIAM inspection read-only, proof savedD; no cloud mutation or deployment. Realtime100vehicle/100WS client-SLO qualification remains pendingTask5.

### 2026-12-08 Sol-high continuation and measured latency constraint
User switched all subagents to GPT-6.1 Sol high. Active Astra tasks stopped; replacements preserve uncommitted UI and frozen ca2d956 backend. Covering test restarted because interrupted log was empty and no process survived. Two read-only regional probes showed India full DB-cycle p95 243.56ms vs Singapore12.01ms; diagnostic only. Probe jobs deleted, proof JSON retained. Reviewed release procedure must co-locate realtime authority and preserve both URLs. Historical India/Gujarat geometry retained (2.998MB) with source/ODbL/offline checks; no native build qualification yet. Cloud serving/main push still pending.

### 2026-12-08 Task3 review clean
Fresh GPT6.1 Sol-high review accepted R3-1 at ca2d956, no Critical/Important new findings. Final39 tests passed, no fail/skip,472warnings184.60s. Task3 complete locally; hosted identity/image/load gates remain. Task8 now eligible for implementation; separate Task9 UI work continues. All future subagents remain Sol6.1 high per user.

### 2026-12-08 Task10 parallel preparation
Task10 isolates public-data/native-engine/index/matcher primitives from Task7 integration to shorten critical path without shared edits. All subagentsSol6.1 high. Successful unqualified native-context-v2 evidence retained; Task7 still needs all authority/queue/GPS/expiry/fault integration and tests. Task8 and Task9 continue. Nonsecret platform-log probe proved query retention; Task8 transport/logging mitigation and Task5 scoped config verification added. No customer logs/tickets read; no infrastructure policy changed.

### 2026-12-08 road engine accepted, UI independent review
Accepted Task10 fresh Sol-high review and docs closure; integrated only reviewedengine commits be93473/d9e03f8 after coordinating Task8 Git pause. Current authority remainsTask7; engineering positives cannot authorize driving. FrozenUIc775316 goes to independentSol-high review after web70/mobile75/browser3 and productionweb/internalarm64 Androidbuild/lint qualification. Task8 firstfull520pass/1callbackmockfailure retained; CORS/ambiguouscredentials/bridgekeylifecycle regressions precede newfreeze. All Astra workers stopped, futureagentsSol6.1high. No serving migration/cloudpromotion/mainpush; actual100vehicle/100WS client-SLO and installed/publicsigning gates remain.

### 2026-12-08 UI reset review and native component qualification
Task9I1 sequential-service reset acceptedc279f78 afterred/7focusedgreen/freshSolreview; productionbrowsernewcase+latestAPK rebuild stillTask4. Task11source7eababd reviewclean andcomponentbuild747f44e1passed; nonroot/systemTLS/driver/pip/model/6tests verified, imageb3cd8ce3. Rootrehashed12objects/archive andlivebuildmetadata. FirstAPTcompanionconflict retained, singlematchingbuilderpin retrypassed. Glibcu5newermetadata/libacl/finalPG/security/SLO gates open. No centralHEAD/venvchange whileTask8finishespool1transaction-safetyboundary; no serving/cloudpolicy/mainpush. Actualrecentbackupcompletion/sharedSA/maintrigger metadata retained forTask5, no unrelatedworkloadchanges.

### 2026-12-09 frozen backend review and live-client test preparation
Task8frozen1246819 fullcanonicalbackend-cwd running; initialwrong-cwd3collectionerrors/0producttests retained. FreshSolreviewneeds3Importantfixes: column/routineWGOdrift, concurrentfaultactor/vehicleauthorization, workerDBplan/apply/headbounds. OriginalSolfixround1queuedafterfullrun, no sourcechangeunderrun. RootverifiedcleanCBCexportmanifest/all180hashes. Task12isolatedliveUIc279base auditsnowpreparestestsourcesonly; CPUexecution/productworkpauseduntilbackendquietrelease. FutureTask5mustinclude~20statusreads/s for100drivers plusTask7faultinvalidationdelivery andfinalCBCnativehelperoverlaybuild. No mainpush/servingmigration/promotion.

### 2026-12-09 Task8 final593 acceptance and local source integration
Final017e5a9 canonical593passed/0fail/error/skip/8367warnings1001.58s exit0; rootvalidatedloghash468f5f81...a766a9c, before/aftercleanproduct/index/rootdocpreservation andall180CBCexporthashes. I1/I2/I3/N1 closedindependentSolreviews after2rounds; lifecycleminorremainsfinaltriage. AcceptedUIc775/c279cherrypicked0ac9355/5c96246; nativea2cc/7eabcherrypicked3a67e09/2b80439, no conflicts. No mainpush/servingmutation. Task12CPUreleasedserialweb/nativeTDD, no production/devicebuild. PrimaryPILOT_CONTEXT rewrittenascurrentstate/handoff; sourceTask7mustextendclosedhead/relaymatrices andpublishdurablefaultinvalidation, notguessunsupportedAPIs. Finalclient100vehicle/100WS+status20rps mixedload andexternalactivation gates remain.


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

Final browser observation: portfolio forecast link opened the existing Accounts route;15gap records and4evidence-needed records filtered correctly. Work & range and Finance showed the same outlook. Downloaded EMI94rows/insurance21rows and parsed both CSVs. Final TypeScript/ESLint/Python syntax and diff-whitespace checks passed; automated tests remain unrun. Local API healthy after guarded restart; local signed-in Finance account left open.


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
