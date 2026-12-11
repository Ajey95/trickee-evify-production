# Founder dashboard performance and refresh — 11 December 2026

The deployed founder demo was measured, optimized and checked in the actual signed-in browser. Website: https://trickee-founder-web-pylmkxap6a-el.a.run.app/emi-demo. These checks cover the isolated founder services and ordinary single-user use; the earlier production load qualification remains held. Mobile remains paused.

## Measured hosted API responses

Three sequential authenticated requests per endpoint through the hosted frontend proxy, before and after deployment. Values are median elapsed milliseconds, including transport; they are not concurrent-load percentiles or browser Web Vitals. All requests returned HTTP 200.

| Data | Before ms | After ms |
| --- | ---: | ---: |
| Finance accounts | 1399 | 616 |
| Portfolio charts | 460 | 396 |
| Bajaj dashboard | 285 | 139 |
| Vehicle history | 221 | 180 |
| Vehicle finances | 172 | 128 |
| Battery forecast | 140 | 125 |
| Pilot metrics | 817 | 776 |

Main Finance response improved by 56%. Its decoded JSON remains 942,909 bytes; actual gzip wire bytes measured separately were 156,338, an 83% reduction. Decompression and all 20 accounts were verified. Slow client networks, new sessions, cold restarts and concurrent traffic can differ.

## Changes

The earnings calculation previously loaded receipt payloads for all historical revisions before discarding old/out-of-window rows. It now reads scoped revision metadata first, selects the latest revision of each record, then loads full receipts only within the required window. Tenant, source, as-of, cancellation and currency checks remain in place. Selecting the latest correction before applying the date window prevents older records from reappearing. Large API responses use the installed Starlette gzip middleware with modest compression effort; no new dependency or authorization cache was introduced.

Costs still included the refresh revision in its React key, remounting its controls on every refresh. Its key now represents the actual partner/replay scope, and it uses the existing Finance read hook. Same-scope data and controls remain mounted while refreshing; scope changes or denied access still withdraw previous facts. Background data refresh is every 60 seconds while visible and online.

## Live browser results

| Page | Click to visible ms |
| --- | ---: |
| Portfolio | 1728 |
| Accounts | 1427 |
| Earnings | 1493 |
| Costs | 1075 |
| Battery forecast | 1466 |
| Shared plans | 1257 |
| Insurance | 1379 |
| Reports | 752 |

Each page displayed its meaningful content. These observations include browser-tool/state-inspection overhead and are not precise render instrumentation. No browser error or warning was captured. On Costs, Neha's selected vehicle and chart zoom (1 of 2 points) survived 104 seconds on the visible page, spanning the configured refresh interval, and a subsequent manual Refresh finance data action. The URL stayed on Costs. This checks visible retention; no resource-request counter or full-page navigation instrumentation was available.

## Verification and deployment

Focused dealer/forecast/API tests: 25 passed. The latest-revision-outside-window regression was extended and rerun: 1 passed. Frontend chart/navigation/refresh checks: 4 passed, including Costs vehicle and zoom retention. TypeScript, targeted ESLint, compression round-trip and the cloud production build passed. Existing backend UTC deprecation warnings remain.

Current API revision: `trickee-founder-api-00003-rp9`; web: `trickee-founder-web-00004-8p6`; SOC: `trickee-founder-soc5-00002-qkf`. Non-secret samples and release identifiers are in `docs/qualification/2026-12-11/founder-performance.json` and `founder-release.json`. Private build/deployment receipts remain outside Git. The original production backend remains unchanged; this work neither merges the branch into main nor clears production security, privacy or load gates. No real email was sent.
