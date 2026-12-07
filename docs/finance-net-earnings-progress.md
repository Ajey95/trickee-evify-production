> Website/backend released on 2026-12-05 at main `9ad676d`, Vercel `dpl_5e1EQcTSsUfAPrPmJmxCyHkE6ASq`, Cloud Run `trickee-backend-earnings1205a` at 100%, migration 0017. See `finance-website-release-2026-12-05.md`. The internal Android APK is now built and startup-tested; see `driver-earnings-android-release-2026-12-07.md`. Public signing, native 16 KB compatibility, real-device/account qualification and real rate-card setup remain pending. Earlier checkpoints below are history.

# Net earnings implementation status — 2026-12-05

- Branch: `codex/driver-net-earnings`, from production main `ac53a5b`; original main checkout preserved.
- Implemented: four scoped finance tables/additive 0017 migration, shared pricing/energy/day services, driver/finance/admin APIs and CSV; existing outbox/bill logic reused.
- Driver: post-trip manual/local-rate/unpaid entry, work expense corrections/voids, completeness and energy allocation, daily/seven-day earnings/efficiency, account-specific offline queue/cache and async account/period guards.
- Finance: daily charts, totals, sources, incomplete-day states, efficiency, rates/provenance and export. Missing money or energy remains unavailable.
- Admin: reviewed rates and asset assignments, integrated daily review, documented trip corrections retaining costs, expense/day review, stable submission IDs and distinct company component keys.
- Verified: 147 backend tests, 52 website tests/contracts/timezone checks, 18 app tests; web/app TypeScript, targeted web ESLint, production webpack build, driver release JS bundle, isolated desktop/phone finance/admin browser flows and rate publication/assignment. Fresh independent review completed and all actionable findings fixed.
- Regressions: correction back to an older amount, partial energy intensity, known payout subtotal on incomplete days, cross-trip command replay, enrollment revocation during a write, admin provenance, duplicate UI keys and lost-response expense retries.
- Native release gate: no APK. Gradle repository TLS/HEAD failures prevented native dependency resolution; offline retry also lacked required metadata. See `finance-net-earnings-2026-12-05.md` and `C:/Users/AJEYA/.codex/tmp/finance-net-android-*`.
- Configuration/release gates: publish real reviewed locality/energy/benchmark cards, confirm enrollment, deploy migration/backend/website and build/install the Android release. No production seed, cloud deployment, provider worker or insurer action was performed.
- Automatic verified bill collection remains blocked; the two new entry modes work independently.
- Durable optional browser checks: `docs/qa/`; current isolated artifacts `D:/codex-build/finance-net-qa/`; temporary build/cache files on D: remain outside Git.
- Cleanup: isolated synthetic QA records and session tokens removed; zero-row proof retained; QA servers stopped. Original workspace and production data preserved.
