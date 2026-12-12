# Sourced Fleet charging stations — 12 December 2026

Implemented and verified in PR36. **Not published to trickee.co.in:** Vercel rejected both Git-triggered builds and the explicit existing-project production deployment with HTTP402, `api-deployments-free-per-day`, more than100 deployments, retryAfter86400seconds. The existing website and production backend traffic remain unchanged. No billing, plan, account, domain or hosting changes were made.

## Result

The dataset Fleet map no longer projects financial charging allowances as physical station markers. A separate authorized backend read finds published charging station coordinates around qualified recorded fixes. Vehicle loading remains independent of station loading. The map and scrollable expandable list consume the same station rows, with source links, addresses, operator, public/restricted access, connector/power details, original provider update dates and straight-line distance. Existing stop information, map layers, zoom, fit, fullscreen, vehicle filter and other pages remain available. Radius choices are5/10/25km; refresh preserves the chosen radius.

The checked default Fleet period26October–6December returns12/22/63 unique listings for5/10/25km respectively. All19 vehicles with usable recorded coordinates contribute search positions. Older retained provider fixes are used where the latest work area is estimated, with original dates intact. Mahindra ckiv000001691 remains excluded from geographic matching; it has no observed GPS. Estimated locations are never converted to recorded search centers. Coordinate geographic meaning remains unconfirmed, so these are conditional matches to the recorded coordinate frame, not established physical proximity or station visits.

## Source

1,812 approved, openly licensed India listings from Open Charge Map Contributors, [export commit8e3bedca48ca94807d96b2f5e7ee02cffe63ae54](https://github.com/openchargemap/ocm-export/tree/8e3bedca48ca94807d96b2f5e7ee02cffe63ae54), published22April2026, checked12December2026. The export contained1,872India rows:39known private sites and21non-operational/unapproved rows were excluded. Original record dates are retained; retrieval time is not a station observation. Attribution and [CCBY4.0](https://creativecommons.org/licenses/by/4.0/) are visible in the UI.

Coverage is partial and this is a published catalogue snapshot, not a live availability feed. Operational status is explicitly labelled as published status. Connector compatibility, current price and availability need checking with the operator. Station listings do not establish tariff eligibility or change the charging cash ledger.

The catalogue can be rebuilt with `python scripts/import_charging_station_catalog.py <ocm-export-checkout> --checked-on YYYY-MM-DD`; the checkout must include `data/IN` and `data/referencedata.json`. The importer retains the source Git revision and publication timestamp. No API key or runtime station lookup is required, so provider outages do not delay the vehicle map.

## Checks

25focused backend tests,34Fleet frontend tests, TypeScript, targeted ESLint and full [PilotCI137](https://github.com/Ajey95/trickee-evify-production/actions/runs/48952048953) passed. Tests cover distance/zero/radius boundaries, date/timezone handling, invalid or estimated coordinates, older retained GPS, deduplication, account isolation, unchanged financial rows, asynchronous station reads and stale-radius response rejection.

The deployed backend candidate passed read-only API checks: all3radii, all19search positions, per-vehicle scope, Mahindra missingGPS, original provider clocks, actual station sourceHTTP200, foreign404, anonymous401, invalid radius422, and unchanged totals across all20accounts.

Actual Next.js pages were rendered locally at `http://127.0.0.1:18361/map`, using the deployed candidate API with no response mocks. Browser checks passed for API/list/marker agreement, source URLs and dates, station popup and banner visibility, vehicle changes, refresh, missingGPS, returning to fleet scope and390px layout. Screenshots were visually reviewed. No unexpected API writes or uncaught browser errors occurred. These are **local frontend plus hosted candidate checks**, not checks of a published frontend.

## Release state and retry

Backend candidate `trickee-backend-realstations1212b` is ready at0% default traffic. Production `trickee-backend-mapstops1212a` remains100%. PR36 is left open and reviewable rather than treating source push as production publication. After Vercel's limit resets or the account owner resolves the plan limit, confirm publication is available, promote the additive backend candidate if still current, publish the tested frontend source and repeat the actual website checks. Verify the latest main branch and service configuration first; preserve unrelated changes. No APK release, email sending, model training or hosted-load testing is authorized by this work.

Machine evidence: [qualification receipt](../qualification/2026-12-12/fleet-real-charging-stations.json).
