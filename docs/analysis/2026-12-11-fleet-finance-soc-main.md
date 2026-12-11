# Main Fleet Finance and SOC energy planning — 11 December 2026

Release worktree is based on the deployed Fleet release e2a6c14, retaining all existing main-site roles and Fleet screens. The original dirty Finance/mobile worktree is untouched. User authorized integration, merge to main and deployment to trickee.co.in.

## Implementation

Finance is available from Fleet sidebar and uses the existing main layout/theme. The complete current Finance views, account drilldowns, charts, reports, notifications and CSVs are ported. Fleet access is restricted to the declared Finance demo company only when every linked asset is wholly owned by the user's fleet; mixed, foreign, deleted, inactive and Driver access is denied. Actual Finance partners retain explicit membership checks. No user role or identity was changed.

A shared server-side energy planner connects the SOC ensemble, compatible guarded fallback, timely BMS readings and dated declared inventory to route range, arrival SOC and charging suggestions. It uses the exact selected vehicle and trip distance for the charging preview. The range-by-route chart uses the same source snapshot. Archived replay dates are visible; source failure reasons, consumption period, capacity, reserve, energy margin, tariff reference and formulas are available on click. Unknown evidence stays unknown; a known zero stays zero. Nothing grants driving permission, dispatches a vehicle or starts charging.

The SOC model service and weights remain unchanged. The feature consumes its existing authenticated results; archived forecasts are not represented as live telemetry. Verified live profiles can supply future five-minute outlooks, with their target timestamp. Unsupported Piaggio, timeout, malformed evidence, stale or future-issued forecasts degrade explicitly to a valid dated source or unavailability. Conservative two-decimal rounding is documented. Capacity/consumption estimates and charging budgets remain illustrative, not measured battery certification or a station bill.

## Database and compatibility

Backup1796995214064 completed SUCCESSFUL. Additive Alembic0019 creates only report subscription/delivery tables. Import appended56synthetic Finance ingest batches, preserving repayment revision5 and all20accounts/80instalments; repeat import adds zero rows. Every prior row in46existing tables was compared unchanged. No source identity, telemetry, trip, expense, loan price, policy input or existing earnings revision was imported over or rewritten. Absent source creator foreign keys map to an existing administrator; statement payloads, checksums and source timestamps remain original. Early failed import checks rolled back their data transactions; no partial statement import was published.

The main production runtime retains its existing actor/domain authorization. Newer RLS helper RPCs are used only when a serving actor scope actually exists; otherwise the same scoped ORM queries used by this main runtime are retained. Finance-only gzip preserves no-store and leaves operational responses untouched. Original production dependency lockfiles and physical safety logic are retained.

## Verification and release status

Focused backend87passed before the final narrow planner hardening; final planner/access/compression18passed plus an added timeout test. Frontend/Fleet19passed, TypeScript and production standalone build passed. A full corrected release run and cloud/browser checks will be appended to the final receipt. PostgreSQL read checks over the actual main database loaded20accounts with unchanged23%/36month loan terms, repayment revision5 and a genuine ensemble-backed plan; unsupported Piaggio used explicit inventory fallback. No email was sent and no mobile build was performed.

Cloud rollout and main merge are pending at this source checkpoint. Exact live SHA/revisions, hosted role/fallback/CSV checks and rollback instructions will be recorded in docs/qualification/2026-12-11/fleet-finance-soc-main.json after verification.
