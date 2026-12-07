# SDD ledger — plan: docs/superpowers/plans/2026-12-07-charging-cost-estimates.md

Base: 480c5bc3eac66ab8a9d54124acf5d7bfea21e9e8. Design/plan commit: 4c33a9f66ef44f275b4d1582e49542d525b633c8.
Existing linked worktree verified; branch codex/charging-cost-estimates. Other worktrees are untouched.
User already delegated implementation without further questions. Scope: location-based charging expense estimates plus optional manual/human corrections across existing three surfaces.

## Rulings
- Use this existing isolated checkout, not another worktree. Existing local demo process/data remain unchanged until a copied fixture is ready.
- Google Places does not supply an EV tariff field. Google Search-grounded tariff discovery must reject unsupported evidence; reviewed geofence/station tariffs are the reliable fallback.
- Preserve existing purchase-vs-consumption accounting and sticky human overrides; add estimated purchase cash-balance fields rather than double-debiting energy.
- Implementers run serially under subagent-driven-development; coordinator commits only task-owned files after reports, then task-scoped reviews. No shared-index races.
- Windows System32 bash cannot resolve Windows script paths. Use C:/Program Files/Git/bin/bash.exe for the skill scripts; no WSL changes.
- Provider terms inspected live: standard Gemini Search grounding forbids the proposed collection/shared-ledger persistence; Places business names/addresses also have storage restrictions. Search extraction stays default-off behind CHARGING_GOOGLE_SEARCH_ENABLED and an explicit rights/display gate. Reviewed station/geofence tariffs provide the automatic estimator; original device/user inputs and Place IDs can be retained. No sandbox iframe rendering of standard grounding output. Provider agent informed; dependent tasks must follow the amended spec.
- Live read-only Cloud Run metadata confirms Maps and Places keys are configured as secret references. GEMINI_API_KEY was not listed in the inspected service environment. No values read/printed or cloud changes made.

## Pre-flight scan
| Tasks | Shared interface/files | Finding/ruling |
|---|---|---|
| 1 self | Provider returns source-backed rates, tests reject unsupported evidence | Consistent; provider does not own financial scope or DB |
| 2 self | Lifecycle, immutable receipt and daily projection | Consistent; provider networking outside asset lock and source/manual precedence required |
| 3 self | Driver commands vs actor/asset/date | Consistent; stable retries and existing queues must be preserved |
| 4 self | Finance read-only, admin publication/corrections | Consistent; Next guide/AGENTS applies |
| 5 self | Integration and isolated demo | Consistent; preserve original demo and state actual Google credential limits |
| 1 → 2 | lookup_charging_price dict | Exact interface in spec; Task 2 must accept unavailable and never assume Maps priceLevel is a price |
| 1 ↔ 2 | config.py/external_context.py | Owner is Task 1 only; Task 2 uses existing settings or provider return values |
| 2 → 3/4 | Shared schemas/routes/daily fields | Spec is single contract; changes require coordinator notice before clients implement |
| 1 → 3/4 | google_search_html | Provider ruling supersedes proposed iframe: reserved/null receipt field, no framing/rendering under standard terms |
| 3 ↔ 4 | Client-owned files only | No file overlap; preserve optional new fields for compatibility |

## Tasks
- Task 1: in progress. BASE 4c33a9f66ef44f275b4d1582e49542d525b633c8.
- Task 2: pending.
- Task 3: pending.
- Task 4: pending.
- Task 5: pending.

Baseline: 70 existing finance backend tests passed (known warnings), 19 mobile tests passed. Logs C:/Users/AJEYA/.codex/tmp/charging-cost-baseline-*-20261207.log. Provider's explicit ledger_eligible flag is required before finance consumes an available external price; raw provider HTML/Places business content is not persisted.

Ruling: Manual cost corrections create/revise one linked FinanceExpense; edits/voids flow through the existing immutable expense ledger. Exclude/re-estimate refuses active payments until explicitly voided. This keeps reported cash consistent without silently dropping payments; a more convenient combined action can be added later.
Ruling: Tariff commands have stable action IDs, optional supersedes_tariff_id and explicit audited retirement, preserving receipts. This prevents duplicate retries from creating ambiguous live tariffs and lets admins correct future matching.

