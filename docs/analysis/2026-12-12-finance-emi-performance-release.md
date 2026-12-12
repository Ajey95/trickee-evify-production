# Finance EMI explanation and page performance release


## 12 December 2026 — EMI explanation and page performance release

User authorized production publication. Release branch codex/finance-emi-release-1212 starts from origin/main 318be3c and excludes the dirty development checkout and unpublished recorded-distance-v3 revision. Added accessible daily cash-to-EMI explanation using the existing forecast engine, exact dated allocations, selected day context and matching CSV rows. Financial terms and payment history unchanged. All 20 production account/Fleet payloads matched before versus API candidate. Route Intel previously rendered 11,215 location buttons; now pages 24 searchable locations without dropping coordinates. Map setup survives parent renders and cancels timers on navigation; unopened Fleet screens load separately.

Checks so far: 19 backend tests, 46 focused frontend tests, three map performance regressions, TypeScript and targeted ESLint. Initial browser timing: Finance14.94s, Fleet15.30s; several warm Fleet routes below1s. API baseline Fleet9.06s/19.1MB decoded, Finance2.69s/3.18MB. First page audit had invalid-route and selector issues and is diagnostic only; final checks pending. No production DB/seed/migration/payment/identity mutations. Backend candidate emiinfo1212a at zero traffic, further final qualification required before promotion.

The backend is an additive four-file overlay on the exact waiting-time1212b production image. No source files, receipts, financial schedules or activity revisions are replaced. Roll back with the prior Cloud Run revision and Vercel deployment dpl_Dy8TFDeZ6DPKDFXe2QRtaeGHnGuq.

Performance acceptance uses single-user, sequential real browser navigation, measured to usable page content. This is not hosted load testing. No zero-lag guarantee or load/capacity claim.
