#!/usr/bin/env bash
# One-time high-memory indexing; the serving service has a separate identity.
set -euo pipefail
mkdir -p /work
exec > >(tee -a /work/build.log /dev/console) 2>&1
cd /work
SDK=gcr.io/google.com/cloudsdktool/google-cloud-cli:stable
OSRM=ghcr.io/project-osrm/osrm-backend@sha256:86140c634512916259f51e59587d9ef828e5551fe4a893a1115d71069cf82775
BUCKET=gs://trickee-road-build-397358873357
IMAGE=asia-south1-docker.pkg.dev/trickee-jaswanth-pilot/fleet-road-routing/router:india-1213
cloud() { docker run --rm --network=host -v /work:/work -w /work "$SDK" gcloud --quiet "$@"; }
finish() {
  code=$?
  trap - EXIT
  set +e
  printf '{"exit_code":%d,"finished_at":"%s"}\n' "$code" "$(date -u +%FT%TZ)" > /work/build-result.json
  if command -v docker >/dev/null; then
    cp /work/build.log /work/build-upload.log
    cloud storage cp /work/build-result.json /work/build-upload.log "$BUCKET/build1213/"
  fi
  shutdown -h now
  exit "$code"
}
trap finish EXIT
export DEBIAN_FRONTEND=noninteractive
timeout 300 bash -ceu 'apt-get update -qq && apt-get install -y -qq --no-install-recommends docker.io python3 ca-certificates curl skopeo'
systemctl enable --now docker
timeout 600 docker pull "$SDK"
timeout 600 docker pull "$OSRM"
cloud storage cp "$BUCKET/source/india.osm.pbf" "$BUCKET/source/source.md5" "$BUCKET/source/source.json" "$BUCKET/source/Dockerfile" "$BUCKET/source/.dockerignore" /work/
python3 - <<'PY'
import hashlib
from pathlib import Path
with Path('india.osm.pbf').open('rb') as source:
    digest=hashlib.file_digest(source,'md5').hexdigest()
assert digest == Path('source.md5').read_text().split()[0]
assert Path('india.osm.pbf').stat().st_size == 1722146008
print('Road source checksum passed',flush=True)
PY
timeout 2400 docker run --rm -v /work:/data -w /data --entrypoint osrm-extract "$OSRM" -p /opt/car.lua --threads 8 india.osm.pbf
timeout 1200 docker run --rm -v /work:/data -w /data --entrypoint osrm-partition "$OSRM" --threads 8 india.osrm
timeout 600 docker run --rm -v /work:/data -w /data --entrypoint osrm-customize "$OSRM" --threads 8 india.osrm
du -ch india.osrm* | tail -1
timeout 900 docker build -t "$IMAGE" .
# The token is piped directly to the registry client, never logged or put in a command argument.
cloud auth print-access-token | skopeo login --username oauth2accesstoken --password-stdin asia-south1-docker.pkg.dev
timeout 2400 skopeo copy --format oci --dest-compress-format gzip --dest-compress-level 1 "docker-daemon:$IMAGE" "docker://$IMAGE"
digest=$(skopeo inspect --format '{{.Digest}}' "docker://$IMAGE")
printf '["asia-south1-docker.pkg.dev/trickee-jaswanth-pilot/fleet-road-routing/router@%s"]\n' "$digest" > /work/image-digests.json
cloud storage cp /work/source.json /work/image-digests.json "$BUCKET/build1213/"
