# One AI workspace vehicle selector — 12 December 2026

The AI workspace now has one vehicle dropdown showing `codename — vehicle name`, for example `ckiv000000405 — Euler HiLoad DV`. The independent Driver dropdown is removed. The selected vehicle automatically resolves its driver through an explicit current assignment (or its scoped latest-driver association when no current assignment is supplied). Ambiguous, conflicting or missing assignments do not fall back to the first driver. Vehicle actions remain guarded; Fleet Summary remains a fleet-level action.

All eight panels, voice controls, driver profiles, coaching, result invalidation and role boundaries remain present. Changing vehicles updates both request identifiers and clears prior context. Failed account-context reads clear stale lists instead of exposing the previous account's choices.

## Vehicle names

Names reuse the Finance account's existing model reference rather than a duplicate frontend OEM/model table. The Fleet read exposes only the reference name, Assumed status, original URL and source-check date; financial terms and source keys are unchanged. The selected reference is explained in collapsed Vehicle name source details. Names are not presented as verified factory variants. Canonical reference names take precedence over a potentially conflicting OEM label; ordinary assigned vehicles still use their existing make/model. No source or loan evidence is overwritten.

All20dataset-linked accounts have names and retain their original reference URLs/check dates. Candidate and production API checks confirm each vehicle's financial totals and portfolio totals are unchanged.

## Verification

10focused vehicle-name/dataset backend checks and39Fleet frontend checks passed. TypeScript, targeted ESLint and full [PilotCI140](https://github.com/Ajey95/trickee-evify-production/actions/runs/48954939313) passed for application commit55fc992de1abe85f9724fb8239c48736d2f08f8f. Tests cover one selector, exact labels, correct driver/vehicle request pairs, conflicting/ambiguous assignments, account switching with failed reads, source metadata and retained Fleet functionality.

Actual local Next.js pages against the deployed API passed: one dropdown, all20exact codename/name labels, source links and Assumed wording, changing vehicles, Assistant and Driver Profile actions, all eight panels and390px layout. Screenshots were visually reviewed. No response mocks, uncaught browser errors or unexpected API writes occurred. Fresh Google OAuth was not re-tested.

## Deployment state

PR36 is merged to main at07d024a5a1c0a71d8f90224aa8e053727a8c4da4, including the earlier station and review-priority changes. Backend `trickee-backend-aiselector1212a` is now at100%traffic with the existing1CPU/2Gi/concurrency4 configuration. The production API was read back and reconciled after promotion. No database migration, dataset revision or payment/telemetry write was required.

**The visible website update is not published yet.** Vercel accepted a READY preview (`dpl_6ev9gJMrrZY2itF5ZCSnic29iVF1`) but rejected both the main production build and an explicit production deployment with HTTP402 `api-deployments-free-per-day` (>100), retry86400seconds. The preview lacks production-scoped authentication/runtime configuration, so it was not substituted for production or promoted unchanged. No environment, billing, plan, domain or authentication setting was changed.

Production frontend remains `dpl_Dy8TFDeZ6DPKDFXe2QRtaeGHnGuq`, sourcee1eab738. A read-only rendered check of the actual current website confirmed its existing two-selector AI page still loads20drivers/20vehicles against the updated backend without errors. This compatibility check is not a claim that the new single-selector UI is live.

After Vercel's quota resets or the account owner resolves the limit, deploy the latest main source to the existing trickee-evify-live **production** environment and repeat live `/ai` and Fleet map checks. Backend is already promoted; verify its state before changing traffic again. Keep source/preview readiness separate from production publication.

Email sending, hosted-load testing, model training and APK releases remain paused. [Machine qualification receipt](../qualification/2026-12-12/ai-single-vehicle-selector.json).
