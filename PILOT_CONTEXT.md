# Voice pilot integration - current handoff

Updated9 December2026. This is the current state; earlier chronology is retained in Git and Trickee/analysis/daily_logger.md.

## Scope and workspace

Complete the seven internal review/integration/testing/Android/load/security/release tasks. Partner onboarding,provider agreements and physical vehicle access are excluded. User prioritizes product outcome per credit:one agent,focused checks,reuse existing work,no unnecessary confirmations.

Canonical worktree: E:/vab-downloads/trickeeomen/trickee-evify-production/.worktrees/finance-partner, branch codex/voice-pilot-integration. Leave the original dirty checkout on codex/recover-rohith-mobile-build untouched. Current implementation commita8b87b719da033d09c2ed7f4c485203c97ec0f73. Remote integration branch was verified atcfb2e231b3284f017fc2876a5f8d30644d8f8630;main remainscbc60e8ab14860e278a1239a4f215e060ecf40d2. Legacy main auto-deploy trigger4a642a8e-c724-4a60-bf24-a5458b6db429 must be controlled before a main push.

## Completed implementation and qualification

- GPS destination changes withdraw old authority. Web/mobile use shared safety and journey lifecycle logic; cancellation,reconnect,expiry and fault invalidation fail closed. Native phone GPS uses the five-second road freshness boundary and is not replayed from the offline queue.
- Both screenshot consent/revocation bugs are fixed. Shared private-workspace recovery retains same-owner drafts only after fresh authorization; account/scope changes clear private data and handles. CSV late responses cannot open a share sheet in another account.
- Telemetry inference now leaves an explicitly owned trip destination/lifecycle untouched,including when a newer inferred row exists. Six regressions plus road/supervisor checks passed74 tests.
- Native expiry now hides private tabs and resets root detail history to authentication. TTS4.1.1 obsolete local AGP bootstrap is removed via patch-package; the root AGP is used.
- Backend baseline full run:615 passed,0failed/error/skip. After bounded database admission:129 focused safety/road/auth/telemetry tests passed. Real PowerShell release command checks:6 passed. New auth optimization:91 focused cases passed,then36 auth/key/JWT cases including all five new actor tests passed. The complete auth-source regression passed630 tests with zero failures/errors/skips in1312.38s using isolated local PostgreSQL; the owned container was stopped afterward. Subsequent inference-loop/shared-state changes have separate focused evidence.
- Web:163 tests and production build passed. Actual browser/actual backend:5 checks/55 requests. Axe/responsive/keyboard:15 page/viewport combinations,0violations/overflow,180keyboard samples.
- Android:152 tests/25 suites passed. Internal production-configured release1.0.13/code14 assembled with full lint637 tasks. Installed owned emulator cold starts1585/1175/1173ms; offline authentication and no fatal runtime error verified. Account switching,offline draft recovery and CSV chooser passed separately with QA transport. No data was sent from the chooser. Public signing and16KB native compatibility remain unqualified.

APK: D:/codex-build/voice-pilot-final-20261209/Trickee-1.0.13-internal-release.apk, SHA256dcd905d6980b5a23f96baa08c36238fca72614d97ce008015e87f577ca5261cb. Device/ABI/signature/test boundary receipts are archived in docs/qualification/2026-12-09. Owned emulator and local Metro/Next/API test servers were stopped after evidence capture.

## Hosted results - release held

Evidence root D:/codex-build/voice-pilot-final-20261209. No hosted100 qualification has passed.

