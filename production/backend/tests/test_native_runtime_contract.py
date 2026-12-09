"""Reject regressions to a bundled/old driver or a privileged build-tool runtime."""
import copy
import unittest

from scripts.check_native_runtime import validate


def qualified_inventory():
    return {
        "system": "Linux", "machine": "x86_64", "python": "3.12.1", "uid": 10001,
        "driver_distributions": {"psycopg2-binary": "2.9.13"}, "libpq": 170012,
        "openssl": "OpenSSL 3.5.10 1 Dec 2026", "pip": "26.3",
        "packages": {
            "libc6": "2.41-12+deb13u6", "libc-bin": "2.41-12+deb13u6",
            "gcc-14-base": "14.2.0-19",
            "libpq5": "17.12-0+deb13u1", "libssl3t64": "3.5.10-1~deb13u1",
            "openssl": "3.5.10-1~deb13u1", "openssl-provider-legacy": "3.5.10-1~deb13u1",
            "login.defs": "1:4.17.4-2+deb13u1", "passwd": "1:4.17.4-2+deb13u1",
            "libzstd1": "1.5.7+dfsg-1+deb13u1",
        },
        "mapped_libraries": ["/usr/lib/x86_64-linux-gnu/libpq.so.5.17",
                             "/usr/lib/x86_64-linux-gnu/libssl.so.3",
                             "/usr/lib/x86_64-linux-gnu/libcrypto.so.3"],
        "ldd": "libpq.so.5 => /lib/x86_64-linux-gnu/libpq.so.5 (0x123)",
        "private_driver_libraries": [], "compiler_commands": [], "ensurepip_wheels": [],
        "ca_certificates_bytes": 1000, "pip_check_returncode": 0,
    }


class NativeRuntimeContract(unittest.TestCase):
    def test_accepts_qualified_system_linked_inventory(self):
        self.assertEqual(validate(qualified_inventory()), [])

    def test_rejects_original_publisher_driver_and_toolchain(self):
        report = qualified_inventory()
        report.update(driver_distributions={"psycopg2-binary": "2.9.9"}, libpq=160000,
                      compiler_commands=["/usr/bin/gcc"])
        report["packages"]["libpq-dev"] = "17.12-0+deb13u1"
        errors = validate(report)
        for fragment in ("distribution", "libpq", "compiler", "development"):
            self.assertTrue(any(fragment in error for error in errors), errors)

    def test_rejects_bundled_tls_even_when_version_numbers_match(self):
        report = qualified_inventory()
        report["mapped_libraries"][1] = "/usr/local/lib/python3.12/site-packages/psycopg2_binary.libs/libssl.so.3"
        report["private_driver_libraries"] = ["psycopg2_binary.libs"]
        self.assertTrue(any("system libssl" in error for error in validate(report)))

    def test_rejects_root_wrong_architecture_and_duplicate_distribution(self):
        report = qualified_inventory()
        report.update(uid=0, machine="aarch64", driver_distributions={"psycopg2": "2.9.13", "psycopg2-binary": "2.9.13"})
        errors = validate(report)
        for fragment in ("UID", "architecture", "distribution"):
            self.assertTrue(any(fragment in error for error in errors), errors)

    def test_rejects_unresolved_linkage_and_broken_python_environment(self):
        report = qualified_inventory()
        report.update(ldd="libpq.so.5 => not found", pip_check_returncode=1)
        errors = validate(report)
        self.assertTrue(any("unresolved" in error.lower() for error in errors))
        self.assertTrue(any("pip check" in error for error in errors))

    def test_rejects_stale_security_packages_and_bootstrap(self):
        report = qualified_inventory()
        report["packages"]["libssl3t64"] = "3.5.9-1~deb13u1"
        report.update(ensurepip_wheels=["pip-25.0.1-py3-none-any.whl"], ca_certificates_bytes=0)
        errors = validate(copy.deepcopy(report))
        for fragment in ("libssl3t64", "ensurepip", "CA"):
            self.assertTrue(any(fragment in error for error in errors), errors)

    def test_rejects_the_superseded_glibc_security_revision(self):
        report = qualified_inventory()
        report["packages"]["libc6"] = "2.41-12+deb13u5"
        self.assertTrue(any("libc6" in error for error in validate(report)))


if __name__ == "__main__":
    unittest.main()
