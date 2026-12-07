# Location-based charging costs with human correction

User intent: automatically estimate charging expenses from the location and available prices; make manual amount entry optional and let humans correct wrong inferences. Continue the user's existing instruction to implement without further questions. This extends the current driver app and finance/admin website using the existing finance ownership, immutable revisions and daily costing rules.

## Approach and limits

Use recorded charging sessions and their GPS, never a default map centre, as the event source. Prefer a dated, admin-reviewed station/geofence tariff; otherwise try Google Places station discovery and Google Search-grounded tariff discovery. Google Places EV fields describe connectors/availability, not a trustworthy charging price. Generic `priceLevel`/`priceRange`, model guesses, unrelated stations and ungrounded snippets cannot become a tariff. Missing price or energy remains unavailable, not zero. Home/ambiguous locations must not silently inherit a nearby public charger's price.

Alternatives considered: requiring every driver to enter an amount fails the automation goal; treating nearby Maps price levels as electricity tariffs is incorrect. A source-backed, explicitly estimated value with an immutable human override is the chosen implementation approach, selected under the user's delegation of routine implementation choices.

Only per-kWh pricing with a disclosed fixed session fee is automatically supported initially. Do not infer kWh as charger rated power multiplied by elapsed time. Use adequately covered signed charging telemetry if current polarity is known; otherwise an explicitly labelled battery-capacity/SOC estimate with a declared efficiency, or optional driver-reported kWh. Invalid/reversed SOC or missing quantities stays unavailable. Charging start/end continue to work when lookups fail.

## Accounting

Keep consumption-based operating net separate from charging purchases: purchase costs may supply later trips. Preserve human trip/day energy overrides and existing known energy costs. When a trip has known consumed kWh but no cost, a scoped applicable completed charging receipt may supply an explicitly labelled consumption-cost estimate. Prefer a charge linked to that trip, otherwise the most recent prior completed charge on the same finance asset/driver within seven days. Never use a future unrelated charge or cross currencies/owners. Effective battery-energy unit cost includes disclosed session fee spread over purchased kWh and charging efficiency.

Existing `charging_cash_paid` remains reported payments. Add `charging_estimated_cost`, `charging_cost_total` (effective recorded/estimated purchase costs, counted once), and `estimated_cash_after_costs`. Existing `net` remains consumption-based. Never subtract the purchase again from operating net. Linked manual charging expenses replace the matching estimate once; unlinked expenses are separate payments. The UI must explain this and offer a charging-session link for manual charging expenses. Unknown completed charging costs make the new purchase-cost total/estimated cash balance incomplete, rather than treating missing data as free.

## Data and corrections

Add finance-tagged `FinanceChargingTariff` and immutable `FinanceChargingCost` tables in additive migration 0018, with tenant constraints, RLS and no anonymous/public grants. Add nullable `charging_session_id` on immutable FinanceExpense revisions. Tariffs require a source URL, checked date, validity dates, station ID or GPS geofence, currency, per-kWh price, fixed fee and efficiency. Exclude expired/ambiguous tariffs and prefer exact station matches over geofences. No real rate is invented or published as part of implementation.

Charging cost states: `pending`, `unavailable`, `estimated`, `manual`, `excluded`. Preserve the original estimate alongside a correction. Corrections require action IDs, expected revisions and a reason; retries are idempotent and stale edits conflict. Automatic recomputation must never overwrite manual or excluded decisions. An explicit `replace_manual` request is required to return to automatic estimation. One active manual expense may link to a session; prevent accidental duplicate links. Voiding that expense removes its payment, making the estimate visible again if not explicitly excluded.

Create pending finance work on charging completion, commit it with the completion, and resolve it in a background task using a new DB session. Pending work can be retried through a worker command and explicit refresh. Provider networking happens outside financial locks; recheck revision/enrollment before applying results, so a concurrent human edit wins. Unknown/unconfigured services return a clear reason and preserve manual entry.

## Shared API contract

All routes use `/api/v1`; existing auth and finance scopes apply. Finance partners read only. Driver writes are limited to their own sessions and current enrollment; admin writes require `trickee_admin` plus partner/asset validation. Historical charge receipts remain scoped to their original owner, including asset reassignment.

