# Waiting duration and frequency — 12 December 2026

The actual production Wait Events graph now shows five duration bands with their frequencies. Its former single **2,032** bar counted assumed paid-trip turnarounds, rather than inferred waiting intervals. The backend corrects the existing name/value chart feed while preserving its shape, so this improvement is visible without a frontend rebuild.

## Live selected-period result

For 30 November–6 December 2026 across the 20 dataset vehicles, the shared ledger projection returns **792 inferred waiting intervals**, **2,248.01 known waiting minutes**, and **2.84 minutes average**. The 2,032 assumed trip turnarounds remain separate work-plan assumptions. They remain available in the daily trip counts, the new explicit `assumed_turnaround_counts` field and the new waiting detail/CSV, without being counted as waiting evidence.

| Waiting duration | Number of times | Total known minutes |
| --- | --- | --- |
| <5 min | 650 | 1040.08 |
| 5–<15 min | 129 | 946.57 |
| 15–<30 min | 12 | 224.61 |
| 30–<60 min | 1 | 36.75 |
| 60+ min | 0 | 0.00 |

Waiting is inferred from eligible stationary observations with ignition on under the existing activity classifier. Parked, unknown-ignition stationary and unobserved periods are excluded. Source gaps remain visible; 96,743.84 unobserved vehicle-minutes in this selected period are not converted into waiting. Known zero is preserved, while invalid/reversed/missing duration boundaries remain unknown. Source intervals split at daily boundaries count separately; durations are rounded to 0.01 minute before grouping. These are vehicle-state intervals, not confirmed customer waits or passenger journeys.

## Shared calculation and read scope

`waiting_time.py` supplies the canonical per-day and selected-window aggregates. The compact PostgreSQL receipt read retains all waiting boundaries, rather than limiting them to the map's first 24 stop samples. It continues to omit full GPS arrays. The Fleet cache variant advances to `fleet-stops-waits-v3` so a cached older projection cannot hide the new boundaries; previous cached/source records are not overwritten. Existing authorization/latest-revision queries remain in place.

`fleet_dataset.py` exposes a compact per-day waiting summary. `activity_ledger_views.py` aggregates only selected days, emits the detailed duration/count/minute summary, and supplies the same duration-band frequencies to deployed chart clients through the existing `wait_type_counts` name/value shape. Original assumed trip counts are retained under a clear separate key. No finance/battery calculations consume the new waiting summary, and no recorded activity or financial terms are changed.

## New website controls ready in source

Decisions and Reports reuse one `WaitingTimeChart`: five duration bands, Number of times / Total waiting minutes modes, count/total/average summaries, both measures in hover details, bounded 38px bars, an expandable source/value table, and an actual CSV download. The opaque hover cursor box is disabled. Recording gaps, unknown durations, absent source days and assumed turnarounds are explained separately. Background refresh retains the selected measure; late older report-window responses cannot replace the selected period. The other reports, SOC/trip charts, charging history, order modes and role boundaries remain.

**These richer controls are not live yet.** The existing trickee-evify-live production build was rejected by Vercel's daily build-rate limit. Its visible frontend remains `dpl_Dy8TFDeZ6DPKDFXe2QRtaeGHnGuq`, source `e1eab738`. No preview/different project, domain, authentication configuration or billing setting was substituted. The already-deployed graph nevertheless receives the corrected waiting-duration band data, and this was checked on the real website after backend promotion. Once the limit permits publication, deploy latest main to the existing production environment and repeat the new-control checks on the hosted page.

## Validation and release

51 Fleet frontend checks passed, including five new cases for band data/CSV reconciliation, both measures, refresh state, known zero versus unknowns, the real Decisions/Reports callers, and late-period rejection. TypeScript and targeted ESLint passed.25 focused backend checks passed; one disposable-PostgreSQL fixture case is skipped because that URL is absent in the current local/CI configuration. Full [Pilot CI151](https://github.com/Ajey95/trickee-evify-production/actions/runs/48961279985) passed for the final source.

Independently of that skipped fixture, real hosted PostgreSQL-backed reads reconcile all 20 accounts, every day/bin count and total minutes, and the one-day window. A full-detail Montra ckiv000001493 day has 64 waiting intervals, versus 24 retained map samples; all 64 are included and match the detailed source states. All account identities, active activity revisions and each vehicle/portfolio financial total match the previous projection. Anonymous reads remain rejected. Original source/reporting dates and unknown GPS evidence remain intact.

Actual local Next.js against hosted candidateA passed Decisions/Reports, seven/one-day periods, all bands, both measures, period/refresh/mode retention and 390px layout. Three actual CSV downloads reconcile their summary values and every band row with the API. Final compatibility candidateB preserves exactly those waiting summaries and corrects the old chart series. The actual current www.trickee.co.in/decisions page was checked after promotion: all five duration-band labels and frequencies appear, the old 2,032 bar is absent, and no uncaught browser errors or unexpected API writes occurred. No response mocks were used. An existing approved Fleet QA actor was used; a fresh Google sign-in was not repeated.

Application `1daf049b74fd69f45826a9e954eda38a3293c066`, [PR42](https://github.com/Ajey95/trickee-evify-production/pull/42), merge `243782f57f46f2497d8c3b5bb8aacf482e0952be`. Backend `trickee-backend-waitingtime1212b` now serves 100% traffic. Non-image runtime configuration, secret references, mounts, service identity, resources and concurrency match the prior revision (fingerprint `9d740c7f59e476f3f9ab9375735286bcf46fd17eca3a485a747976a7153ad479`). Old revisions/tags are retained. Frontend enhanced-control publication is the remaining external gate; the core live chart correction is already verified.

Application changes are limited to five backend service files plus focused tests, and the shared waiting widget/chart/report callers plus frontend tests. No DB migration, activity revision creation, seeding, payment/manual record/raw telemetry rewrite, model training, email, hosted-load suite or APK release occurred. Unrelated local work was preserved through a separate Git index.

[Qualification receipt](../qualification/2026-12-12/waiting-time-frequency.json).

![Actual live waiting-duration frequencies](../qualification/2026-12-12/waiting-time-live.png)

![New waiting controls tested on desktop](../qualification/2026-12-12/waiting-time-desktop.png)

![New waiting controls tested at 390px](../qualification/2026-12-12/waiting-time-mobile.png)

[Actual downloaded CSV: waiting-time-decisions.csv](../qualification/2026-12-12/waiting-time-decisions.csv)

[Actual downloaded CSV: waiting-time-reports.csv](../qualification/2026-12-12/waiting-time-reports.csv)

[Actual downloaded CSV: waiting-time-reports-one-day.csv](../qualification/2026-12-12/waiting-time-reports-one-day.csv)
