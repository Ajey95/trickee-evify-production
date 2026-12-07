# Charging release review evidence

Final source a3f285e approved; no open Critical/Important findings. All findings and decisions are retained in the companion review ledger.

# Whole branch review at e20c3d9

Approval withheld. One Critical and five Important findings; focused disposable in-memory checks confirmed original-amount and historical-void defects. No live writes.

1. Critical account isolation: replacement login mapped to same driver sees previous account's linked charging payment through owner_key-only expense filter; /mobile/me active charge selected by driver only leaks station/coordinates. Admin mapping supports replacement accounts. Scope linked expenses via original charging session user (including admin-created payments); scope active charges and related trips to user. Preserve original-owner access. charging_projection.py:38, finance_daily.py:115,269, routers/mobile.py:212, admin.py:258.
2. Important original amount: direct estimate correction changes original24 to34, clear-location erases original entirely. Carry first automatic amount AND currency through all revisions (refresh/correction/exclude/payment/void), preserve explanation on no-change refresh. Mobile must display comparison for corrected estimated/unavailable states, website original currency accurate. finance_charging.py:247,657, mobile ChargingReceipt.tsx:240, web ChargingReceiptList.tsx:32.
3. Important historical manual/void: unavailable receipt, enrollment disabled, permitted manual corrected coords then void creates fresh automatic24 while can_estimate=false. Keep historical manual/exclude permission; only applicable frozen evidence may restore, no new tariff/current calibration when no enrollment. finance_charging.py:202,375,623.
4. Important repeated starts: sheet/native quick action generate new keys per retry; backend lacks serialization/open-session guard; lost start response or simultaneous entry points creates duplicate sessions/receipts/purchases. Stable start action through transport retry + enforce one active charge for applicable driver/vehicle concurrently. DriverActionSheet.tsx:110, LiveDataContext.tsx:556, routers/mobile.py:425,439.
5. Important stale trip: start accepts completed trip; projection prioritizes link without time validation, today's charge can recost yesterday's trip. Validate recording and old-row projection; a charge starting after trip completion cannot be linked. Keep seven-day prior-charge rule separately. services/mobile.py:81, routers/mobile.py:430, charging_projection.py:100.
6. Important access downgrade during I/O: initial read_only guard enforced, after external I/O actor refreshed checks role/active/deleted but not effective write access. Same admin role downgraded read_only can commit. Recheck effective permission after locking, test race. services/auth.py:357, finance_charging.py:567.

Minor/deferred: bound charge history report query and per-trip scanning before higher volume; provider quota reason/operation timeout precision nonblocking (always unavailable); styles nonblocking; full historical-source UI deferred after original amount fix. Prior enum/coordinate keyboard/Maps link/GPS/tripqueue findings closed.

Declined to judge: final native/device/public release; CloudSQL actual migration/PG locks/RLS-role/staged promotion; live Google tariffs/provider bills; explicit standalone old backfill/full history UI deferral. Cutover old bridge cannot enqueue standalone new receipts; account for in release. Plan checklist/handoff must reflect actual gates.


---

# Consolidated charging review fixes

Worktree `finance-partner`, base `e20c3d9`. This wave addresses the six findings in `final-review.md`.

## Changes and scoped checks

