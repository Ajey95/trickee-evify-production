"""A release export must contain the application even from a backend shell."""
import json
import hashlib
from pathlib import Path
import subprocess
import sys
import tarfile


def test_backend_working_directory_exports_real_committed_inputs(tmp_path):
    backend = Path(__file__).resolve().parents[1]
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=backend, text=True,
    ).strip()
    subprocess.run(
        [sys.executable, str(backend / "scripts/native_runtime/prepare_source.py"),
         "--revision", revision, "--output-dir", str(tmp_path)],
        cwd=backend, check=True, capture_output=True,
    )
    receipt = json.loads((tmp_path / "source-receipt.json").read_text())
    assert {"Dockerfile", "requirements.txt", "app/main.py"} <= receipt["file_sha256"].keys()
    for name in ("Dockerfile", "app/road_engine/native.py"):
        blob = subprocess.check_output(
            ["git", "show", revision + ":production/backend/" + name], cwd=backend,
        )
        assert receipt["file_sha256"][name] == hashlib.sha256(blob).hexdigest()
    with tarfile.open(receipt["archive"]) as archive:
        assert set(receipt["file_sha256"]) <= set(archive.getnames())
        assert not any(part.startswith(".env") for name in archive.getnames() for part in Path(name).parts)
