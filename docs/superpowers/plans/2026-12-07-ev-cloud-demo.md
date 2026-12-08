# EV Cloud Demo Implementation Plan

> Execute inline using superpowers:executing-plans; deployment is explicitly authorized. Finish with independent review of new workload/isolation code.

**Goal:** Deploy the supervisor candidate to Google Cloud and test it with realistic, isolated mixed traffic.

**Architecture:** Private Cloud Run API and finite same-region load job, separate Postgres DB/credentials, existing VPC connector. Pure deterministic trip generator feeds authenticated normal API paths; reports retain every failure.

**Tech stack:** Existing FastAPI/SQLAlchemy/PyTorch, Cloud Run, Cloud SQL, Secret Manager, Artifact Registry and Cloud Storage.

**Spec:** docs/superpowers/specs/2026-12-07-ev-cloud-demo.md

## Constraints and review focus
- Never target live service/data or upload local secrets in build context.
- Never invent BMS freshness, model predictions or road-provider evidence.
- Check isolation before migration/seeding; repeat runs must not delete unrelated data.
- Bound samples, concurrency, resources and duration; report rate-limit/capacity/deadline errors separately.
- Count all failures and retain original latency targets.

## Tasks
- [ ] Add red-first generator/isolation tests, implement deterministic scenario payloads and bootstrap.
- [ ] Add finite authenticated cloud workload, report serialization and safe build context; run full backend tests.
- [ ] Provision isolated DB/secrets/IAM, build image, qualify migration 0014 on fresh Postgres and deploy private service.
- [ ] Run same-region mixed load job, collect results/logs and verify live service remained unchanged.
- [ ] Independent review, address material findings, document deployed revisions, results and limitations, commit.
