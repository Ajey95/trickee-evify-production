# Isolated native runtime packaging

This component recipe qualifies Linux/amd64 CPython 3.12 only. It preserves the
actual product requirements, CPU Torch constraints, CAs and credential-safe
`python -m scripts.serve` launcher. It does not run migrations or seed data.
Only psycopg2-binary is compiled, from SHA-verified 2.9.13 source in a sibling
digest-pinned trixie builder. Other Python packages must have binary wheels.
The runtime has system libpq 17.12/OpenSSL 3.5.10, no Debian development/compiler
packages, and UID 10001. Installed pip remains usable; removing the obsolete
bundled bootstrap wheel deliberately disables ensurepip and ordinary venv pip
seeding in this immutable runtime.

After committing the packaging source, run from the repository root in
PowerShell (use a new dedicated output subdirectory for every source revision):

```powershell
$revision = git rev-parse HEAD
python -B production/backend/scripts/native_runtime/prepare_source.py --revision $revision --output-dir D:/codex-build/voice-native-package-20261208/input
$receipt = Get-Content D:/codex-build/voice-native-package-20261208/input/source-receipt.json -Raw | ConvertFrom-Json
$tag = $revision.Substring(0,12)
$image = "asia-south1-docker.pkg.dev/trickee-jaswanth-pilot/trickee/voice-native-package:$tag"
$prefix = "gs://trickee-jaswanth-pilot_cloudbuild/voice-native-package-20261208/$tag"
$substitutions = "_REVISION=$revision,_SOURCE_SHA=$($receipt.sha256),_DOCKERFILE_SHA=$($receipt.file_sha256.Dockerfile),_REQUIREMENTS_SHA=$($receipt.file_sha256.'requirements.txt'),_IMAGE=$image,_EVIDENCE_PREFIX=$prefix/evidence/"
gcloud builds submit $receipt.archive --project trickee-jaswanth-pilot --config production/backend/scripts/native_runtime/cloudbuild.yaml --gcs-source-staging-dir "$prefix/source" --substitutions $substitutions --async --format=json
```

The 1800-second build uses the existing private bucket/repository and service
account, with the prior verified CloudBuild Docker builder pinned by digest.
One default worker is bounded to 30 minutes, plus source/artifact storage and
network charges; actual elapsed usage is in the build receipt. It creates no
serving resource and passes no database/provider secret or build environment.
Download the build JSON, raw log and `$prefix/evidence/*`. Keep the CloudBuild
source object generation/hash, archive SHA, source commit, image digest and
`image-inspect.json` together. Verify the digest/config/architecture via registry
read-back; a tag alone is not artifact identity.

The recipe executes runtime assertions, required native imports, pip check and
the existing model hash/numeric parity canary as UID 10001, including a fresh
read-only/network-disabled container run. It captures builder/runtime APT
inventories/repository definitions, installed Python versions and wheel SHA.
Exact direct package pins fail closed when withdrawn. Signed Debian repositories
remain live; transitive package versions are receipted rather than frozen to a
snapshot. This is reproducible input/provenance packaging, not a claim of
bit-identical future rebuilds; retain the built digest and receipts.

Final Task5 must independently qualify the combined backend/bridge/road-worker
digests, full PostgreSQL and feature behavior, final scans and load. Debian's
present libacl remains a deployment-specific reachability gate; no scan-clean or
VEX disposition follows from this build. Ubuntu road workers must not reuse the
Debian wheel without their own ABI qualification.
