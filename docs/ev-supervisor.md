# EV prediction supervisor: backend implementation

This branch adds strict telemetry ingestion, source freshness/continuity checks, shared prediction supervision, informational fallback, and guarded route/charging advice. It is a local candidate, not a deployed or vehicle-validated release. Vehicle protection remains in the OEM BMS/controllers; this backend has no vehicle actuation authority.

## Data contract

- Missing, malformed, non-finite or wrong-unit core fields (`soc`, `soh`, pack voltage/current, speed, maximum battery temperature) return 422. Missing/invalid event time is never replaced with receipt time. Future timestamps beyond the configured tolerance are rejected before they can pin the latest window. Valid zero values and false flags are preserved.
- Optional model fields remain null, with input-quality provenance. Single/bulk ingestion rejects cross-fleet driver binding. A batch is validated before telemetry writes; reported faults for existing authorized vehicles are latched independently even when the rest of a packet/batch is rejected.
- Historical rows without provenance remain readable for analysis but cannot authorize current driving advice. Do not backfill provenance to make old defaults appear observed.
- A separate `bms_observed_at` UTC timestamp must represent the oldest actual BMS observation among required battery signals. Gateway receipt/GPS timestamps must not fill it. Missing or stale BMS time blocks model authorization; GPS fallback ages and integrates from the original BMS/SOC observation, not a newer packet timestamp. The backend cannot independently prove that a gateway reports this timestamp honestly.
- V4.1 requires 20 complete, ordered readings, matching configured training cadence, finite/plausible values and SOC transitions. Both packet times and actual BMS observation times must be continuous and match cadence; duplicate or regressing BMS observations cannot form a fresh window. Permits expire at the earliest packet, BMS or prediction deadline. MCU-current substitution is preserved for ingestion but cannot silently satisfy the pack-current model contract.
- Persisted predictions bind their exact sample IDs, source end time, policy version and safety revision. Missing/corrupt model assets leave fallback/status service available; they do not make the entire API fail startup.

## Operating modes

| Mode | Meaning | Planning approval |
| --- | --- | --- |
| `verified` | Fresh input window and matching validated model-output record | Eligible, subject to route/context/reserve checks |
| `estimated` | Continuous recent phone GPS after a trusted SOC anchor | Informational only |
| `unavailable` | Required evidence missing, stale, inconsistent or over budget | Withheld |
| `fault` | Reported/observed battery fault or active safety hold | Withheld; fallback cannot clear a fault |

The GPS fallback uses configured vehicle capacity/range, GPS distance and conservative consumption assumptions. It subtracts consumption since the anchor and increases uncertainty with time. It rejects poor, gapped, future or excessive GPS coverage, missing SOC anchors, charging/unknown charge state and invalid specifications. Phone battery percentage is never vehicle SOC. This is an unvalidated vehicle-spec baseline, not the synthetic-trained ElasticNet artifact. Neither the baseline bounds nor V4.1's engineering reserve are calibrated probability intervals.

## Shared consumers

- `POST /api/v1/predictions/infer/{vehicle_id}` returns supervised status and suppresses ineligible raw prediction output; inference runs outside the decision worker group.
- `GET /api/v1/predictions/{vehicle_id}/status` returns current supervision without invoking model inference or providers.
- Route score, explanation, reroute, live decision, charging recommendation and order/charging decision entrypoints use server evidence; request SOC/range never authorizes a decision.
- Approvals need fresh **exact-coordinate** road context, populated by a separate provider/context refresh. A cold cache returns `context_unavailable`; it does not fetch a provider or invent routes on the decision path. Synthetic alternatives remain analysis helpers and are never approved.
- Orders need both pickup and delivery legs, sufficient reserved range for the complete journey, and the earliest expiry across battery and all route evidence. Missing delivery evidence cannot mean “continue delivery.”
- No current charger provider proves availability and connector compatibility, so this implementation does not approve charging detours. A nearby place is not an available charger.
- Profile/fleet analytics cannot issue a second set of driving instructions. Their action is neutral and includes supervision. Safety-related assistant answers and warning copy are deterministic. Notification personalization cannot republish caller-authored route/charging instructions; legacy parked/low-SOC charging nudges are suppressed pending verified charging evidence. Genuine server-authored vehicle warnings are retained.
- Every final decision rechecks current vehicle safety state and expiry. Composed decisions share bounded reads and finalize once at their outer publication boundary; private deferral flags are not API parameters. Reusable SQL statements cache query shapes, never query results.

