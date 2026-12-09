# Trickee workspace context

Updated10 December2026 (Asia/Kolkata). Current task: Finance website remake with a clean dealer dashboard, portfolio → OEM → vehicle card flow, detailed graphs and receipt-level glassbox calculations. No new reference images; mobile builds remain paused. User prioritises outcome per credit and requires clear sources, unknowns and calculations rather than unexplained scores.

## Workspace and actual application

Canonical checkout E:/vab-downloads/trickeeomen/trickee-evify-production/.worktrees/finance-partner, branch codex/voice-pilot-integration, remake baseline8c455f8. Leave the original dirty checkout alone. Live local web http://localhost:3000 (proxy to18897), API127.0.0.1:18896; qualified Node24 source mirror D:/codex-build/oem-showcase-web. Use the current Codex runtime Node, not system Node21. Credentials remain outside Git. /emi-demo signs into the actual Finance role; the separately authorised Google account also retains its local Finance membership.

## Finance result and data boundaries

Finance has compact top navigation/no sidebar, financial/urgent cards, OEM/vehicle cards, lazy chart views/tabs, clicked calculations, a small payment-first bell, account search/pagination, daily trip/charging/expense detail, authenticated reports/CSVs and member email preferences.20 vehicles/80 declared instalments/1,200 distinct workdays live in separate dealer-finance-demo; each day has5 trip receipts/2 charging stops. Actual provider history remains in showcase-isolated and has no invented borrower money; isolated-programme-demo is preserved. Historical source inventory/projection versions are not re-ingested or rewritten.

Daily contribution subtracts fees, consumed energy and other work costs once. Cash after purchases subtracts purchased energy instead. Current EMI target, gap, unit contribution, similar-trip estimate, work capacity and missing settled-cash evidence are visible on click. Unknown instalments or energy remain unknown; no bounce probability, issued carbon money, current driving authority or insurer approval is invented. Driver household goals/wallets remain private. Ordinary finance assets retain existing telemetry/earnings/insurance access.

Coverage, arithmetic, review fixes, graph qualifications and exact verification are in docs/analysis/2026-12-10-finance-remake.md; execution ledger docs/superpowers/plans/2026-12-10-finance-remake.md. Focused backend42passed; frontend165passed; production build/types and changed-component lint passed. Actual browser verified receipt flow, alerts, chart navigation, CSV download and responsive views. Local artifacts D:/codex-build/oem-showcase-20261209. Email provider is unconfigured; no live email or subscription activation was performed.

## Publication and prior release gates

No main merge, GitHub push, cloud change or production promotion belongs to this remake. Prior draftPR12 is https://github.com/Ajey95/trickee-evify-production/pull/12; recheck live state before any future publication. Prior release evidence from9December (not requalified here): hosted100-vehicle test failed with high latency/errors/missing updates; organisation153384967636 logging.sinks.list remains denied and the user said admin inventory/access is currently unavailable. Keep private sharing/query tickets disabled and release/load/security gates held. Do not renew the14December public-road source expiry by build/restart clock.

The9December implementation/release record is retained in Trickee/analysis/built_implementation_and_remaining_work.md, Trickee/analysis/daily_logger.md and docs/qualification/2026-12-09/RELEASE_REVIEW.md. Those historical test counts, container scans, cloud cleanup and deployment pins are not fresh readbacks for this task. Any future release needs the documented migration/runtime-role/traffic/served-version checks and renewed bounded load evidence. Preserve unrelated workloads.