Task 1 review: five Important evidence gaps, three Minors; fix round 1 starting at c6a083e.
Ruling: current Google generated citations cannot independently verify current operator prices. The connector remains financially unavailable/ineligible even under discovery opt-in, and directs to reviewed tariffs. Remove speculative extraction rather than claim price certainty; future approved operator-source work is a real gate. Explicit station identity is required and missing names stay missing. This narrows external capabilities but preserves honest estimates from reviewed station/geofence tariffs.
Task 1 minor (deferred): quota-specific unavailable reason and HTTPX per-operation timeout semantics; resolve if affected by the simplification. Existing suite warnings are pre-existing and not a demonstrated regression.

Task 1: fix round 1/5 (5 addressed, 0 open; commits c6a083e..0d150a3), scoped re-review clean.
Task 1: complete (commits 4c33a9f..0d150a3, review clean). Current provider supports optional station investigation only; no live automatic Google tariff. 42 focused regressions passed after simplification.
Task 2: in progress. BASE 0d150a3. Implementer charging_ledger, astra/high for money/concurrency/lifecycle design.
Baseline website43 tests passed. Original local demo SQLite copied with sqlite3.backup to D:/codex-build/charging-cost-qa-20261207/data/qa.db, preserving6trips/6expenses; original unchanged.

Task2 interface clarification: missing_charging_cost_count is the shared daily/chart/totals count; linked_expense_id is stable expense entry_id. No contract shape change.
Task3 named risk to cover: current DriverActionSheet uses telemetry GPS/SOC without freshness checks. LiveDataContext overlays foreground GPS recorded_at over older vehicle SOC. Charging must not treat fresh GPS as fresh SOC; preserve/check SOC evidence timestamp or omit stale auto-filled SOC, leaving manual kWh optional.

Ruling: no speculative legacy standalone charging backfill; trip-linked historical charges require immutable enrolled-trip binding. Preserve unlinked old payments separately. Primary automatic collection is new completed sessions.
Ruling: add owner_key to receipt view so finance/admin can distinguish historical owners on same asset/day; matches existing daily ownership key. Clients informed before dispatch.
Task2 progress: core lifecycle6 tests green; migration2 tests green; adding stale payment revision/provider race/telemetry tests. energy_kwh convention is purchased/meter across sources.

Integration evidence limit: local docker executable is present but Docker Linux engine pipe is absent; psql is not on PATH. Real PostgreSQL runtime tests are not available locally without starting extra infrastructure. Migration SQLite and PostgreSQL SQL/RLS compilation checks are the current test evidence; do not describe them as live PG concurrency tests.

Task2 integration notes: attributable legacy sessions project virtual revision0 until explicit authorized write. They must match immutable completed finance-bound trip, same driver/user/vehicle and interval; standalone legacy sessions stay unattributed. Driverwrite requires currentenrollment; adminhistoricalmanual allowed. Full backend192 passed with28 newtests; typedOpenAPI finalcheck pending report.

Task2 review at c11c8d9: fourImportant (mixed charging payment/report snapshots, explicitstation geofence mismatch, original paymentID reuse afterrelink, correctedlocation staleefficiency). Fixround1starting. Minorsdeferred: energy_source OpenAPIenum and interval-bounded projectionquery; existingwarningsunchanged. CopiedDB actual0018upgrade preserved6trips/6expenses; localbackend11072 on18096. Driver/admin password-login daily net968 passed; finance role correctly rejects legacylogin (use isolated Google-claim fixture token, no productionauthbypass). QAadmin/viewer addresses corrected only inQA copy to qa-admin@example.com/qa-finance@example.com because EmailStr rejects .test special-use domain.

