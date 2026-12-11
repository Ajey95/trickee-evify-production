# Restricted serving access implementation plan

> Execution: native inline by the assigned Task 8 implementer; controller supplies independent whole-change review. No subagents or cloud actions.

**Goal:** Serve finance and realtime APIs with actual restricted PostgreSQL identities, a tested old-schema bridge and bounded regional relay.

**Architecture:** Immutable transaction-local actor/capability context, versioned table/column ACLs and scoped RLS. Named auth/worker boundaries retain existing application checks. A reproducible patched CBC bridge spans the forward migration; an India relay preserves URLs while Singapore owns realtime checks.

**Tech stack:** Existing FastAPI, SQLAlchemy, PostgreSQL 16, Alembic, PyJWT/httpx and pinned release interpreter.

**Spec:** `.superpowers/sdd/2026-12-08-voice-pilot-integration/task-8-brief.md`; decisions in `task-8-rulings.md`, source matrix in `task-8-approach.md`.

## Constraints

- BASE `540c1792643dff420cf98ce5b714ccfd42b5e7bb`; accepted backend `ca2d956`, unique forward head 0026 before this change.
- No production seed/downgrade, owner DSN in serving/ordinary workers, cloud mutation or push.
- Unchanged 200 ms deadline; OMP/MKL=1; real local PostgreSQL 55438 `voice_pilot_qa_integrate_task1`.
- Preserve finance revisions, corrections, provider restrictions, private planner/programme pools and strict trusted-schema validator.
- GUC context assumes trusted backend and does not resist stolen runtime DB credentials.

## Review focus

- Internal commit/autobegin and delivery/WS/worker fresh sessions must not lose or reuse another actor.
- Bootstrap must not permit public account promotion or protected identity mutation.
- Prior broad stage/column/default grants and managed-owner closure can defeat apparent isolation.
- Bridge must still work after nullable new records and private writes; old ORM can never infer unknown values.
- Relay must not extend positive authority past deadlines or convert client headers into trusted identity.

## Implementation steps

- [x] Add failing real-LOGIN PostgreSQL tests for immutable scope, pooled commit/rollback isolation, positive finance reads/writes and protected-column/private/DDL denials. Implement `app/services/serving_access.py` and `scripts/serving_acl.py` / `provision_serving.py` with guarded head/schema/database checks, dry-run/apply and normalization. Test managed-owner normalization and deliberate old-stage grant reconciliation.
- [x] Add auth/bootstrap regressions and implement exact-key bootstrap/verified actor contexts in auth routes/services. Add prepared remote-key regressions and implement external prewarm/rotation with bounded fail-closed timed misses.
- [x] Add fresh-session and worker regressions; bind WS, push and both decision-delivery sessions. Give charging immediate resolver exact actor/receipt context; workers use separate finite capability-bound sessions.
- [x] Add populated old/current/fresh-supervisor bridge regressions. Implement deterministic CBC export/patch recipe, safe route/nullable ingestion/consumer restrictions and uvicorn-only startup; record attribution.
- [x] Add relay transport/deadline/header/WS tests. Implement a fixed-origin, actual method/path manifest relay without DB/signing credentials; no nonidempotent replay.
- [x] Add durable BMS/thermal bridge fault capture, head-aware atomic current holds, replay/clearance chronology and private reconciliation/readiness gates. Cover rejected single/bulk frames, reassignment and fresh delivery after a fallback fault.
- [ ] Produce guarded executable release commands and durable role/bridge/identity contracts. Run focused verification, commit frozen product, run one canonical full backend suite, and write exact results/remaining hosted gates in Task 8 report.

Each step follows red → intended failing assertion → minimal implementation → focused green. Record commands/results in the Task 8 report. Controller performs independent review after implementation; no new user approval gate.
