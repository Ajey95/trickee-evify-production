# Internal qualification checkpoint,9 December2026

Release is held pending hosted100 acceptance and controlled production migration/deployment. This folder contains engineering evidence, not partner onboarding or physical-vehicle approval.

## Verified results

- Backend full run:615 passed,0failed/error/skip before the final admission/trip changes. Afterward,129 focused admission/safety/road/auth/telemetry tests and74 trip/road/supervisor tests passed. Real PowerShell release CLI checks:6 passed.
- Web:163 tests and production build passed. Actual browser against actual backend:5 authenticated checks/55 requests. Accessibility:15 page/viewport combinations,0axe violations or horizontal overflow;180keyboard samples.
- Android:152 tests/25 suites passed. Internal release1.0.13/code14 assembled with full lint (637 tasks). Exact APK/signature/ABI, installed cold-start and offline-authentication receipts are included. Functional account switching/private offline recovery/export used the isolated QA transport; they are not a claim of production-hosted operational E2E. CSV chooser was dismissed without sending.
- Final API/bridge/native-worker image findings and digest-specific dispositions are in [the security report](../../../Trickee/analysis/voice_release_security_20261209.md). Residual findings remain; these images are not scan-clean.

## Hosted results and limits

The100-vehicle Singapore-authority run677a1c3f18e249e7a496e3be4ef730a5 failed before subscription qualification:70accepted preparations,17capacity503,13fresh-GPS409,8540errors,0native-ready and0unsafe approvals. The full raw report/samples/events remain under D:/codex-build/voice-pilot-final-20261209/hosted-load-677a1c3f18e249e7a496e3be4ef730a5. No passing100-subscription, reconnect, fault or cancellation result is claimed.

Reduced diagnostics did prepare10real native journeys and connect10driver plus5fleet subscriptions. No accepted GPS updates were missing; capture-to-client p95 was402ms nominal and560ms reconnect in run4b301ce59e3e48d9a72f6704dc70a34c. Request latency/capacity and positive-authority coverage still failed.

The India-hosted health probe measured warmed p90=92.595ms through the India relay and77.915ms directly to Singapore (11warmed samples per endpoint). This is only a network-floor diagnostic. It leaves inadequate room for the accepted client decision p90<=100ms. Recent server ingestion p95=129.02ms and read-only warmed supervisor SQL18.17/18.49ms are separate diagnostics, not replacements for client gates. A temporary Mumbai-local SQL/API comparison is in progress; production is unchanged.

## Reproduction boundary

`hosted-realtime-load.py` uses only normal synthetic-account HTTP authentication and WS tickets. It has no database URL, owner credential or application signing key. It refuses non-QA origins and requires an explicitly synthetic100-vehicle manifest. Its fixed source-capture cadence is5seconds;100vehicles offer100HTTP operations/second across ingestion,phone GPS,inference,status and route decisions, plus live subscriptions. Inference waits at most1second for the matching telemetry acknowledgement. Read offsets after capture are declared in the output. Upload/preparation/GPS clocks and model cadence stay distinct.

The client gate is decision/status p90<=100ms,p95<=200ms; ingestion p95<=200ms; capture-to-client p95<=1000ms. All errors, missing accepted updates, missed offered arrivals, unavailable-only coverage, native readiness, fault/cancel controls and subscription counts are retained. Reconnect attempts begin across0.99seconds. A10-vehicle diagnostic cannot pass the100-vehicle qualification.

The current temporary QA bucket, isolated SQL names, job regions and cleanup inventory are in D:/codex-build/voice-pilot-final-20261209/owned-resources.json. Expiry labels do not delete resources. Preserve the original production SQL instance and backup1796791021311. Keep credentials out of this folder and all reports. Full build/cloud execution receipts remain in the local evidence root and immutable Cloud Build artifact prefixes.
