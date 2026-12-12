# Route Intel and seven-day picker corrections

The live baseline reproduced broken `marker-icon.png` assets (naturalWidth0), zero plotted SVG paths, and a departure card saying Route pending after a successful comparison. The coordinate list contained many nearby fixes; the old0.0001-degree selection tolerance marked several as selected. The earlier pagination limited DOM size but did not solve that selection ambiguity.

A compact search/select now edits exactly one active endpoint, compares exact coordinate identities, and scopes saved locations to the chosen vehicle. Every saved coordinate remains searchable with its own vehicle association. Coordinate entry retains known zero and validates bounds. SVG circle markers remove missing image dependencies; both endpoints and a dashed connector are plotted. The connector is explicitly not a measured road path. Source uncertainty remains visible.

The departure card now uses the available informational route, keeps decision_authorized=false for estimated plans, maps the existing buffer field, displays estimated battery change and explains missing departure timing. Route energy charts show readable names and kWh, preserve zero, and avoid entrance animation hiding initial bars. Work-duration estimates are labelled accordingly.

Seven-day planning now sends the selected vehicle_id, uses a fixed chosen destination by default and retains daily destination rotation as an explicit checkbox. Generation checks retire stale builds when inputs change; manual and automatic building remain supported. No database, source dataset, revision, payment, financial calculation, model or backend changes.

Checks before publication:70 general and54 Fleet tests passed;40 affected tests re-run after final UI corrections. TypeScript and targeted ESLint passed. Actual browser used unchanged live API responses through local Next runtime; endpoint selection isolation, three map SVG paths, visible chart bars, departure card, seven rows, vehicle switch, optional rotation and390px layout passed. No unexpected server writes or uncaught page errors. The temporary local server was stopped and its generated guidance changes removed.

Focused self-review: no raw location was merged into another or discarded, cross-vehicle preset association is retained, unknown coordinates are not converted into observed fixes, source statuses and authority gates are unchanged. The selected points do not provide verified road geometry or a timed departure. Final live deployment verification is pending below.
