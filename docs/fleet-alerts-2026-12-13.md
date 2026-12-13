# Fleet Alerts â€” 13 December 2026, local review

Branch: `codex/alerts-evidence-1213`, based on unpublished `5c9105f`. No push, publication, database migration/reseed, model training, notification or APK release.

## Behaviour and data flow

The previous Fleet adapter generated one warning per vehicle from daily estimated SOC/issues, usually using the ledger's fixed 18:00 marker. It also supplied an assumed charging area. The existing application alert API remains separate and retains its resolve action and access controls.

The dataset API now asks the existing `dataset_view` pipeline for an additive `alerts` projection. The existing source reader validates the active manifest, original source SHA, cutoff, archive digest and catalogue binding before returning whitelisted daily source checks, coverage and qualified closing SOC. `fleet_alerts.py` projects read-only reviews; `fleet-workspace.ts` passes them to the existing Alerts list and notification bell. No frontend financial calculation or extra alert request is introduced. Missing projections produce no substitute seed warnings.

The shared root/Fleet screen displays vehicle/OEM, a meaningful title, reason, supporting values, source window or explicit planning date, suggested next action and expandable provenance. Vehicle/evidence/priority filters, error/retry, refresh, known-zero values and keyboard/mobile sources are supported. Rendering is bounded to 50 cards at a time; more remain accessible. Source reviews are dismissed only for the workspace session, not marked as physical faults resolved. Stored application alerts retain real resolve controls; their created time is labelled as application creation, not an observation time. The bell uses the same alert message, vehicle title and next action.

## Exact projection rules

- Scope comes from the existing authenticated Finance-linked Fleet query, selected vehicle/fleet and inclusive Asia/Kolkata dates. All 20 linked accounts remain included. No new database alert or message is created.
- Quality reviews are grouped by vehicle, source rule and field over the selected source days. Repeated source-check IDs are deduplicated. Check counts, affected days/calculations and up to three original calculation examples are retained. Counts are source checks, not physical incidents.
- Invalid, reversed and wholly outside source windows are excluded. First/last original flagged observations remain the original window, which may overlap the selection boundary. No continuous fault between first and last is claimed. Untimed checks retain no event timestamp.
- Low-SOC review uses the latest qualified provider close in the selected window, below 25% after the existing two-decimal source qualification. A known 0% remains zero. Invalid/missing/conflicting source values do not become zero. It is a dated observation review, not proof of current charge, parking, driver responsibility or a completed charge.
- With no qualified provider close for the latest ledger day, a valid estimated closing quantity below 25% creates a separate Estimated battery-planning review. SOC is calculated on the server from the existing closing/usable kWh; the date is shown without inventing an event time. The financial ledger itself is unchanged.
- Calendar coverage below 80% creates a source-coverage review, showing qualified interval minutes and the selected calendar-day denominator. This explicit review threshold is not an uptime score. Gaps/out-of-evidence dates do not establish waiting, parking or zero work.
- No qualified source position over the selected source days creates a Needs verification position review. Mahindra `ckiv000001691` therefore receives no fabricated vehicle/charger coordinates. No source dates and an unvalidated evidence bundle are separate unavailable cases.
- Source observations sort by actual instant across timezone offsets, newest first, with stable IDs. Undated reviews remain undated and follow timed records. Alert IDs are deterministic for vehicle, selection, rule and source revision.
- Processing/activation time is explicitly separate from source observations. No fresh telemetry is implied. Original provider units/geographic meaning retain their uncertainty; source status does not prove a vehicle fault or message delivery/action.

## Source and reconciliation

Selected review: **26 Octoberâ€“6 December 2026**, Asia/Kolkata. Source revision: `2dfe1441bc765cab1fca0e1911a7c68629a6a734fe25af2db751b7b4e20bf010`. Existing vehicle-specific evidence cutoffs are displayed separately; they are not processing dates. No new activity revision was needed because this is a read-only projection, with version `fleet-alert-evidence-v1`.

The live local API yielded **172 reviews**: 149 source-quality reviews, 19 source-coverage reviews, 3 latest low-SOC observations and 1 estimated battery plan. Evidence: 3 Provider recorded, 167 Calculated, 1 Estimated and 1 Needs verification. There are **67 distinct source timestamps**; undated reviews were not assigned random/fixed times. These are reviews, not 172 vehicle incidents.

All 20 vehicles reconcile against immutable source metadata for every quality rule, deduplicated count, original first/last time and cutoff. Comparing the entire vehicle/day/financial payload with alerts disabled and enabled produced identical payloads after removing the additive alert field. The read-only database snapshot checksum remained identical. Original datasets, previous revisions, account identities, financial terms, payments, charging cash, memberships and manual records were not modified.

