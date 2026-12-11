# Fleet Finance and SOC energy planning release

User authorized Fleet Finance navigation, unified theme, merge to main, SOC-informed range and charging with graceful fallback, and deployment to the existing main website. Preserve the current production Fleet release, unrelated dirty/mobile work, database rows, existing price/EMI/insurance inputs and physical safety guards.

- [ ] Base an isolated worktree on the currently deployed Fleet release; port the Finance workspace and required scoped read/what-if APIs without replacing unrelated roles.
- [ ] Allow active Fleet users only the explicitly linked synthetic Finance company wholly owned by their fleet; test foreign/partial fleet and Driver denial, exports and revocation.
- [ ] Embed all Finance pages in the main sidebar/theme and preserve dates/navigation/refresh controls.
- [ ] Add a shared informational energy planner. Prefer valid SOC model evidence, then compatible guarded evidence, then dated measured SOC or explicitly estimated inventory. No numeric fabrication, old replay presented as live or vehicle authorization. Match consumption evidence to forecast time.
- [ ] Connect planning output to Finance range and Fleet charging/range views; expose sources, timestamps, reserve/energy/tariff calculations and failure reasons on click.
- [ ] Focused tests, production build/types/lint and PostgreSQL parity; safe additive data/migrations with backup/retention checks.
- [ ] Merge qualified release to main and push; stage/promote the main API and website; verify served SHA, roles, range/fallback/charging/Finance/CSV in the browser and record evidence.
