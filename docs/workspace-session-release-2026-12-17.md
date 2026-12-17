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

Final live release evidence is appended after deployment; no completion is implied by these pre-release results.
