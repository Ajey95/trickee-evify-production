"""Check the Hermes driver APK's architecture/runtime matrix before distribution."""

import argparse
import json
from collections import defaultdict
from zipfile import ZipFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk")
    parser.add_argument("--abis", nargs="+", required=True)
    args = parser.parse_args()
    libraries = defaultdict(set)
    with ZipFile(args.apk) as apk:
        for name in apk.namelist():
            parts = name.split("/")
            if len(parts) == 3 and parts[0] == "lib" and parts[2].endswith(".so"):
                libraries[parts[1]].add(parts[2])

    required = {"libhermes.so", "libreactnativejni.so", "libreanimated.so"}
    missing = {
        abi: sorted(required - libraries.get(abi, set()))
        for abi in sorted(set(args.abis) | set(libraries))
        if required - libraries.get(abi, set())
    }
    passed = set(libraries) == set(args.abis) and not missing
    print(json.dumps({
        "passed": passed,
        "expected_abis": sorted(set(args.abis)),
        "packaged_abis": sorted(libraries),
        "missing_runtime_libraries": missing,
    }, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