- Singapore-authority run677a1c3f18e249e7a496e3be4ef730a5:70 preparations accepted,17 capacity503,13GPS409,8540errors,0native-ready. Earlier failures remain in raw artifacts.
- Reduced run4b301ce59e3e48d9a72f6704dc70a34c:10native-ready,10driver+5fleet subscriptions; no missing accepted updates; update p95~402ms nominal/~560ms reconnect. HTTP capacity/latency and positive-authority coverage failed.
- India-hosted health network floor:relay warm p90=92.595ms versus direct Singapore77.915ms,11warmed samples each. These are diagnostics,not application SLO results.
- Temporary Mumbai restore and restricted copied-role rotation succeeded. First Mumbai run85868b404f944cad989f28be8420b6ae still failed:75preparations accepted,9045errors,0native-ready. SQL CPU peaked~68% of2cores; API CPU peaked~27% of4cores,consistent with a single Python process bottleneck.
- Authentication now avoids a redundant bootstrap lookup/scope transaction for cryptographically verified local subjects. It still reads current user permissions under actor RLS,explicitly bypasses stale ORM snapshots and retains external-provider bootstrap mapping. No identity cache or role claim replaces current database authority.
- Qualified auth image is deployed to Mumbai QA and the next100 run is starting/running. Client-observed gates remain p90<=100ms,p95<=200ms decisions/status;ingest p95<=200ms;capture-to-client p95<=1000ms. No deadline/expiry or failure denominator was weakened.

The bounded QA harness is archived in docs/qualification/2026-12-09/hosted-realtime-load.py. It uses normal synthetic-user HTTP/WS authentication,has no SQL or signing credential,offers100operations/second at100vehicles/five-second cadence,and refuses production origins. Inference waits for matching telemetry acknowledgement; GPS refresh does not add BMS samples. Current Mumbai profile:one4CPU/4GiB authority,ordinary pool15,HTTP admission12/queue64/wait100ms;two finite native worker slots. Reconnect attempts span0.99s. Never treat10vehicles or unavailable-only responses as qualification.

## Artifacts and security

- Current API auth image: asia-south1-docker.pkg.dev/trickee-jaswanth-pilot/trickee/voice-full@sha256:0f5d2a55cd8cd7bbed9eea2bc66a2a8918843fe01b2854ba73533d1b1d3a3952. Sourcea8b87b7, archive18a0e24718829237ba91eb1a44b22c667d8078527892a918ca89a48354c03df1. Buildcc2bcd5b-2b26-4591-80a1-89f7e7153ae3 passed runtime/model/admission checks. Final exact-image scanedab124f-292e-44d7-9af6-fac56c3b532b is pending collection.
- Previous API23a508b9621b134e2062d7438225278eead7ac4de5ab5e240f12d9473b9b3f8f scanned87 findings:5HIGH,3MEDIUM,45LOW,34MINIMAL,0fixable. No scan-clean claim. Bridge0aa13155775614bb08a65647ba6940d63dac4d3754466bef1a2526cee387b4f9 independently scanned.
- Native worker536541f1d77f0bd6cb3e3ed4a66787900daaa79ccabb4a5ca73247ff5e6baa24 passed bounded actual native route replay; scan0CRITICAL/HIGH,148MEDIUM,8LOW,2MINIMAL. Earlier failed startup remains in evidence.
- Digest-specific dispositions and Docker-probe versus actual Cloud Run limits:Trickee/analysis/voice_release_security_20261209.md. Reconcile this report to the final auth digest after scan collection.

## Cloud boundaries and required cleanup

Project trickee-jaswanth-pilot,number397358873357. Production traffic/schema/credentials are unchanged. Preserve production SQLtrickee1 and backup1796791021311. Its tested owned restore was migrated0018->0027 with unchanged existing finance counts; those restored17finance tables were empty,not populated-ledger proof.

Owned QA SQL:trickee-voice-restore-1209 inSingapore and trickee-voice-mumbai-1209 inMumbai. Mumbai was restored from owned QA backup1796810595656. Onlyev_supervisor_demo holds the100synthetic load fixtures. Mumbai API secret refs:api-url4,private-url2,programme-worker-url2,road-worker-url2;settings/load-password refs1. Never print/read credential values into reports.

Mumbai authority:trickee-voice-qa-in-1209,regionasia-south1. Singapore control:trickee-voice-qa-sg-1209. Mumbai worker:voice-hosted-road-in-1209;load jobvoice-hosted-load-1209. Full owned services/jobs/regions/secrets/SAs/bucket inventory: evidence-root/owned-resources.json. Expiry labels do not clean resources. Remove only owned QA resources and temporary source-secret binding after qualification;do not leave the HA restore overnight. Preserve original backup,immutable images and downloaded proofs. Local full-test PG uses a separate labeled auto-removed container on127.0.0.1:55448;do not touch existing containers or port55438.

