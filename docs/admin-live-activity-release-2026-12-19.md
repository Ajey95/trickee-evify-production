# PR #46 live administrator activity release

## Scope and source

Authorized: merge PR #46 into `codex/fleet-hourly-activity-1214`, test login and live administrator activity, apply its migration and deploy. Preserve financial calculations, financial records, original data, all existing features and access permissions. Notifications, email, hosted load tests, training and APK releases remain paused.

PR head `f502dce0bb0956e1de0466660ef029743d42d7cb` was merged as `b47bc7b0733f6f86806d02c9f56822f92780e367`. Their trees are identical. Original author commits are `60ebf0b` and `4b7e2f1`; the additional focused correction is `f502dce`. No financial service, financial model, financial page or dependency files changed.

The Admin Console now has a searchable full-admin-only live roster: online/offline, last sign-in in IST, elapsed session time, current page and individual activity history. The roster/detail poll every three seconds without navigation; timers update each second. Existing session usage remains available. Individual page visits begin with new observations after migration; historical aggregate totals are not fabricated into individual visits.

## Correctness review and fixes

- A page transition closed the old visit at the same clock as the new one. Matching only that timestamp marked both as current. Match the page and clock and select only the newest matching visit per session.
- Sessions already open at migration had aggregate usage but never acquired a detailed visit when staying on the same page. Begin detail at the first new observation, retaining previous totals without inventing an earlier start.
- Navigation between different accounts sharing a route template could deliver leave/enter pings out of order. Serialize requests per mounted tracker, discard an obsolete authentication generation and cap queued age at ten seconds. Never include account IDs, query strings or hashes in recorded page names.

Server boundaries require full administrator access for roster and detail; Fleet users and view-only administrators receive 403. Responses are private/no-store. Logout, expired/replaced sessions, refresh revocation, invalid page names and idle gaps retain existing protections. A read-only user may still log out of their own session.

## Qualification before publication

- Original-head backend baseline: 603 passed / one optional PostgreSQL skip. Reproduced two visit-boundary failures before corrections.
- Final complete backend run: 606 passed / one optional PostgreSQL skip / one shared-test-state rate-limit failure in the existing journey query-contract test (429 rather than 422). The unchanged journey suite and strengthened migration test passed in a fresh process, 16 tests. Rate limits and assertions were not weakened.
- Complete frontend suite: 231 passed with unchanged public-page tests pointed at the then-current production site. Source TypeScript passed; lint has zero errors and the existing unused `signal` warning. Both Vercel builds for the qualified head succeeded; the live-project preview is `dpl_5wzzNZCyVCbvmKgPRDngvWZCF686`, source `f502dce`, identical tree to the merge.
- Retained immutable production runtime imports all 202 previous API paths and the new roster endpoint, 203 total; twenty focused tests passed with the optional PostgreSQL case skipped until its separate PostgreSQL gate.
- Actual local full-application UI: full admin roster/detail, three-second refresh, filter retention, independent Fleet login, Reports to Past Trips transition, distinct individual durations, logout/closed history, and restricted administrator visibility/logout passed. This used normal application JWT/session code with an isolated database and test identity verifier, not a real Google identity. A temporary localhost-only fixture was removed and never committed or published.
- Sample rendered Fleet session: Reports 53 seconds plus Past Trips 9 seconds = 62 focused seconds; 67 seconds elapsed session including the initial/non-focused period. After logout, no current page remained. These are sampled test measurements, not guarantees of user attention.
- Production normal Google sign-in for the existing approved Fleet account succeeded before publication; the Fleet overview retained twenty vehicles. Browser-extension body attributes caused local hydration warnings, and extension message-channel errors were observed separately from application activity/API behavior.

## Database and deployment gates

Prior backend: `trickee-backend-sessions1217a`, immutable digest `06323851b20c7f6dd1a8ae8fb4d4cc45bc6abe6915eebda00abc265187120075`. Prior frontend: `dpl_631RqurFNfyErsm9FcePMc9F1KmY`. Baseline migration: `0020_workspace_sessions`. Fresh successful Cloud SQL backup: `1797687399574`.

Protect all 24 baseline tables, including nineteen Finance tables / 9,992 rows, users, access requests, fleets, drivers and vehicles. Also preserve the baseline closed session and aggregate session history. No seeder, financial migration, original-file rewrite or role change is authorized by this release.

1. Restore a fresh read-only production logical snapshot into disposable PostgreSQL 16. Compare protected fingerprints, upgrade to `0021_workspace_visits`, repeat, downgrade to 0020, upgrade again and verify history preservation. Run the PostgreSQL regression and restored-copy API permission/login/activity checks before any production migration.
2. Apply only `alembic upgrade 0021_workspace_visits`, with five-second lock and sixty-second statement timeouts. Reconcile protected fingerprints and prior closed history before/after. This migration adds only `workspace_visits` and its indexes/foreign key.
3. Stage a Cloud Run revision by immutable digest at zero traffic. Preserve the existing runtime specification, all sixty environment entries, secrets, service identity, Cloud SQL attachment, resources and limits. Verify health, authentication rejection and all retained API paths before promotion.
4. Release the exact merged source through the existing Vercel project. Verify READY and both production domains, normal Google login, route transitions and logout against server records. Keep any external reauthentication limitation explicit.

