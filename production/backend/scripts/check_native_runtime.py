"""Assert the installed Linux native runtime, without database/provider access."""
import argparse
import importlib.metadata
import json
import os
import platform
from pathlib import Path
import re
import shutil
import ssl
import subprocess


SECURITY_PACKAGES = {
    "libc6": "2.41-12+deb13u6", "libc-bin": "2.41-12+deb13u6",
    "libpq5": "17.12-0+deb13u1", "libssl3t64": "3.5.10-1~deb13u1",
    "openssl": "3.5.10-1~deb13u1", "openssl-provider-legacy": "3.5.10-1~deb13u1",
    "login.defs": "1:4.17.4-2+deb13u1", "passwd": "1:4.17.4-2+deb13u1",
    "libzstd1": "1.5.7+dfsg-1+deb13u1",
}


def collect():
    # Load the same extension/native dependencies used by the serving model.
    import h3
    import psycopg2._psycopg
    from psycopg2.extensions import libpq_version
    import scipy
    import sklearn
    import torch

    packages = subprocess.check_output(
        ["dpkg-query", "-W", "-f=${binary:Package}\t${Version}\t${db:Status-Status}\n"], text=True
    )
    installed = {}
    for line in packages.splitlines():
        name, version, status = line.split("\t")
        if status == "installed":
            installed[name.split(":")[0]] = version
    ldd = subprocess.check_output(["ldd", psycopg2._psycopg.__file__], text=True)
    mapped = sorted({os.path.realpath(line.split()[-1]) for line in Path("/proc/self/maps").read_text().splitlines()
                     if line.split()[-1].startswith("/") and re.search(r"/(libpq|libssl|libcrypto)[-.]", line.split()[-1])})
    distributions = {}
    for distribution in importlib.metadata.distributions():
        name = re.sub(r"[-_.]+", "-", distribution.metadata["Name"]).lower()
        if name in {"psycopg2", "psycopg2-binary"}:
            if name in distributions:
                raise AssertionError("Duplicate installed driver metadata")
            distributions[name] = distribution.version
    pip_check = subprocess.run(["python", "-m", "pip", "check"], capture_output=True, text=True, check=False)
    site = Path(psycopg2._psycopg.__file__).parent.parent
    import ensurepip
    return {
        "system": platform.system(), "machine": platform.machine(), "python": platform.python_version(),
        "uid": os.getuid(), "driver_distributions": distributions, "libpq": libpq_version(),
        "openssl": ssl.OPENSSL_VERSION, "pip": importlib.metadata.version("pip"),
        "packages": installed, "mapped_libraries": mapped, "ldd": ldd,
        "private_driver_libraries": sorted(str(path) for path in site.glob("psycopg*.libs")),
        "compiler_commands": sorted(path for command in ("gcc", "g++", "cc", "c++", "clang", "make", "pg_config")
                                    if (path := shutil.which(command))),
        "ensurepip_wheels": sorted(str(path) for path in (Path(ensurepip.__file__).parent / "_bundled").glob("pip-*.whl")),
        "ca_certificates_bytes": Path("/etc/ssl/certs/ca-certificates.crt").stat().st_size,
        "pip_check_returncode": pip_check.returncode, "pip_check_output": pip_check.stdout + pip_check.stderr,
        "native_imports": {"torch": torch.__version__, "h3": h3.__version__, "scipy": scipy.__version__, "sklearn": sklearn.__version__},
        "scope": "Packaging-only Linux/amd64 evidence; no database, feature, load or vulnerability-scan qualification",
    }


def validate(report):
    errors = []
    if (report["system"], report["machine"]) != ("Linux", "x86_64") or not report["python"].startswith("3.12."):
        errors.append("Unqualified architecture or Python ABI")
    if report["uid"] != 10001:
        errors.append("Runtime UID must be 10001")
    if report["driver_distributions"] != {"psycopg2-binary": "2.9.13"}:
        errors.append("Exactly one psycopg2-binary 2.9.13 distribution required")
    if report["libpq"] != 170012:
        errors.append("Expected system libpq 17.12")
    if not report["openssl"].startswith("OpenSSL 3.5.10 "):
        errors.append("Expected OpenSSL 3.5.10")
    for name, version in SECURITY_PACKAGES.items():
        if report["packages"].get(name) != version:
            errors.append(f"Unexpected security package version: {name}")
    for name in ("libpq", "libssl", "libcrypto"):
        paths = [path for path in report["mapped_libraries"] if Path(path).name.startswith(name + ".so")]
        if len(paths) != 1 or not paths[0].startswith("/usr/lib/x86_64-linux-gnu/"):
            errors.append(f"Expected one mapped system {name}: {paths}")
    if "libpq.so.5 => /" not in report["ldd"] or "not found" in report["ldd"]:
        errors.append("Unresolved or non-dynamic libpq linkage")
    if report["private_driver_libraries"]:
        errors.append("Unexpected private driver libraries")
    development = sorted(name for name in report["packages"] if name.endswith("-dev") or "-dev-" in name)
    if development:
        errors.append(f"Runtime development packages present: {development}")
    # gcc-N-base is the runtime-library metadata package, not a compiler.
    compilers = sorted(name for name in report["packages"]
                       if re.match(r"^(gcc|g\+\+|cpp|clang|binutils)(-|$)", name)
                       and not re.fullmatch(r"gcc-\d+-base", name))
    if compilers or report["compiler_commands"]:
        errors.append(f"Runtime compiler/toolchain present: {compilers}, {report['compiler_commands']}")
    if report["pip"] != "26.3" or report["pip_check_returncode"] != 0:
        errors.append("Installed pip version or pip check failed")
    if report["ensurepip_wheels"]:
        errors.append("Obsolete ensurepip bootstrap wheel present")
    if report["ca_certificates_bytes"] <= 0:
        errors.append("CA certificate bundle missing")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = collect()
    report["errors"] = validate(report)
    encoded = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")
    if report["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
