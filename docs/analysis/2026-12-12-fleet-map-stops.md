# Fleet map stop information — 12 December 2026

The live Fleet map now shows waiting, parked and stationary stop information. Managers can open stop areas on the map or expand the stop list to see vehicle, start/end in IST, duration, available coordinates, the location observation time and inference status. Mouse and keyboard activation are supported. The stop type filter controls the list; the vehicle filter scopes both map and list. Existing map controls and layers remain available.

## Evidence and calculation

The Fleet receipt projection now retains original stop-state start/end boundaries and intervals without location samples. Duration is calculated from those boundaries; unknown and zero remain distinct. A new Fleet cache variant prevents reuse of older location-only receipts. This is a read projection change: it does not create activity, payments, locations, revisions or schema changes. The Finance ledger and all 20 vehicle identities remain unchanged.

The selected 26 October–6 December window contains 3,180 waiting, 2,852 parked and 9,414 stationary retained intervals; 6,201 have no recorded position. Mahindra ckiv000001691 retains its unlocated intervals without acquiring GPS points. Stop boundaries/classifications are inferred and do not prove stop purpose, passenger activity or a historical visit. Coordinate masking/geographic meaning remains unconfirmed. Original location observation times remain distinct from stop boundaries and processing time.

To preserve the existing compact projection, counts cover at most 24 retained stop intervals per vehicle/day. The map shows the latest 80 located areas; the list shows the latest 80 matching intervals and discloses the limit. These are historical retained intervals, not concurrent waiting vehicles.

## Validation

25 focused backend checks and all 32 Fleet frontend checks passed; TypeScript and targeted ESLint passed. Full Pilot CI127 passed for the backend/map release and CI129 passed for keyboard access; the final popup layout also passed TypeScript, lint, the 19 affected frontend regressions and its Vercel build. Read-only API checks confirm all 20 vehicles, unchanged financial totals, correct duration arithmetic, location times inside their intervals, missing GPS preservation, and anonymous/foreign-account denial.

Actual live browser checks use the production APIs without response mocks: expanded stop list, all vehicle options, parked filter, selected vehicle, map popup and matching details, keyboard activation, refresh state, clearing prior-vehicle details, Mahindra missing locations, and 390px layout. Screenshots were visually reviewed. No unexpected API writes or uncaught browser errors occurred.

## Release

Application changes: PR32, PR33 and PR34. Backend trickee-backend-mapstops1212a receives 100% traffic. Frontend release and detailed checks are recorded in [the qualification receipt](../qualification/2026-12-12/fleet-map-stops.json).

Email sending, hosted load testing, model training and APK releases remain paused. No historical source files or protected records were changed.
