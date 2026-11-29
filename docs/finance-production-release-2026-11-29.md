# Finance website release — 29 November 2026 (Asia/Kolkata)

Follow-up from the video rehearsal: fixed finance asset detail navigation for Next 16 by reading `assetId` with the client `useParams` hook. The earlier synchronous page-prop read yielded an undefined asset ID. The production build/typecheck, 43 frontend tests and 8 contracts passed. A production-build browser rehearsal then passed all 20 metric cards, behaviour graphs, coverage-based earnings projection, monthly comparison, insurance/policy/history, review queue and export without page or server errors. The local synthetic fixture was deleted and all 40 database tables verified empty. The recording harness and simulated Google identities remain outside application source; no production fixture data was added.

The user authorized pushing and deploying the finance features, with automatic bill collection kept blocked. Implementation and release tests were pushed to `main` at `1a780c3d0dd32c61c3c9a0b0f3a0db0a7d44698d`; runtime finance integration is `697879a`. This record is a subsequent documentation-only change.

## Deployed services

- Website: https://trickee.co.in and https://www.trickee.co.in.
- Finance onboarding: https://trickee.co.in/finance-access.
- Vercel project: `trickee-evify-live` (`prj_8NEG3O2xm2yEy95l5crnuiWLdI0Q`). Application release deployment `dpl_9AodavoF5wy51oNtyxnNqgEzYmBb` reached READY and received both custom domain aliases at release commit `1a780c3`.
- Backend: Cloud Run `trickee-backend`, project `trickee-jaswanth-pilot`, region `asia-south1`, revision `trickee-backend-finance1129b`, verified at 100% traffic.
- Image digest: `asia-south1-docker.pkg.dev/trickee-jaswanth-pilot/trickee/trickee-backend@sha256:2c1b5f17b8dd5a0dbf1e091c85d949de00d22066466f0eb3c03d4c76e412c334`.
- Cloud Build: `edca513b-0140-48aa-a565-dfa61a7ec824`, SUCCESS.
- Existing Cloud SQL connection, secrets, service identity, resources and production backend proxy were preserved. Set only `FINANCE_ENABLED=true` and `DEMO_SEED=false`; legacy authentication remains false.

## Verification

- Backend: 113 tests passed, including native Google pending-request → selected-company approval → Google session → scoped portfolio access → operational denial → refresh.
- Website: 43 tests and 8 contract checks passed. Node 24 production build/typecheck passed.
- New revision first started without live traffic. Startup ran additive migration `0015_account_access -> 0016_finance_workspace`; demo seeding was skipped. The first staged attempt rejected a malformed environment boolean before migration; a correctly quoted deployment command resolved it. The failed revision received no live traffic.
- Read-only PostgreSQL check execution `finance-release-schema-check-vlldr` succeeded: migration head `0016_finance_workspace`, all 11 finance tables present with RLS enabled, zero public grants and zero direct anon/authenticated grants. The temporary check job was deleted afterward. This checks installed DDL/privileges; it is not a production concurrency/load certification.
- Staged and public backend `/health` returned 200, model ready, finance enabled and `automatic_bill_collection: blocked`. Signup options returned 200; unauthenticated account, finance partner and finance admin membership reads returned 401.
- Both custom domains returned 200 for `/finance-access`, 200 for proxied signup options and 401 for proxied finance reads.
- Live Chromium checks passed at 1440×1000 and 390×844: meaningful finance form, Google button rendered, editable company/name fields, no page exceptions/framework overlay/horizontal overflow, and navigation back to login worked. No access request or customer data was submitted by these checks.
- Browser plugin was unavailable; regular installed Playwright was used. Screenshots and temporary probes are outside the repository under `C:/Users/AJEYA/.codex/tmp/trickee-finance-release-20261129/`.

## Product boundaries and pending inputs

Automatic bill retrieval remains BLOCKED: no provider adapter is selected, the worker entry point supplies `connector=None`, and no collection worker was deployed. The durable trip-end event and documented manual amounts are available. No live bill amounts, customer finance telemetry or insurer pricing rules were fabricated/imported.

The website uses production native Google Identity sign-in and rotating refresh sessions. Admin approval and company membership are required. Real user Google consent was not exercised during automated release checks; verified-token approval/session behavior is covered by regression tests. Existing production mobile actions were preserved; the original finance branch's driver declaration screen is not an Android release.

Real finance feeds, insurer-supplied rules/prices and the bill/payout provider remain external inputs. Missing metrics and unsupported earnings projections remain unavailable until evidence is supplied.

## Rollback

Disable finance via `FINANCE_ENABLED=false` if needed, or route Cloud Run traffic to previous revision `trickee-backend-00007-jgj`. Keep the additive finance tables and audit evidence; do not downgrade/drop financial records as an application rollback. Vercel's previous production deployment is `dpl_4Lefz4Lp8c3arMMbNDmWvGntkyHL` at `055c600`.

There is no automatic bill collector to stop. Keep it undeployed until a provider contract and implementation are separately authorized and verified.
