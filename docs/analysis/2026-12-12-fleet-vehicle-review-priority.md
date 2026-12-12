# Fleet vehicle positions and review priority — 12 December 2026

The map position panel now supports Critical, High, Medium, Low and Needs verification, with a filter and all20vehicles in a scrollable list. Higher priorities appear first. Map marker text/colours, card badges and the scoped High/Critical count use the same backend priority; the browser does not recalculate thresholds.

“Reported vehicle positions” is now “Vehicle positions”, since the panel includes both recorded and estimated locations. Each card identifies its position evidence, shows the original position time or estimate date, and separately identifies the battery value and its own time. Estimated inventory is labelled EstimatedSOC; a GPS timestamp no longer makes it appear to be recorded battery evidence. “Recorded heuristic” is removed. The classification is labelled as a review priority, with method and source date collapsed until clicked.

## Rules and evidence

The shared Fleet dataset service derives review priority from the existing shared energy-plan output. Critical means planningSOC below the plan's15%reserve. High means SOC from the reserve up to, but not including,25%. Otherwise source-data flags produce Medium, and no elevated threshold produces Low. Missing or invalid planning evidence produces Needs verification. These are dated planning rules, not a fault diagnosis, a current safety assessment or driving clearance. Estimates remain estimates, and `decision_authorized` remains false.

For the current26October–6December period there are2High,8Medium and10Low priorities. There are **no Critical vehicles in this period**. Critical behavior is covered by boundary and rendered-component tests; no Critical examples or vehicle evidence were manufactured. High accounts are ckiv000001968 and ckiv000002466. Mahindra ckiv000001691 keeps an estimated location and battery value without acquiring recordedGPS.

## Checks

35focused backend checks and36Fleet frontend checks passed. TypeScript, targeted ESLint and full [PilotCI138](https://github.com/Ajey95/trickee-evify-production/actions/runs/48953628035) passed on the application commit. Checks cover boundary values and known zero versus unknown, invalid/undated plans, source-data flags, recorded versus estimatedSOC, independent location/battery clocks, all20cards, priority order/filter, refresh persistence, backend-to-map projection and previous Fleet features.

The deployed candidate API confirms all20accounts and every vehicle/portfolio financial total are unchanged, each priority matches the shared plan and original timestamp, and station results remain22listings around19recorded coordinate histories. Stop information remains present.

Actual local Next.js pages against the deployed candidate API passed desktop/mobile checks without response mocks:20cards,Highfirst/filter, truthful emptyCriticalfilter, separate source/date labels, refresh persistence, matching High map marker, Mahindra estimated location,390px layout, and retained stop/station controls. Screenshots were visually reviewed. No uncaught browser errors or unexpected API writes occurred.

## Release state

Ready in PR36, application commitb483c1ee862a9cda183ab35dc07bc088720c9cce. Candidate `trickee-backend-vehiclepriority1212a` is ready at0%default traffic. Production remains unchanged. The current `trickee-evify-live` Vercel status still reports a build/deployment-limit failure and no deployment for this commit exists in that project. This is **not live on trickee.co.in yet**. No billing, domains or plan settings were changed. The earlier station report's quota-resolution steps still apply, using this newer candidate and application commit; verify latest source and configuration before publication.

No dataset revision, original telemetry, payment history, financial terms, role boundary or schema changed. Model training, hosted-load testing, emails and APK releases remain paused. Detailed machine evidence is in [the qualification receipt](../qualification/2026-12-12/fleet-vehicle-review-priority.json).