## Next actions

Collect full backend regression and exact auth-image scan;complete100-vehicle/100-driver-subscription realtime/reconnect/fault/cancel qualification. If capacity still fails,profile the measured bottleneck;do not reduce the workload or substitute server-only timing. Then finish production IAM/logging/bridge/drain/serialized forward migration/scoped-role checks,controlled main integration/push,backend+web deployment and actual served-version verification. Vercel canonical project is trickee-evify-live (trickee.co.in);integration previewcfb2e23 isREADY. No production promotion is recorded. Finish with owned-resource cleanup and a precise handoff.

9 December event-loop finding: the inference route offloaded only the model call while synchronous access/supervision queries still ran on the ASGI loop. A loop-progress regression failed for all3 model outcomes. The entire sequential Session operation now runs in one worker call, preserving scope checks, output withholding and errors. Focused final safety results are pending collection. The auth-only100 run6727b8c95dda4d04956ddaf4eb2ce2db still failed before native preparation; no qualifying result is claimed. Temporary Mumbai QA SQL is being increased to4CPU/16GiB to leave capacity for the complete100-subscription workload. Production is unchanged.

## Shared serving candidate (qualification pending)

Latest100-vehicle Mumbai run166abb1fcbf7440f860b8c234ff718ba failed:8312errors,74/100native prepare acceptances,0native-ready; subscriptions were not reached. Inference loop fix3e6a8a7 had98focused tests passed. Its image91c7da3a289430ecbdbb9956b496b4a559e6db90ed04aec3ffda99a694228787 passed Linux runtime/model/admission checks but failed the100-vehicle gate. Only the owned Mumbai SQL was raised to4CPU/16Gi. Production is unchanged.

Next candidate: at most4processes, pooled Redis, atomic rolling quotas, namespace isolation, fail-closed shared budget outages, subscription readiness/reconnect and fresh delivery-scope checks. Owned local Redis:6new tests passed; initial focused regression48passed; release CLI7cases passed (12combined before final TLS validation case). No hosted success claimed. QA-owned AUTH+TLS Redis trickee-voice-redis-1209 refs voice-final-qa-redis-url:1 and voice-final-qa-redis-ca:1. Preserve existing shared trickee-pilot-vpc connector and trickee-pilot-redis. D:/codex-build/voice-pilot-final-20261209/owned-resources.json tracks cleanup. CLI now updates the exact reviewed sink exclusion while preserving others; production logging is unchanged.

9 December TLS readiness correction: first shared candidatecfa0dfe/imagec474db449e9974b2813b0168d77ab2946a3688a42f3c11ce911e29aa38a7c5f5 passed build/readiness but runa7f9051c63fb4e838972a8828f0f3771 failed its first normal login503, so no vehicle/subscription result exists. A separate actual TLS probe confirmed50ms connect timeout fails (305.36ms elapsed);1s connect timeout succeeded50.8ms. Warming10connections took461.22ms; five subsequent atomic quota checks took3.38-4.21ms. Move handshake work to bounded startup, retain40ms request wait/fail-closed behavior.31focused tests passed. CI now starts its own Redis fixture so shared-state tests run without skips. Final harness requires300s nominal, keeps real fixed cadence, and exits nonzero after publishing failed evidence. Organization153384967636 denied logging.sinks.list; user confirmed organization-admin inventory/access is currently unavailable, so production promotion is externally blocked.

9 December readiness review extended the same verified TLS setup policy to the synchronous live-snapshot pool: four connections are warmed off the event loop, alongside the async request pool, before multi-process readiness. Six actual Redis cases passed again in the CI-shaped environment. The prior async-only warm image305b98974af60cd0a0bd2a737fc807f764cb98d138db478d00b7b519526ead53 built successfully but was not deployed; final candidate includes both pools.
