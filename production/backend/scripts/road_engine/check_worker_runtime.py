"""Fail closed on a privileged, bundled-TLS or non-Valhalla worker build."""
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess


def main():
    import psycopg2
    from psycopg2.extensions import libpq_version
    import ssl
    import valhalla
    from app.services.road_release import load_release

    assert platform.system() == "Linux" and platform.machine() == "x86_64"
    assert os.getuid() == 10001
    assert valhalla.__version__ == "3.9.3"
    assert importlib.metadata.version("psycopg2-binary") == "2.9.13"
    # A target-directory install can shadow, but cannot remove, vulnerable
    # distro package metadata. Reject either a stale import or a second copy.
    http_pins = {"requests": "2.34.2", "urllib3": "2.8.0", "certifi": "2026.11.20", "idna": "3.21"}
    for name, version in http_pins.items():
        found = [d.version for d in importlib.metadata.distributions() if d.metadata["Name"].lower() == name]
        assert found == [version], (name, found)
    assert not any(shutil.which(name) for name in ("gcc", "g++", "cc"))
    mapped = sorted({line.split()[-1] for line in Path("/proc/self/maps").read_text().splitlines()
                     if line.split()[-1].startswith("/") and any(n in line for n in ("libpq", "libssl", "libcrypto"))})
    assert all(".libs/" not in path and "/opt/worker-deps" not in path for path in mapped)
    assert all(any(name in path for path in mapped) for name in ("libpq", "libssl", "libcrypto"))
    assert libpq_version() >= 160000
    assert subprocess.run(["python3", "-m", "pip", "check"], capture_output=True).returncode == 0
    runtime = load_release(os.environ["ROAD_RELEASE_DIRECTORY"], native=True)
    print(json.dumps({"uid": os.getuid(), "machine": platform.machine(), "driver": psycopg2.__version__,
                      "libpq": libpq_version(), "openssl": ssl.OPENSSL_VERSION, "mapped_libraries": mapped,
                      "engine": valhalla.__version__, "release": runtime.release_id, "native_worker_contract": "pass"}))


if __name__ == "__main__":
    main()