| Vehicle | OEM | Before | Reviews now | Provider recorded | Calculated | Estimated | Needs verification |
|---|---|---|---:|---:|---:|---:|---:|
| ckiv000000405 | euler | 1 generic | 4 | 0 | 4 | 0 | 0 |
| ckiv000000518 | piaggio | 1 generic | 7 | 0 | 7 | 0 | 0 |
| ckiv000000725 | piaggio | 1 generic | 8 | 0 | 8 | 0 | 0 |
| ckiv000001287 | mahindra | 1 generic | 9 | 0 | 9 | 0 | 0 |
| ckiv000001346 | piaggio | 1 generic | 9 | 0 | 8 | 1 | 0 |
| ckiv000001374 | euler | 1 generic | 5 | 0 | 5 | 0 | 0 |
| ckiv000001432 | bajaj | 1 generic | 14 | 0 | 14 | 0 | 0 |
| ckiv000001493 | montra | 1 generic | 9 | 0 | 9 | 0 | 0 |
| ckiv000001691 | mahindra | 1 generic | 10 | 0 | 9 | 0 | 1 |
| ckiv000001710 | piaggio | 1 generic | 7 | 0 | 7 | 0 | 0 |
| ckiv000001804 | bajaj | 1 generic | 14 | 0 | 14 | 0 | 0 |
| ckiv000001968 | euler | 1 generic | 4 | 1 | 3 | 0 | 0 |
| ckiv000002198 | montra | 1 generic | 9 | 1 | 8 | 0 | 0 |
| ckiv000002217 | bajaj | 1 generic | 16 | 0 | 16 | 0 | 0 |
| ckiv000002466 | mahindra | 1 generic | 9 | 0 | 9 | 0 | 0 |
| ckiv000002742 | bajaj | 1 generic | 15 | 0 | 15 | 0 | 0 |
| ckiv000003175 | mahindra | 1 generic | 10 | 1 | 9 | 0 | 0 |
| ckiv000003338 | euler | 1 generic | 3 | 0 | 3 | 0 | 0 |
| ckiv000003668 | jsa | 1 generic | 5 | 0 | 5 | 0 | 0 |
| ckiv000003677 | jsa | 1 generic | 5 | 0 | 5 | 0 | 0 |

## Verification

- Full backend suite: 507 passed, 1 existing PostgreSQL fixture skipped before the final missing-position and cross-offset-ordering cases. Final affected subset: 59 passed, including all 11 alert cases. Final unavailable-error wording rerun: 11 alert cases passed. These counts overlap.
- Fleet suite: 83 passed; additional persisted-action failure/retry/double-submit regression passed. Final alert subset: 5 passed, including retained high-priority styling for legacy application alerts. General frontend suite: 79 passed. TypeScript, targeted ESLint (no warnings), Next 16.3.3 webpack production build and diff whitespace checks passed.
- Actual Next-rendered application with the real read-only backend, no response mocks: all 20 vehicle filters match API counts/scope, 50-card bounded first render, source values/times/cutoffs, keyboard expansion, refresh preserving filters, session-only dismissal without a server write, Estimated planning date and 390px tap/fit passed. No page/console errors or unexpected API writes. Desktop/mobile screenshots reviewed.
- Source cutoff and post-cutoff Mahindra selection verified independently. Unit coverage includes IST midnight, known zero vs missing/invalid SOC, duplicate/reversed/outside windows, stable IDs, ordering across offsets, no invented GPS and another fleet's isolation.
- Four sequential local service passes compared alert-disabled/enabled payloads. Last warm pair was 3.550s without alerts and 3.673s with alerts; this is a small local diagnostic sample, not a load/SLA guarantee. Existing shared dataset loading remains roughly 3.6s warm on this snapshot. Rendering was verified in development mode; a separate optimized build passed.

Reproduce from `production/backend`: `python -m pytest tests/test_fleet_alerts.py tests/test_fleet_dataset.py tests/test_activity_metrics.py tests/test_closing_battery.py -q`. From the frontend with its existing dependency environment: `npm run test:fleet`, `npm test`, `node node_modules/typescript/bin/tsc --noEmit`, targeted ESLint, and `node node_modules/next/dist/bin/next build --webpack`.

Machine summary: `docs/qualification/2026-12-13/fleet-alerts.json`. Private local QA scripts, screenshots and read-only logs: `C:/Users/AJEYA/.codex/qa/fleet-alerts-1213` (session/credential files must not be committed).

Defect-focused self-review checked source integrity/scope, timestamp vs processing semantics, missing/zero values, rounding, deterministic IDs, timezone sorting, financial immutability, local vs persisted action states, escaped source rendering, stale responses and bounded initial cards. Restored legacy application alert urgency styling during review. No unresolved high-severity finding.

## Limits and held work

Provider evidence is historical/partial and some unit/geographic interpretations remain unconfirmed. These checks do not establish live safety, a paid trip, electricity bought/delivered, a driver's acknowledgement or an outcome. No inferred stationary category was promoted into a real-time incident. Original source files and financial data remain unchanged. Production authentication, hosted rendering, PostgreSQL execution, load testing and publication were not performed; hosted load tests and message sending remain held.
