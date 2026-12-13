# Fleet production release — 13 December 2026

## Production result

Deployed branch `codex/fleet-production-1213`, application source **1608927c8ea8f8731ab8407e29c56b5bd078cdb1**. Vercel `dpl_GiwCyuS6PYRRwAc6UFeRwFxb8ys9` is READY on both `trickee.co.in` and `www.trickee.co.in`. Backend `trickee-backend-fleetfinal1213` receives 100% traffic, image digest `b776db9fe5fe212b5e7a90455d1efb3775288f2f4274ced54690233e6fe49516`. Subsequent documentation/build-helper commits do not imply another runtime image.

All ten pending Fleet commits are included: 4454f33 charging grouping; dd063db Decisions evidence; 4ce9ef0 road routes/departure/reroute; ec93d73 full-day schedules; a8b2d7c Reports/Scorecards/Impact; 5c9105f categorized activity/history; 14d5912 detailed alerts; 5f6a83a marked fault example/charger candidates; aa4355f provider Data Quality; 9f47130 odometer coverage. The existing five pure Finance commits remain. Unrelated dirty mobile/voice worktrees were untouched.

Private router `trickee-road-routing-00001-w9r` is READY at `https://trickee-road-routing-pylmkxap6a-el.a.run.app`, image digest `583a4b5ae46c3b5a5147646a379b8da2f7cc73b724147cc7f7fb8888040d783e`. It uses 2 CPU / 8 GiB, min 1 / max 2, concurrency 16, MLD memory mapping. Only the backend identity can invoke it; anonymous requests were rejected. No public demonstration endpoint or user login token is used. All 55 existing backend environment settings and all 186 API paths/methods were preserved. Five routing/read-only evidence settings were added. Backend service-level min 1 (existing max 3) now reduces scale-to-zero delays. Warm capacity incurs ongoing charges.

### Preservation and automated/cloud evidence

- All nine Finance before/after table fingerprints match: 20 assets, 57 batches, 3,874 daily metrics, 6,040 earnings rows; the other five checked tables remain empty. Total 9,991 rows unchanged. No financial revision activation, payment rewrite, migration or reseed.
- All six original Parquet SHA256, sizes and modification timestamps match before/after. Active financial revision remains `dataset-activity-v2`; read-only source bindings cover all 20 accounts without DB writes.
- Final backend **537 passed / one existing PostgreSQL fixture skipped**; frontend **85 general + 89 Fleet checks passed as run**; TypeScript, targeted lint and hosted Next.js 16.3.3 build passed. Six binding tests cover identity/isolation/relink withdrawal. No dependency upgrades or training.
- Actual read-only cloud reconciliation: 20 vehicles / six OEMs / 840 days / 20 qualified source bindings / 10 supported charging mappings; reconciled ledger, zero new or dirty rows. Candidate health 200; unauthenticated dataset 401.
- Private router accepted backend identity and rejected unsupported endpoints. Noida: 13.492 km / 17.705 min / 13 geometry points. Surat: 8.456 km / 10.462 min / 20 points and two alternatives. Kochi: 7.466 km / 11.625 min / 24 points. Provider checks took 2.99–4.67 seconds.

### Rendered production verification

Normal signed-in work-account browser; no token minting/injection or authentication bypass. Finance portfolio amounts match the prior release. Fleet overview all 20 vehicles, vehicle forecast, trips, Live Map, Assistant controls, Decisions, Route Intel, seven-day plan, Daily Impact, Scorecards, Reports, Alerts and Data Quality rendered.

- Route Intel visually plots actual road geometry. First endpoint pair: 13.49 km, 17.7 min, 0.80 kWh and 51.6% estimated arrival SOC; arrival 14 December 10:00 IST with 10min buffer gives 09:32 departure. A single-route refresh explicitly says no alternative.
- Changed endpoints scored in **6,081 ms** through the live page: alternatives 15.86 km / 17.3 min and 16.33 km / 17.4 min. Selecting the second updates map and battery values; adding 30min delay returns the genuinely different route. Earlier score/reroute backend logs: HTTP 200 in 1.6–1.8 seconds. Final console errors: none.
- Reports closing counts for 6 December: 3 low / 3 medium / 14 high; 14 recorded / six estimated closes. Breakdown opens; chart zoom/export controls remain. Seven-day charging stays separate: 256 observed starts / 116 estimated sessions, coverage 10/20.
- Decisions shows distinct stationary timestamps/durations with evidence labels. Montra selection: 59 observed starts / 33 estimated sessions; history shows `vehicle_status=Charging`, first/last observation, sample counts, actual gaps, 180s rule, incomplete physical boundaries and IST start dates. No dispatch/customer/payment/outcome is invented.
- Impact: recorded charging 1,787.82min, modelled charging 1,206min and inferred stationary 5,834.41min remain separate; unknown recorded waiting stays unavailable. No time-saved or message-compliance claim.
- Scorecards: rendered vertical scroll container 461px high and sticky header; pace factors vary (1.800, 1.575, 0.719 examples).
- Seven-day plan has one model/number selector, complete 24h bands, hourly SOC and carry; selected Sunday retains zero driving. Energy-limited weekdays show Needs review. No planning snapshot was saved.
- Provider Data Quality and odometer coverage render. Mahindra ckiv000001691 shows recorded 24.5°C but unknown location, preserving its missing GPS evidence. Forecast renders archived model targets separately from estimated inventory. Alerts have distinct source times/reasons; mock charging fault remains explicitly an example. Live Map retains stop/charger/priority controls and published-station evidence. Assistant controls checked without sending/voice actions.

