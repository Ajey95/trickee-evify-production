# Finance and Fleet loading follow-up — 12 December 2026

The optimized backend is live on trickee.co.in as `trickee-backend-speed1212c`, with 100% traffic. Source PR [25](https://github.com/Ajey95/trickee-evify-production/pull/25), head `5f3b9bddeeb134f152bd77927975819264cfebaf`, merged as `ed1ad149a956c1de43cf1529508ad21e06de8ef9`. Production frontend deployment `dpl_7k8Mff7T416AhhcUio4SSwkigWy1` is READY; frontend source did not change in this follow-up.

## Cause and change

Summary reads loaded the complete immutable receipt payloads, including activity evidence that only detailed views need. A read-only profile of the 1,220 active receipts measured 211,249,165 bytes of JSON; the financial projection measured 10,433,353 bytes. PostgreSQL now parses and projects each receipt once, and summary callers use the shared projection. Fleet retains all existing exposed days, trips, stops and locations. Detailed evidence still reads the full original payload.

The existing Redis stores gzip-compressed, immutable receipt projections for one hour. Every request first reads current authorized metadata, revision selection, amount and payment status from the database. Keys include company, vehicle, receipt identity, payload hash and projection variant. Corrupt entries, cache outages and full-detail requests fall back to source reads. This avoids caching changing financial status or bypassing workspace authorization. Unnecessary recursive Python JSON encoding was removed on the two large dashboard responses.

No schema, raw telemetry, activity revision, payment history, financial assumption, membership, role or feature changed. Existing 2 GiB memory and concurrency 4 settings remain. No new infrastructure was created. The original dirty application files in the Finance worktree were preserved; focused source changes used a temporary Git index.

## Measured results

These are single bounded checks, not throughput tests or percentile guarantees.

| Read | Prior serving release | First projection-cache fill | Repeated read |
| --- | ---: | ---: | ---: |
| Fleet API | 26.17 s | 15.12 s | 6.92 s |
| Finance API | 30.12 s | 7.75 s | 2.92 s |

The final actual website check rendered Finance in 9.48 s, Fleet in 6.58 s, Trips in 0.23 s and Reports in 4.49 s. Mahindra details, including selecting 2 December and waiting for that date's actual response, passed in 11.89 s. This used the live www.trickee.co.in website with no API response substitution, the existing authorized Fleet actor and the actual navigation links. There were no uncaught page errors or unexpected API writes.

Earlier browser runs were much slower: Finance/Fleet 105.88/56.58 s and 40.11/29.47 s. The trace on the latter measured Fleet's first response byte at 4.63 s but total response transfer at 28.19 s (2,040,885 encoded bytes). Finance similarly spent time transferring its response. Therefore the final warm timings must not be represented as guaranteed first-load speed: cold cache, network transfer and first browser assets can still cause substantial delays. An earlier direct vehicle reload timed out; the final check followed the Fleet vehicle link and passed. No claim is made that all network variance is eliminated.

## Reconciliation and verification

- All 20 accounts and all existing 180 API paths remained present. Anonymous access was rejected and a foreign company request was rejected.
- All Finance account data and Fleet days, trips, stops and presentation locations matched the previous serving release. Money strings were compared exactly. Optional absent/null fields were normalized; only existing weekly chart binary-float sums were compared to 8 decimal places.
- The 26 October–6 December window still totals 71,942.41 km, ₹13,66,905.79 payout, ₹11,64,303.00 operating earnings, ₹58,762.64 charging purchases and ₹11,64,258.33 cash surplus.
- The actual portfolio CSV was downloaded and parsed: 20 rows, payout ₹13,66,905.79. Finance overdue cards showed ₹1,44,041.57. Fleet Reports showed ₹9,890.02 charging purchases for its report window. Mahindra ckiv000001691 showed zero screened coordinate samples on 2 December; no recorded GPS was fabricated.
- 56 focused backend tests passed after the cache addition, including cache scope/fresh-status/outage/corruption checks, compact reads, financial forecasts, revisions, evidence and Fleet wire responses. Pilot CI run [109](https://github.com/Ajey95/trickee-evify-production/actions/runs/48941811055) succeeded on the exact deployed source head. The prior broader 69-test pass preceded the cache addition. No new frontend code needed testing in this follow-up.
- Cloud Run's final 25-minute error check returned no severity ERROR records for this revision. Environment, secrets, service identity, volume mounts, CPU, memory, concurrency, timeout and schema compatibility checks passed.

The dataset stays at immutable revision `2bc9c7a7-0c44-53b8-a9b4-58847d754439`; its reporting date stays 11 December 2026 at 18:00 IST and provider evidence remains dated through at most 6 December, varying by vehicle. Processing today does not imply fresh vehicle evidence. JSA/Piaggio payment scenarios and all other protected history are unchanged.

Hosted-load tests, email sending, model training and APK release remain paused. Fresh Google sign-in and new driver enrollment were not performed. Full details and earlier source-quality limitations remain documented in [the dataset release report](2026-12-12-vehicle-activity-revision.md).

Machine-readable evidence: [dashboard-loading-speed.json](../qualification/2026-12-12/dashboard-loading-speed.json). Local browser screenshots, the downloaded CSV and request traces are in `C:/Users/AJEYA/.codex/qa/activity-revision-1211/`; private authentication files and raw account responses are not committed.