Consumers must handle nullable estimates, `decision_authorized=false`, absent recommendations, expiry and changed safety revisions. A source confidence flag is not permission to execute an action. Frontend expiry/revocation handling must be integrated before live activation; old clients that keep a previous green recommendation after an error are not an acceptable deployment target.

## Fault holds and clearance

Accepted faults, first packets for new vehicles, and reported faults in otherwise rejected packets create a persistent hold. Every latch increments a database safety revision atomically. New healthy-looking data does not clear it.

An administrator may call `POST /api/v1/predictions/{vehicle_id}/safety-hold/clear` with `inspection_confirmed=true` and a meaningful `review_note`, after a fresh complete healthy window is available. Clearance conditionally updates the **observed** revision, hold timestamp/reason and review timestamp, increments the revision, and writes an audit event in the same transaction. A concurrently arriving fault causes 409 and preserves the new hold. Earlier predictions cannot authorize after clearance; new inference is required.

This records a human inspection assertion; it is not remote proof that a physical battery fault has been repaired. The mapped fault signal, units and temperature thresholds require vehicle-specific validation.

## Configuration and commissioning

The checkpoint includes feature order, architecture and sequence length, but **no training sampling cadence**. `SUPERVISOR_MODEL_CADENCE_SECONDS` deliberately has no default. Authorization stays blocked until that cadence, BMS observation timestamps and the feature/aggregation semantics have been independently checked. The benchmark's five-second cadence belongs only to its synthetic fixture.

| Setting | Initial value |
| --- | --- |
| `SUPERVISOR_MAX_AGE_SECONDS` | 15 |
| `SUPERVISOR_MAX_GAP_SECONDS` | 10 |
| `SUPERVISOR_CLOCK_SKEW_SECONDS` | 2 |
| `SUPERVISOR_PREDICTION_MAX_AGE_SECONDS` | 15 |
| `SUPERVISOR_MODEL_CADENCE_SECONDS` | Unset; verification required |
| `SUPERVISOR_ANCHOR_MAX_AGE_SECONDS` | 120 |
| `SUPERVISOR_GPS_MAX_AGE_SECONDS` | 5 |
| `SUPERVISOR_GPS_MAX_GAP_SECONDS` | 10 |
| `SUPERVISOR_HOT_BATTERY_C` | 60; provisional, not an OEM-approved threshold |
| `DECISION_TARGET_P90_MS` | 100 |
| `DECISION_TARGET_P95_MS` | 200 |
| `DECISION_DEADLINE_MS` | 200 |
| `DECISION_WORKER_COUNT` | 2 per event loop |
| `DECISION_CONCURRENCY_LIMIT` | 4 per process; excess requests fail fast; scale replicas for additional capacity |

Do not guess a cadence or widen ages until a window passes. Match training preprocessing, establish vehicle/spec/signal provenance, validate fallback/error coverage on untouched real trips, and obtain vehicle-specific fault limits. A loaded model (`/health` `model_ready=true`) is different from eligible data or an authorized decision. `/health` also reports whether cadence is configured.

## Latency contract

The realtime path has no provider or LLM calls. A separate bounded worker limiter keeps decision work off the event loop and separate from the default inference/provider limiter. Saturated admission returns 503 immediately. Redis rate-limit waits have a bounded dependency budget. Single-process serving retains the local fallback; qualified multiple processes require shared quotas and return503 when that store is unavailable.

`Server-Timing: decision;dur=...` and `X-Decision-Deadline-Missed` describe application request handling. Late or expired successful responses are replaced with 503 and no decision. **This is an issuance check, not a hard execution-time guarantee:** database/OS delays can still make a request take longer than the budget. Mobile/WAN latency and availability are separate concerns.

