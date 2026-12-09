"""Export only committed backend inputs, with an immutable archive/hash receipt.

No cloud operations, credential reads, local Docker, shared cache or venv writes.
"""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import tarfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="Full committed Git revision")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[4]
    revision = subprocess.check_output(["git", "rev-parse", "--verify", args.revision + "^{commit}"], cwd=repository, text=True).strip()
    if revision != args.revision:
        parser.error("Use the full 40-character commit SHA")
    raw = subprocess.check_output(["git", "-c", "core.autocrlf=false", "archive", "--format=tar", revision + ":production/backend"], cwd=repository)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    archive = args.output_dir / ("native-runtime-" + revision + ".tar.gz")
    if archive.exists():
        parser.error("Output archive already exists; preserve immutable inputs")
    files = {}
    members = []
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as source:
        for member in source:
            name = PurePosixPath(member.name)
            if member.isdir():
                continue
            if not member.isfile() or name.is_absolute() or ".." in name.parts:
                raise ValueError("Non-regular or unsafe committed backend input")
            # Examples are documentation too; no .env files enter the build upload.
            if any(part.startswith(".env") or part in {".venv", ".superpowers", "__pycache__"} for part in name.parts):
                continue
            if name.suffix in {".db", ".pyc", ".log"} or "firebase-adminsdk" in name.name or name.name.startswith("service-account"):
                raise ValueError("Unexpected sensitive/generated backend input: " + member.name)
            data = source.extractfile(member).read()
            files[member.name] = hashlib.sha256(data).hexdigest()
            members.append((member.name, data, member.mode))
    if not {"Dockerfile", "requirements.txt", "app/main.py"} <= files.keys():
        raise ValueError("Committed export is missing required backend inputs")
    manifest = {"revision": revision, "target": "linux/amd64 CPython 3.12", "file_sha256": files}
    encoded = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    members.append(("native-source-manifest.json", encoded, 0o644))
    with archive.open("xb") as output, gzip.GzipFile(filename="", mode="wb", fileobj=output, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as target:
            for name, data, mode in sorted(members):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(data), mode, 0
                target.addfile(info, io.BytesIO(data))
    receipt = {"archive": str(archive.resolve()), "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(), **manifest}
    (args.output_dir / "source-receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: receipt[key] for key in ("revision", "archive", "sha256")}, indent=2))


if __name__ == "__main__":
    main()
