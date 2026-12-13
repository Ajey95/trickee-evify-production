# Seven-day activity profiles — 13 December 2026

Local review on `codex/week-realistic-activity-1213`, extending Route Intel commit `4ce9ef0`. No push/deployment, financial edits, raw telemetry changes, seeding, training, notifications or APK release. Original dirty checkout and stored history remain untouched.

## Change

The previous weekly plan used uniform work-leg distances, seven-minute turnarounds, constant auxiliary behavior and large morning charging blocks. The hourly-only chart could miss short top-ups and their peaks. Most accounts in the current snapshot also failed to build because the context reader discarded every incomplete provider day, including its dated estimated inventory.

`fleet-week-plan-v2` creates deterministic, vehicle/day-specific 24-hour engineering schedules. It reuses the existing own-history work budget and shared energy calculation; it does not create recorded trips or charging sessions. Previous saved versions remain immutable and readable.

- Spread departures across the shift; vary own-history work legs and estimated travel pace. Explicit user-entered leg distances and coordinate-distance assumptions retain their existing precedence. Distance allocation still reconciles with daily work; unserved work stays visible when time or energy runs out.
- Separate driving, powered-on waiting, estimated turnaround, parked time, rest and checks. Turnarounds vary 4–16 minutes, waiting allowances 8–26 minutes, checks 12–18 minutes and meal/rest allowances 35–55 minutes, using stable hashes of vehicle/date/activity. These are declared assumptions, not inferred customer orders or verified waiting reasons.
- Idle/check/turnaround auxiliary load is assumed 60 W; parked/rest standby is assumed 3 W. Driving retains the existing net-consumption rate and one 15% planning energy margin; regen is not deducted again. Empty batteries cannot supply negative inventory, and reserve-margin exhaustion is flagged for review.
- Plan need-based pre-shift, mid-shift/rest-opportunity and next-workday evening top-ups. Reuse the same next-day weekday demand when planning ahead. Skip tiny top-ups below the greater of 0.15 kWh or 5% of capacity. No charge is inserted just to add a graph fluctuation.
- Charging assumes wall power at most the selected power or 0.5 times capacity kW, whichever is lower, with half power above 80% SOC. Charge ceiling remains 95%; routine demand targets are at most 85%. This is an explicit engineering curve, not an OEM rating. Battery gain equals wall input × 90% once; quantities and charging budget reconcile. Unsupported charger availability, physical sessions and tariff eligibility remain unverified. A charge target that cannot fit the time window remains a review condition, not an invented completed session.
- Rest may coincide with charging. Its overlap is reported separately and visibly labelled as already included in charging time; the activity partition always sums to exactly 1,440 minutes/day.
- Closing energy carries exactly into the following day's opening; no arbitrary reset or independent daily SOC seed. Zero-work/rest days retain zero driving. They may have standby use or a declared top-up for the next workday.

## Source handling

The context reader now retains the original dated estimated battery inventory from incomplete days. Positive qualified covered distance can support a clearly labelled future partial-coverage estimate, without pretending that it establishes a complete historical workday. Incomplete zero-distance days are excluded because missing coverage does not prove zero work. Complete zero days remain included. Source coverage and original evidence/inventory dates remain visible; processing time is not a fresh vehicle observation. No peer history, payment rows or generic legacy work records are silently substituted.

This resolved the initial local result of only one usable plan: all 20 dataset-linked accounts now build with their own retained source context, including GPS-missing Mahindra 1691. Source bank quantities and financial transactions are not changed.

## UI and exports

The graph uses every activity boundary plus the original hourly values. Short top-ups, their peaks and slower high-SOC charging are therefore visible between hourly ticks. Charging bands, a 24-hour activity strip, a text legend and duration cards explain the curve. Hour-axis ticks stay readable; brush zoom/reset, one vehicle selector and independent day selection remain. Hourly values and the sticky, keyboard-scrollable activity table remain available without hover. Old saved snapshots can use their original hourly curve and show unknown new fields honestly.

CSV keeps existing daily/hour/activity columns and appends activity durations, planned top-up counts, included rest overlap, wall energy and average wall power. Additional SOC-point rows contain the same detailed curve as the chart. Future activity stays Estimated; no recorded movement/order/session claims are added.

## Verification

- Baseline weekly checks: 9 passed. Full backend after the main integration: 476 passed / one existing disposable PostgreSQL integration skipped. Final focused weekly checks: 14 passed, including previous-snapshot preservation and the last reserve guard. Conservation, carry, exact 24-hour coverage, distance allocation, bounds, taper/cap/losses, overlap, disabled charging, zero/unknown inputs, partial observations, source isolation and deterministic/idempotent saves are checked.
- Frontend Fleet checks: 70 passed. New regression verifies server activity durations, between-hour SOC points and CSV values; existing legacy-snapshot, selected-day, zoom and scope checks remain. TypeScript, targeted lint and locked Next 16.3.3 production build passed.
- Actual read-only API: all 20 vehicles / 140 future days for 13–19 December reconcile across events, daily/weekly distance, battery used/added, wall energy, hourly/curve endpoints and midnight carry. Repeated requests yield equal plan IDs and activity rows; foreign vehicle selection is rejected. SHA-256 of the original local QA database was unchanged before/after the checks. No saved-plan or operational writes were sent.
- Actual development-server rendering with FastAPI and the unchanged snapshot, no response mocks: Montra 1493, Mahindra 1691 and Piaggio 518; one active day at a time, detailed curves, activity durations, real chart-brush zoom/reset, 390px layout and keyboard table scrolling. Three actual CSV files were downloaded and parsed against API dates, scope, distances, energy, activity minutes and curve rows. Eight walkthrough checks passed; no page errors or unrelated writes. The final run included the reserve warning and readable hour ticks. Screenshots were visually inspected and retained privately outside Git.

Core files: `fleet_week_plan.py`, `fleet_week_data.py`, weekly tests; Schedule page, `week-plan.ts`, `week-plan-csv.ts` and Fleet UI tests. Commands: backend `python -m pytest tests -q` / `python -m pytest tests/test_fleet_week_plan.py -q`; frontend `npm run test:fleet`, TypeScript, targeted ESLint and `node node_modules/next/dist/bin/next build --webpack`. Existing linked test dependencies need the per-command settings documented in the earlier activity-evidence note; no dependency/lockfile update.

## Limits

These are estimated future activity plans, not observed schedules or a seven-day ML accuracy claim. Partial recorded distance does not establish full-day demand; charger access/power, standby load, waiting/turnaround and break behavior remain assumptions. Source geographies/tariff eligibility and current physical battery condition still need verification. The planner is bounded and conservative rather than an optimal dispatcher; time/energy shortfalls are shown for review. Financial records, source timestamps, previous activity revisions and old planning snapshots remain intact. Not deployed or pushed; hosted-load testing and email remain paused.