Independent local HTTP workflow against reviewed headc11c8d9 passed on copiedDB: new synthetic charge2meterkWh @10+2=22, manual25 createsonepayment/replaystable, voidrestores22, stalecommand409, financewrite403, all3roleviews net968 and purchase82/estimatedcash898. Artifacts D:/codex-build/charging-cost-qa-20261207/*-charging.json and verify_charging.py; localaccounts.json contains testtokens (never printed). Source2reviewfixes stillrequired; this is ordinaryflow evidence only.

Task2: fixround1/5 (4addressed,0open; commits c11c8d9..ad3e1d9), scopedre-reviewclean. OpenAPIenumMinorfixed; performancehistoryscanMinor remainsdeferredforfinaltriage.
Task2: complete (commits0d150a3..ad3e1d9,reviewclean).199fullbackendtests. Independent localHTTPworkflow repeated successfullyafterQAbackendrestartatad3e1d9; newownedPID11040.
Task3: inprogress. BASEad3e1d9. Driverimplementercharging_driver,sol/high; sourcesonly,no nativebuild.

Release preparation only: CloudBuild31e9d8fc-d7e7-4dc3-9024-df8211a5c394 regionasia-south1 builds clean backendad3e1d9 to charging-ad3e1d9-20261207; no traffic/schema changes. Vercelconnectorverified liveprojectprj_8NEG3O2xm2yEy95l5crnuiWLdI0Q team_yL8SZ4XsRnUSTEmFovJ7GajZ, domains trickee.co.in/www, latestREADYproductiondpl_9QjDLxSPWERNsoSPnF7Dx3WjNZhN (changed since priorrelease note). CurrentCloudRun remains earnings1205a100percent.
Release design: avoid previousold-alembiccoldstartincident. Before0018advance, deploy oldimage bridge withuvicorn-only startup (sameapp,no migration runner) andverify; then migrationjobnewimage, stagednewruntime(no startupmigrations), verify/promote. Oldbridgeis schema-compatible but financial rollback afternewchargingpayments requirescare/fixforward. No live mutationsbeyondbuild performed yet.

Task3reviewatdda7ec1: CriticaloverlappingLiveDataoldAloadcanoverwriteAuthuserwithBtoken andmis-keycache; Importantdraftscopechecks endbeforeAsyncStorageappend/directflush; ImportantendSOCmaypredatechargestart. Fixround1originalimplementerresumed. Minor signedcoordinateAndroidkeyboarddeferredunlessformaffected. Reporttask-3-review.md hasexactfindings. Task3full32tests/typespassedbeforefix; newregressionsrequired.
Nativepreflight: ADB currentlylistsnodevices (useremulatornotrunning); do notclaimstillopen. RAMfree2.8GBof15.7, JDK/Gradlecache/Dsnapshotavailable; useboundednativebuild andstopownedworkersbeforeemulator. No userprocessesstopped.

CloudBuildcandidateSUCCESS31e9d8fc-d7e7-4dc3-9024-df8211a5c394 at17:49:47UTC: backendad3e1d9 image digestsha256:c6b444854326fd284becc757353c192f9398d68f38c28b24bf9a0eee017e1636. Stillnotdeployed/schemaunchanged.

Task3: fixround1/5 (3Critical/Importantaddressed+keyboardMinor,0open; commitsdda7ec1..179db9c), scopedre-reviewclean. NewMinor: ordinarypollcaninvalidateforegroundGPSfixforsamedriver/vehicle. OutofscopeMinor: existingTripEarningsSheetdoesnotpassqueuepredicate. Bothroutedtofinalbranchreview, notsilentlydropped.
Task3: complete (commitsad3e1d9..179db9c,reviewclean).39mobiletests,TypeScriptpassed. Task4startingBASE179db9c.

Task5packagingprep: mobileversion advanced1.0.11/code12 (mechanicalreleaseidentity,6existingreleaseconfigtests passed). Sourcefinalreviewwillincludeit; no signing/origin change. PreparingphysicalDsnapshotfornativebuild whilewebsiteTask4works ondisjointfiles.

Ruling: publicreceipt sourcefields describeeffectivepricingbasis, originalestimated_amount shownseparately; nevermislabelcurrentsourceasoriginal afterlocationchange. Originalbasis remainsimmutableDBaudit. FullhistoricalsourceUI deferred; ifwrongthiscosts laterread-onlyrevision/sourceexposure, notmoneyloss. Websiteimplementerinformed, noAPIchange.

Nativecandidatebuildrunning session84787 (no-daemon/offline/JDK17/Node24,1024Mheap,Metro1worker) from113byte-matched mobilefiles at243948b; physicalD:/codex-build/finance-net-mobile, manifestinQAfolder. InitialdriftguardwasGitLFversusWindowsCRLF; normalizedcomparisonconfirmedno usercontentdrift beforecopy, thenexactbytecopyverified.
ReleaseDBmetadataonly(no credentialvaluesread): CloudSQL trickee-jaswanth-pilot:asia-southeast1:trickee1; serviceaccounttrickee-backend@trickee-jaswanth-pilot.iam.gserviceaccount.com; DBsecretreftrickee-database-url:latest. MigrationjobmustmountCloudSQL. LiveDBisCloudSQL, not a Supabaseproject; Supabasesecurityguidancewasreadforlegacyrole/RLScompatibility, do notretargetanotherDB viaSupabasetools. ExistingAlembic0018pipelineiscanonical,noSupabaseCLIhistory.

Task4 reviewatc8cfa49:3Important (tariffselectionimplicitlychangesstation; linked-payment/estimatecorrectionsbypassreason; historicaladminrefreshadvertisedbutforbiddensource). Fixround1starting. MinorstationlistingMapslinkroutedfinaltriage.
Ruling: keep current-enrollment requirement for automatic re-estimation, includinghistoricaladminreceipts; preserve historicalmanual/exclude permission. Expose additivecan_estimate capability andhonorit inweb, ratherthaninfercurrentowner frompublicassetdata. Ifwrong, historicalautomaticrecompute requiresa future explicitoriginal-vehicle/calibration policy.
Ruling: expand Task4fixownershiponlyasneeded to sharedbackendcapability/reasonvalidation andmobileformalignment, no parallelimplementers. Human metadata/quantity/tariff changes and linkedpaymentedits/voids requiremeaningfulreason; pureunchangedautomaticrefreshremainsoptional. Preserve oldunlinkedexpense/replay behavior. ReasonAPIchange requiresnativealignmentbeforepackagingclaim.
Browserinspectprovisional: viewerfinancepage renderedchargingdata/zeroReviewbuttons/nohorizontaloverflow. Adminlabelchangedfromoldtext; inspectscriptmustuseactualnewsummarylabel, nottreattestlocator timeoutasproductfailure. Artifacts viewer-dom/charging-desktopPNG available.

Androidcandidate243948b buildSUCCESS15m28,530tasks(36executed/494uptodate), app1.0.11/code12/com.trickeeandroid. Copiedandroid-candidate-243948b.apk; ABIverifierpassedexactARM64/x86_64withHermes/reactnative/reanimated. NotfinalbecauseTask4sharedAPIreasonalignmentmaychangemobile. No emulatorevidenceyet.
IndependentprovisionalwebdesktopQAatc8cfa49: finance/admin1440x1000 renderednewcharginggraphs/receipt/net/cash, viewer0reviewbuttons/admin1, nohorizontaloverflow/noruntimepageerrors. viewer/adminPNG+DOM inQAfolder. Adminsummarynewlabel Reviewdailyearnings,chargingandtripamounts. Need phone+mutation/retryQAafterfix.
Task4 initial69Node/type/lint/webpack35pagespassed; originalfixworkeractive withnarrowcrossbackend/mobileownershipauthorizedabove.

Task4: fixround1/5 (3originalImportant+MapsMinoraddressed,2newImportantopen; commitsc8cfa49..a873177). Newmeterclear/void/newpaymentrevivesoldquantity; omittedcurrencyvsdefaultINRpresencehashcollision. Round2originalimplementerresuming. Currentfullmobile42tests independentlypassed afterround1.
Ruling: retained human input clears/corrections must continue through payment voids. Restore original automatic estimate only while its inputs stillapply; otherwise recompute from valid frozen reviewed basis/current quantities or remainunavailable, keeping original snapshots in immutable history. This refines earlier blanket void-restore wording; ifwrong, void can show a different estimate than before payment, but it cannot revive a quantity the human removed.
Datecontextrolledto2026-12-08Asia/Calcutta; project/QA folder remainsstartdate20261207. Finalreleaseartifactdate20261208. AndroiddemoTodaywillbeemptyforoldDec6/7data; showLast7days/selectedDec7 oradd clearlysynthetic currentdayexamples later, preserving originalsixtrips.
Overlaycandidate017154bd-8d3a-4820-8d0d-295e672b3326 builds a873177 from basec6b4448 image; knownround2backendfixmeansnotreleasecandidate. No trafficschemamutations.

Task4: fixround2/5 (2addressed,0open; commitsa873177..33f04b4), scopedre-reviewclean. StrictUTF8singleapostrophefixed,72websitefulltestsindependentlypassed, webpackrerun session1788pending.
Task4: complete (commits179db9c..33f04b4,reviewclean). Backend209fulltests, mobile42fulltests(independent), web15focused+types/lint passedaftercap/auditfix.
Task5: inprogress. FreshintegrationimplementerwillfixdeferredGPS/tripqueuescopeMobileMinorsand3touchedscreenlintererrors; coordinatorownsRolebrowser/native/releasechecks. No backend/migration/APIchangesintended, so finalbackendcandidatecanbuildinparallel.

Task5 source: fix round1/5 (2 addressed,1 new Important open;366690d..4c81780). Round2/5 (1 addressed,0 open;4c81780..d883ecc), scoped re-review clean. 60 full mobile tests/14 focused, TypeScript passed, changed lint0 errors/10 style warnings. GPS metrics retain same-assignment socket SOC/speed without giving old battery a fresh GPS timestamp. Initial50 tests expanded to60. No money/API schema changes.
Task5 integration: browser desktop/phone flow passed lost-response replay with same actionID, manual27, reason-required linked void restoring22, unavailable location/null then restore, historical refresh disabled/manual allowed, finance read-only, no horizontal overflow or page errors. Expected injected ERR_FAILED separate. Native final packaging/deployment qualification continue after final source review. Backend209/web72 full tests, frontend production webpack35 pages passed. Source tasks complete; final whole-branch review now required.
Ruling: prior user push/deploy authorization persists. Finishing skill's integration menu is unnecessary because user already chose deployment; use reviewed PR/CI/merge and staged runtime rollout without asking again. Existing isolated worktree is preserved for release verification and contains no newly created sibling checkout.

Final review e20c3d9 withheld:1Critical(account remapping leakage),5Important(original amount lineage,historical void recalibration,duplicate charging starts,late linked charge changes priortrip,read-only downgrade during I/O). One consolidated final fix wave will address all six; no live schema/traffic writes. Full report final-review.md. Deferred performance/provider timeout/quota/styles/full historical-source UI accepted for pilot with limits, originalamount defect mustfix. Source finalbuild frozen e20 pending, notreleasequalified.
Ruling: charge start must serialize against existing active sessions and use stable client retry identity; no new financial receipt for a duplicate physical start. If wrong, returning an existing open charge could require the driver to explicitly end/correct an abandoned prior session rather than opening another.
Ruling: preserve first automatic amount/currency and human explanation across later estimate states. Historical corrections may use only applicable frozen evidence when original enrollment is no longer current; new tariff/calibration must remain unavailable. If wrong, historical financial estimates remain incomplete until an explicit policy permits recomputation.
Ruling: final source reviewer deferred report query bounds/provider messaging/styles/full history UI for pilot. Cost if wrong is slower large histories or less precise investigation errors; no invented money. Public high-volume expansion needs query bounding; full source history needs a later read-only audit view.

Final fix wave e20c3d9..6dd3dff: all original6 findings addressed;219 backend/63mobile/72web tests +types +webpack passed. Scoped re-review found3 residualImportant: historical successive corrections back to original location lose frozenbasis; neveraccepted durable offline start reused at later physicalstop; orphan activecharge preventsreassigned account/vehicle starting. No live rollout. First issue incomplete historicalestimate, other2 loadbearing operational recovery.
Ruling: user explicitly requires autonomous implementation without more queries; residual recovery defects are internal, not external blockers. Continue a narrowly specified recovery task and focused review under that authorization. This is an explicit exception to the skill's one-final-fix-wave cap, not a silent parked defect. Cost if wrong: additional implementation/review time and recovery UI; no live promotion until those paths are verified.
Ruling: an unknown pending start needs a read-only reconciliation and explicit driver recovery choice before a later physical stop can reuse old timestamp/GPS/SOC. An admin needs audited cancellation of an orphan open charge, with no inferred purchase/completion or ownership transfer. If wrong, additional recovery controls remain but avoid silent historical relabelling and unavailable-driver deadlocks.
Release preparation: production Android6dd candidate stopped deliberately after recovery requirements changed, to avoid packaging supersededsource. e20candidate had built successfully6m31/530tasks, savedoutsideGit, notqualifiedrelease. Originaldemo/userprocesses untouched. Owned QAemulator was cleanly stopped forRAM; no currentemulatoropenclaim. CloudBuild db369e6e-9b28-4ef6-8e48-1394875a7349 candidate6dd remains buildonly/notfinal. Browser6dd andHTTPflows independentlypassed afterreadiness startupsettled (initial HTTP attempt was tooearly/refused, rerunpassed).
Ruling: cancellation records retain null physical ended_at and a terminal operational context with cancellation timestamp/audit. Old unaware runtime is not a rollback after cancellation or new linked financial writes. Retire incompatible South1 earnings-release/finance-release/charging-bridge public tags when promoting; preserve revisions for evidence, prefer fix-forward with compatible image. Cost if wrong: old tagged rehearsal URLs stop working, while canonical API stayscompatible.
Live inventory read-only: legacy same-name backend in asia-southeast1 shares DBsecretref/CloudSQL, old imagee531394..., FINANCE_ENABLED absent. Its /health alreadyreturns500 beforethisrelease. No changes made to that legacyservice or othergps/chargingpilotservices. Canonical South1 currentlyearnings1205a100%; deploymenttargets onlycanonical. No cross-region rollback tooldruntime.
Recovery task6dd..296b9ab approved: all3 residualImportant addressed, no newCritical/Important.226backend/68mobile/73web tests +types/affectedlint passed. Finalsource reviewclosed. Minor open-admin-list pagination/fullconsole refresh deferredpilot. Cost ifwrong: largerfleet admin latency, notfinancialmisstatement; pagination beforelargerrollout.

Final release qualified: sourcea3 reviewed/CI228 backendgreen, mobile68/web73 unchanged, featuremerge5459b08, CloudRuncharging1208b100%, VercelGvN...READY bothdomains, actualPG all3blockingraces/24lineage andprivatecleanup passed. NativeAPI30passwordlogin/manual25/original22/net968/cash895 verified, visiblewindow124,125. Retryworker15min+forcedschedulerexecutionSucceeded, temporaryjobdeleted. No customer/businessseed.
Ruling: add scoped scheduled recovery for durable pending estimates every15minutes; it is not bill collection. Ifwrong, tunebatch50/frequency forvolume.
Ruling: LinuxCI exposed a real absentcache/earlyhostuptime defect; fixpresenceguard andcovervalidemptycache instead ofhiding thecondition. Ifwrong, an ordinarycachemiss causesoneproviderlookupwithinexistingquota/TTL, not speculativepricing.
Ruling: use the lighter AOSPAPI30emulator fordemo afteractualAndroid37LOW_MEMORY kills; preserveoldAVD/source andpublicqualificationgates. Ifwrong, demonstrationcoversolderAndroid only andcannotqualifyGoogle/16KB/physicaldevice.
