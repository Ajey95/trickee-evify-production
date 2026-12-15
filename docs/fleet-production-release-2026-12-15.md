# Fleet production release — 15 December 2026

Application source **ea1715f2b774c8419fb5129121efd07e6a7a01cc**, branch `codex/fleet-hourly-activity-1214`. Production Vercel **dpl_2s9r7p5HgYpTVmGsXa22rL7qNmnz** is READY on both `trickee.co.in` and `www.trickee.co.in`. Backend **trickee-backend-fleet1215c** receives 100% traffic; immutable image digest **fcf998439bb0a5d32f5329c38999fc2b4843573ab01e628178a03d9352110925**. Later documentation commits do not imply a different running application.

## Delivered behavior

- Canonical estimated vehicle archetypes across Fleet; detailed conditional next-24-hour activity/SOC/range plan, daytime charging breaks, arrival charge/range cards and matching exports. Existing journey/history/model tools and navigation remain.
- Past Trips uses the vehicle’s qualified source movement groups and own timestamped locations, continuous route connections, SOC history and charging-period pins/details. Inference and missing-path evidence remain in expandable sources. No arbitrary planning-city or peer endpoints fill history; no station visit/payment is invented.
- Data Quality and the shared Fleet feed use dated source temperatures instead of a constant 30°C. Source-period ranges, original clocks, known zero and unknown inputs remain distinct. Source outliers remain available for review, not silently corrected.
- The separately supplied external email now has audited, active, **view-only Fleet** access to the existing 20-vehicle fleet. Idempotent provisioning and all 20 account/vehicle scope checks passed. No Finance membership addition, admin privilege, password, manufactured Google identity/token or notification. The owner must complete normal Google sign-in with the approved address; their first sign-in was not performed on their behalf. Private receipts retain the email.

## Production compatibility and preservation

The hosted preview caught a development-only webpack hook interfering with production Turbopack. Scope that hook to development and pin the already-supported Node 24 major in package/lock metadata; no dependency upgrade. A staged backend then caught production FastAPI 0.110 predating query-model support. The journey endpoint now validates the same canonical model through a compatible dependency and publishes the same query fields in OpenAPI. The failed candidate received no production traffic. A retained-image import/route-preservation build gate passed before the replacement was released.

Backend overlays 14 changed application files on the exact previous immutable image. Its complete runtime specification, apart from image, matches the active baseline: all 60 environment entries, service identity, resources and SQL connection retained. All **195 existing API paths/methods** remain; the final application has 200 paths. Candidate health 200 with model/Finance readiness, and unauthenticated new Fleet endpoints return 401. No schema migration, financial revision activation, payment rewrite, raw telemetry update or financial reseed.

All **19 production Finance tables / 9,992 rows** retain identical before/after fingerprints, including identities, financial terms and histories. All six original extracted Parquet SHA256 values, sizes and modification timestamps match the prior preserved receipt. The signed-in Finance portfolio still has 20 vehicles/six OEMs and every displayed INR amount matches its pre-release screen: 9 overdue / ₹1,44,041.57; 2 due today / ₹19,478.74; 4 next seven days / ₹54,348.45; 8 paid-history accounts / ₹70,812.97.

## Verification

- Final backend: **597 passed, one existing PostgreSQL fixture skipped**. Fleet frontend **120 passed**, general frontend **85 passed**, production-config **3 passed**. Source type/lint and locked hosted production builds passed. The optional legacy `test:backend-contract` command has a pre-existing missing Fleet mock and is not claimed passing; pinned-image OpenAPI preservation and actual critical journeys were verified separately.
- Actual production browser, normal approved work-account Google login, no injected tokens or auth overrides. Finance before/after amounts match. Provider Data Quality has all 20 rows, 16 source temperatures / 13 distinct latest values (20.5–33°C), with four Piaggio temperatures unknown and source ranges/times retained.
- Past Trips: Montra ckiv000001493 has 44 movements / 76.198894217504 km, plotted source-point route, two OEM charging periods totalling 261.083333 minutes. Actual downloaded CSV preserves IDs, IST day/ISO times, inferred boundary evidence and unconfirmed station identity; amounts and durations reconcile. Mahindra ckiv000001691 retains movement/charging evidence without a manufactured route.
- Forecast: 24-hour activity-coloured SOC curve, charging rises/driving declines, retained Mixed profile, range/arrival cards and selected-day context rendered. Downloaded production CSV has **135 points / 45 exclusive activities / 1,440 minutes**, continuous timestamps, bounded SOC/range, actual planned rises and falls and 61.84% close. Journey forecast completes through the private road provider: **9.33 km / 8.73 min / 93.38% arrival SOC**, two road options plotted; these are planning estimates, not live-traffic or driving approval.
- Desktop 856×732 plus mobile 390×844 checked without document overflow. Console contained no application warnings/errors. One initial 3-second automation selector wait expired during the full archival dataset load; the page completed normally without an application retry/error. No hosted-load test, training, email send, notification or APK release.

Source details and remaining uncertainty remain: masked/shifted coordinate meaning is unconfirmed, joined points are not a measured historical road path, complete session boundaries and physical charger visits need separate evidence, and future activity is conditional. First owner Google sign-in remains untested. Initial archival loads can remain noticeable; this is not an all-pages latency guarantee.

## Recovery

Rollback the website to `dpl_7hSraj9X2t8sZdoE5EwCuehZS9fv` and backend traffic to `trickee-backend-forecast1214`. Do not restore/reseed Finance. The authorized account permission is separate from code rollout and should not be revoked by application rollback. Existing images and previous revisions remain.

Receipt: `docs/qualification/2026-12-15/production-release.json`. Private evidence, images, source and table fingerprints: `C:/Users/AJEYA/.codex/qa/fleet-release-1215` (no credentials committed).
