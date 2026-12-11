# Finance chart zoom and refresh retention - 11 December 2026

## Delivered locally

Added Zoom in, Zoom out and Reset to the shared finance line/bar chart. The range selector supports panning and keyboard adjustment. Each chart has independent bounded index selection, a visible point count, full-range reset and a matching numeric time domain when zoomed. Null values remain gaps; a single visible point remains visible. Existing full source-value tables/export semantics are retained. Raw earnings and charging-purchase charts now reuse the same component rather than having separate controls. Heatmap/table paging remains unchanged.

## Reload/reset cause and fix

The finance workspace has a 60-second refresh; there is no 10–15-second full-page reload timer in the inspected finance code. Both useDealer and DealerPage history fetching cleared their data before requesting the next snapshot, causing the loading branch to replace/unmount AssetRecord and discard tabs, open disclosures, quote edits and chart state. Recorded vehicle/insurance and daily receipt readers had equivalent resets. Local development source changes can also trigger Next hot refresh; no source synchronization loop was found or added. The user's reported exact 10–15-second interval was not independently established.

New useFinanceRead keeps the existing component tree for the same request scope while a background response is pending. A different company/asset/date scope or historical playback cutoff immediately withholds the old data, cancels prior requests and starts the new read. Failures withdraw old facts rather than leaving an unauthorised record visible. Recorded insurance's paired detail/history requests retain the same-scope view until both succeed. Authentication/role/consent gates and backend authority checks remain unchanged.

Finance account tabs, work/range subviews and portfolio insight choices now live in URL parameters, using Next's documented native history integration. The live check caught a URL-to-tab sync issue: forwarding Next's existing __NA history marker bypasses its search-parameter store update. Passing null lets Next copy its own router state and notify useSearchParams correctly. Both tab selection and finance-company/date selection now use that supported boundary. The authored regression models this Next history behavior. Manual page reload/back navigation can restore those selected views without a new server navigation for each tab click. Generic disclosures and unsaved quote fields survive background refreshes, not a full manual browser reload or a real account/access change. Chart zoom survives the same-scope finance refresh; full browser reload resets graph zoom.

## Scope and implementation

Shared helpers: hooks/useFinanceRead.ts, hooks/useFinanceView.ts and lib/chart-window.ts. Consumers: dealer.tsx, DealerPage, RecordedVehicle, RecordedInsurance, DailyEarnings, FinanceEarningsView and ChargingPurchases. No dependencies, backend changes, migrations, service restart, source push/deployment or mobile build. Changes are local above3026086, synced to D:/codex-build/oem-showcase-web at http://localhost:3000.

## Verification and hold

Full frontend no-emit TypeScript check passed. Targeted ESLint passed after removing one unused destructuring binding; whitespace check passed. Authored tests/finance-navigation-chart.test.mjs for zoom bounds/centering, same-scope editor retention, cross-company withdrawal, denied refresh and URL persistence/prototype-key rejection. Automated tests are intentionally unrun under the user's existing pause. No production build, load test or mobile build executed.

Actual local UI: Charge history zoomed380 ->190points; Zoom out restored380. Finance refresh retained the selected Usage tab and190-point zoom. A renewed local demo login was needed because the prior browser session had expired. After 82seconds, including the 60-second automatic update interval, Usage remained selected with190of380points shown. Tab clicks updated the visible page after the native-history fix. Work & range plus EMI plan & graphs persisted in tab=work&work_view=plan and were both still selected after an actual full browser reload. The finished live page remains available in the existing browser tab.
