# Charging costs: live release and handoff

Status: implemented, reviewed and deployed. Feature PR11 merged at5459b08; backend sourcea3f285e, image5f841bd11c29e1a849c87d42e37173b82788003c09dc7e69c1dc5acab6cec0f6, CloudRun trickee-backend-charging1208b at100%. Website deployment dpl_GvNUSnxB6Uq2AQGjdgSjXHtNn341 is READY for https://trickee.co.in and https://www.trickee.co.in.

## Behavior

- Completed charging stops use recorded location and reviewed station/area tariffs. Optional meter readings, time-qualified signed charging telemetry, or disclosed battery/SOC assumptions supply quantities. Unknown costs remain unavailable.
- Manual payment entry is optional. Drivers and full admins can correct amounts, financial location and meter readings with a reason. Immutable receipt/payment revisions retain the original automatic amount and currency; payments replace estimates once.
- Daily earnings distinguish consumed work energy from charging purchases. The cash estimate uses purchases instead of consumed energy, preventing double deductions. Existing toll, parking, maintenance and other expenses remain editable.
- Finance users have company-scoped read-only purchase charts, cost/source breakdowns and exports. Admin → Finance management → Charging tariffs publishes/replaces/retires reviewed rates. Admin → Open charging starts cancels abandoned tracking with an audited reason and no invented purchase.
- Driver offline-start recovery first checks the original submission, then offers retry earlier stop/start new here/cancel. Account reassignment, duplicate starts, stale trip links and permission downgrade races are guarded.
- Finance records retain their finance tag and tenant/owner scope. Operational cancellation does not create a financial receipt or expose another account's session to the successor.

## Verified release

228 backend tests passed locally and on Ubuntu/Python3.11 in GitHub run47906063810. Mobile68 and website73 tests passed locally, both TypeScript checks passed, affected lint passed, and the website webpack production build completed35 static pages. CI frontend lint/build and secret checks passed. Baseline style/deprecation warnings remain; these counts describe runner test cases, not physical driving measurements.

Migration0018 ran in CloudSQL through a temporary job while an old-image uvicorn-only bridge served traffic. Actual PostgreSQL checks verified both new tables' RLS, zero PUBLIC/anon/authenticated grants, and the charging expense FK. Customer/business tables were not seeded. Source-checked fixtures ran in private owner-only QA schemas and observed real blocking across separate backend PIDs for competing starts and both cancel/end orders. Historical correction/void restored24 INR. Both temporary schemas were verified absent afterward; the temporary CloudRun job was deleted.

The final runtime was staged healthy at0%, then promoted100%, retaining secrets, identity and CloudSQL attachment. Incompatible earnings-release, finance-release and charging-bridge tags were removed. The retained trickee-charging-cost-retry job runs every15minutes; a forced scheduler invocation succeeded. Its task resolves pending estimates, not bills. Health reports model_ready/finance_enabled true and automatic_bill_collection blocked.

Live desktop/phone checks verified login rendering, unauthenticated finance redirection, no horizontal overflow/runtime page errors, and401 from the new admin charging route through both domains. Authenticated finance/admin workflows used the isolated local fixture; real Google consent is not claimed.

## Android and local demonstration

Internal APK: D:/Trickee-Releases/2026-12-08/Trickee-Driver-1.0.11-arm64-x86_64.apk (SHA2569a59d744b07869707a2a62da2dd74a30cf821a15895350d792cd19d18ec4229d). Version1.0.11/code12, com.trickeeandroid, ARM64/x86_64 including Hermes/Reanimated, signature verified, cleartext disabled, hosted South1 origin. Signing is the existing internal Android Debug identity, not public-store signing.

Local-only demo APK is alongside it: com.trickeeandroid.demo, cleartext only for emulator loopback18096. Production source was restored and all116 snapshot files byte-verified. Mobile and web trees built at296b9ab are identical to the merged feature trees; later changes only fixed backend cache behavior. Packaging proof and SHA256 files record both APKs.

The original six-trip/six-expense demo and loopback18095 remain intact. QA used a copied SQLite database on18096; no demo data went to customer tables. On Android11 emulator5584, real local password login, selected Dec7 earnings and a native payment correction were exercised. Before correction: estimate22, purchases82/cash898. After the synthetic payment25: original22 remains visible, purchases85/cash895, operating net968 unchanged. The emulator is left visible on Daily earnings with the synthetic charging record. Android37 low-memory kills were an emulator resource failure; it was stopped and its data retained.

All release artifacts, screenshots and structured evidence: D:/Trickee-Releases/2026-12-08. Detailed local scripts/logs: D:/codex-build/charging-cost-qa-20261207. Do not print, commit or deploy accounts.json tokens or the isolated runtime.

