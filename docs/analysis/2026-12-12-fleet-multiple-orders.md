# Fleet multiple-order selection — 12 December 2026

Order details now offers **Single order** and **Multiple orders**. Complete the existing editor, choose Add order, enter the next unique order ID and its details, then select the rows to evaluate. Individual selection, Select all, Edit, Update order, Remove and Stop evaluation are included. The cart is limited to ten orders per run. Editing an existing ID updates that row rather than creating a duplicate. Drafts remain while toggling modes within the mounted account workspace; they are cleared on account change or leaving the page.

Each selected order uses the same existing wait, assignment and charging services and field validation as the single-order flow. Shared request/context builders avoid separate calculations. Selection does not combine destinations, reserve drivers, approve dispatch or allocate a shared battery budget. The existing battery planner applies to the current editor order, as explained next to the editor. All original charts, history, supervisor checks, navigation and the single-order workflow remain.

Only selected orders are submitted, sequentially; each order's three existing service calls retain their original parallel behavior. Per-order caches retry failed calls without reissuing completed calls within their evidence lifetime. Updating a row clears its cached result. Stop finishes the in-flight order without starting remaining rows. Account, vehicle, session, offline/visibility and supervisor-context changes retire pending work; operational evidence guards and declared-workspace ownership still govern displayed guidance. A successful request receipt is kept separate from authorization. Original server expiry and request elapsed time are retained when displaying results.

Known zero preparation time is preserved by the Finance workspace adapter, replacing its old truthy default that changed 0 to 3. No source files, datasets, financial calculations, payment histories, database tables or API contracts were renamed or replaced. No physical vehicle or dispatch commands were sent.

## Changed files

- `fleet-release/app/(dashboard)/decisions/page.tsx`: modes, scoped editor draft and shared single-order requests; clears retired context after failed account reads.
- `fleet-release/components/intelligence/MultipleOrders.tsx`: cart, selection, independent evaluation, retry/stop behavior and checked result rows.
- `fleet-release/lib/decision-orders.ts`: common field validation, driver/vehicle context and request builders.
- `fleet-release/lib/fleet-workspace.ts`: retains known zero preparation.
- `tests/fleet-release.test.mjs`: five new behavior cases and scoped test-only battery-plan fixture.

All are under `production/trickee-frontend`. Application commit `b55295bc6e39c87e232c143206b842a10caac9fd`; [PR38](https://github.com/Ajey95/trickee-evify-production/pull/38), merge `e4e6b19062669d45e5f101ec8873aff62b7bd2c1`. The changes were assembled through a separate Git index; unrelated local work was preserved.

## Verification

44 Fleet frontend checks passed. Five new cases cover selected-only validation, duplicate IDs/limits/invalid fields, independent copied drafts, selection-only evaluation, known zero preparation, edit/removal and mode retention, partial retry without duplicate successful requests, stopping after the in-flight order, and retiring/clearing a pending cart across account changes. Unit tests use scoped fixture responses; rendered checks below do not mock backend responses.

TypeScript and targeted ESLint passed. A first TypeScript attempt overlapped Next dev regeneration and reported deleted generated `.next` files; after generation completed, the unchanged code passed. Full [Pilot CI143](https://github.com/Ajey95/trickee-evify-production/actions/runs/48958356432) passed for the application commit, including production frontend lint/build and backend regression checks.

Actual local Next.js against the hosted API passed: all 20dataset vehicle/driver options, adding two distinct orders, checking only one, zero preparation, evaluating both, editing one without clearing the other's result, retaining both modes/cart, removal, desktop and 390px layout. Screenshots were visually reviewed. No response mocks, uncaught browser errors or unexpected API writes occurred. An existing approved Fleet QA actor was used; a new Google OAuth sign-in was not tested. Test orders were transient planning drafts, not persisted transactions. See the [qualification receipt](../qualification/2026-12-12/fleet-multiple-orders.json).

## Publication

**The visible website update remains unpublished.** The existing Vercel project rejected production publication: Both the main Git production build and an explicit production deployment were blocked by the Vercel daily build limit (>100). Explicit request returned HTTP402 api-deployments-free-per-day, retryAfter86400seconds.. Production source remains `e1eab738e2f7803069096e7e2a969767e26e0775`. No preview with different environment configuration was substituted for production. No authentication/environment/billing/domain settings were changed. Retry latest main in the existing production environment once the external limit permits it, then repeat the hosted Decisions checks. Backend remains aiselector1212a; no backend rollout was needed.

Dataset revision `2bc9c7a7-0c44-53b8-a9b4-58847d754439`, original evidence dates and account identities remain unchanged. Email sending, hosted-load testing, model training and APK releases remain paused.

![Multiple-order selection on desktop](../qualification/2026-12-12/multiple-orders-desktop.png)

![Multiple-order selection at 390px](../qualification/2026-12-12/multiple-orders-mobile.png)