1. Driver reports filter linked expenses by the original operational charging session's user and driver, after selecting the latest expense revision. This includes administrator-created payments and entries that have been voided and relinked. Daily finance trips and active mobile trip, wait and charge lookups use account ownership. A remapped login cannot see the original receipt, linked expense, trip or active charge. The original login still sees its own trip, active station and admin-recorded 37 payment. Existing unlinked expense and day-coverage ownership conventions continue to apply.
2. Every newly appended charging revision carries the first automatic amount and currency. Older JSON snapshots missing the currency marker recover the first estimated revision at or before the revision being viewed. Reads and first writes after upgrade use this immutable history. The public additive field is `estimated_currency`. The two clients display the original amount in its own currency alongside current estimated, unavailable, manual or excluded decisions. A pure refresh keeps the last human explanation. Regressions cover 24 INR, a corrected 7 USD estimate, refresh, location removal, exclusion, 9 USD payment and void. A separate fixture strips lineage metadata to reproduce legacy JSON and verifies read and first-write recovery without rewriting history.
3. Historical admin manual edits can keep an applicable frozen tariff and correct its meter quantity. Changing pricing inputs outside enrollment cannot select a fresh tariff. Clearing a meter cannot consult today's vehicle capacity or telemetry polarity. Voiding uses the retained evidence, including after tariff retirement, and an ineligible historical pending basis becomes unavailable. Regression cases exercise both unavailable sources and recovery of a 34 INR estimate from a retired frozen rate and a corrected 3 kWh meter. Historical admin `can_estimate` stays false.
4. Both start buttons use the same account, driver and vehicle scoped start submission. It persists the timestamp, ID, trip, vehicle, GPS and SOC actually captured before sending. Concurrent calls share the outstanding promise. Transport errors preserve the command for retry, including across a process restart. A recovered completed session is returned to the caller and the driver sees an explanation. On the server the initial start locks the driver and, when identified, the vehicle, and rejects a distinct action if either is already charging. SQLite takes a writer lock because it ignores row-level FOR UPDATE. An accepted ID always replays its original session before open-session and trip checks. A different action gets a generic 409 without another account's session details. The client refreshes on a conflict. Tests use two simultaneous independent SQLite connections and a separate remapped-vehicle case. The mobile test drives the native subscription, loses its first response, changes trip and GPS during a poll, and retries from the shared sheet entry point. The retry sends the identical command and receives the already-ended session.
5. An explicitly selected trip must be active for this user and vehicle and have started by the charge timestamp. Projection of existing linked records checks the charge start against the trip interval. The independent seven-day prior-completed-charge rule still applies. The daily stop count also validates trip, vehicle and interval for old active records. A charge starting the following day cannot price yesterday's trip. An in-trip charge can, even when charging ends after the trip.
6. The receipt writer reloads and locks the actor after external lookup and financial lock acquisition, then rechecks role, deletion, active status and read-only access. The race regression keeps the administrator role, downgrades write access from a second session inside the lookup and verifies 403 with the receipt revision unchanged.

## Files

Paths are relative to the worktree.

- Backend API and services: `production/backend/app/routers/mobile.py`, `production/backend/app/schemas/finance_charging.py`, `production/backend/app/services/charging_projection.py`, `production/backend/app/services/finance_charging.py`, `production/backend/app/services/finance_daily.py`, `production/backend/app/services/mobile.py`.
- Backend tests: `production/backend/tests/test_finance_charging.py`, `production/backend/tests/test_mobile_action_button.py`.
- Mobile: `production/trickee-driver-mobile/src/services/chargingStart.ts` (new file, include in commit), `production/trickee-driver-mobile/src/components/ChargingReceipt.tsx`, `production/trickee-driver-mobile/src/components/DriverActionSheet.tsx`, `production/trickee-driver-mobile/src/context/LiveDataContext.tsx`, `production/trickee-driver-mobile/src/services/api.ts`, `production/trickee-driver-mobile/src/services/economicsTypes.ts`.
- Mobile tests: `production/trickee-driver-mobile/__tests__/chargingEarningsScreen.test.js`, `production/trickee-driver-mobile/__tests__/liveDataAccount.test.js`.
- Website: `production/trickee-frontend/components/finance/ChargingReceiptList.tsx`, `production/trickee-frontend/types/finance-charging.ts`, `production/trickee-frontend/tests/finance-charging.test.mjs`.

## Verification

Commands ran in their respective production app directories. Python was `D:/projects/trickee-evify-production/production/backend/.venv/Scripts/python.exe`. Node 24.22.3 came from the coordinator's node-path.txt, with `NODE_OPTIONS=--max-old-space-size=2048`.

