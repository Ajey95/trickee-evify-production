# Frozen SOC5 integration and isolated founder website

Date: 11 December 2026, Asia/Kolkata. The user explicitly requested implementation and cloud deployment for a founder demonstration before 10am. This supersedes the attachment's local-only deployment restriction for the isolated demo. Production forecasting, production data changes, retraining and mobile work remain outside this release.

## Authoritative application and artifacts

Application source: `E:/vab-downloads/trickeeomen/trickee-evify-production/.worktrees/finance-partner`, branch `codex/voice-pilot-integration`. The existing localhost API is launched from its `production/backend`; the running Next development mirror is `D:/codex-build/oem-showcase-web`. Earlier Finance/EMI/insurance changes are in this checkout. Other application copies and the original dirty checkout were not edited. Frontend AGENTS.md requires the installed Next documentation; its standalone output guidance was read before packaging.

The trusted package at `outputs/final-soc-search-20261210/release` was copied, including all checksummed source and weights, to `production/soc-forecast/frozen-release`. All 21 source hashes were verified before copying. The original package, guarded artifact, reports, recipes, weights and archived predictions remain unchanged. The package's original recommendation documents are preserved; the newer `ensemble-versus-guarded-20261210` decision and user attachment select the ensemble as experimental lead, with guarded as comparator.

Lead SHA256: `ccb07f970f4c24e63c9593f191faed2a197a8d6e453e84496871bcc21536ee78`.
Guarded source SHA256: `0cf3d7588139408499bd86e8633529ae9a0079e01769b74a9ad81c3f1bb77f3c`.
Trusted release checksum-manifest SHA256: `4746885a594b0e726b4218d2b3ba8a5fb3247226235cfba4ce774907e8d6750a`.

The guarded prediction is exactly `prior_route(frame, prior_predict(frame, bundle['previous']['previous_artifact'])[0], {}, bundle['previous'])`. It is not the older `previous_artifact` prediction. Protected OEM guarded intervals use their inherited interval; Euler/Mahindra use the current guarded policy's intervals when routed. Ensemble intervals retain the release's own widths. No outputs are averaged across policies or rerouted based on inspected errors.

## Implementation map

- `production/soc-forecast/soc5_worker.py`: trusted manifest/source verification, checksum-checked loader, exact 210-feature order, strict public-input preprocessing, JSA current/power withholding, no numerical fallback, separate lead/comparator inference and empirical intervals. A dedicated subprocess owns PyTorch's four-thread deterministic configuration. Numerical libraries never replace the application's V4.1 runtime.
- `app.py`: default-off service, explicit per-tenant/vehicle profiles, bounded single inference worker, deadlines, no concurrent unbounded inference queue, canonical telemetry receipt, frozen issuance, archived demo bootstrap and controlled-access reads. Lead completion is stored before comparator execution; comparator failure cannot promote a replacement or erase a valid lead. Interrupted comparator completion becomes an explicit error on retry.
- `soc5_store.py`: immutable forecast, observation, completion and versioned score tables. Forecast identity includes tenant, vehicle, issuance, requested horizon and frozen model checksum. The first committed snapshot wins. Later packets and retries cannot revise it. Stored errors/pending results retain the original identity. Application ORM updates/deletes are rejected.
- `soc5_journal.py`: private generation-zero object journal for durable evidence across disposable container restarts. The service account has object create/read/list access, without object overwrite/delete permission. SQLite is restored from immutable journal objects on startup. This reuses managed cloud storage without creating another paid database instance or changing a production schema. Local schema creation is explicit through `migrate_local.py`; the cloud demo builds its disposable isolated schema and restores the journal. The journal is not a general-purpose production database replacement.
- `soc5_metrics.py`: raw, unrounded errors; MAE/RMSE/signed bias; fraction within ±2/±3 SOC points; fleet weighting, OEM macro, OEM/vehicle/horizon/start-SOC strata; same-target paired comparison; opportunity/error/unsupported/label coverage; residual timeline and vehicle-day bootstrap abstention for sparse samples.
- `pilot_tick.py`: deterministic UTC five-minute opportunity issuer for an approved future schedule. No live schedule was activated.
- Backend `app/routers/soc5.py`: Finance membership/asset scoping and separate fleet/vehicle authorization. Finance routes live under `/finance/soc5`, preserving the existing global Finance-only boundary. Caller-supplied tenants are forbidden on operational write bodies. Model keys remain server-side. Main router registration, settings and relay inventory are updated.
- Frontend `components/finance/SocForecast.tsx` and `/finance/soc5`: measured-at-issuance SOC, five-minute predicted SOC, age, target time, consumption arithmetic, explicit archived/experimental/unsupported states, optional pilot comparison, evidence disclosure, CSV, zoomable measured/target scatter points and evaluation/coverage views. Measurements and predictions are plotted at their actual timestamps with no interpolated gap values. A later withdrawn label cannot be displayed as a valid matched target.