`GET /api/v1/predictions/supervisor/metrics` requires fleet/admin access. It exposes fixed-operation, process-local rolling histograms (last 4,096 samples), nearest-rank p90/p95, sample counts, deadline misses and capacity rejections. Aggregate/export across replicas in deployment monitoring; do not treat one process's window as a fleet-wide SLO.

Run from `production/backend`:

```powershell
python -m pytest -q
python scripts/check_supervisor_migration.py
python scripts/benchmark_decisions.py --samples 300 --concurrency 4 --vehicles 50 --workers 2 --output ../../docs/benchmarks/ev-supervisor-local-final-2026-12-07.json
```

The load harness uses a separate temporary uvicorn process on loopback and a disposable SQLite WAL database. It exercises verified, GPS-estimated and unavailable states, and reports both client/server percentiles, modes and every HTTP status. Model outputs, road context and identity are synthetic fixtures; JWT/JWKS, real providers, real model execution/accuracy, concurrent ingestion/inference, production Postgres, device and WAN latency are excluded. Fixtures are refreshed between batches of 100 requests to represent repeated fresh scenarios; clocks are never overridden. The command fails on target misses, unexpected modes or non-200 responses. Eight simultaneous clients exceeded the provisional p90 budget on this host, so the default admission envelope is four per process. The retained eight-client and initial in-process reports failed their targets; it is not production evidence.

### Measured local result

[Final report](benchmarks/ev-supervisor-local-final-2026-12-07.json), code revision `3189562`, clean code tree: 50 synthetic vehicles, 4 concurrent HTTP clients, 2 decision workers, 300 samples per operation/state (2,700 HTTP requests plus 900 serial supervisor evaluations). Worst server percentiles across verified, estimated and unavailable states:

| Operation | p90 ms | p95 ms |
| --- | ---: | ---: |
| Supervisor, serial | 6.435 | 6.970 |
| Route HTTP | 57.041 | 59.791 |
| Charging HTTP | 61.898 | 67.958 |
| Live decision HTTP | 73.555 | 78.170 |

Every percentile target passed. **The strict overall benchmark reports `passed=false`: four GPS-estimated charging requests exceeded the 200 ms issuance deadline and returned 503 with no decision** (maximum server duration 215.613 ms; 2,696 measured HTTP 200s, zero capacity rejections). This preserves evidence of tail stalls rather than claiming every request is instantaneous. The worst client-observed p90/p95 were 82.019/86.334 ms on loopback. Reports retain all statuses and timings. The local interpreter differs from the pinned production environment and emitted a saved-scaler scikit-learn version warning; real inference compatibility and accuracy were not tested by this benchmark.

Validation: 141 backend tests passed. Alembic 0014 upgrade/downgrade/upgrade and refusal of evidence-destroying rollback passed against a disposable SQLite database built from the prior schema. Independent source review's timing, safety-state and consumer-bypass findings were fixed with regression coverage. No production database was modified.

## Migration and release boundaries

Apply Alembic 0014 only through the normal migration process. It adds provenance, safety hold/revision fields, nullable optional inputs and lookup indexes. The isolated SQLite migration check starts from the exact previous schema, exercises upgrade/downgrade/upgrade and verifies that rollback refuses null evidence. Rollback also refuses active safety holds. Earlier migrations require Postgres extensions, so the check does not claim to validate the complete migration history on SQLite.

Before activation: verify the migration and concurrent latch/clear behaviour on staging Postgres; run a production-shaped load test with real auth, Redis, DB latency and mixed inference traffic; integrate client expiry/unavailable handling; validate CAN interruption, GPS loss and recovery on a bench and controlled vehicle. Keep OEM warnings and protections independent. Do not automatically roll back to an older backend that ignores active safety holds. No deployment, real-vehicle test, trained-GPS promotion or automotive safety certification is claimed by this change.

## Cloud follow-up

The isolated Cloud Run/Postgres deployment and mixed-load results are documented in [ev-cloud-demo.md](ev-cloud-demo.md). Cloud testing exposed and fixed event-loop blocking during telemetry writes and fault-state loss during withdrawal. The current 153-test candidate is deployed to staging; its p95 passes but p90 still exceeds100ms under four-client mixed traffic, so production latency qualification remains incomplete.