## Remaining gates and rollback

Real reviewed tariffs must be configured for each station/area. Google Places has no supported tariff field; the connector returns financially unavailable. Automatic permitted operator/Google tariff retrieval and verified bill collection remain pending. Physical telemetry accuracy, real Google consent, public signing and native16KB compliance are separate qualifications. Higher-volume rollout needs bounded historical queries and a paginated open-start listing.

After a linked financial write or cancellation, do not roll back to the pre-feature/bridge backend: it cannot interpret the new ledger and cancellation state. Keep a compatible backend and fix forward; do not downgrade the schema. Frontend rollback must retain that backend. The unrelated legacy AsiaSoutheast1 backend already returned500 before this release and was not changed; canonical clients use South1.

Provider references: https://developers.google.com/maps/documentation/places/web-service/reference/rest/v1/places ; https://developers.google.com/maps/documentation/places/web-service/policies ; https://aistudio.google.com/docs/terms#grounding-with-google-search

## Rulings I made


Chronological coordinator decisions retained from temporary review ledger, including costs if wrong:

1. Reuse isolated checkout and preserve original demo. If wrong, move release work to another checkout; user data remains intact.
2. Reviewed prices only; unsupported Google prices unavailable. If wrong, coverage remains narrower until a permitted verifiable operator connector exists.
3. Human charging payments use immutable expense ledger; active payment must be explicitly voided before exclusion/re-estimation. If wrong, add combined workflow rather than silently delete money.
4. Stable tariff publish/replace/retire actions retain history. If wrong, extra audit fields remain; retries cannot silently create ambiguous prices.
5. No speculative standalone legacy charge attribution; historical trip links require immutable ownership. If wrong, explicit historical reconciliation is needed.
6. Expose original driver owner_key. If wrong, clients carry an extra identifier that prevents ambiguous historical attribution.
7. Effective public pricing source/current basis; original source retained in server audit. If wrong, add read-only revision/source UI; preserve original amount regardless.
8. Historical admin manual/exclude allowed; refresh requires original current enrollment, exposed as can_estimate. If wrong, historical recomputation needs an explicit calibration policy.
9. Reasons for human metadata/payment changes, not unchanged refresh; align shared backend/mobile contracts within client task. If wrong, simplify extra reason step; preserve old unlinked expenses.
10. Input clears/corrections survive void. Restore original automatic amount only if applicable, otherwise applicable frozen evidence or unavailable. If wrong, void can show a different estimate but cannot revive removed inputs.
11. Prior push/deploy authorization persists, no repeated integration approval; preserve checkout through verification. If wrong, release needs Git/runtime rollback using recorded versions.
12. Serialize charging starts/reuse retry identity. If wrong, abandoned open session must be explicitly ended/corrected before starting another.
13. First automatic amount/currency and correction explanation persist across revisions; inactive historical enrollment cannot use new tariff/calibration. If wrong, historical estimates stay incomplete pending policy.
14. Defer query bounding/provider quota-timeout wording/styles/full historical-source UI for pilot. If wrong, large history can be slow or investigation errors less precise; bound queries before higher-volume rollout.

15. Continue targeted recovery qualification after residual load-bearing defects, under the user's autonomous/no-queries instruction. If wrong, this costs extra implementation and review time; no unresolved defect was silently promoted.
16. Reconcile an unknown pending start with an explicit driver choice. Admin cancellation is audited and creates no purchase; physical ended_at stays unknown. If wrong, recovery needs an extra step and older unaware backends cannot serve as rollback.
17. Retire incompatible public legacy revision tags at promotion and fix forward with a compatible backend. If wrong, old rehearsal URLs stop working; the canonical API remains available.
18. PostgreSQL fixtures use source-checked, owner-only temporary schemas, guarded connections and RESTRICT cleanup. If wrong, isolated QA cleanup would need inspection; no customer/business tables are seeded. Both probes verified complete removal.
19. Fix the real cold-host cache defect exposed by Linux CI. If wrong, one ordinary map lookup can occur on a genuine cache miss, within the existing quota and TTL. No pricing eligibility changes.
20. Use a lighter Android11 AOSP demo after the Android37 emulator killed the app for low memory. If wrong, this demo represents an older Android environment; public16KB, Google consent and physical-device qualification remain gates.
21. Defer pagination of the new open-start admin list for the pilot. If wrong, large fleets see admin latency; pagination is required before higher-volume expansion.
22. Recover durable pending estimates every15minutes in a scoped CloudRun job. If wrong, tune batch50/frequency for higher volume; this worker never collects provider bills.
