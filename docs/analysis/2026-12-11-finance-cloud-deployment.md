# Finance website cloud deployment — 11 December 2026

The existing founder website has been updated in place and verified at https://trickee-founder-web-pylmkxap6a-el.a.run.app/emi-demo. Both new images passed Cloud Build, were first deployed with no live traffic, checked, and then promoted to 100% traffic. Readback and authenticated verification completed at 2026-12-11T16:33:42.813439+05:30.

## Source and scope

Application commit `809c916bfd5d8102ad55aee372399f22a21a3b47` was pushed to `codex/voice-pilot-integration`. Follow-up `5102b8a1121b59a417e3ebd0eb90700a07f2602c` only renames a test-helper variable to satisfy Next ESLint; application/build source is unchanged. The immutable images carry the application commit as their OCI revision label. No source merge to main was performed. Paused Android client changes, model-runtime work and unrelated load follow-up work remain outside these commits.

This publishes the current finance implementation and its required already-hosted backend/web dependencies, including consistent dataset-anchored daily work, EMI/insurance explanations and forecasts, evidence/known-zero separation, selected-period charging CSVs, retained chart/navigation refresh and internally scrollable priority accounts. Original model prices, reference dates, EMI inputs/results and insurance plan terms remain unchanged.

## Served versions

| Service | Live revision | Image digest |
|---|---|---|
| Founder API | trickee-founder-api-00006-tam | sha256:ff90016bf3c15793d16dc5033a306a1bf7e45003b5ff78d400ddfb95989ff796 |
| Founder website | trickee-founder-web-00006-rur | sha256:3be0227039781c2dff1eb624a905ed82ff23601c63ce2c2dd1f9d755f2ba60f8 |
| Existing SOC service, unchanged | trickee-founder-soc5-00002-qkf | sha256:b5f40ddc5268e79dd81ec314b847a32f791720ce85bc8f3f2a3bdfdf54bd4ff7 |
| Original production backend, unchanged | trickee-backend-charging1208b | sha256:5f841bd11c29e1a849c87d42e37173b82788003c09dc7e69c1dc5acab6cec0f6 |

Cloud Build: API `dcc508fd-6575-4023-b311-9243f5fb038f`; web `fe33f14c-10e9-42a9-9fa5-cfb251a7d7be`. Existing service accounts, secret references, resources, concurrency, timeouts and non-revision environment were compared unchanged. No new SQL instance, public bucket, mobile build, email send or live lender mutation was performed.

## Deployed data and verification

The consistent SQLite snapshot passed `PRAGMA quick_check` before packaging. It contains alignment manifest `d85af211-8767-56bf-99e7-4665b214f8a8`, all20accounts,1220 appended aligned daily work revisions and unchanged repayment statement revision5 `c5ad57f2-6eff-5341-bcb3-b5c00570d73c`. Snapshot hash and image/build receipts are in the machine receipt. Provider evidence remains dated through6December; the11December seed does not renew it.

Authenticated candidate API checks and subsequent requests through the actual served website proxy compared every account's work, full calculated loan, payments, balances, policy terms and illustrative premium against the local audit. All20matched. All20EMI forecast states also matched. For26October–6December,656charging estimates total₹52,837.73 in the JSON cards, downloaded CSV and daily ledger. Karthik shows Tight, unchanged EMI₹12,789.69 and base funds₹14,733.49.

Actual cloud-browser sign-in succeeded. The priority region contains15accounts, has324px visible height and1069px content. PageDown moved its internal scrollTop from0 to283px. The main portfolio, OEM cards, balances, unknown amount label and forecast links rendered. The live dashboard tab was retained as a deliverable.

Fresh local deployment regression checks:70backend tests and12frontend tests passed. The CI test-helper lint failure was fixed without changing application code; its ESLint check and3alignment tests passed. The corrected GitHub workflow includes real PostgreSQL/Redis backend and migration checks, full frontend lint/build, mobile source checks and secret/env safety. Its final status is recorded below; no claim of a new APK build follows from mobile source CI.

## CI status

Run https://github.com/Ajey95/trickee-evify-production/actions/runs/48768355033 — completed, conclusion `success` at this readback. Full backend suite: 838 passed in317.37seconds against real PostgreSQL/Redis. See the machine receipt for job details.

## Rollback and limits

The prior API `trickee-founder-api-00005-rg9` and website `trickee-founder-web-00004-8p6` remain available for traffic rollback. Roll back only the founder services, using `gcloud run services update-traffic <service> --to-revisions=<prior-revision>=100 --region=asia-south1 --project=trickee-jaswanth-pilot`. The existing SOC service and production backend were read back unchanged.

This remains the existing isolated founder demonstration. The packaged SQLite ledger is disposable across revisions/instances, not a durable production financial ledger. Published price references are preserved; fares, filled activity, driving events and premium tiers remain explicitly illustrative. This deployment does not clear the separate production load, privacy, security or prospective model-accuracy gates. Real email authorization remains a separate existing gate.

[Machine receipt](../qualification/2026-12-11/finance-cloud-deployment.json). Private logs, source hashes, snapshot and downloaded CSV: `C:/Users/AJEYA/.codex/qa/finance-deploy-1211`. Credentials and databases are excluded from Git.
