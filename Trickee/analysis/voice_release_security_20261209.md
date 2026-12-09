# Voice release image security evidence, 9 December 2026

This is a digest-specific engineering disposition, not a scan-clean claim or a physical-vehicle qualification. Production traffic has not been changed by these checks.

| Image | Immutable digest | Actual scanner result |
| --- | --- | --- |
| API | `sha256:0ae70ef526c7040567a508cf5d6b852ebefe3857707df0f9ab0ecc64bd4680f4` | 87 occurrences: 5 HIGH, 3 MEDIUM, 45 LOW, 34 MINIMAL; none reported fixable |
| Bridge | `sha256:0aa13155775614bb08a65647ba6940d63dac4d3754466bef1a2526cee387b4f9` | Same counts; independently scanned |
| Native road worker | `sha256:536541f1d77f0bd6cb3e3ed4a66787900daaa79ccabb4a5ca73247ff5e6baa24` | 158 occurrences: 0 CRITICAL/HIGH, 148 MEDIUM, 8 LOW, 2 MINIMAL |

The worker's earlier fixable certifi/urllib3/requests/idna findings were corrected by removing inherited distro copies, installing the reviewed versions and rejecting duplicate metadata. Exact-source build `ec487513-5c3a-4580-bc72-e25315ec92cc` passed runtime, bounded native-child startup and actual native route replay. A previous unchanged-deadline startup failure remains in the evidence; the later pass does not erase it. Hosted queue/startup behavior is a separate qualification gate.

Scans: `9de13575-3f33-4629-862e-90a06cef6427` for API/bridge/old worker; `90de27d4-6f2f-490f-a41c-697836ccd6d3` for the corrected worker and API/bridge reachability probes. Tool versions are retained. Local evidence root: `D:/codex-build/voice-pilot-final-20261209/security-reports`. Immutable cloud receipts: `gs://trickee-jaswanth-pilot_cloudbuild/voice-final-20261209/worker-security-final/` and `final-scans-complete/`.

## API and bridge HIGH findings

Both exact images were executed separately with no network, read-only filesystem, dropped capabilities and no-new-privileges. Both reported UID10001, zero effective capabilities, and no `sudo`, compiler, ACL/attribute utilities, Perl Archive::Tar module or Cyrus DIGEST-MD5 plugin. Those flags describe the isolated probe, not Cloud Run platform configuration. The restricted-runtime disposition relies on the image USER10001, absent affected utilities/plugins and absence of any application path to privileged ACL operations; dedicated non-owner workload identities and SQL grants are separately verified deployment gates. Do not claim that Cloud Run has a read-only root filesystem or these Docker flags from this probe.

| Finding | Relevant code and reachability disposition |
| --- | --- |
| [CVE-2026-54369](https://security-tracker.debian.org/tracker/CVE-2026-54369) | libacl is present. The vulnerable pathname APIs require a privileged caller operating on an attacker-controlled path. No application/serving entrypoint calls those APIs or invokes ACL tools. The API/bridge run as UID10001; graph extraction is a build-only operation over a fixed SHA-256 archive, with regular-file/path/size checks. No remote privileged ACL operation is exposed. Conditional mitigation, not absence of the vulnerable library. |
| [CVE-2026-54370](https://security-tracker.debian.org/tracker/CVE-2026-54370) | Vulnerable recursive getfacl/setfacl/chacl tools are absent in both images; no application invocation exists. |
| [CVE-2026-54371](https://security-tracker.debian.org/tracker/CVE-2026-54371) | Vulnerable getfattr/setfattr utilities are absent; libattr's package presence does not install these utilities. |
| [CVE-2026-9538](https://security-tracker.debian.org/tracker/CVE-2026-9538) | The affected Perl Archive::Tar module is absent. An actual `perl -MArchive::Tar` import failed in both images. Python's separately validated build archive assembly does not load this Perl module. |
| [CVE-2026-107161](https://security-tracker.debian.org/tracker/CVE-2026-107161) | The affected DIGEST-MD5 plugin is absent from both SASL module directories. Application database connections use reviewed CloudSQL destinations, not a user-selected DIGEST-MD5/HTTP Digest server. |

Debian's stable trackers still list these package versions; retain the findings and rebuild/requalify when stable fixes arrive. This disposition expires if packages/plugins, filesystem inputs, process privileges, serving entrypoints or authentication destinations change. It does not waive an arbitrary future HIGH finding.

## Worker MEDIUM disposition and remaining tracking

The single occurrence marked fixable is [CVE-2026-41990](https://ubuntu.com/security/CVE-2026-41990). The worker contains standard Noble `libgcrypt20 1.10.3-2ubuntu0.2`. Ubuntu identifies the affected Dilithium implementation as introduced in1.12.0 and lists the scanner's proposed1.12.0 FIPS update for the distinct Noble FIPS branch. The reviewed1.10.3 package does not contain that implementation. Do not cross-install a FIPS release-candidate branch to satisfy a version-only match.

The other MEDIUM/LOW/MINIMAL occurrences remain explicitly tracked in the complete raw reports. The scanner offers no fixes for those occurrences in this image's repositories. Their presence remains a maintenance limitation; this report claims neither universal non-exploitability nor zero vulnerabilities. Keep the qualified image digest, private role checks, bounded worker leases, independent settings key, fixed public graph hashes and normal HTTP authentication as release constraints.

Final API application image23a508b9621b134e2062d7438225278eead7ac4de5ab5e240f12d9473b9b3f8f, source9d75e4ff0b9b6210b65ba86ba80af4e1a0ff1f10, passed runtime/model/admission checks in buildab0e28b0-1002-44f0-bc54-665054f4978e. Fresh exact-digest scan/reachability builde85bea21-f87f-44a7-8e28-9c3ff564a975 succeeded with the same87 occurrences,5 HIGH/3 MEDIUM/45 LOW/34 MINIMAL,0 fixable. Reports: security-reports/api-tripfix and gs://trickee-jaswanth-pilot_cloudbuild/voice-final-20261209/api-security-tripfix/. These supersede the baseline API digest; bridge and worker digests above remain unchanged.

Final shared-serving candidate image0ae70ef526c7040567a508cf5d6b852ebefe3857707df0f9ab0ecc64bd4680f4,sourcef35e58d2d5c44ec19f06d38e363bec72d34e75f9,passed exact committed-source Linux runtime/model/admission build45f86f6f-3c14-43b9-a2e2-14ffe6fa842d. Exact-digest scan/reachability build9d0f50dc-5768-46b6-b9ee-3bb44831ba5d succeeded:87occurrences,5HIGH/3MEDIUM/45LOW/34MINIMAL,0fixable. The exact image again reported UID10001,absent affected utilities/Perl module/SASL plugin under the separately stated Docker-probe restrictions. Existing conditional dispositions remain; production identity/logging gates are separate. Raw reports and hashes: security-reports/api-pools/summary.json and gs://trickee-jaswanth-pilot_cloudbuild/voice-final-20261209/api-security-pools/. This supersedes earlier API application digests; bridge/worker digests remain unchanged.
