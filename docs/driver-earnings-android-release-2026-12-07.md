# Driver earnings Android release — 2026-12-07

Status: internal APK built and installation/startup verified. Public-release qualification remains open below. Website/backend are already deployed; see [the website release](finance-website-release-2026-12-05.md).

## App changes

- Corrected the hosted driver API origin from the retired `asia-southeast1` service URL to the deployed `https://trickee-backend-397358873357.asia-south1.run.app`.
- Advanced the existing managed application `com.trickeeandroid` to version **1.0.10**, code **11**. This carries the previously implemented post-trip manual/local-rate earnings, work expenses, daily net earnings, completeness states, efficiency analytics and account-isolated offline queue.
- Matched Android APK ABI filters to `reactNativeArchitectures`. The first APK advertised additional transitive-library architectures lacking Reanimated (and an obsolete ABI lacking the React/Hermes runtime); those incomplete architectures must not be offered to devices. The internal build selects ARM64 and x86_64; normal builds retain the four standard architectures by default.
- Added a regression through the actual earnings API client for its hosted URL and authorization header. The old origin/version failed the two new regression expectations; corrected configuration passed.
- No finance calculation, role scope, production financial record, backend deployment or automatic provider worker was changed in this follow-up. Live read-only health confirms finance enabled and `automatic_bill_collection=blocked`; OpenAPI includes the mobile earnings context route.

## Verification and build provenance

- The actual first APK failed the new runtime/architecture verifier (RED), including missing Reanimated on x86/ARMv7. Portable release check: `python docs/qa/check_android_apk_abis.py <apk> --abis arm64-v8a x86_64`. The corrected APK passed (GREEN): exactly ARM64/x86_64 with all three required runtime libraries. The filtered release build passed: 530 tasks, 16 executed and 514 up-to-date.
- All **19 mobile tests** across four suites passed; TypeScript passed. Focused independent review found no actionable issues.
- All **107 tracked/new mobile source files** in the D: build snapshot matched the worktree byte-for-byte. The snapshot places Metro beside its locked dependencies because cross-drive dependency junctions fail Metro SHA-1 resolution.
- Native build uses Node 24, JDK 17, Gradle 8.3 and the declared NDK 25.1.8937393. The incomplete local NDK was replaced for this build by the official Google archive, verified against its published repository SHA-1. SDK Build Tools 34 had been installed one directory too deep; its complete contents were copied to their expected SDK location without deleting existing files.
- A temporary loopback Maven bridge works around this machine's Java/OpenSSL repository certificate-chain failures using Windows HTTPS certificate verification. Upstream TLS verification remains enabled. No application network policy or tracked repository URL was weakened. Metadata requests use cached full downloads to avoid upstream HEAD stalls. Downloads and SHA-256 evidence are kept outside Git.
- Local evidence: `C:/Users/AJEYA/.codex/tmp/finance-app-*20261207*`, regression RED/GREEN logs, and `D:/codex-build/finance-maven-bridge/downloads.jsonl`.

## Deliverable and device evidence

- APK: `D:/Trickee-Releases/2026-12-07/Trickee-Driver-Earnings-1.0.10-arm64-x86_64.apk` (39,724,275 bytes).
- SHA-256: `26087c2c3e7662303319491af3352369872fcbc4f9f09e98120b99b0433bf368`.
- Android inspection confirms managed package `com.trickeeandroid`, version code 11 / 1.0.10, min SDK 24, target 36 and exactly ARM64/x86_64. APK v2 signature verifies; cleartext HTTP is disabled in the merged manifest.
- Installed successfully on a disposable `finance_earnings_qa` emulator. Boot completed, x86_64 selected and `PAGE_SIZE=16384`. Cold `am start -W` returned `Status: ok`; intro, skip-intro and Google login screen rendered. The Google button opened Google's account-picker/account-setup flow. No account was entered and no authenticated earnings/real-driver flow is claimed.
- Android displayed its page-size compatibility warning for the existing native framework libraries. After selecting OK, the app ran in compatibility mode. This is **not** native 16 KB compliance. Do not suppress the warning or describe this as Play-ready. A native/framework/toolchain update and retest is required; see [Android's guidance](https://developer.android.com/guide/practices/page-sizes).
- Screenshots: `D:/codex-build/finance-app-qa/driver-startup.png` (compatibility warning), `driver-login.png`, `google-entry.png`. Logs: `C:/Users/AJEYA/.codex/tmp/finance-app-*`. Google account-entry launch is separate from successful authenticated sign-in.
- Owned emulator, Gradle/Kotlin workers and loopback download helpers were stopped after validation. No production seed or customer financial record was created.

## Qualification limits

This is an internal APK for the existing managed package. The existing debug signing fallback is used when the ignored production signing configuration is absent. It is not a Play Store release or an update to the separate public `com.trickee.vrtrickee` package. Public signing material was not created or changed.

Real Google account sign-in, approved-driver data and physical-vehicle telemetry need qualification on the intended device/account. Real reviewed locality/energy/benchmark cards and enrollment must be configured by admin; missing rates remain unavailable. Automatic verified bill collection stays blocked.