## Runtime and data contract

The frozen numerical pins are joblib 1.4.2, numpy 2.4.4, pandas 3.0.2, scikit-learn 1.5.2, scipy 1.17.1, torch 2.14.0 and xgboost 3.0.5. The model container derives from an immutable existing qualified Linux/amd64 Python 3.12 application image, then installs the frozen pins in that separate container. The backend retains its existing numerical packages. Local verification used Python 3.12.1, a documented patch-version deviation from the package's audited Python 3.12.14. Actual cloud startup runs both frozen policies on all 5,032 archived feature cases and fails closed unless every value is within 1e-6 SOC pp and all ±2/±3 classifications are identical. This tests the actual container platform rather than assuming patch/kernel equivalence. The startup check is a parity test on already inspected data, not fresh accuracy evidence.

SOC observations retain event time, actual availability and value. Normalized sensor packets retain channel/value/provisional and both UTC clocks. Live receipt assigns availability at first actual service receipt; clients cannot backdate it. Exact retransmissions retain first receipt. Conflicting SOC identities withhold a prediction; conflicting sensor identities follow the frozen quarantine/missing-value behaviour and are flagged. Missing sensors remain absent/null/NaN through the trained transformation; raw values are not zero-filled. JSA `current_discharge`, `current_magnitude` and `power` are always removed, regardless of a caller flag.

For issue T, only `event_time <= available_at <= T` enters the immutable snapshot. SOC feature history is the actual preceding 60 minutes; sensors retain up to 24 hours and the release's channel-specific freshness/masks. The release's five-minute history and 300-second SOC freshness rules are unchanged. Last valid measured SOC can still be displayed, with timestamp/age, when a forecast is unavailable. Intraday charts label the actual hour/minute rather than repeating the date on every tick. Old measurement context is kept separate from model features. Consumption is starting measured SOC minus target SOC; the elapsed interval includes starting-observation age.

Raw Evify packets are not silently treated as compatible OEM inputs. Existing ingestion, V4.1/GPS inference, physical capacity and safety routes remain separate. The normalized SOC endpoint requires an approved live profile with exact channel units, OEM, mapping/profile version, live-verification flag, frozen-at time, evaluation start and 300-second cadence. There are currently **no verified live profiles**. Piaggio and unknown profiles remain unsupported. No Evify capacity, current sign, SOH or temperature defaults enter the new model.

## Demo evidence versus prospective evaluation

The founder demo uses deterministic first archived origins for all 16 SOC-covered vehicles, including Euler vehicle 3338. Their real archived histories and availability clocks are preserved. They are replayed now, with current ledger creation times and explicit `archived_replay` mode; this does not pretend the historical packets first arrived in today's service before their historical issuance. Labels are independently read from the source BMS archive and appended only after forecasts are committed. All four Piaggio vehicles remain visible in the 20-vehicle inventory as unsupported. They are not given fabricated SOC or labels.

The 16-case replay is an integration sample, not a replacement for the 5,032-case historical benchmark. The first hosted sample had MAE 0.5002 pp, RMSE 0.7611 pp, bias -0.4075 pp, 15/16 within ±2 and 16/16 within ±3. Scored coverage is 16/20 when unsupported inventory is included. This sample's 93.75% is shown honestly. Its small size does not establish performance, and no prospective goal is declared achieved. Original benchmark results and limitations remain in the preserved reports.

For a future approved pilot, freeze the artifact, profile mappings/units, tenant/vehicle allowlist, evaluation start, cadence and matching rules before collecting data. Each live issue follows the UTC five-minute grid. Retry the same issuance/ID, even after a timeout. A missed scheduled opportunity remains in the operational denominator; do not choose a new issue time after seeing errors. Tick/scheduler activation needs a separate approved live profile and period; none is enabled by this deployment.