### Limits, cleanup and rollback

One initial Route Intel request displayed Request timed out. Backend logs showed 200 and subsequent changed-point/alternative/reroute checks passed. Exact cause was not established; warm API capacity is configured, but the timeout is not claimed conclusively diagnosed. Normal cloud dataset benchmark: cold 15.187s / warm 4.566s, about 21.5MB full-history JSON. Initial loads can remain noticeable; no all-pages latency/load guarantee.

Actual CSV download events started but saving failed while E: had zero free bytes. No downloaded CSV was parsed/reconciled during this release; export tests passed. Repeat actual download/parse after storage is restored. Unrelated files were not removed to make space.

Road ETA has no live traffic, closure or commercial three-wheeler access guarantee. Source geography remains unconfirmed. Battery figures are planning estimates, not driving approval. Charging status does not prove electricity purchase, payment or recommendation compliance. Unsupported OEM mappings remain unavailable. Hosted load, email/notification sending, training and APK publication remain paused.

Temporary builder VM/auto-delete disk, isolated subnet/network, unused builder identity and one-off verification job were deleted. Serving infrastructure, immutable source bucket and images remain. Existing authorized build identity was reused without broadening permissions.

Rollback backend: `gcloud run services update-traffic trickee-backend --project=trickee-jaswanth-pilot --region=asia-south1 --to-revisions=trickee-backend-financescroll1213=100`. Restore Vercel deployment `dpl_8yAJgGkKhnsRUEQ82pab614HrMhR` (source ed4a0aefec5d2cd336fa0808e91f4fb8d5cfe71e) through production rollback. Do not restore/reseed financial records. Review minimum-capacity cost settings separately if reverting infrastructure.

Private QA evidence: `C:/Users/AJEYA/.codex/qa/fleet-production-1213` (signatures, hashes, build/config/read-only results and test logs; no credentials committed).

## Earlier rollout checkpoints (superseded by production result above)

User authorized production road routing and deployment of all pending Fleet work, preserving every existing feature and financial data. Source branch starts at codex/alerts-evidence-1213 / 2c8d355; current production rollback is Vercel dpl_8yAJgGkKhnsRUEQ82pab614HrMhR / application ed4a0ae and Cloud Run trickee-backend-financescroll1213.

Scope includes road Route Intel/departure/reroute; full-day seven-day schedules; recorded versus estimated charging; categorized waits and activity history; SOC reports; scorecard scrolling/pace factors; Daily Impact evidence; detailed alerts and marked fault example; provider Data Quality and odometer coverage. The five integrated Finance commits remain.

Routing uses a private, IAM-authenticated OSRM service with an India OpenStreetMap extract and the existing OSM map interface. The release must not use the public demonstration server. Generic motor-vehicle road profiles do not certify three-wheeler/commercial access, live traffic, closures or vehicle safety. Requests remain bounded; missing/no road results remain explicit. The routing container/OSM snapshot will be pinned after build.

Production's active financial revision remains dataset-activity-v2. Fleet provider views use an immutable read-only deployment binding tied to the 20 existing account/company/vehicle/source-history identities plus source archive/index hashes. This adds recorded observations without activating recorded-distance-v3 financially, reseeding, changing assets, rewriting payments or recalculating stored cash records. Existing database-bound source revisions retain priority. Unbound accounts and changed source identities cannot reuse this evidence. Original observation/cutoff times remain separate from bundle processing.

Validation checkpoints: 530 backend baseline passed / one existing PostgreSQL fixture skipped; 537 final backend passed / one existing fixture skipped; 65 affected checks passed (overlap); 85 general and 89 Fleet frontend passed; TypeScript and targeted lint passed (two existing cleanup-ref warnings). Six original Parquet SHA256/timestamps match; all 20 cloud account bindings validate. Before fingerprints cover nine Finance tables and will be compared after deployment. Backend image overlays the exact existing production image and must preserve all 186 existing API paths. Builds and actual staged/live validation are pending. Hosted load, email sending, model training and APK releases remain paused.

Routing source: immutable Geofabrik india-261212.osm.pbf, 1,722,146,008 bytes, MD5 c912268c0d01b8a3fa4a7b53ccad16d3. Official OSRM v26.6.0-amd64-debian is pinned to sha256:86140c634512916259f51e59587d9ef828e5551fe4a893a1115d71069cf82775; its --mmap option passed the cloud preflight. Full-India indexing exceeded the standard build worker memory (exit 137), so a bounded temporary 128 GiB builder is prepared. The current deployer cannot grant repository IAM roles; the existing authorized build identity already has image-write access and is reused without broadening its permissions. Application publication remains gated on successful index, read-only cloud reconciliation and live UI checks.

Defect-focused self-review strengthened read-only source activation to include the operational vehicle link as well as account, company, external vehicle, provider and source-history digest. A relink now withdraws the projection; manual financial terms remain outside that binding. The extra regression case passed in the full 537-test backend run. Final binding SHA256 is bbdcf1082f138507355c46588cf309aa2c346b933491d7e09ed1d7a2660859b2; original evidence revision remains unchanged.
