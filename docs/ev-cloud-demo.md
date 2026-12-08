# EV supervisor: isolated Google Cloud demo

This deployment is a staging load-test candidate. It does not replace the live backend or connect to real vehicles. All driver/vehicle identities and observations are synthetic and explicitly prefixed `DEMO`.

## Resources

- Project/region: `trickee-jaswanth-pilot` / `asia-south1`.
- API: private Cloud Run service `trickee-ev-supervisor-demo`, 2 vCPU / 2 GiB, minimum 0 and maximum 2 instances, Cloud Run concurrency 8 and application decision admission 4 per process.
- Network: existing `trickee-pilot-vpc` connector; private Cloud SQL IP with TLS. No public DB address is added.
- Database: separate `ev_supervisor_demo` database on existing `trickee-pilot-postgres` (Postgres 16). A separate ordinary SQL login is used by the runtime. Bootstrap uses a separate administration credential/service account.
- Jobs: `ev-supervisor-demo-bootstrap` and `ev-supervisor-demo-load`; one task, zero retries, finite task deadlines. There is no scheduled or continuously running simulator.
- Reports: private bucket `gs://trickee-jaswanth-pilot-ev-supervisor-demo/ev-supervisor/<run-id>/`, with complete `samples.jsonl` and `report.json`.
- Credential namespace: Secret Manager secrets prefixed `ev-supervisor-demo-`. No production auth secrets/provider keys are copied. Runtime IAM cannot read the bootstrap URL.

## Reproduce

From `production/backend`, use PowerShell 7 and the already authenticated project account:

```powershell
./scripts/provision_ev_demo.ps1
gcloud builds submit . --project trickee-jaswanth-pilot --region asia-south1 --config cloudbuild.ev-demo-update.yaml --ignore-file .gcloudignore
# Resolve and pass the immutable image digest; code revision identifies image source.
./scripts/deploy_ev_demo.ps1 -Image <registry-image@sha256:digest> -CodeRevision <40-character-source-commit>
gcloud run jobs execute ev-supervisor-demo-load --project trickee-jaswanth-pilot --region asia-south1 --wait
gcloud run jobs logs read ev-supervisor-demo-load --project trickee-jaswanth-pilot --region asia-south1 --limit 20
```

The service requires Cloud Run IAM and normal application authentication. For local inspection, authorized project members can use `gcloud run services proxy trickee-ev-supervisor-demo --project trickee-jaswanth-pilot --region asia-south1 --port 8088`; health is then available at `http://127.0.0.1:8088/health`. Application endpoints still require their own bearer token. Generated passwords/tokens are never committed or included in reports.

The staging-only auth path is the existing password login and short-lived signed JWT with real authorization/DB lookups, behind Cloud Run IAM. Production Google/Supabase auth settings remain unchanged. The five-second sampling contract belongs to the simulator; it is not evidence about V4.1 training cadence.

When the finite workload stops, its telemetry and GPS naturally become stale and live permits expire. The API should then report unavailable rather than keep displaying the last estimate as current. Rerun the finite load job for a live demo; never refresh old source timestamps to keep a demo green.

## Workload and pass conditions

Fifty varied synthetic scooter/driver profiles model stop/start traffic, nominal 1.824 kWh batteries, declining SOC from integrated current/voltage assumptions, varied health/cycles and moving GPS fixes. Cohorts include healthy driving, low SOC, charging, CAN interruption followed by recovery, stale BMS source time despite newer packets, missing GPS, persistent battery fault, missing optional fields and intentionally rejected missing core voltage.

Historical warmup passes through normal bulk ingestion. Live simulated source timestamps progress on a five-second grid; delayed ingestion does not rewrite them to receipt time. Phone GPS and actual V4.1 inference requests run alongside decision requests. No predictions, provider responses or dependency injections are fabricated in the cloud process.

The finite job runs closed-loop decision clients with 50 ms think time: concurrency 1 for 30 seconds, 4 for 120 seconds and 8 for 30 seconds, after warmup. It records every HTTP/transport outcome, server/client p50/p90/p95/max, reason/mode distributions, auxiliary ingestion/GPS/inference errors, exact inference eligibility and nested unsafe approvals. Expected invalid-core 422s are permitted; other auxiliary failures fail mixed-workload integrity. Crashes after sampling produce failed partial reports. Every required mode must be observed; all-unavailable responses cannot qualify the workload. The job finishing and uploading a report does not imply its `strict_normal_load_passed` verdict is true.

Targets remain server p90 <=100 ms and p95 <=200 ms, with a 200 ms issuance deadline. Cloud Run queueing/ingress overhead is included in the client timings, not the application header. First health-request latency is reported without claiming a proven cold start. Raw samples retain failures and any offending synthetic unsafe response.

## Boundaries and cleanup

This uses real Postgres and mixed API traffic, but synthetic driving does not validate battery accuracy or physical safety. No real road/charger evidence is configured, so route/charging approvals must remain withheld. No Redis deployment, external interactive Google/Supabase login, WAN/device latency or sustained open-loop capacity qualification is claimed. Metrics fetched from the API are one replica's process-local snapshot, not an aggregated fleet histogram. The existing small Cloud SQL instance is shared infrastructure; the finite test is deliberately bounded.

Fresh installation explicitly creates the current ORM schema and stamps it, then exercises the actual 0014 downgrade/upgrade on empty Postgres before seeding. The legacy 0001 imports current ORM metadata and cannot validly replay its whole history onto an empty DB; this deployment does not claim that full-history validation. Bootstrap refuses production, any other database name, unexpected schema versions and unrelated records. It never resets or truncates a pre-existing dataset.