| Check | Command | Result |
| --- | --- | --- |
| Backend RED | `python -m pytest tests/test_finance_charging.py tests/test_mobile_action_button.py -q -k test_final_ --tb=line --disable-warnings` against an isolated git archive of e20c3d9 with the initial seven regression cases | 7 failed, 50 deselected, 20.30s. Baseline created two open rows, exposed the earlier trip, accepted the stale trip and a downgraded write, lost the human note and recalibrated historical amounts to 129 and 24. |
| Backend focused GREEN | Same command against the fixed worktree | Initial seven passed, 50 deselected, 17.58s. Subsequent full suite includes legacy recovery, frozen retirement and driver reassignment. |
| Backend full | `python -m pytest -q --tb=line --disable-warnings` | 219 passed, 4,383 warnings, 59.94s. Includes migration checks. |
| Mobile RED | `node node_modules/jest/bin/jest.js --runInBand __tests__/liveDataAccount.test.js __tests__/chargingEarningsScreen.test.js -t 'lost charging start\|original currency'` | Three failures. The shared retry did not exist, the corrected estimate hid the original and the unavailable receipt displayed the effective currency. |
| Mobile full | `node node_modules/jest/bin/jest.js --runInBand` | 63 passed in 8 suites, 7.77s. |
| Website RED | `node --test --test-name-pattern='finance rendering' tests/finance-charging.test.mjs` | Failed because the original 44 was displayed as INR instead of USD. |
| Website full | `node --test --test-concurrency=1 'tests/*.test.mjs'` | 72 passed, zero failures or skips, 23.85s. Includes three rendered public route checks. |
| Mobile and web types | `node node_modules/typescript/bin/tsc --noEmit --incremental false` separately in both apps | Both exited 0. |
| Web affected lint | `node node_modules/eslint/bin/eslint.js components/finance/ChargingReceiptList.tsx types/finance-charging.ts tests/finance-charging.test.mjs` | Exit 0. |
| Mobile affected lint | `node node_modules/eslint/bin/eslint.js src/context/LiveDataContext.tsx src/components/ChargingReceipt.tsx src/services/chargingStart.ts src/services/economicsTypes.ts __tests__/liveDataAccount.test.js __tests__/chargingEarningsScreen.test.js --quiet`, then `node node_modules/eslint/bin/eslint.js src/services/api.ts src/components/DriverActionSheet.tsx --rule 'prettier/prettier:off' --quiet` | Both exited 0. Full-rule checks of the two legacy files using ESLint stdin against e20c3d9 and the final source found identical formatting error counts: api.ts 17 and DriverActionSheet.tsx 144 on both. |
| Backend static check | `ruff check --stdin-filename <path> --output-format=json -` for each of the eight changed Python files from e20c3d9 and final source | Both have 103 findings with identical per-rule counts. The existing codebase is not Ruff-clean. |
| Whitespace | `git diff --check -- production` | Exit 0. Git printed Windows LF conversion notices. |
| Webpack production build | Coordinator-owned final web build | Coordinator reports 35 static pages and success. Log at `D:/codex-build/charging-cost-qa-20261207/web-reviewed-build.log`. |

The disposable SQLite test verifies concurrent empty-to-open charging starts. PostgreSQL lock behavior still needs a runtime database check. The Google connector and pricing policy, schema and operational demo databases received no changes in this wave. Local tests did not exercise real payments, native installation or a hosted release. The coordinator owns those release gates and the independent scoped re-review.


---

# Charging recovery qualification

Base `6dd3dff`, worktree `finance-partner`. All three residual findings were addressed within the recovery wave. No migration or provider changes.

## Historical tariff and energy evidence

A historical manual correction searches that session's immutable revisions for the reviewed tariff attached to matching final inputs, including currency, station, coordinates and explicit tariff selection. A manually supplied meter quantity can use that frozen tariff. Battery/SOC or telemetry quantities must already be frozen under the same tariff. A missing quantity stays unavailable. Moving away from the original station, moving back, then voiding the payment restores the original 24 INR in the regression fixture. The test fails immediately if a current tariff lookup or vehicle calibration is attempted. The most recent applicable frozen review wins if the session contains multiple reviews.

## Driver recovery and API

Both the driver sheet and native charging shortcut call the same durable submission path. A persisted attempt triggers `GET /api/v1/mobile/charging/submission?action_id=<id>&vehicle_id=<id>` with the driver's bearer token. The optional vehicle query field is omitted for a no-vehicle capture. The server scopes the lookup to the mapped driver, original user and vehicle. It returns HTTP 200 with the usual success envelope and either `data: null` or the matching operational session. The response uses `Cache-Control: private, no-store`. An active, completed or cancelled match consumes the persisted attempt and returns the original row without a second POST. Session responses additionally expose `status: active|completed|cancelled` and nullable `cancelled_at`.

If lookup succeeds but finds no matching submission, the driver sees **Earlier charging start**, with the captured local date/time and coordinates or “location unavailable”. The three buttons are **Retry earlier stop**, **Start new here**, and **Cancel**. Retry sends exactly the stored time, key, scope, GPS and SOC. New captures a new action, timestamp and currently available trip/GPS/SOC only after the choice. Cancel retains the previous attempt. Network failures during either write or read retain it. An intervening account or vehicle switch invalidates the choice before a write. Drivers recovering an already completed stop see **Earlier charge recovered**. Drivers recovering a cancelled start see **Earlier start cancelled**. The backend prevents an open charge from overlapping an active or later completed physical charge, including a delayed previously unaccepted start arriving after its replacement ended.

## Administration and browser QA

