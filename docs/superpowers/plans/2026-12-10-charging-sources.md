# Driver-reported and location-estimated charging Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans inline. One fresh whole-change reviewer at the end.

**Goal:** Implement driver-entered amounts/bill photos and cited location-based cost estimates, with complete demo trips/stops and explainable energy effects feeding finance totals.

**Architecture:** Reuse FinanceExpense, FinanceIngestBatch immutable evidence, finance scopes and existing charging-energy math. A small shared Decimal costing engine computes estimated traction/auxiliary/regen/net/wall energy and tariff/fees; measured net energy bypasses heuristic adjustments. Driver charging reports append revisions; finance views read their own company. Driver web forms accept manual/bill reports or estimate requests. No mobile build or provider-payment verification.

**Tech Stack:** Existing FastAPI/SQLAlchemy/Next/Recharts; Pillow only for safe, bounded, EXIF-free bill-image decoding. No new database tables/cloud services. Preserve current branch baseline11a208e and the supplied untracked handoff.

**Spec:** User10December: two sources, manual/bill-photo by driver or internet estimate from location; consider regen, driving style, consumption and station charging; seed complete information. Prior card flow and clicked glassbox explanations remain binding.

## Global constraints

- Seeded trips/coordinates/driver reports stay explicitly demo; published tariff citation is separate from a verified station bill. Do not attach fabricated facts to provider history.
- Published ANERT28May2025 schedule: Kerala operator-specific AC solar8/non-solar13, DC solar13/non-solar18INR/kWh,9–16Asia/Kolkata solar hours. These include stated duty/service; no duplicate service charge. Cite https://www.anert.gov.in/assets/web_user/images/notices/291094.pdf, checked10December2026. Live operator quote is not verified. Do not apply this price to arbitrary stations outside its scope.
- Engineering factors are declared scenario inputs, not calibrated probabilities or manufacturer guarantees. Measured net already includes regen/style/auxiliary; do not apply them twice. Metered wall kWh already includes charging losses.
- Finance profit consumes energy once; charging purchases remain a separate cash view. Driver-reported amounts/bill photos are unverified reports, not a new actual-amount integration.
- Driver writes require current own asset assignment. Finance reads require current membership; photos are private authenticated endpoints, never public URLs. Idempotency/revisions and scope changes must remain safe.
- Keep every seeded row useful: trip endpoints, map links, complete energy components, both cost sources, bill examples, price source dates, fees and ledger reconciliation. Missing real evidence is not permission to manufacture a verified fact.
- Mobile stays paused; no cloud/main/push/deployment/email.

## Review focus

- Regen or losses counted twice when measured/metered data exist.
- Wrong operator/geography/time band or double service/tax; stale and historical tariff provenance.
- Day/trip cash and consumption totals, rounding, battery stock/opening/closing energy, EMI targets and carbon reconcile after changed costs.
- Cross-tenant/driver photo access, malformed/large images, spoofed MIME, stale writes and concurrent revisions.
- Source changes and browser account changes cannot reveal previous photos or mutate read-only finance records.

## Tasks

- [x] 1. Costing engine and public price catalogue. Tests for each energy boundary, factors, time bands, fee arithmetic and applicable region/operator; record source research.
- [x] 2. Private bill-photo evidence and immutable driver charging reports on existing ledgers. Tests own/revoked/foreign scope, dedup/revisions, image validation, estimate-versus-reported separation and day integration.
- [x] 3. Seed v3 coherent20-account workdays and report/photo examples from the same engine. Keep all provider history; test reproducible totals, battery ledger and no duplicate expenses.
- [x] 4. Web driver source-entry page, finance Costs page and daily detail locations/energy/source explanations, photos and CSV. Preserve compact cards/tabs and private download guards. Test/render both flows.
- [x] 5. Fresh whole-change review, appropriate tests/build/browser checks, context/log updates and local commit. No release promotion.

## Execution ledger

Baseline11a208e. Existing finance worktree is clean apart from user handoff. Implement inline for credit efficiency. Ruling: static reviewed official tariff catalogue is used for reliable location/operator/time matching; arbitrary web snippets and Google station discovery do not establish a price. Ruling: driver-entered/photo amounts remain driver-reported; OCR/verified provider settlement are not claimed. Bill-photo amount must be confirmed by the submitting driver. Ruling: complete declared demo assumptions fill the showcase, while real unsupported records require inputs rather than false numbers.


### Final verification and decisions

Task4 implemented and covered by rendered legacy-card/entry initialization tests, source build/types and live API checks. Actual browser/responsive inspection was blocked by the CUA transport and is explicitly unverified; no website screenshot substitute was created. Final reviewer: two Important findings, no Critical or deferred minors. Fixed legacy-stop visibility/immutable-time initialization/CSV retention and out-of-state tariff applicability with RED-to-GREEN tests. Backend645passed/100skipped; frontend180passed; changed-component lint and production build/types passed. Relay manifest regenerated after its coverage test failed; full suite subsequently passed. Live local proxy API verified40cost cards/10private bills/CSV/day arithmetic/driver previews.

Ruling: Use the reviewed official operator tariff catalogue rather than unverified web snippets - repeatable cited pricing; cost if wrong is stale estimates until catalogue review. After applicability review, supported matching is deliberately restricted to central Kochi; other places require a driver report until reviewed sources are added.
Ruling: Driver entry and bill photo remain unverified reports, with a driver-confirmed amount - no OCR or payment-verification claim; cost if wrong is entry errors requiring correction.
Final: fixed hidden legacy stops - test_legacy_completed_stop_is_visible_and_gets_report_without_duplicate_session and rendered-list/entry tests RED-to-GREEN; backend645/645 executed passing,100skipped; frontend180/180.
Final: fixed neighbouring-state tariff acceptance - test_neighbouring_state_cannot_use_kerala_reference_but_manual_report_can RED-to-GREEN; backend645/645 executed passing,100skipped.
Deferred minors: none. Retain current local branch/worktree; no merge, push, deployment, live email or mobile build.