Truth is the first unambiguous independent BMS observation with event time in the closed `[target_at, target_at+30 seconds]` window. There is no interpolation or nearest observation outside the window. Actual availability and matching offset are recorded. Before the window closes, truth is pending; afterward an absent label is missing. Late arrivals append a versioned score; they cannot change predictions or inputs. A newly known conflicting identity can withdraw/reconcile a label with another appended record. Reports use the latest valid scoring version. Only predictions with status `ok` are scored as model predictions. Missing comparators are disclosed; paired metrics use identical targets. Failure-inclusive success divides by all scheduled opportunities, rather than silently excluding failed or unsupported cases.

Vehicle-day bootstrap intervals are withheld below 100 matched samples or seven blocks, with the reason displayed. Available uncertainty is conditional on the observed vehicles/days; it is not new-fleet qualification. Euler's known retrospective failures remain disclosed. No unqualified 95%-accurate badge, physical battery-health claim or underwriting/control action is introduced.

## API and owner operations

Application routes, using the existing user session:

```text
GET  /api/v1/finance/soc5?partner_id=...&asset_id=...&comparison=false
GET  /api/v1/finance/soc5/metrics?partner_id=...&mode=archived_replay
GET  /api/v1/soc5/vehicles/{vehicle_id}
POST /api/v1/soc5/vehicles/{vehicle_id}/telemetry
POST /api/v1/soc5/vehicles/{vehicle_id}/forecast
```

An operational normalized packet body has `events`, each with `event_time`, `channel`, `unit`, `value`, and a boolean `provisional` for sensors. Issuance body is `{"issued_at":"2026-12-11T09:00:00Z","horizon_min":5}`. It is accepted for live inference only with the verified frozen profile described above. These endpoints do not make an unverified live feed valid.

Internal model API requires its dedicated bearer key, never a browser key. Routes are `/v1/telemetry`, `/v1/forecast`, `/v1/vehicle`, `/v1/metrics` and controlled `/v1/provenance/{forecast_id}?tenant=...`. Provenance includes the full frozen input snapshot, exact feature order/vector, input and feature digests and source/receipt times. Owner access uses Secret Manager authorization, not a public download. Strict output JSON uses null for missing numbers. The full actual example response and deployment receipts are stored outside Git in `C:/Users/AJEYA/.codex/qa/trickee-founder-1211`; no credentials are included in this document.

## Tests and reproducible commands

From `production/soc-forecast`, with a disposable `SOC5_DATABASE_URL` and the documented pinned numerical environment:

```powershell
python -m pytest tests/test_soc5.py -q
python verify_archive.py --workspace E:/vab-downloads/trickeeomen --output <private-evidence>/archive-parity.json
```

`test_soc5.py`: 16 cases passed. These cover all five supported OEMs against successful public predictions, source-manifest failure, missing sensors, future/late exclusion, JSA withholding, conflicts, stale/insufficient inputs, clock validation, immutable retries, comparator timeout, tenant isolation, disabled/unsupported states, matching, raw metric formulas, live units/cadence/first receipt and appended late-label scoring.

The real-worker integration test needs `SOC5_ENABLED=true`, `SOC5_DEMO_ENABLED=true`, `SOC5_INTERNAL_KEY=local-integration-key`, a new local SQLite URL and `SOC5_PROFILES_JSON` containing the isolated demo catalogue profiles. Run `python -m pytest tests/test_integration.py -q`. One scenario passed: actual worker inference for 16 vehicles, 20-profile coverage, independent later labels, authenticated reads, metrics, cross-tenant denial and restart identity preservation. It is an integration replay, not prospective validation.

The read-only archive audit reproduced all 4,011 later-period and 1,021 unseen-vehicle cases across Bajaj/Euler/JSA/Mahindra/Montra, including 3338. Maximum lead difference was 1.1921604681e-7 pp; guarded difference was 4.9999115959e-11 pp. Every ±2/±3 hit classification was identical. Sixteen source-event/public-call cases also passed. Source hashes were unchanged before/after. The compressed startup parity fixture contains these already inspected cases and is not used as a live input or training data.

From `production/backend`, in its existing runtime, run `python -m pytest tests/test_soc5_gateway.py tests/test_finance_api.py -q`. Fifteen cases passed, including existing Finance scope/export/subscription behaviour. A missing required fleet city in the new test fixture was corrected; the final run passed. The four gateway cases were rerun after the Finance namespace correction and passed. Existing database UTC deprecation warnings remain.