The first two cloud attempts stopped before database access when official proxy container registries rejected the pull. The isolated harness then used the accessible official HTTPS Linux binary in the retained runtime, without altering IAM or production settings. Initial runner failures also exposed a root-owned workspace mount and application-user library isolation. The final harness provides a private application-owned QA directory and runs application checks as the unchanged `appuser`; it does not run the production application as root or change dependencies. Reference: [Cloud SQL Auth Proxy documentation](https://docs.cloud.google.com/sql/docs/postgres/connect-auth-proxy).

Cloud job `b7b82940-67a8-4670-a5cc-2e4a0cab2640` built and retained candidate digest `dc1e94674b9e9a22ebf6e65ebddb806f6ea5b681a8575e0d9f88b4c34eb2b42c`. It passed the fresh snapshot restore, protected fingerprints, upgrade/repeat/downgrade/upgrade preservation and two PostgreSQL regressions, then stopped at the isolated API runner's wrong OS-user library path. Job `26801815-b2c1-49d5-8243-bf419856350b` repeated those successful database gates under the actual application user, then exposed a test-clock attribute shadowing `datetime.now()`. That harness bug was corrected; its exact login, permission, visit-timing, idle, logout and replacement checks passed against disposable local identities before retrying. Job `a56ec8cb-1237-4e82-992f-dc1ed5a2eb1b` repeats all final gates against the same immutable image before any production migration. None of these harness fixes change application source or production configuration.

## Recovery and limits

On application failure, restore backend traffic to `trickee-backend-sessions1217a` and Vercel to `dpl_631RqurFNfyErsm9FcePMc9F1KmY`. The additive visit table can remain; old code ignores it. Do not drop collected history or restore the financial database to reverse application code. A data-recovery incident requires separately reviewed recovery scope.

Focused usage is an estimate from server-timed browser heartbeats, not proof of attention/productivity, vehicle activity or a financial transaction. Pauses over sixty seconds do not receive continuous focused credit. Elapsed sign-in time includes idle time. Different browser profiles/devices may contribute overlapping focused intervals. Individual history is limited to the latest hundred visits; twenty sign-ins plus still-open sessions are returned. Aggregates still scan the user's session history; database aggregation/pagination should be considered as history grows. No hosted scale claim is made.

## Release status

**Deployed on 19 December 2026.** Final qualification job `a56ec8cb-1237-4e82-992f-dc1ed5a2eb1b` is SUCCESS. Under the unchanged application OS user, the fresh restored database passed full-admin roster/detail, Fleet and read-only administrator denial, privacy-safe page validation, individual visit timing/current-page uniqueness, idle exclusion, bearer logout, refresh revocation, browser-session replacement and Finance portfolio access. Financial fingerprints remain unchanged. The Google verifier was substituted only inside that disposable process; no production token was manufactured.

Production migration `0021_workspace_visits` completed after those gates, with all 24 protected fingerprints matching. All six pre-migration session IDs and both then-closed sessions were preserved; the new visit table began with zero rows. No automatic seeder or financial migration ran. The retained Cloud Run command remains `uvicorn app.main:app --host 0.0.0.0 --port 8080`.

Backend `trickee-backend-admin1219a`, digest `dc1e94674b9e9a22ebf6e65ebddb806f6ea5b681a8575e0d9f88b4c34eb2b42c`, was staged with zero traffic and then promoted to 100%. The complete container/runtime specification, sixty environment entries, secrets, identity, Cloud SQL attachment, resources, autoscaling and startup settings match the preceding release. Tagged and production checks returned health 200 and guest/invalid-token authentication 401; all 202 previous paths remain, 203 total.

Vercel production `dpl_9A4bSje1GxBRwEVqSWiSnkxxFioq` is READY on `trickee.co.in` and `www.trickee.co.in`, built from exact merge `b47bc7b`. The three hosted public-page tests passed again against this release.

Post-release normal Google sign-in for the existing approved Fleet account, Fleet, Finance, Reports and Sign out were exercised in the actual hosted browser. Fleet retains twenty vehicles; Finance retains twenty accounts / six OEMs and the preceding headline amounts: overdue ₹1,44,041.57 / nine accounts, due today ₹19,478.74 / two, next seven days ₹54,348.45 / four, payments received ₹70,812.97 / eight. Reports loaded its closing groups (3 low, 3 medium, 14 high; 14 recorded / 6 estimated), charts and categorized stationary history. The low-SOC breakdown control opened; its individual rows were not separately qualified in this session.

The actual production session has one Fleet visit, two Finance visits (including a page reload) and one Reports visit. Stored individual spans and per-page aggregate totals reconcile within 0.01 seconds; logout sets an end, `reason=logout` and no current page. These are sampled focused browser intervals, not proof of productive work. The final read-only production comparison still matches all 24 protected tables, nineteen Finance tables / 9,992 rows and baseline closed history.

**Remaining limitations:** the production full-admin Google chooser stalled, so a signed-in full-admin browser check on the production domain is not claimed. The actual isolated full-app administrator UI and restored PostgreSQL administrator API were tested separately. First Finance navigation temporarily showed no companies; one hard refresh restored the correct portfolio. Its access guard was checked against production (all twenty assets pass), financial/access fingerprints and Finance code are unchanged; the transient initial state is retained as an unresolved loading observation. Initial archival Fleet/Reports loading also remains slow. Inspected post-release console entries were browser-extension message-channel errors; no application endpoint errors appeared there. No production permissions or Google protections were changed to bypass a check.

Structured evidence: `docs/qualification/2026-12-19/admin-live-activity.json`. Detailed private snapshots, credentials-free test scripts, fingerprints and logs remain outside the repository. Original dirty worktrees were preserved. Temporary local sign-in route and preview processes were removed/stopped. Notifications/email, hosted load tests, model training and APK releases remained paused.
