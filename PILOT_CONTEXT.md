# Voice requirements pilot context

Updated 8 December 2026. Work is in progress; this is not a deployment certificate.

## Scope and authority

Only trickee-evify-production is in scope. The user authorized integrating finance and supervisor, implementing the voice-note requirements, comprehensive testing, merging to main, pushing GitHub and updating the cloud for the pilot. Public manufacturer/insurer information and explicitly synthetic demo data are authorized because physical telemetry and provider arrangements are not yet available.

The implementation branch is `codex/voice-pilot-integration` in the existing `.worktrees/finance-partner` checkout. The original root checkout contains unrelated user work and must be preserved. Finance main baseline was `cbc60e8`; supervisor source was `623bbca`. Design and acceptance are in `docs/superpowers/specs/2026-12-08-voice-pilot-design.md`; execution order is tasks 1, 6, 2, 3, 7, 4, 5 in the corresponding plan.

## Current evidence

- Real merge `05a5275` preserved both histories. Follow-up safety fixes extend through `c062bfb`; the integration cleared independent scoped review.
- The full backend at `b4a6d24` passed 356 tests in the direct-pinned Python environment, including PostgreSQL upgrade paths, races, delayed commits and interrupted sends (6,880 warnings). Subsequent fixes passed covering suites of 160, 126 and 75 tests; these overlap and are not additive. Final full-runtime qualification, dependency remediation and warning triage remain open.
- Earlier integration web and mobile runs passed 61 and 68 tests respectively, with mobile TypeScript passing. These do not qualify the future feature UI.
- V4.1 model/scaler artifacts loaded with `weights_only=True`, Torch 2.2.2 CPU, scikit-learn 1.6.1 and NumPy 1.26.4. Synthetic numeric canaries establish runtime compatibility only.
- The new forward-only migration head is `0020_supervisor_safety_hardening`. Rehearsals preserved populated finance corrections and supervisor fault state, and verified a fresh installation.
- Runtime hardening through `7a37507` passed 409 tests with eight native PostgreSQL cases and zero skips. Model/scaler/matrix hashes match; numeric drift is below the 1e-6 gate. Installed/upstream-mapped and Linux dependency audits found no advisories; image/OS scanning and deployed Linux execution remain pending. The runtime cleared independent review after the finance QA import fix `d9371b3`. Web/mobile dependency remediation, new planning/programme features, feature UI, moving-route preparation, realistic mixed load and production deployment remain pending.

Detailed transient reports and review state are in `.superpowers/sdd/2026-12-08-voice-pilot-integration/progress.md`. Durable qualification artifacts are being collected under `D:/codex-build/voice-pilot-qualification-20261208`. Public fixture provenance is in `docs/pilot-public-sources.json`.

## Release gates

Decision client latency targets are p90 at most 100 ms and p95 at most 200 ms under an arrival-paced mixed workload of at least 100 vehicles. A 200 ms deadline withdraws late positive decisions. Report p99, all errors/rejections, missed arrivals, queue times, eligible positive coverage and event freshness; the historical 50-vehicle benchmark is not acceptance evidence.

Preserve financial history and use forward repairs. Old finance vectorizers cannot consume new nullable telemetry: use the compatibility bridge, one migration job, uvicorn-only serving startup and drain incompatible instances before nullable admission. Qualify the isolated staging service's explicit server-role finance access without public or owner escalation. Deploy compatible backend APIs before the main push triggers the updated web UI.

Real insurer underwriting, commercial reward fulfilment, carbon registry issuance/sales and physical BMS accuracy remain external activation gates. Demo workflows must remain labelled and cannot perform those real transactions.



