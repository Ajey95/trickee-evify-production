# Trip completion to finance earnings — proposed design

Date: 2026-11-26. Design only. Extends the finance partner design and implementation plan dated 2026-11-26.

## Required behaviour

After every eligible completed trip, automatically trigger collection of its bill or trip amount and store the result. Daily/monthly earnings and graphs update from the accepted records. Finance data retains `data_tag='finance'` and the owning partner boundary. The amount comes from a connected ride/payment source or submitted evidence; trip completion itself cannot supply an unknown price.

## Existing integration points and a necessary distinction

- `production/backend/app/routers/mobile.py::end_trip` completes `MobileTripSession`, not the operational `Trip` table. Its current repeated end request returns no active session; make the finance-enabled completion flow idempotent.
- `app/services/trip_inference.py::update_inferred_trip` and `update_inferred_trips_for_rows` close operational trips when movement stops. Those segments are not necessarily paid commercial rides. Do not equate each segment with a bill.
- Confirmed source ride IDs are the commercial identity. Link mobile sessions and inferred segments as evidence; one paid ride may have multiple movement segments, and a generic mobile journey may have no paid ride.
- Use explicit finance enrollment/source mapping effective at completion. Only a specifically authorized asset/source/partner mapping can enqueue a finance event. Do not silently import all existing driver history or emit events from a historical telemetry replay. Capture the partner/source assignment on the event; a later reassignment cannot retag it.

## Event and collection flow

1. Driver ends a trip, or a connected ride platform confirms a completed ride. An inferred segment end creates a collection candidate only when linked to a commercial source; otherwise it stays unmatched.
2. In the same database transaction as the completion state, insert a durable collection event into `finance_earnings_outbox`. If the transaction rolls back, neither completion nor event is committed. No external bill fetch occurs inside this transaction.
3. A separate worker polls due jobs, claims each with a lease and retrieves the bill/amount using the configured connector and exact source ride ID. A verified incoming bill webhook or authorized manual submission can satisfy the same job.
4. Validate source, partner, ride identity, driver/asset match, currency, amount and bill status. Save raw source evidence admin-only. Reject conflicting identity rather than guessing from nearby time/location.
5. Persist an immutable accepted revision in `finance_ride_earnings` and mark its collection event resolved in the same transaction. Deduplicate retries, webhooks and manual records by canonical commercial ride and source bill/revision identity.
6. Invalidate/recompute the affected local-day earnings summary, monthly actual and projection. Worker completion durably marks the aggregate dirty; read APIs can derive current totals from accepted earnings while a summary is rebuilt. The existing 60-second finance page refresh displays the change.

Trip completion is fast even when the billing source is offline. Collection uses at-least-once delivery; database keys and transactional revision handling provide one effective counted ride. Do not describe this as exactly-once network delivery.

## Storage and identity

Add `finance_earnings_outbox` as the eleventh finance table: id, `data_tag='finance'`, partner_id, asset_id, verified driver reference when available, source, commercial_ride_id when known, completion origin (`mobile_session|source_ride|inferred_segment`), origin_id, origin_revision, completed_at, payload/context reference, status, attempt_count, next_attempt_at, lease_until, lease_owner, last_error_code, resolved_earnings_id, created_at and updated_at.

Unique producer key: `(partner_id, source, completion_origin, origin_id, origin_revision, event_type)` where event_type is `trip.completed`. That prevents repeated trip-end calls from scheduling the same origin twice. Consumer earnings identity: `(partner_id, source, commercial_ride_id)` plus immutable bill/payload revisions; distinct origins converge to that same ride. A worker rechecks whether an accepted bill already resolves the ride before another fetch/write. Store multiple bills/adjustments for a ride as revisions or identified adjustments, never duplicate full fares. Multiple actual rides within one mobile session remain separate commercial identities.

For mobile trip end, accept optional declared commercial ride reference and fare submission; validate finance enrollment and source linkage on the server. These inputs cannot set partner ownership or mark a bill verified. An unmatched trip may enqueue an `awaiting_reference` candidate but cannot be fetched until a trusted source ride reference exists. A source webhook can arrive before mobile completion: the canonical earnings record is accepted after source validation, and the later event recognizes it instead of counting it again.

The outbox is API-only, RLS enabled, with direct `anon`/`authenticated` table/sequence privileges revoked like all other finance tables. Finance viewers receive only allowed collection status and normalized earnings fields. Connector credentials are server-side, stored through the existing secret configuration, never raw browser fields or outbox payload secrets.

## Sources and evidence levels

Preferred: authenticated provider API lookup by commercial ride ID, backed by signed provider webhook updates. Exact connector endpoints, webhook verification and amount semantics are defined when the actual provider contract is supplied.

Fallback: at trip completion, the mobile app prompts the driver for amount and optional bill attachment if no usable automatic source is configured. Save this as `driver_reported` evidence, separate from `provider_confirmed`. The prompt is a one-time in-app completion action, not an unsolicited external message. Offline submissions retain an idempotency key and upload when connectivity returns. Admin can review/import a documented bill under the same ride identity.

