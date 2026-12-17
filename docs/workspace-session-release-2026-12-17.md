# PR #45 workspace session release

Authorized scope: merge PR #45 into `codex/fleet-hourly-activity-1214`, qualify login and full-admin dashboard activity, apply migration `0020_workspace_sessions`, then deploy. Existing financial records, calculations, roles, memberships, datasets and features are protected.

## Pre-release qualification

- Original production backend: `trickee-backend-fleet1215c`, immutable image digest `fcf998439bb0a5d32f5329c38999fc2b4843573ab01e628178a03d9352110925`. Frontend: `dpl_2s9r7p5HgYpTVmGsXa22rL7qNmnz`, source `ea1715f`.
- Production Alembic version was `0019_finance_report_preferences`. Migration adds only a session table, nullable refresh-session link, indexes and foreign keys. No seeder or financial migration is run.
- Cloud SQL backup `1797493928744` completed successfully. A separate compressed logical snapshot was restored into disposable PostgreSQL 16; all 24 protected table fingerprints matched, including 19 Finance tables / 9,992 rows. Existing refresh rows: 94 at snapshot time. Restored snapshot upgrade and repeat upgrade passed; isolated migration upgrade/downgrade passed.
- Backend baseline: 601 passed, one existing skip. Added secure-cookie/expiry and already-open WebSocket replacement regressions: 11 authentication tests passed. Cookie/session replacement, independent browsers, refresh rotation, old refresh migration, logout, invalid activity fields, idle exclusion and full-admin restrictions are covered.
- Frontend baseline: 224 passed, three public-page checks failed because the local Turbopack server could not resolve junctioned dependencies. The existing PR preview build is READY. Added mounted component tests cover focused/hidden state, navigation, account withdrawal, private uncached admin requests, retry, IST display and dialog close. Thirteen focused auth/activity frontend checks passed. Changed-source lint has zero errors and one existing unused-variable warning; source TypeScript passed.
- A concurrent socket regression uses separate SQLite connections: an in-memory StaticPool shares one connection and cannot model concurrent HTTP/socket transactions correctly.

## Deployment and recovery gates

1. Build from the retained immutable production runtime, overlay only PR application files and migrations, and require all retained API paths plus the two new activity endpoints to import under the pinned runtime.
2. Apply `alembic upgrade 0020_workspace_sessions` with a five-second lock timeout and sixty-second statement timeout. Compare protected table fingerprints before/after. Do not stamp, reseed or run unrelated migrations.
3. Stage a Cloud Run revision with zero production traffic, preserving existing environment, secrets, service identity, resources, Cloud SQL attachment and limits. Verify health and authentication rejection before traffic promotion.
4. Release the exact merged source to the existing Vercel project and verify both production domains, real Google login, visible tracking and role restrictions. Record observed limitations honestly.
5. If qualification fails, retain/revert traffic to `trickee-backend-fleet1215c` and restore the prior Vercel deployment. The additive session migration can remain: old code ignores the new table/nullable column. Do not drop recorded activity or restore the entire financial database merely to roll back application code. Backups are for a separately reviewed data-recovery incident.

## Boundaries

- Device scope means one cookie-bearing browser profile, not a physical-device identity. Clearing cookies or using another profile creates another identity. Existing JWTs without a session ID retain their original expiry; old refresh tokens acquire tracking on rotation.
- Usage measures server-timed focused intervals reported by the browser, not proof of attention, productivity or GPS movement. Concurrent devices can contribute overlapping time. Idle gaps over sixty seconds are excluded; session duration includes idle time.
- Only full administrators can read another user's history. No raw query strings, typed content, device cookie secret or bearer tokens are returned. History detail contains the latest twenty sessions; aggregate totals currently scan that user's history. Consider database aggregation if history volume grows materially.
- Local generated-cache cleanup was automatically rejected; the cache was left intact. No dependency upgrade or security setting change was used to bypass that restriction.

## Observed production release

PR #45 was merged into `codex/fleet-hourly-activity-1214` as `c7e0fe87c017181a650816c6c29ed5cc4267e266`. Cloud Build `52b4cbd7-4249-4d32-b8b2-fe35789dd877` passed the pinned-runtime import/route gate and twelve auth/migration tests. Backend `trickee-backend-sessions1217a`, digest `06323851b20c7f6dd1a8ae8fb4d4cc45bc6abe6915eebda00abc265187120075`, serves 100% of production traffic. The staged service-spec comparison preserved all sixty environment entries and every runtime setting except the intended image. All 200 prior API paths remain; the new total is 202.

Migration `0020_workspace_sessions` completed on production after backup/restore qualification. All 24 protected table fingerprints still match, including 19 Finance tables / 9,992 rows, users, access requests, fleets, drivers and vehicles. No financial-service, financial-page, financial-model or dependency changes exist between the previously deployed application and this merge. The migration did not reseed or change financial terms.

Vercel production deployment `dpl_631RqurFNfyErsm9FcePMc9F1KmY` is READY with both `trickee.co.in` and `www.trickee.co.in`, built from the exact merge commit. The complete 229 frontend tests pass when the public-page tests use the deployed application through `TEST_BASE_URL`; this resolves the three local-server qualification failures without deleting the denied cache or changing dependencies. TypeScript passed; changed-source lint has zero errors and the pre-existing warning noted above.

Actual browser validation used normal Google sign-in for an existing Fleet account. The production session recorded one Fleet visit / 47 seconds, one Finance visit / 12 seconds and one Reports visit / 58 seconds during this check, then recorded `reason=logout`, an end time and no current dashboard after the actual Sign out action. These are a sampled QA session, not guaranteed duration measurements for every browser. The new table and real foreground heartbeats were independently checked through a read-only database connection. No production token was fabricated.

The Fleet overview rendered all twenty vehicles; Finance rendered all twenty accounts and six OEMs, including overdue ₹1,44,041.57 / nine accounts, due today ₹19,478.74 / two, next seven days ₹54,348.45 / four and payments received ₹70,812.97 / eight. Reports rendered the retained categorized stationary tables. No application errors appeared in the inspected console; one browser-extension message-channel error was present during the earlier Google popup. Initial archival Fleet loading was slow before and after the change; this release does not claim to solve that pre-existing cold-load behavior.

The restored PostgreSQL snapshot additionally passed login replacement, rejection of the replaced access and refresh tokens, full-admin history reads, Fleet-user denial, uncached history, unknown-user 404, Finance portfolio access and logout. Google's verifier was substituted only in that isolated process. Mounted UI tests cover the activity dialog and focus/navigation lifecycle.

**Remaining external check:** the production full-admin Google account requests a fresh password. The live admin dialog cannot be claimed as browser-verified until the account owner completes normal Google reauthentication. Its authorization, calculations and mounted UI are covered by the tests above. No permissions or Google protections were weakened to complete this step.

Structured release evidence: `docs/qualification/2026-12-17/workspace-sessions.json`. Private snapshot, protected-table fingerprints and detailed logs remain outside the repository. The earlier local worktree and its uncommitted documentation/Next.js-generated guidance were preserved.
