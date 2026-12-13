# Finance-only release — 13 December 2026

User authorized integration of five Finance-only commits, complete checks and production publication.

| Original commit | Original time (IST) | Behaviour |
| --- | --- | --- |
| a5f33c2 | 14:30:09 | Workday stop spans/totals and refresh retention |
| 1ed8610 | 14:40:28 | Ageing-account drilldown and clickable score explanation |
| 3fbbe88 | 14:52:44 | Stable dense-chart point/series selection |
| 6123d4a | 15:06:26 | Vehicle Data day filter and reset |
| 8695399 | 18:56:46 | Visible reporting period and accessible mobile controls |

The integration branch retains our Fleet work; the production release branch isolates the Finance delta on f85bdf8. No other Rohith commit was cherry-picked. Minimal Finance-only chart selection and disclosure-ref support is necessary for these features. Existing detailed insurance explanations and assumed/scenario provenance remain. No model, backend, route, battery-reserve, data import or revision change.

Checks completed: 82 general frontend tests (11 Finance scrolling/interaction tests included); 56 Fleet tests; TypeScript noEmit; targeted ESLint. Local Node 21 was incompatible with the cached jsdom dependency; Node 24.22.3 was used. Shared developer dependencies differ from the lockfile, so the hosted production build must use the committed lockfile before release. No dependency or lockfile changes.

A proposed local authenticated browser harness was blocked by automatic approval review. Normal website sign-in is required for signed-in rendered verification; no authentication bypass or production token minting was performed. Production deployment is not yet promoted. Rollback target: dpl_EaKHDR5U9UwvgwGR76JfVwzKBqXW.

## Final review

Added focused coverage for score-meter disclosure with a known zero, unknown overdue-age exclusion, and zoom/dense-point selection/reset. All 13 focused Finance tests pass, overlapping the general suite. The earlier 82 general and 56 Fleet checks passed. The final source review preserves detailed score calculation/provenance and scenario charging labels; missing overdue age is not silently placed in the first ageing bucket.

Hosted preview dpl_GvhRHKfECap3xVAaSBs8kjyWTxfu built successfully using Next.js 16.3.3, with compilation and TypeScript enabled. Final production source must include the last review fix below. The previously saved production session returns 401; no signed-in production browser or CSV result is claimed.

## 13 December 2026 — Finance-only production release verified

The five requested Rohith Finance commits are integrated into codex/alerts-evidence-1213 (application head 4f38c3d). Production release codex/finance-only-release-1213 isolates that Finance delta on f85bdf8; application ed4a0aefec5d2cd336fa0808e91f4fb8d5cfe71e is READY on both trickee.co.in and www.trickee.co.in through dpl_8yAJgGkKhnsRUEQ82pab614HrMhR. Final 84 general frontend, 56 Fleet and 13 focused Finance checks pass (focused checks overlap the general suite), with TypeScript and targeted ESLint. Hosted production compilation and TypeScript pass under locked Next.js 16.3.3.

Backend/Fleet/application routes/shared libraries/API types/package/lockfile match the prior production source. No financial engine, original dataset, stored history, source revision, user membership or model changes. Source scope, score provenance, known zero, unknown ageing, chart zoom and saved account tabs remain. Backend health and both Finance URLs return HTTP 200. Normal browser rendering reaches approved Google sign-in; the saved session returns 401. Signed-in live interactions and new CSV downloads are not yet verified and require normal user sign-in. The local authenticated harness was blocked by automatic approval review; no bypass or production token minting was performed.

Rollback: restore Vercel dpl_EaKHDR5U9UwvgwGR76JfVwzKBqXW; no backend/schema/data rollback is needed. Hosted load testing, email and APK publication remain paused.
