# Building and testing Larnneire

Run these commands from the [source branch](https://github.com/ancientcatz/larnneire/tree/dev).

## Build on Linux x86-64

Run from this repository root on a glibc host with Bash, curl, CA certificates, Git, GNU tar/coreutils, gzip, zip/unzip, Python 3.11+ with pip, a C++17 compiler, Java 21 with keytool and .NET system prerequisites (including ICU and OpenSSL). Example Ubuntu 24.04:

    sudo apt-get update
    sudo apt-get install -y build-essential curl ca-certificates git tar gzip unzip zip python3-pip openjdk-21-jdk-headless libicu74 libssl3t64
    scripts/setup.sh --cli
    scripts/check.sh --cli
    scripts/package.sh

For the full build first review and accept the applicable [Android SDK terms](https://developer.android.com/studio/terms). Allow several GB of scratch space. Downloads are checksum checked. Repeat setup reuses archives, extracted tools and module caches. Use an empty private TOOLS directory for a clean toolchain. Remove incomplete extractions before retrying an interrupted setup. Keep the same absolute path for a CMake build directory.

    export JOBS=3
    scripts/setup.sh
    source scripts/env.sh
    scripts/check.sh
    scripts/package.sh
    (cd out && sha256sum -c SHA256SUMS)
    out/larnneire doctor
    out/larnneire reference out/larnneire.apk

By default tools live in ignored .local/, products in out/. Set TOOLS to an absolute directory before setup to relocate. Uses Go 1.27.5, pflag 1.1.0, .NET 10.0.405, Mono.Cecil 0.11.6, Kotlin 2.2.21, SDK 33, build-tools 33.0.2, NDK r30 (30.0.16248370). SDK and NDK stay on Linux. CMake and Ninja are locked to Linux wheels. The full build tests the FastNoiseSIMD sampler and synthetic palettes, verifies Go tests and vet, reads a managed test assembly, checks synthetic driver ZIPs on the JVM, builds ARM64 libraries and signs, verifies, aligns and inventories the APK. Build inputs are pinned where practical. Timestamps and signing keys can change APK bytes.

For personal test builds scripts/apk.sh creates a persistent private debug keystore under TOOLS. Back it up securely. For a separate persistent key export KEYSTORE pointing outside Git and supply SIGN_PASS via the environment, with one alias and matching key/store passwords. Never release debug-signed builds or commit credentials.

## Local evidence without game uploads

Use a closed, unmodified installation. Keep reports outside it. The tree digest includes **every** regular file, including mods and logs, and rejects symlinks. Only the expected Elin_Data layout is recognized. Hashing streams bytes. Inspection of an APK is static and looks for names, not executable behavior. The assembled report is a compatibility lead, not proof of integrity against a vendor or proof of ownership.

    export GAME="$HOME/Games/Elin"
    out/larnneire inspect "$GAME" > pc.json
    out/larnneire verify "$GAME" pc.json
    source scripts/env.sh
    for name in Elin Assembly-CSharp Plugins.BaseCore Plugins.UI; do
        dll="$GAME/Elin_Data/Managed/$name.dll"
        if [ -f "$dll" ]; then
            dotnet out/managed/Metadata.dll "$dll" > "$name.json"
        fi
    done
    adb push pc.json /sdcard/Download/

Run the managed command only for a present managed assembly. No reflection or game execution. If IL2CPP markers appear, send only the PC report first. Include the version shown by the game, OS build type and whether modded. Review reference and module names for privacy. Never upload game files, saves, Steam identifiers or credentials. Repeat for each desired build. The lightweight inspector leaves GameVersion unknown. Use the optional Unity report below to read the declared version. CLI exits 0 on inspection (including unknown fields), 1 for input/integrity errors, 2 for usage. Doctor is an inventory. No prepare, port or build command for games is available.

### Combined PC report

After a full build, run the following outside the game directory from this repository. This collects the installation tree digest and available primary assembly reports. For Mono candidates, it also checks other top-level Managed DLLs for native library names containing FastNoise. The report includes matching native entry points, parameter types, flags and marshalling hints. An unreadable DLL count or missing import requires follow-up. Dynamically loaded bindings can be missed. No game code runs. Review assembly, dependency and file names before sharing.

    source scripts/env.sh
    python3 scripts/pc-report.py "$GAME" > out/pc-report.json

### Optional version and graphics report

Use Python 3.12 in a private environment. UnityPy is optional and only runs on the host. The script accepts either an installation root or an authorized APK. It reads globalgamemanagers in memory (32 MiB cap), checks the embedded content digest when present and reports selected startup metadata. Use an isolated environment for unfamiliar inputs.

    python3 -m venv .local/analysis
    .local/analysis/bin/python -m pip install --only-binary=:all: -r scripts/asset-tools.txt
    .local/analysis/bin/python scripts/unity_report.py "$GAME" > unity.json
    # Or combine the settings and managed reports in one pass.
    .local/analysis/bin/python scripts/pc-report.py --unity "$GAME" > out/pc-report.json

For a first comparison, share the reviewed pc.json and unity.json. CandidateMethods in the optional assembly reports records name matches, arity and signature hashes only. A match does not establish compatible behavior.

### Compare releases locally

With the UnityPy environment above, compare external content and level0 script bindings. Run from the repository root. Supply one installation for its aggregate fingerprint, or additional installations to measure changes from the first. The [paired Android and PC study](pc-comparison.md) explains which folders are included and why an equal fingerprint alone cannot establish playability.

    .local/analysis/bin/python scripts/compare_builds.py "$GAME" > out/comparison.json
    .local/analysis/bin/python scripts/compare_builds.py "$GAME" "$OTHER_GAME" > out/releases.json

### Package external content

For an unmodified installation matching one of the [two measured profiles](https://github.com/ancientcatz/larnneire/blob/dev/profiles/external-content.json), use the Python environment above. Keep the output private.

    mkdir -p private
    .local/analysis/bin/python scripts/pack_content.py "$GAME" -o private/content.tar
    python3 scripts/pack_content.py private/content.tar --verify

This archive covers the five external content roots in the [PC study](pc-comparison.md). It excludes the game executable, Unity scenes and compiled assemblies. Any added or changed files under those roots, including personal saves in User, cause packaging to stop. Leave your saves intact. The current Android app cannot run these packs.

### Scene and native compatibility

The [WorldInspector and mobile asset report](world-mobile.md) includes instructions for comparing a paired Android scene, staging texture mips, checking shader contracts and auditing managed calls. The scene audit is read-only. No playable profile has passed the runtime checks.

The [scene rebinding and noise interface study](scene-noise.md) documents a verified PC scene round trip and an experimental ARM64 plugin. Use `scripts/remap_scene.py` for read-only matching by default. Cross-platform writes are blocked. Use `scripts/noise_abi.py` with a local assembly report to check the plugin interface.

## Development

* [Foundation choice and NAPL evidence](research.md) · [source inventory](inventory.md)
* [Elin Android 0.23.362.1 findings](elin-0.23.362.1.md)
* [Reference intake and static investigation](reference.md) · [profiles and roadmap](runtime.md)
* [Driver matrix, APK testing and ADB recovery](graphics.md)

Use dev for implementation, docs for documentation and main for validated milestones. CI verifies builds from synthetic inputs. A v* tag requests a draft CLI release only. No automatic public game or Android release. For a CLI-only development image:

    docker build --build-arg JOBS=3 -t larnneire-cli:local .
    docker run --rm --network none larnneire-cli:local doctor

If the Docker image lacks a trusted organization CA already installed on the Linux host, supply the host public trust bundle only to the dependency step. This keeps certificate checks enabled. Use BuildKit.

    docker build --secret id=ca,src=/etc/ssl/certs/ca-certificates.crt -t larnneire-cli:local .

For future GHCR publication use ghcr.io/ancientcatz/larnneire:sha-<commit> from a clean verified build, main for the stable branch and version plus latest only after release review. Use packages:write on trusted publishing jobs only. No registry push configured. Keep the build context restricted to the CLI and notices.

Original code under [MIT](https://github.com/ancientcatz/larnneire/blob/dev/LICENSE). See notices/, [graphics dependencies](graphics.md) and the APK assets/notices directory. Cecil [0.11.6](https://github.com/jbevain/cecil/tree/5de7d8cbc91f6fd98dcc24b26b8c398db497809c) is archived. Keep it confined to trusted local metadata and reassess maintenance before patching. No affiliation with the game or engine developers.
