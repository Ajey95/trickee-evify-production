## EMI demo login - 10 December 2026

Actual app email/password login is available at http://localhost:3000/emi-demo and linked from Login. The dedicated Finance demo account opens the real dashboard with payment examples; it is limited to the two showcase companies, blocked outside explicit local SQLite demo mode, and has no admin/operational authority. Requested Google Finance account also provisioned locally. Browser verified real demo sign-in, member email controls, expanded calculation and CSV download. Backend18focused tests and frontend lint/types passed. See docs/analysis/2026-12-10-emi-demo-login.md. Credentials are outside Git. No live email, production deployment or mobile work.

# Live finance walkthrough - 10 December 2026

Real user Google sign-in now verified through http://localhost:3000/finance (loopback alias to18897, API18896). Use localhost:3000 for real sign-in;127.0.0.1:18897 is not a registered Google origin. Existing public client audience configured locally; auth validation unchanged. User opened real admin Finance, bell, expanded EMI calculation and live CSV downloads. Admin email panel now shows read-only delivery readiness; finance members retain personal opt-in. Provider/scheduler not configured; no email sent. Mobile remains paused. See the dated follow-up in the website handover for exact source, operator and verification details.

# Website complete locally; mobile paused - 9 December 2026

Current handover: `docs/analysis/2026-12-09-website-handover.md`. Canonical worktree remains `.worktrees/finance-partner`, branch `codex/voice-pilot-integration`, baseline 92e797c. Website http://127.0.0.1:18897/finance; backend 18896 uses local showcase SQLite. Source is prepared as a local review checkpoint; no production promotion or real email.

User's latest instruction: finish the website and stop mobile builds. Do not resume native builds/emulator work without a later request. Existing native source/artifacts are preserved; functional mobile acceptance is incomplete.

Website delivered: six-OEM/20-asset history, qualified charts and source explanations; repayment priorities first on home; immutable statement CSV preview/import/correction with due dates, source/formula and owner/follow-up; account/tenant-safe driver and finance reports; expandable bell; historical replay with exit; opt-in self-email implementation. Real lender data is absent, so actual provider financial status stays unknown. Three explicit examples are isolated from provider data. Email provider/scheduling remain unconfigured.

Current proof: backend619passed/100skipped, web165passed, Next16.5.1 build/types passed, focused changed finance-component lint passed, restricted PostgreSQL4passed, two real-local-API browser walkthroughs9+7checks without page errors and inspected axe violations, source controls and20-read local analytics probe. Counts overlap. Actual finance Google SSO and hosted100vehicle qualification are not proven. Final repair reviewer approved finance scope. See execution ledger checkpoint C and handover for artifacts, exact limitations and retry/operator steps.

Source archive984459raw/501506snapshots/482953redeliveries/4178681signalversions; final20-asset publication oem-v1:786d29b2cd0e80b39291bf9b, oem-analytics-v6. File hashes/monotonic packet order verified. Raw data remains outside Git. Exact historical knowledge timing is unverified. Piaggio units and other source semantics remain explicit blockers, not invented values.

Production release gates remain held: org log-sink IAM inventory unavailable (user already said no admin/export); failed preceding hosted load; final hosted security/dependency/CI/served-version checks. Do not merge/push/deploy as a consequence of local website acceptance. The original dirty checkout is untouched.

# Prior voice-pilot release record (historical; not refreshed by this website phase)


Updated9 December2026. Scope: complete the seven internal release tasks; exclude partner onboarding,provider agreements and physical vehicle access. User prioritizes outcome per credit: one agent,focused checks,reuse qualified inputs,no unnecessary confirmation.

## Workspace and publication

Canonical worktree E:/vab-downloads/trickeeomen/trickee-evify-production/.worktrees/finance-partner,branch codex/voice-pilot-integration. DraftPR12: https://github.com/Ajey95/trickee-evify-production/pull/12. Main remainscbc60e8ab14860e278a1239a4f215e060ecf40d2. Leave the original dirty checkout and unrelated files untouched. Current final CI is on the PR; serving application code is pinned todb04b2aa3530860ebabb9da440b315e687870094. Later edits concern CI/tests,bridge export and evidence.

## Completed implementation

GPS destination/cancel/reconnect/expiry and immediate faults withdraw old guidance across web/mobile. Explicit trip destinations/lifecycle survive inference. Both consent/revocation browser failures are fixed. Shared private workspace recovery retains same-owner drafts only after fresh scope; account/scope changes clear handles/facts and prevent late CSV export across accounts. Native expiry resets authentication navigation. TTS obsolete local AGP bootstrap is patched to use the root toolchain.

Auth reads one fresh current user after verified local JWT subject binding. Inference access/model/supervision run as one sequential worker operation. Bounded shared serving processes use pooled AUTH+verified TLS Redis,atomic rolling quotas,namespace isolation,ready/reconnecting listeners and current database scope on delivery. Both pools warm before readiness; shared quota outages return503. Re-prepare replaces unclaimable/attempt-exhausted generations and releases its own tenant slot before admission; the worker two-minute/three-attempt/global queue limits stay intact.

## Verification

