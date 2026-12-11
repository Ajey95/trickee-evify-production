# Charging sources and explainable daily costing - 10 December 2026

Implemented in the existing Finance website and driver web experience. Mobile builds remain paused. Task baseline11a208e; existing finance-partner worktree and branch retained. The user handoff is preserved.

## Working flows

- Driver: Charging costs navigation -> current enrolled vehicle -> Add cost, or Add cost / bill on a completed existing stop. Choose a driver-reported total (manual or photo plus driver-confirmed amount) or published-price estimate. Preview first; confirm and append a revision. Existing stop times remain immutable. Conflicting revisions return409. Replacing a reported amount with an estimate explicitly reverses its linked expense; estimates never create cash payments.
- Finance: Costs top-navigation page -> company/vehicle selection -> source summary cards and chart -> paginated charging cards -> clicked calculation, energy assumptions, map, published-price comparison and private photo. Company/account changes cancel stale reads. Finance members do not obtain driver write authority.
- Daily earnings: named demo endpoints and route links, five trip charges, energy/regen/auxiliary components, two timed charging stops, expenses, moving battery-value ledger and current EMI goal. Calculations remain clicked details. Costs CSV for both roles and the day-breakdown CSV retain source labels, price links and energy components; photo bytes never enter exports.

## Price catalogue and source boundary

Primary tariff: https://www.anert.gov.in/assets/web_user/images/notices/291094.pdf (ANERT order28May2025; checked10December2026). AC solar8/non-solar13INR/kWh, DC solar13/non-solar18; solar09:00-16:00Asia/Kolkata. The stated duty/service is already included. A crossing session splits energy uniformly across time bands, explicitly labelled.

The implemented catalogue deliberately supports ANERT only in the central Kochi reference area (latitude9.94-10.05, longitude76.23-76.37). A broad Kerala rectangle incorrectly includes neighbouring-state cities; Coimbatore is now rejected. This is a published operator/regional reference, not a verified physical-station match or live quote. Unsupported locations/operators accept a driver-reported amount and explain why a reference comparison cannot be generated. Extending the catalogue requires a reviewed applicable source, date and geography; arbitrary snippets are not prices.

## Energy and expense accounting

Reference traction = work distance x declared Wh/km. Sequential declared factors cover driving style, traffic, payload, terrain, wet weather and tyre condition. Regeneration recovers a declared fraction of traction only; auxiliary kW x driving hours is then included. Positive battery net / charging efficiency gives estimated wall energy. Entered station-meter kWh is used directly for purchase pricing; charging losses are not applied twice. Measured net energy bypasses heuristic penalties and regeneration. Discharge/recovered measurements are subtracted once and are mutually exclusive with measured net.

The scenario coefficients are engineering assumptions, not a calibrated manufacturer model or observed driving behaviour. Physical reference: https://fueleconomy.gov/FEG/atv-ev.shtml. Its generic passenger-car percentages are not imported as three-wheeler coefficients. Driver-supplied distance includes their work/deadhead distance; named demo endpoints do not establish a measured road route.

Additional inputs: separate session and parking charges, idle minutes less free grace at a per-minute fee, extra tax and discount. These change the price comparison; the reported total wins when a driver enters it. Discounts cannot exceed estimated charges. No duplicate published service charge is added. A driver photo is supporting evidence, not OCR or payment verification.

The complete demo uses8.4kWh usable battery capacity,5.04kWh opening stock and a declared opening acquisition value. Trips draw from chronological moving-average stock value; charges add delivered battery energy and reported/estimated purchase value. Opening value + purchases - consumed value = closing value, reconciled to paise. Operating net subtracts consumed energy once. Cash scenario subtracts purchases once. Other day costs include parking, tolls and other work expenses, allocated by distance. Acquisition charges are included in the battery stock value; they must not also be entered as separate day expenses. Opening/closing stock, energy losses and the distinction between cash and contribution are shown. EMI suggestions use current balances, remaining days, contribution/km/trip and declared capacity; they do not confirm available bank funds or a settled EMI payment.

## Seed and privacy

Only dealer-finance-demo receives v3 examples:20 accounts,1200 distinct workdays, five trips/two charges per day;40 latest-day cost cards cover20 driver reports and20 location estimates. Ten private watermarked DEMO bill fixtures illustrate photo evidence. The v3 revisions supersede old earnings without deleting immutable prior rows. Provider history remains separate and receives no invented borrower payments, locations or telemetry. A local SQLite backup was taken before seeding.

Bill evidence reuses the company evidence ledger. Only valid JPG/PNG/WebP is decoded (2MiB input, dimensions/pixel limits); it is resized/re-encoded to a private JPEG, stripping EXIF, capped512KiB, deduplicated and rate limited20 uploads/user/day. Existing company/asset/driver scope gates apply to upload/read/save/export; revoked write assignments fail. Bytes use authenticated no-store endpoints, never public object URLs. Storage is intentionally bounded for the pilot; large-volume production should move bytes into private object storage. The regional relay request cap can require resizing a large base64 upload; no release-load qualification is claimed.

## Verification

One fresh whole-change review found two Important issues: hidden legacy charging stops and overbroad tariff geography. Both received failing regression tests before fixes. The legacy card render/immutable-time initialization, API attachment to an existing stop, CSV retention and neighbouring-state rejection now pass. No Critical findings or deferred minors.

Fresh verification and local API/browser results are recorded below after completion. Test artifacts are outside Git at D:/codex-build/oem-showcase-20261209. No main merge, GitHub push, deployment, mobile build or live email was performed. Prior release/load/IAM gates remain held.


Fresh results: backend full suite645passed/100skipped (environment-gated checks were not qualified); frontend180passed, changed-component ESLint passed without warnings, production build/TypeScript passed. The first broad backend run found a stale relay manifest, including three previously added dealer endpoints; regenerated from actual registered routes and reran the full suite green. API integration through http://localhost:3000/api/backend verified40cost reports (20reported/20estimated),10authenticated private demo bills,40CSV rows with source citations, five trip details and exact paise reconciliation. Driver sign-in/context/list/estimate preview/CSV also passed; no fake costs were written into provider-history accounts. HTTP tests exercise photo upload, saving/correcting reports, stale revisions, replacing reported cash, revoked/foreign scope and legacy stop attachment.

Current browser automation cannot connect: repeated transport-closed responses, empty app/browser inventory and a reset/retry failed. No current screenshot, responsive/keyboard or visual-browser completion is claimed. The actual Next development app and API are running locally; /emi-demo remains enabled only for local demo. The source-based legacy card rendering test and production prerender/type build passed. Live API evidence: D:/codex-build/oem-showcase-20261209/charging-live-checks.json.