Open **Admin Console → Open charging starts → Refresh open starts**. Expand the row identified by vehicle, driver and start time. The details identify **Original account** and **Station**. A write-enabled administrator enters **Reason for cancellation** and presses **Cancel abandoned start**. The form labels the consequence: “Cancellation records your reason and creates no purchase.” The reason is required, the button disables while posting, and transport retries reuse the action ID. Read-only administrators see the original stop details without the form. Finance partners and drivers cannot use the admin routes.

- `GET /api/v1/admin/charging/open` returns the open sessions in start-time order.
- `POST /api/v1/admin/charging/{session_id}/cancel` accepts `{"action_id":"...","reason":"..."}`. Success returns the terminal operational session. Exact actor/action/reason replay is idempotent. An already-ended start, another decision, or a changed reason conflicts. The final locked actor must still have full administrator access.
- The cancellation transaction records actor, reason, action ID, original owner, driver, vehicle and time in `security_events`, and marks the original operational record terminal. Original station, coordinates, ownership and physical observations are preserved. There is no measured physical end, so `ended_at` remains null. The operational state is `cancelled` with its independent cancellation timestamp. Administrative note and actor metadata are omitted from the driver serializer.
- Cancellation, driver end and start contend on the existing driver row. Tests force both terminal transitions to win in separate runs on real concurrent SQLite connections. Cancellation first produces exactly one audit event and zero pending receipts. Driver end first produces exactly one pending receipt and zero cancellation audits. The losing operation gets 409. A newly authorized driver can start after cancellation.
- Cancelled rows are absent from mobile active state, virtual historical receipts, cost projections, worker selection, and daily charging stop counts. Tests also cover a hypothetical previously timestamped cancelled row and a stray legacy pending row.

## Verification

The Python entry point was `D:/projects/trickee-evify-production/production/backend/.venv/Scripts/python.exe`, run in `production/backend`. The JavaScript commands ran in the relevant client with Node 24.22.3 from the coordinator's node-path file, `NODE_OPTIONS=--max-old-space-size=2048`.

| Check | Command | Result |
| --- | --- | --- |
| Initial backend RED | `python -m pytest tests/test_finance_charging.py -k test_recovery -q --tb=line --disable-warnings` | Three failures on the base implementation. Returning to original coordinates lost the tariff, and lookup/cancellation routes were absent. |
| Initial mobile RED | `node node_modules/jest/bin/jest.js --runInBand __tests__/chargingStartRecovery.test.js __tests__/liveDataAccount.test.js -t 'missing prior\|lookup transport\|lost charging start'` | Five failures, 12 deselected. All three choices were bypassed, read failure did not preserve the earlier pending decision, accepted recovery sent a second POST. |
| Initial focused backend GREEN | `python -m pytest tests/test_finance_charging.py -k 'recovery or historical or final_' -q --tb=line --disable-warnings` | 13 passed, 41 deselected. |
| Delayed-start RED and race checks | `python -m pytest tests/test_finance_charging.py tests/test_mobile_action_button.py -k 'delayed_old_start or have_one_terminal or cancelled_legacy' -q --tb=line --disable-warnings` | Both lock orders and virtual-history exclusion passed. One RED case demonstrated the delayed start reopened after its replacement finished. The timestamp overlap guard was then added. |
| Backend full | `python -m pytest -q --tb=line --disable-warnings` | 226 passed, 4,571 warnings, 68.52s. Includes all seven additional recovery cases. |
| Mobile full | `node node_modules/jest/bin/jest.js --runInBand` | 68 passed in nine suites, 6.75s, including loss from a native quick action recovered using the shared sheet entry point. |
| Mobile types | `node node_modules/typescript/bin/tsc --noEmit --incremental false` | Exit 0. |
| Mobile affected lint | `node node_modules/eslint/bin/eslint.js __tests__/liveDataAccount.test.js __tests__/chargingStartRecovery.test.js src/services/chargingStart.ts src/context/LiveDataContext.tsx --quiet`, then `node node_modules/eslint/bin/eslint.js src/services/types.ts src/services/api.ts --rule 'prettier/prettier:off' --quiet` | Both exited 0. The two existing legacy files were checked for semantic lint rules. |
| Website full | `node --test --test-concurrency=1 'tests/*.test.mjs'` | 73 passed in 20.93s on the final run, including the actual recovery form rendering with full and read-only admin access. |
| Web types and affected lint | `node node_modules/typescript/bin/tsc --noEmit --incremental false` and `node node_modules/eslint/bin/eslint.js 'app/(dashboard)/admin/page.tsx' components/admin/OpenChargingRecovery.tsx tests/finance-charging.test.mjs` | Initial lint caught a test-only local variable named module. It was renamed to recovery. Final affected lint and types both exited 0. |
| Static backend and diff | `python -m compileall -q app alembic`; SQLAlchemy PostgreSQL compilation of `select(Charge.id).where(open_charging()).with_for_update()`; `git diff --check -- production` | Passed. Compiled SQL selects null physical end and absent JSON cancellation marker under FOR UPDATE. PostgreSQL runtime concurrency remains a release gate. |

