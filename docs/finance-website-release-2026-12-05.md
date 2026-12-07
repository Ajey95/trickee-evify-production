# Finance net earnings website release — 2026-12-05

## Live release

- Website: https://trickee.co.in and https://www.trickee.co.in. Finance daily earnings: `/finance/earnings`; administrator controls: `/admin#finance-management`.
- Application merge: `9ad676d4b570459711d774ce7ef68a25dd832ac8`, PR https://github.com/Ajey95/trickee-evify-production/pull/9. Both production Vercel projects built successfully; the custom domains belong to `trickee-evify-live`.
- Custom-domain deployment: `dpl_5e1EQcTSsUfAPrPmJmxCyHkE6ASq`, READY, with both aliases verified.
- Backend: Cloud Run `trickee-backend`, project `trickee-jaswanth-pilot`, region `asia-south1`; revision `trickee-backend-earnings1205a` serving 100% of normal traffic.
- Backend image: `asia-south1-docker.pkg.dev/trickee-jaswanth-pilot/trickee/trickee-backend@sha256:25e0cc890a86577b7405d8511d0616ec2b153d192f2d183236f4eef9d2f6f9b1`.
- Successful Cloud Build: `c650d995-e52a-4787-bc4e-0e2155163f67`. Backend runtime source is feature commit `103da89`; later changes only correct website lint, its test module and CI Node version. Backend source equality was verified before release.

## Verification

The release includes manual trip earnings, reviewed locality estimates, work expenses, daily operating take-home, graphs, efficiency, source labels, CSV, admin rate publishing/assignment and correction/day review. Existing Google sign-in, approval/company scopes and historical evidence remain in place.

- 147 backend tests and migration sanity passed on hosted CI. The complete website lint/build and secret/env checks passed with Node 24. Main CI run `47548311261` also passed after merge.
- Website checks: 43 tests, 8 contracts and the converted ESM timezone regression passed. Full local lint/typecheck passed. Both Vercel previews and both production project builds succeeded.
- Native driver source was already checked with 18 tests, TypeScript and a matching-source release JavaScript bundle. This website release does not claim an installed Android package.
- Migration `0016_finance_workspace → 0017_finance_economics` ran on startup. Demo seeding was explicitly skipped. A read-only production check verified all 15 finance tables have RLS, no PUBLIC/direct anon/authenticated grants, valid constraints and the unique outbox owner index. All four new tables had zero rows; no synthetic finance data was seeded.
- Staged and live backend health returned HTTP 200, model ready, finance enabled and `automatic_bill_collection: blocked`. New earnings/rates/admin/mobile paths are present in live OpenAPI. Unauthenticated finance, driver and admin requests returned 401.
- Both custom domains returned 200 for finance onboarding/daily earnings and proxied signup options, and 401 for protected finance reads. Live desktop (1440×1000) and phone (390×844) checks rendered the Google button, exercised onboarding fields without submitting, returned to login, redirected protected pages to login, and verified the live API proxy. No page errors, framework overlay or horizontal overflow occurred.
- Real Google consent, authenticated customer write flows and physical-device behavior were not exercised during live verification. Those role/write flows passed against isolated synthetic fixtures before release; the synthetic records and sessions were cleared.

## Transition incident and rollback limit

While the new revision was staged with zero traffic, its startup advanced the shared database to 0017. The previous revision's startup still ran `alembic upgrade head` using code that only knew 0016, so an old-revision cold start failed with `Can't locate revision identified by 0017_finance_economics`; normal backend/proxy checks briefly returned 503 during the transition. Routing 100% to the already-healthy new revision resolved this, and subsequent live health, onboarding and protected-API checks passed.

Do **not** route normal traffic back to `trickee-backend-finance1129b` unchanged against the new database: its startup migration command is incompatible with the newer head. Do not drop/downgrade financial tables to perform an application rollback. An older application rollback would require an explicitly validated start without the old migration runner, paired with the older website; this was not executed. Future migration releases should stage application startup separately from migration execution and minimize the schema-to-traffic transition. Prefer a verified fix-forward release while preserving financial evidence.

The previous website deployment `dpl_DM8Y4BMKJVowwDR5qzRoqRqUaxZz` remains identifiable, but website-only rollback does not reverse the database migration.

## Boundaries and cleanup

Automatic verified bill retrieval remains blocked; no connector or bill-collection worker was enabled or deployed. Admins must publish/assign real reviewed local fare/energy/benchmark cards. Insurance decisions still need the insurer's documented approval. Android APK packaging remains blocked by the separately documented Gradle repository access issue.

The temporary read-only schema job `earnings-release-schema-check` was deleted after its successful checks. The duplicate build-only main trigger execution `e8c1f5e5-57c2-4118-9838-19143c565b55` was cancelled because the verified backend image was already deployed; that trigger has no Cloud Run deployment step. No production financial rows were deleted, created for demonstration or relabelled. Existing environment/secret references, service identity and resource settings were preserved by the image-only deployment.

Evidence and screenshots: `D:/codex-build/finance-web-release-20261205/`. No credentials or browser authentication state are included in this record. This handoff documentation follows the live application release; it does not represent another runtime change.