The previously authored EMI/insurance/forecast regressions were resumed under this user's implementation/deployment authorization: `python -m pytest tests/test_finance_forecast.py tests/test_finance_insurance_estimate.py tests/test_finance_loan_estimate.py -q` — 35 passed.

Frontend production Cloud Build passed, including Next's TypeScript build checks. Local no-emit TypeScript and targeted ESLint passed. `node --test tests/finance-navigation-chart.test.mjs` passed three meaningful zoom/refresh/navigation cases. An initially missing test file in the development mirror was copied from the authoritative checkout before execution. No mobile build or hosted load qualification was resumed.

## Cloud scope, flags, cost and rollback

Project `trickee-jaswanth-pilot`, region `asia-south1`. New services only: `trickee-founder-web`, `trickee-founder-api`, `trickee-founder-soc5`. Each has its own dedicated service account and a maximum of one instance. Warm instances are retained for reliable founder first visits; service-level minimum can be changed to zero after review. Model capacity is 2 CPU/4Gi, API 2 CPU/2Gi and web 1 CPU/1Gi. Request-based CPU throttling remains enabled. No GPU, training workload, new SQL instance or public data bucket was added. The isolated SOC journal bucket is `trickee-founder-1211-397358873357`; it has uniform access and enforced public-access prevention. Only the model service can create/read its immutable objects; it cannot overwrite or delete them. A 30-day lifecycle applies to the new bucket's `ledger/` prefix; archive approved evaluation evidence before expiry. Production buckets are unchanged. A real pilot must approve its retention period and evaluation/export window before live enablement.

Application flags `soc5_enabled`, service URL/key and demo-comparison flag default off/unset in normal deployments. Demo login remains blocked in ordinary production frontend builds; only the dedicated founder image sets both explicit public demo flags. Backend demo login still requires the isolated `demo` environment and SQLite, with finance-only membership. Legacy password login, external provider credentials, FCM and automatic email delivery are not enabled. No secret or signing key is shipped to the browser.

The Finance database is a consistent copy of the existing isolated local demonstration, packaged compressed and restored to disposable container storage. Its UI preferences/session refresh rows may reset on a cold restart; it is not a production ledger. SOC evidence is separately durable through the private journal. Production SQL databases, the original local database and existing operational data were not migrated or modified.

Rollback: disable `SOC5_ENABLED` on the founder API to withdraw the feature immediately; disable the model service's issuing flag separately. Revert traffic only on the three `trickee-founder-*` services using the recorded prior revision names. `gcloud run services update <founder-service> --min=0 --region=asia-south1 --project=trickee-jaswanth-pilot` removes the warm minimum after review. Preserve the journal/evidence during rollback. Do not delete or modify existing `trickee-backend`, pilot, charging, SQL or Redis services. Production enablement remains off and requires verified live source mappings, approved pilot manifest/retention, prospective evidence, and the existing privacy/security/realtime release gates.

Final hosted revisions, source/image digests, browser observations and shareable URL are recorded in the final deployment evidence and project log after verification. Publishing a founder demo does not clear the earlier production load/security gates or imply source was merged to main.


## Final hosted observation

Final website revision `trickee-founder-web-00003-h9j`; API `trickee-founder-api-00002-fnf`; SOC `trickee-founder-soc5-00002-qkf`. Shareable sign-in: https://trickee-founder-web-pylmkxap6a-el.a.run.app/emi-demo. Final hosted browser verification covered sign-in, measured/ensemble/guarded values, clicked evidence,49-to25point zoom,63-row actual CSV download, supported3338, unsupportedPiaggio and hour/minute graph ticks. Production remained `trickee-backend-charging1208b`. The same forecast ID survived a SOC cloud revision and object-journal restore. Full non-secret image digests and evidence: `docs/qualification/2026-12-11/founder-release.json`. No real-feed or prospective95%qualification is claimed.


## Hosted performance follow-up

The later performance deployment supersedes the web/API revisions in the historical observation above: web `trickee-founder-web-00004-8p6`, API `trickee-founder-api-00003-rp9`; SOC remains `trickee-founder-soc5-00002-qkf`. Current receipts are in founder-release.json. Measurements, refresh verification and limits: [founder performance and refresh](2026-12-11-founder-performance-and-refresh.md).