Service minimum instances are zero after requests finish. Retained demo resources are the service, two job definitions, dedicated database/users, image, credentials and private reports. To retire them, remove those explicitly named demo resources through the normal cloud process; do not delete the shared Cloud SQL instance, VPC connector, live service or other databases. Image and report storage continue to incur their normal storage costs until removed.

## Execution results

Private API: [trickee-ev-supervisor-demo](https://trickee-ev-supervisor-demo-pylmkxap6a-el.a.run.app/health). Unauthenticated health access returns 403. A job using the configured service account reached health with 200 and confirmed V4.1 ready, 20 features and a 20-sample window. The initial IAM propagation preflight failed before sampling; its [failed partial report](benchmarks/ev-supervisor-cloud-iam-preflight.json) is retained.

Bootstrap execution `ev-supervisor-demo-bootstrap-kzqjd` completed the real Postgres 0014 downgrade/upgrade and created 50 explicitly synthetic profiles. The second bootstrap verified/reused the existing demo schema and records without resetting data.

The first mixed run (`ev-supervisor-demo-load-6kbjx`) measured 3,787 decisions plus real ingestion/GPS/inference traffic. It had zero detected unsafe approvals, clean auxiliary HTTP outcomes (including 108 expected invalid-core 422s), and 730 completed model inferences. It **failed** normal-load p90: route 144.115 ms, charging 144.694 ms, live 149.995 ms, status 144.242 ms. Corresponding p95 values were 159.890/176.873/166.987/162.380 ms. All failures remain in the [before-fix report](benchmarks/ev-supervisor-cloud-before-ingest-offload.json).

This run exposed synchronous telemetry persistence blocking the event loop for 1–2 seconds. Source revision `0b7e29db11ebcf257c25567b3e55b4ee2b776c04` moves complete ingestion persistence/commit/serialization into awaited workers, preserves fault status through permit withdrawal, and fixes correlated vehicle/request selection so every vehicle is exercised through every decision operation. Four regression cases demonstrated the failures first; all 153 backend tests passed afterward and independent source review found no remaining Important issue in those fixes. The dependency/model image is pinned to the qualified prior image; updated application/workload code is layered over it without changing package versions or model assets.

Final candidate: Cloud Run revision `trickee-ev-supervisor-demo-00002-8cd`, image digest `sha256:3729b53e28593e9598b63c24791eec856b19fbfe138f98a39b9d3d25b69252dc`. Final mixed run `ev-supervisor-demo-load-jszl4` completed and uploaded a [complete report](benchmarks/ev-supervisor-cloud-mixed-load.json). Raw data is retained privately at `gs://trickee-jaswanth-pilot-ev-supervisor-demo/ev-supervisor/20261208T101708Z-e8b2a6b7/samples.jsonl` (8,695 decision/auxiliary samples).

There were **5,624 measured decision requests**, all four supervisor modes (901 verified, 33 estimated, 3,932 unavailable, 412 fault), and **zero detected unsafe approvals**. Real inference completed 766 times; 734 other inference requests correctly reported ineligible input/output. These counts prove path execution, not predictive accuracy.

At the intended four-client load, 3,503 decision requests produced the following results:

| Operation | Server p90 ms | Server p95 ms | Client p95 ms | HTTP 200 / 503 |
| --- | ---: | ---: | ---: | ---: |
| Status | 106.465 | 118.160 | 157.687 | 868 / 5 |
| Route | 106.359 | 117.798 | 159.095 | 872 / 3 |
| Charging | 103.031 | 113.761 | 153.287 | 880 / 3 |
| Live advice | 109.403 | 120.919 | 164.815 | 868 / 4 |

**Qualification still fails.** The server p95 target passes, but p90 remains above 100 ms. Fifteen normal-load responses exceeded the issuance deadline and returned `decision_deadline_exceeded` with no decision. The maximum normal-load server duration fell from about 1.8 seconds to 300.192 ms, and measured throughput rose from about 19.5 to 29.2 decisions/second; the changed selector means these are informative comparisons rather than a controlled microbenchmark.

The eight-client overload phase produced 330 decision 503s plus one route read timeout; one GPS request also timed out during overload. The job recorded both 20-second timeouts instead of retrying/excluding them. That GPS failure makes overall mixed-workload integrity false as well. All 30 recurring bulk telemetry requests and 1,500 inference HTTP calls succeeded, and all 120 intentional invalid-core packets returned 422. An immediate response under arbitrary platform/network delay has not been established.

Next qualification work is to reduce the remaining database/auth/worker tail latency, investigate the overload transport stalls and bound client waiting, then rerun production-shaped traffic with actual auth/provider/Redis settings. Real BMS cadence, vehicle signal contracts, client expiry handling and controlled vehicle validation remain activation gates. The live backend remains on `trickee-backend-charging1208b` with its existing 100% traffic allocation; no production fleet records or credentials were migrated.

Final read-only cloud probe `ev-supervisor-demo-load-sqmlf` verified 50 vehicles/drivers, 5,524 telemetry rows, 1,496 predictions and 2,693 phone locations in the isolated database. The runtime role is `ev_supervisor_demo` and is not a member of `cloudsqlsuperuser`. After source data aged out, the previously healthy vehicle returned `unavailable`, `can_authorize=false` with stale-source reasons; the faulted vehicle continued to return `fault`, `can_authorize=false`, `battery_fault_requires_review`. [Probe evidence](benchmarks/ev-supervisor-cloud-final-probe.json) is retained alongside the load reports.
