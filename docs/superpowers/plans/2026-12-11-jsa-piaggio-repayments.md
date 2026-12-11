# JSA and Piaggio demo repayment correction

> **For agentic workers:** Use superpowers:executing-plans inline; no subagents, commits, deployment or emails. Existing dirty work must be preserved.

**Goal:** Correct only six isolated local demo examples, with full immutable statement coverage and honest zero/unknown amounts.

**Architecture:** Dedicated SQLite/demo-only seeder appends one complete statement through the existing importer. Fixture-only immutable metadata preserves unchanged rows original evidence dates and revision-specific synthetic payment dates/scenario labels. No loan pricing, forecast policy, telemetry, identity, expense or membership mutation.

**Spec:** User requirements in this chat,11December2026.

- [x] Snapshot current dirty tree/local SQLite; inspect six before scenarios and all other records.
- [x] Add failing focused tests for1/1JSA,2/2Piaggio scenarios, immutable/idempotent complete revisions, fresh/old evidence, known zero versus unknown and exact forecast reserves.
- [x] Implement targeted seeder and bounded internal demo metadata; show synthetic scenario labels and honest unknown amounts on existing account screens.
- [x] Run focused backend/frontend checks; reseed only verified local dealer-finance-demo and compare every table/previous row/other-OEM account.
- [x] Verify local APIs, portfolio/OEM/account/alerts/CSV agreement and rendered six account pages.
- [x] Record exact before/after sums/dates,revision,checks and limitations; update workspace context/logs.

Review: preserve current23percent/36month/20percent-down assumptions; complete80-row snapshot; future follow-up dates cannot manufacture arrears; current reporting date is explicit; old carried-forward facts retain their original evidence age. Payment dates belong to the new immutable revision, not mutable asset history. No missing evidence becomes zero. No entire real-loan-history claim.
