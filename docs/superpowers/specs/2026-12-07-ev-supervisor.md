# EV telemetry supervisor, first implementation

Authorized by the user's request to implement strict inputs, freshness, shared graceful fallback, guarded route/charging decisions, and p90/p95 latency checks. Work is local on an isolated branch; deployment is outside this change.

## Design

Reject missing/invalid core battery fields and source timestamps with 422 before any ingest writes. Preserve absent optional model signals as null, with explicit input-quality provenance. Historical records without provenance cannot authorize decisions. Add nullable optional columns and prediction provenance through Alembic.

Use a deterministic shared supervisor over bounded DB reads: a 20-reading complete, ordered, physically plausible window; configurable source-age, inter-reading gap, prediction age, future-clock tolerance, and hot-battery limits. Bind a cached V4.1 prediction to its actual input window. Recovery requires a full valid window. A non-finite or implausible model output cannot be published. Current fault evidence overrides estimates.

When V4.1 is ineligible, use complete, fresh GPS coverage after the last trusted SOC anchor and configured vehicle capacity/range for a bounded, conservative consumption estimate. This baseline is informational until independently validated; it cannot authorize route/charging advice. Missing anchor, poor/gapped GPS, charging, stale data, unknown provenance, or invalid vehicle specifications cause an explicit unavailable response. No synthetic learned GPS artifact is promoted.

Route scoring, rerouting, live advice, charging recommendations, intelligence charging/assignment and AI battery/route tools must consume the same server-derived supervisor result. Request SOC/range never authorizes a decision. Legacy hypothetical route arithmetic may remain a pure helper, but all production entrypoints must be guarded. External provider calls and LLM composition are excluded from realtime decisions; unverified route/charger context remains informational. Every response includes source, reason, expiry, and permitted capabilities.

## Latency

Provisional server decision targets: p90 <=100 ms, p95 <=200 ms; configurable 200 ms deadline. Instrument bounded rolling histograms for fixed operation names, explicit percentile algorithm/sample counts and misses, Server-Timing headers for relevant API paths, authenticated metrics. Expired or over-budget decisions cannot authorize actions. No claim of a hard scheduling guarantee or production/network latency from a local test. Benchmark supervisor/service and concurrent HTTP separately, with stale/fallback/healthy states and actual provenance; record hardware, sample counts and concurrency.

## Validation and limits

Fault tests: missing/malformed fields, valid zero values, old/future/gapped windows, missing flags, stale or mismatched cached prediction, impossible SOC jump, non-finite output, missing GPS/anchor, GPS gap, charging, expired/deadline result, spoofed caller SOC/range, route/charging bypasses and cold external dependencies. Run the full backend suite and migration upgrade/downgrade/upgrade on a disposable SQLite DB. Production Postgres and physical vehicle validation remain separate gates. Existing 5-minute model training cadence versus live cadence must be made explicit; configuration is not field validation.

## Implementation rulings

- The checkpoint contains no training-cadence metadata. `SUPERVISOR_MODEL_CADENCE_SECONDS` therefore defaults to unset and model authorization remains blocked until verified. Fixture cadence is explicitly synthetic (5 s); it is not evidence about training.
- Actual `bms_observed_at` is independent of GPS/receipt time and represents the oldest required BMS signal observation. Missing/stale source time, repeated/regressing observations and cadence mismatches block authorization. Decision expiry includes the BMS freshness deadline. No timestamp is invented by the backend.
- Missing core fields reject the whole batch before telemetry writes. A reported battery fault for an existing authorized vehicle is durably latched independently, even if that packet/batch is rejected; later healthy packets cannot clear it. Admin clearance requires inspection confirmation, review note and fresh complete healthy readings, writes an audit event atomically, and invalidates older predictions.
- Historical telemetry remains queryable, but records lacking provenance cannot authorize new advice. Optional missing signals are nullable; rollback refuses existing nulls rather than inventing values.
- Existing hypothetical route helpers remain available to tests/analysis; production route entrypoints require exact-coordinate, fresh road context. Synthetic named alternatives are never approved. With current charger providers, no verified availability/compatibility feed exists, so no charging detour is approved.
- Initial benchmark used TestClient without a persistent event loop and failed latency targets. Preserve that report; repeat with a persistent ASGI event loop, then report all measured requests including deadline misses. This is application-boundary testing, not a production load guarantee.
