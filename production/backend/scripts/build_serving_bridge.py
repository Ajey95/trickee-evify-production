"""Deterministic CBC finance export plus explicit reviewed overlay; no dirty release build."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

CBC = "cbc60e8ab14860e278a1239a4f215e060ecf40d2"
OVERLAY = (
    "requirements.txt", "constraints-runtime.txt", "Dockerfile", "app/config.py",
    "app/bridge.py", "app/services/bridge_faults.py", "app/services/operational_invalidation.py", "app/services/fault_observation.py", "app/services/serving_access.py", "app/services/auth.py",
    "app/routers/auth.py", "app/routers/mobile.py", "app/routers/ws.py",
    "app/services/ws_manager.py", "app/services/live_state.py", "app/services/evify_adapter.py",
    "app/services/serving_workers.py", "app/services/charging_evidence.py",
    "app/services/finance_metrics.py", "app/services/finance_quality.py", "app/services/finance_economics.py",
    "app/services/finance_access.py",
    "app/services/rate_limit.py", "app/services/redis_clients.py",
    "app/workers/charging_costs.py", "app/workers/finance_earnings.py",
    "app/services/private_logging.py", "scripts/serve.py",
    "scripts/check_model_parity.py", "scripts/model_parity_baseline222.json",
    "scripts/check_native_runtime.py",
)


def build(target, overlay_sha="HEAD", *, test_workspace=False):
    backend = Path(__file__).resolve().parents[1]
    def git(*args):
        return subprocess.run(["git", *args], cwd=backend.parents[1], capture_output=True, check=True).stdout
    sha = git("rev-parse", overlay_sha+"^{commit}").decode().strip()
    if not test_workspace and git("status", "--porcelain", "--untracked-files=no").strip():
        raise ValueError("Release bridge requires a clean committed source checkout")
    target = Path(target).resolve()
    if target.exists() and any(target.iterdir()):
        raise ValueError("Bridge output must be a new empty directory")
    target.mkdir(parents=True, exist_ok=True)
    archive = git("-c", "core.autocrlf=false", "archive", "--format=zip", CBC, "production/backend")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for item in z.infolist():
            if item.is_dir():
                continue
            relative = Path(item.filename).relative_to("production/backend")
            if ".." in relative.parts or (item.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Unsafe source archive entry")
            out = target / relative
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(z.read(item))
    for relative in OVERLAY:
        content = (backend / relative).read_bytes() if test_workspace else git("show", sha+":production/backend/"+relative)
        out = target / relative
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(content)
    model = target / "app/services/ai_engine.py"
    source = model.read_text(encoding="utf-8")
    if source.count("        self.load()\n") != 1:
        raise ValueError("CBC model initialization patch precondition changed")
    source = source.replace("from __future__ import annotations\n", "from __future__ import annotations\nimport os\n", 1)
    source = source.replace("        self.load()\n", '        if os.getenv("TRICKEE_SERVING_BRIDGE") != "1":\n            self.load()\n', 1)
    model.write_text(source, encoding="utf-8")
    # Imports bypassing the ASGI bridge cannot inherit its validation patches.
    # They are deliberately unavailable in this temporary serving artifact.
    for relative in ("app/utils/ingest_evify_json.py", "app/utils/backfill_evify_json.py", "app/utils/seed.py"):
        (target / relative).write_text('raise RuntimeError("Administrative import/seed is unavailable in the serving bridge")\n', encoding="utf-8")
    docker = (target / "Dockerfile").read_text(encoding="utf-8")
    docker = "\n".join(line for line in docker.splitlines() if not line.startswith("CMD "))
    (target / "Dockerfile").write_text(docker+'\nCMD ["python","-m","scripts.serve","--app","app.bridge:app"]\n', encoding="utf-8")
    files = {str(p.relative_to(target)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(target.rglob("*")) if p.is_file()}
    result = {"cbc_base": CBC, "overlay_commit": sha, "synthetic_review_workspace": test_workspace, "files": files}
    (target / "bridge-provenance.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n", encoding="utf-8")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True)
    p.add_argument("--overlay-sha", required=True)
    a = p.parse_args()
    result = build(a.output, a.overlay_sha)
    print(json.dumps({k: v for k, v in result.items() if k != "files"}, sort_keys=True))


if __name__ == "__main__":
    main()