Full auth-source630passed,0failure/error/skip (1312.38s). Later focused98inference/safety,48initial serving,31TLS/safety,64journey/ordinary PostgreSQL recovery (73.26s),39quota/finance/safety,15CBC bridge/PostgreSQL (155.63s),and1planner HTTP/real-role case with legacy auth disabled (36.14s) passed. Counts overlap. Current complete CI is authoritative on PRchecks. It now has isolated PostgreSQL/Redis,full pinned CBC history,Ubuntu24.04 browser host,and independent test quotas; production auth/limits are unchanged.

Web163tests/build,actual browser/backend5checks/55requests,15axe/page/viewport cases with0violations/overflow and180keyboard samples passed. Native152tests/25suites,types/dependency checks passed. Internal APK1.0.13/code14: D:/codex-build/voice-pilot-final-20261209/Trickee-1.0.13-internal-release.apk,SHA256dcd905d6980b5a23f96baa08c36238fca72614d97ce008015e87f577ca5261cb. Full release lint/assemble637tasks; installed cold starts1585/1175/1173ms,offline auth,no fatal error. Functional account switch/offline draft/CSV chooser used QA transport; no CSV was sent. Public signing and16KB compatibility remain unqualified.

## Hosted100 result - FAILED

Final run d6c507f890ac4c02a8749ca4b0ae92f8,executionvoice-hosted-load-1209-v89ls. Mumbai4CPU/4Gi API,4processes/one replica;4CPU/16Gi SQL;isolated AUTH/TLS Redis. Per-process8HTTP admissions,3decision workers,6decision slots. Normal synthetic HTTP login; load client has no DB URL or signer. Reached100native-ready,100driver+5fleet subscriptions,300second nominal phase,then99reconnected. Fault10/10 accepted422and delivered,p95=736.399ms. Cancel503unconfirmed.18107errors,9733missed arrivals,missing accepted updates353nominal+6reconnect,0positive routes and0unsafe observed. Client nominal decisionp90/p95=2404.394/12253.655ms,status2776.471/15012.738ms,ingestp95=8131.266ms,updatep95=1147.389ms. Reconnect updatep95=7346.788ms. No load pass or production readiness claim.

Earlier failures remain retained. Source client SHA82ddbe9f2a44d3d7c16dab50b5cedd5a99b3df427f240850e9a303b28ff26e07; committed source matches after newline normalization. Retries preserve all failures,source cadence5s and one-second reconnect cohort. Full summary/raw hashes in docs/qualification/2026-12-09/hosted-final-summary.json.

## Images and security

API0bdd4d8a6e64a5da4ff36452d87cd5fc9e5ff3bbd686bd69d089c9f622b9ed35,source db04b2a,archivef7563edf82d7546eb80fe9b782291498f1fc8d65c0808d1d358b5f959ed7a3dd. Runtime/model/admission builded4ad27e-cc91-4f35-af3a-2209d7a6a863 and exact scan4ce1da53-1e24-4075-ba83-338356ca1e6a succeeded:87findings,5HIGH/3MEDIUM/45LOW/34MINIMAL,0fixable. Bridge0aa13155775614bb08a65647ba6940d63dac4d3754466bef1a2526cee387b4f9 and worker536541f1d77f0bd6cb3e3ed4a66787900daaa79ccabb4a5ca73247ff5e6baa24 remain unchanged. Worker0CRITICAL/HIGH;158lower-severity occurrences. Conditional dispositions and actual Docker-probe versus Cloud Run boundaries: Trickee/analysis/voice_release_security_20261209.md. No scan-clean claim.

## Cleanup and preserved production

Live readback verified0owned QA services,jobs,SQL,Redis,secrets,SAs,bucket/direct project grants; source-secret temporary accessor removed.73objects/91790184bytes retained with matching CRC/size in gs://trickee-jaswanth-pilot_cloudbuild/voice-final-20261209/qa-archive-final/. Local evidence D:/codex-build/voice-pilot-final-20261209; inventory and deletion/readback scripts retained there. Task-owned emulator,local API/Metro/Next and test containers are stopped. Existing user containers,shared trickee-pilot-redis and trickee-pilot-vpc are preserved.

Production SQLtrickee1 is runnable; backup1796791021311 remainsSUCCESSFUL. India trickee-backend-charging1208b and Singapore trickee-backend-00012-lbq retain100%traffic. Production schema/credentials and web promotion are unchanged by this work. Cloud restore0018->0027 kept counts; its17finance tables were empty,with populated-ledger proof provided by separate PostgreSQL tests.

## Remaining gates and next action

Do not promote this branch as100-vehicle ready. Profile/reduce DB,worker and push contention and requalify unchanged client SLO/coverage/cancel controls. Owned QA infrastructure and credentials are deleted; any retest needs a new bounded synthetic stack,not stale secret refs.

Organization153384967636 denies logging.sinks.list to the current account; user confirms admin inventory/access unavailable. Verify all applicable sinks/copies,including Vercel proxy URLs,before private sharing/query compatibility promotion. Keep query tickets disabled until proven. After gates pass: control legacy main trigger4a642a8e-c724-4a60-bf24-a5458b6db429 and automatic Vercel production promotion,bridge/drain old consumers,serialized forward0018->0027 migration,scoped non-owner runtime roles,tagged smoke,traffic switch and actual served-version readbacks. Preserve unrelated workloads and the original dirty checkout. Public road source expires14December2026; never renew it through a build/restart clock.
