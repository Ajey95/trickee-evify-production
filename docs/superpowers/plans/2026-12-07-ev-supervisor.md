# EV Supervisor Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans inline. Tasks use red/green tests and a whole-branch independent review.

**Goal:** Prevent untrusted telemetry or expired decisions from authorizing routes or charging, with explicit fallback and measured latency.

**Architecture:** Strict normalization and provenance feed a shared deterministic supervisor. Online decisions use bounded queries and no external/LLM calls; model inference is separate and its cached outputs are bound to input evidence.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, PyTorch, pytest; no new runtime dependency.

**Spec:** `docs/superpowers/specs/2026-12-07-ev-supervisor.md`

## Global Constraints
- Preserve unrelated changes in the original checkout.
- No deployment or promotion of the learned GPS artifact.
- Targets: server p90 <=100 ms, p95 <=200 ms; report measured distributions and limitations.
- Unknown evidence never authorizes a route or charging detour.

## Review Focus
- Real zero current and false flags must survive strict parsing.
- An old prediction cannot be refreshed by reading it or by receiving old packets.
- All route/charging and AI-tool entrypoints enforce the same gate.
- Delayed/partial GPS cannot produce an optimistic fallback.
- Cold providers and expired/deadline results cannot cause approvals.

### Task 1: strict inputs and provenance
Files: evify_adapter.py, telemetry_ingest.py, physics.py, entities.py, Alembic 0014, test_telemetry_quality.py.
Produces: normalize_evify_payload returns absent inputs as None; validate_core_inputs raises 422; Telemetry.input_quality and Prediction.input_quality preserve evidence.
- [ ] Write and run failing parsing/ingestion tests.
- [ ] Implement strict core validation, nullable optional features, provenance and migration.
- [ ] Run focused tests and commit.

### Task 2: shared supervisor and guarded inference
Files: prediction_supervisor.py, ai_engine.py, predictions.py, decision_latency.py, test_prediction_supervisor.py.
Consumes: input_quality. Produces: supervise_vehicle(db, vehicle, now=None) -> dict; validate_window(rows, now=None) -> reasons; guard_decision(result) -> dict. JSON result has mode, source, reason_codes, evaluated_at, expires_at, can_authorize, range_lower_km, estimated_soc_pct and metadata.
- [ ] Write and run failing freshness/fault/fallback/output/deadline tests.
- [ ] Implement bounded supervisor and informational GPS fallback; guard inference and bind provenance.
- [ ] Run focused tests and commit.

### Task 3: all consumers and latency contract
Files: guarded_decisions.py, routes.py, chargers.py, intelligence.py, live_intelligence.py, ai_features.py, ai/tool_registry.py, main.py, tests/test_guarded_decisions.py.
Consumes: shared supervisor. Produces: guarded_route_scores and guarded_charging_decision, deterministic live decision response; realtime consumers cannot bypass capabilities with caller values.
- [ ] Write and run failing integration/bypass/slow-provider tests.
- [ ] Wire every consumer, deadline checks, metrics and headers.
- [ ] Run focused tests and commit.

### Task 4: verification and benchmark
Files: scripts/benchmark_decisions.py, docs/ev-supervisor.md, local benchmark report and full-suite logs.
- [ ] Run full backend suite; fix regressions with red/green evidence.
- [ ] Exercise migration roundtrip in disposable DB.
- [ ] Benchmark service and concurrent HTTP p90/p95 and deadline misses.
- [ ] Independent whole-branch review; address substantive findings, rerun affected checks, commit.
