# Production road routing

The Fleet road preview uses a private OSRM service, an immutable India OSM extract,
and the existing Leaflet/OpenStreetMap interface. No public demonstration endpoint
or estimated work leg is a substitute for a failed road request.

`cloudbuild.json` first checks the pinned official OSRM image, downloads and checks
the extract, caches that source in the private project build bucket, and stores the Dockerfile in the dedicated private road-build bucket. It only
prepares sources; it does not publish a routing image. Run `build-on-vm.sh` on the
isolated temporary 128 GiB index builder to extract, partition, customize and
push the image to `fleet-road-routing`. The project's standard Cloud Build
worker ran out of memory on the full India extract. The extract URL and expected
length are pinned in `download.py`; every range and the final provider MD5 are
checked. Refresh both pins together for a new source snapshot. Original vehicle
datasets are unrelated to this road-network snapshot and must remain unchanged.

Deploy the routing image as `trickee-road-routing` in `asia-south1`, project
`trickee-jaswanth-pilot`, with a dedicated service account and authenticated
invocation. Grant `roles/run.invoker` on this service to the existing backend
service account only. It needs no database or application-secret access.

Set both `ROAD_ROUTING_URL` and `ROAD_ROUTING_AUDIENCE` on the backend to the
router's canonical Cloud Run service URL. The backend obtains a short-lived
service identity from Cloud Run metadata; application login tokens are never
forwarded. A mismatched audience or unavailable identity withdraws the preview.
Retain the backend's other environment, SQL connections, model configuration and
`DEMO_SEED=false`. Do not activate a financial data revision for this release.

Qualify a no-traffic backend revision before moving traffic. Check unauthenticated
router rejection, authenticated road responses, endpoint snapping, alternatives,
route geometry, distance/time, missing-route handling, and the signed-in Fleet UI.
Compare the recorded Finance table fingerprints after the rollout. Keep the old
backend revision and website deployment available for rollback; financial records
and raw observations must not be rolled back or reseeded.

The car profile estimates road travel time. It does not provide live traffic,
guarantee access for a commercial three-wheeler, confirm a historical vehicle path,
or authorize driving. Battery predictions retain their independent evidence and
planning assumptions. Hosted load tests and notification sending remain paused.

The temporary index builder uses the existing production build identity and an
isolated network with no ingress rules. Configure a 90-minute maximum VM runtime,
disable automatic restart, and delete its boot disk with the VM after checking
`build1213/build-result.json` and `image-digests.json`. The startup script also
shuts down on success or failure. A source-preparation build succeeding does not
mean the routing image or service is ready. No new project-wide role grants are
needed; the serving identity remains separate from the build identity.

## Released configuration and rebuild notes

13 December 2026: the private service is READY at
`https://trickee-road-routing-pylmkxap6a-el.a.run.app`, using image digest
`sha256:583a4b5ae46c3b5a5147646a379b8da2f7cc73b724147cc7f7fb8888040d783e`.
The India extract MD5 is `c912268c0d01b8a3fa4a7b53ccad16d3`.
Router capacity is 2 CPU / 8 GiB, concurrency 16, minimum 1 / maximum 2;
startup uses memory-mapped graph files. The API also retains one warm instance
(service-level minimum 1, existing maximum 3) to reduce scale-to-zero delays.
These warm instances incur ongoing infrastructure charges. No hosted load test
or capacity guarantee is implied.

Publish the large indexed image with Skopeo OCI gzip level 1, bounded to 2400
seconds; the default Docker compression exceeded the earlier 900-second bound.
Snapshot the build log before upload to avoid uploading a changing file. The
successful recovery reused completed index files rather than rebuilding them;
its result is `build1213/recovery-result.json`. Keep the immutable source and
image digest for reproducibility. Delete the one-off builder VM/disk and its
isolated subnet/network after verification; keep serving infrastructure.