- Existing mobile charging-end request gains optional `charged_kwh` (driver reported); preserve it in session context. Capture a fresh own location when available, including existing recorded location/telemetry fallback only with freshness/ownership checks.
- Existing economics daily response gains root `charging_sessions: ChargingCostView[]`; daily/chart/totals gain the three purchase-cost fields above and a count of missing completed charging costs. Existing response fields remain compatible.
- `GET /mobile/finance/economics/charging/{session_id}?asset_id=...` returns a ChargingCostView.
- `POST /mobile/finance/economics/charging/{session_id}` accepts ChargingCostCommand.
- `POST /admin/finance/economics/charging/{session_id}` accepts the same command with `partner_id` required.
- `GET/POST /admin/finance/economics/charging-tariffs?partner_id=...` lists/publishes reviewed tariffs (POST body includes partner_id).
- `GET /finance/economics/charging-tariffs` is scoped read-only.

`ChargingCostCommand`: `asset_id`, optional `partner_id`, `action_id`, `expected_revision`, `mode: estimate|manual|exclude`, optional `amount`, `currency` (default INR), `charged_kwh`, `tariff_id`, `station_name`, `station_place_id`, `latitude`, `longitude`, `note`, `replace_manual` (default false). Manual/exclude requires a meaningful note; estimate can use automatically captured values. Coordinates are supplied as a pair and validated. Never change the original operational GPS to correct a financial inference; keep corrected inputs in the revision.

`ChargingCostView`: `session_id`, `asset_id`, `revision`, `local_date`, `status`, `amount` (effective purchase cost or null), `estimated_amount`, `currency`, `energy_kwh`, `energy_source`, `unit_price_per_kwh`, `session_fee`, `charging_efficiency`, `source` (manual/reviewed_tariff/google_search/unavailable/pending), `source_url`, `source_checked_on`, `source_quote`, `location` ({latitude,longitude,area,station_name,place_id,maps_url}), `reason`, `correction_note`, `can_edit`, `tariff_id`, optional `google_search_html` and `linked_expense_id`. Missing optional values may be null. Provider HTML is untrusted display-only content: no JS or parent-page privileges.

`ChargingTariffCommand`: `partner_id`, `name`, `region`, `latitude`, `longitude`, `radius_m` (1..25000), optional `station_place_id`, `currency`, `unit_price_per_kwh`, `session_fee` (default 0), `charging_efficiency` (0.1..1, default 1, explicit visible assumption), `valid_from`, `valid_to`, `source_url`, `source_checked_on`. A published row adds `id` and `is_active`. Require finite nonnegative prices and valid bounded dates. Price source review rules match existing reviewed cards.

Provider interface, owned independently: `app.services.charging_price_lookup.lookup_charging_price(*, latitude, longitude, station_place_id=None, station_name=None) -> dict`. Return `status: available|unavailable`, `source: google_search`, price/currency/session_fee, source_url/checked_on/quote, location, reason and optional `google_search_html`. Use current settings/server-side keys and existing external quota/cache controls. Never print keys or log full provider bodies. No arbitrary source-URL fetching. Reject unsupported units, ranges, absent grounding, currency ambiguity and implausible quantities. Respect Google's grounding attribution/display requirements; record provider capability/credential limits honestly.

## User interfaces

Driver: charging start/end uses optional location/kWh already available; Daily earnings shows each charging session, area/station, energy, rate, amount, source/date/status, original estimate vs correction, retry/manual/ignore controls, and optional manual expense linkage. Manual amount is not required when an estimate can be computed. Preserve account-specific queues and stable IDs for edits; account/asset/day switches must not leak data or stale results.

Finance: read-only charging breakdown, purchase-cost totals and comparison chart alongside existing net/efficiency views, with source links and incomplete states. Admin: publish station/geofence tariffs and correct/re-estimate/exclude charging decisions with reason and revision checks. Human corrections are visible everywhere. Source errors must not suppress other expenses or earnings.

## Validation and release boundaries

Tests must cover matching/stale/ambiguous tariffs, known zero vs unknown, quantity sources, wrong currencies, reassignment/revocation, concurrent manual correction vs background lookup, linked expense deduplication/voids, historical ownership, Google failures/missing keys/ungrounded prices, day timezone, no double deduction, and client retry/account isolation. Run backend regression suites, both clients' type/tests/build checks, focused review, and isolated driver/finance/admin workflows. Keep the existing local demo data intact until a copied/migrated fixture is ready. Do not claim live Google price availability, production deployment, physical telemetry or native/public release qualification without current evidence. Automatic verified provider bill retrieval remains blocked.