## Files

- `production/backend/app/routers/admin.py`
- `production/backend/app/routers/mobile.py`
- `production/backend/app/services/charging_projection.py`
- `production/backend/app/services/charging_sessions.py` (new)
- `production/backend/app/services/finance_charging.py`
- `production/backend/app/services/finance_daily.py`
- `production/backend/app/services/mobile.py`
- `production/backend/app/services/serializers.py`
- `production/backend/app/workers/charging_costs.py`
- `production/backend/tests/test_finance_charging.py`
- `production/backend/tests/test_mobile_action_button.py`
- `production/trickee-driver-mobile/__tests__/chargingStartRecovery.test.js` (new)
- `production/trickee-driver-mobile/__tests__/liveDataAccount.test.js`
- `production/trickee-driver-mobile/src/context/LiveDataContext.tsx`
- `production/trickee-driver-mobile/src/services/api.ts`
- `production/trickee-driver-mobile/src/services/chargingStart.ts`
- `production/trickee-driver-mobile/src/services/types.ts`
- `production/trickee-frontend/app/(dashboard)/admin/page.tsx`
- `production/trickee-frontend/components/admin/OpenChargingRecovery.tsx` (new)
- `production/trickee-frontend/tests/finance-charging.test.mjs`

## Release boundary

The prior backend sees a null physical end as open. After the first cancellation or linked financial writes, rollback must keep a cancellation/charging-ledger-aware backend or fix forward. The legacy startup bridge is pre-cutover only. Firmware, deployment, live provider/network billing, and copied QA databases were untouched in this task. The coordinator owns final webpack, Android packaging, role/browser QA, focused re-review and rollout.


---

# CI charger-cache regression

The coordinator reported that GitHub Actions run 47903476619 failed two ordinary charger-map lookups at commit `296b9ab015d6fbf3d352934ef392b4a4e3ac0b62`. On a newly started host, the missing-key default `(0.0, [])` passed the 1,200-second freshness check and returned an empty list before the provider lookup ran.

## Change

- `production/backend/app/services/external_context.py` checks that the requested in-memory map cache entry exists before checking its age. A stored tuple still counts as present when its result list is empty. The existing freshness cutoff, persistent-cache handling, map fallback, quotas, and separate fresh station-investigation branch are preserved.
- `production/backend/tests/test_charging_price_lookup.py` contains two regressions. At a simulated monotonic time of 10 seconds a missing entry fetches the expected fixture station. A second test fetches an empty result at 10 seconds and reads again at 20 seconds. Its fetch function must have been called exactly once.

## Local CI-equivalent verification

Run directories were `production/backend` and the repository worktree. Each test process used `ENVIRONMENT=test`, its own temporary SQLite database URL, a disposable test signing value, and false values for `LEGACY_AUTH_ENABLED`, `LIVE_STATE_REDIS_ENABLED` and `EXTERNAL_CONTEXT_REDIS_CACHE_ENABLED`. Google HTTP calls in these cases used the test fixture's mock transport. Local Python is 3.12 on Windows; the GitHub workflow runs 3.11 on Ubuntu.

| Check | Command | Result |
| --- | --- | --- |
| Base RED | `python -m pytest tests/test_charging_price_lookup.py -k 'early_in_host_uptime or cached_empty_result' -q --tb=short --disable-warnings` | 2 failed, 17 deselected in 3.58s. One test got an empty station list. The other expected one fetch and observed zero. |
| Fixed provider/map suite | `python -m pytest tests/test_charging_price_lookup.py -q --tb=short --disable-warnings` | 19 passed in 2.85s, including the two originally failing CI cases. |
| Full backend suite | `python -m pytest tests -q --tb=short --disable-warnings` | 228 passed, 4,571 warnings in 72.60s. |
| Scope and whitespace | `git diff --name-status 296b9ab -- production` and `git diff --check -- production` | Only the two files above changed, whitespace check passed. |

The release coordinator owns the GitHub rerun and backend image qualification. No cloud commands or Git mutations were performed in this task.