Store attachments in private storage with MIME/size checks and short-lived authorized access; raw bill evidence remains admin-only by the finance design. OCR, if added, creates a proposed amount requiring confirmation; it does not make evidence provider-confirmed. Store declared amount, gross fare, driver payout, fees and settlement status separately. A final bill does not establish payout receipt; show payout due versus paid only when the provider explicitly supplies that state.

The dashboard can show driver-reported totals separately with their coverage/evidence label. Provider-confirmed actual payout and projection must not silently mix unreviewed declarations. A reported zero is a valid recorded value; “bill not available” is null/pending, not zero earnings.

## Worker behaviour and recovery

Use a small dedicated Python worker process and the existing PostgreSQL database, not an in-memory request background task. Claim jobs using `FOR UPDATE SKIP LOCKED`, commit the lease before network I/O, and finalize only if the worker still owns the lease. Lease duration 120 seconds; provider request timeout 20 seconds. A crashed worker's expired lease is reclaimable. Index `(status, next_attempt_at)` and partner/ride references.

Collection statuses: `queued`, `processing`, `awaiting_reference`, `awaiting_bill`, `retry_wait`, `collected`, `manual_required`. Keep bill finality and payout settlement status separate from collection status.

Proposed retry delays after unsuccessful transient fetches: 1 minute, 5 minutes, 15 minutes, 1 hour, 6 hours, 24 hours, 72 hours, then `manual_required`. Honor provider Retry-After and a connector-level rate limit. “Not ready yet” is `awaiting_bill`, not a permanent failure. Authentication/configuration errors go to `manual_required` with an admin-visible reason rather than repeated invalid requests. Invalid identity is quarantined for review. A reviewed replay reuses the same event/ride identity.

Disabling a partner or revoking a source enrollment pauses its collection without deleting evidence. Worker checks current partner/enrollment before claiming and again before persisting; a disabled partner cannot have a new earnings write committed. User membership controls dashboard reads separately; revoking a viewer does not delete company ingestion jobs. Record attempts and provider status codes without credentials, raw bill content or sensitive tokens in logs.

## Updated APIs and interface contracts

- Existing mobile `POST /mobile/trips/end`: idempotent terminal response; optional commercial ride reference / declared fare fields; completion event inserted atomically only for enrolled finance scope. Existing ordinary driver behaviour remains supported.
- `POST /finance/earnings/submissions`: authenticated driver submission using validated own trip/source enrollment, or audited admin submission. Finance viewer role has no earnings-write permission. The driver can submit to their own enrolled trip without gaining general finance dashboard access.
- `POST /integrations/finance/{source}/bills`: provider-specific authenticated callback. Source credential maps to one permitted partner/source, validates signature/timestamp/replay and canonical bill identity. An unsigned body `partner_id` is not authority. Enable only once a real connector contract is known.
- Scoped read earnings APIs additionally return collection status, evidence level, bill finality and data-through timestamp. Export uses the same fields and scope.

Internal functions:

`enqueue_trip_earnings(db, completion: TripCompletionEnvelope) -> FinanceEarningsOutbox | None` — same transaction as trip end, validates enrollment, idempotent producer key.

`collect_due_earnings(db_factory, connector_registry, *, now: datetime, limit: int = 50) -> CollectionRunResult` — worker lease/retry orchestration.

`accept_bill(db, scope: FinanceScope, bill: FinanceBillEvidence) -> FinanceRideEarnings` — validated immutable revision, canonical ride deduplication and dirty aggregate marker, used by worker/webhook/submission/import.

DTOs carry partner/source identity, commercial ride ID, completion origin, normalized amount components/currency, evidence level, bill revision and timestamps. Only server-resolved enrollment supplies trusted partner ownership.

## UI and acceptance

Trip finish shows “Trip saved — collecting earnings”, then collected amount or “bill pending”. If no source is configured, offer amount/bill submission. Finance dashboard displays missing-bill count, pending amount coverage, actual daily/monthly earnings by evidence level and clearly labeled projections. An admin retry/review queue exposes failed source mappings and delayed bills.

Required tests: repeated mobile end, same ride from mobile plus source webhook, multi-segment ride, mobile journey without paid ride, multiple paid rides in one journey, completion transaction rollback, process crash before/after bill persistence, duplicate webhook, webhook arriving first, missing credentials, provider not-ready response, late bill, refund/correction, zero amount, currency mismatch, offline resubmission, expired lease, source disablement and two partners using the same ride ID. Verify one effective earnings amount, preserved evidence revisions, no unrelated operational data exposure and correct monthly reconciliation.

External input still required: billing/payout provider or ride data source, its ride IDs/API/webhook contract and credentials, finance enrollment mapping and bill samples. Pipeline infrastructure and manual collection can be built/tested before that source is available. Automatic fetching becomes live only when a source is connected.
