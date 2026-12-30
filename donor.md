# Android donor experiment

Test the smallest pieces of the [observed ARM64 port](elin-0.23.362.1.md) before trying a game conversion. No game files, extracted player binaries or repack are needed. The diagnostic app works independently of Unity. The donor is a separate synthetic Unity project.

|Component|Evidence|Still needed|
|---|---|---|
|Linux x86-64|C# P/Invoke through a compiled FastNoiseSIMD plugin passed repeat and different-seed checks. Level 3, seed 1337, SHA-256 `163dbae1a5556b531a1d3c2f0dfb4190f414e620480880cd2500a33f9cc70daf`|Compare algorithms against authorized PC inputs|
|External files|Linux validated both palette slots and rejected wrong digest, empty, oversized and unknown inputs|Android persistent path, JSON state and lifecycle|
|ARM64|NDK r30 built the JNI and C exports. The diagnostic APK contains the same plugin bytes as the native build|[Two device NEON passes](graphics.md#first-device-baseline). Compare the Unity digest next|
|Unity 2021.3.45f2|Roslyn compiled the scene against Android IL2CPP managed references and the builder against Editor references. Batch build stopped with “No valid Unity Editor license found” before project import|Licensed Editor, scene generation, stripping, IL2CPP, Gradle, APK inspection and phone tests|
|Graphics|Diagnostic app supports independent system probes and an experimental app-local Vulkan path|[System probes reported on fog](graphics.md#first-device-baseline). Unity rendering and Turnip remain untested|

See the [standalone compiler results](standalone-il2cpp.md) for the separate Linux ARM64 build. It stops before scene generation and APK packaging.

## First test on Redmi 10C

After the [full Linux build](building.md), connect an authorized ADB device with Android 13. The diagnostic package uses the project ID. The donor uses a separate ID to avoid replacing it. Use the same signing key for updates. Back up any app-private data before uninstalling.

    source scripts/env.sh
    sha256sum -c out/larnneire.apk.sha256
    adb install -r out/larnneire.apk
    adb shell am start -W -n io.github.ancientcatz.larnneire/.Main
    adb logcat -v threadtime -s Larnneire:I

Tap **FastNoiseSIMD · ARM64 test** twice. Expect NEON, seed 1337, repeat passed and the same digest both times. The plugin samples 64×64 simplex values at frequency 0.0625. The activity checks finite nonconstant output, exact repetition, and different output at seed 1338. Both clients hash raw little-endian float32 values. Compare on the same phone and plugin build. FMA and SIMD variants can change the result across architectures. An elapsed probe time includes library loading and validation. See [graphics testing](graphics.md) for the two system probes, crash collection and fallback. Send only reviewed probe lines.

## Linux build on an activated host

Use the [official release](https://services.api.unity.com/unity/editor/release/v1/releases?version=2021.3.45f2) for Linux x86-64 revision 88f88f591b2e with Android Build Support, SDK platform 33, build tools, OpenJDK 11 and Unity's NDK r21d. Install the matching components through Unity Hub or the official installers. The downloaded Linux editor archive had SHA-256 `faaeafc17dd251ae0d3489ef762929f393928ad19b60d1f9b4155bb7d25d76d3`. See the static report for the module hash. Keep Unity's own compiler toolchain separate from r30 used for our plugin. Activate under the build user using Unity's supported licensing process. Keep credentials, licenses and full Editor logs private.

    # Run scripts/setup.sh and scripts/check.sh as in the README first.
    export UNITY_EDITOR="$HOME/Unity/Hub/Editor/2021.3.45f2/Editor/Unity"
    export JOBS=3
    python3 -m pip install --only-binary=:all: --target .local/assetpy -r scripts/asset-tools.txt
    scripts/compile-donor.sh
    scripts/donor.sh auto
    sha256sum -c out/donor/auto.apk.sha256

Override UNITY_EDITOR for your installation. The workspace default is .local/unity/Editor/Unity. Compilation alone uses the managed reference assemblies without starting Unity. The batch script stages the synthetic sources in a fresh directory, adds the plugin and notices, generates a scene, requests API 33 and ARM64 IL2CPP and checks signing, alignment, package, ABI, ELF headers, Unity version and metadata magic before publishing a local APK. Check the exit status and the log under out/donor before using an output. A failed attempt can leave an older verified APK there. Keep generated APKs private. No license or proprietary binaries ship in the source archive.

Use `scripts/donor.sh gles` and `scripts/donor.sh vulkan` for isolated backend tests. Auto requests Vulkan then GLES3, matching the reference order. A device or initialization error can still prevent startup. Reinstall the GLES build for recovery. All three use the system graphics stack. The diagnostic process cannot select a driver for a different Unity process.

## Build on a different Linux host

Run `scripts/donor.sh kit` to produce `out/donor/donor-kit.tar` and its checksum without starting the Editor. The host preparing the kit still needs the matching Unity reference assemblies. Transfer the pair to an activated Linux build host. The kit includes the synthetic project, an original shader, two converted ETC2 blocks, the r30 plugins, notices and a standalone builder. Follow the [kit instructions](kit.md).

    sha256sum -c donor-kit.tar.sha256
    tar xf donor-kit.tar
    cd larnneire-donor
    ./build.sh gles

The kit passed checksum verification and reached the official license client after unpacking in Cloud. The client reported no active entitlement. The managed expression and reflection tests passed on Linux .NET. Roslyn compiled both Unity targets. IL2CPP stripping, shader compilation, texture readback and device performance remain untested. Inspect both startup checks in the log before trusting the grid.

## Donor acceptance test after a successful build

    source scripts/env.sh
    pkg=io.github.ancientcatz.larnneire.donor
    adb install -r out/donor/auto.apk
    adb shell am start -W -n "$pkg/com.unity3d.player.UnityPlayerActivity"
    adb logcat -v threadtime -s Unity:I AndroidRuntime:E

1. On a fresh install check for a grayscale grid, graphics API and device string, seed 1337 and the same NEON digest as the diagnostic app. The goal is 30 fps. No frame rate has been measured. Check both slot buttons and Next seed. Stop log capture with Ctrl+C.
2. Push only the generated fixture after first launch. If MIUI denies shell access, record that result and continue with the built-in palette. No root or broad storage grant is needed by the app.

       adb push out/palettes/donor-v1 "/sdcard/Android/data/$pkg/files/"
       adb shell dumpsys meminfo "$pkg" > out/donor/memory-local.txt
       adb logcat -d -s Unity:I AndroidRuntime:E > out/donor/unity-local.txt

3. Reselect each slot. Expect external, different colors, independent seeds and unchanged hashes for identical seeds. The 768-byte palettes have adjacent checksums to catch transfer errors. They are read after Unity starts. This tests ordinary file I/O only. It cannot establish external loading of Unity serialized objects, shaders or executable code.
4. Change slot 1 alone. Background, resume, force-stop with `adb shell am force-stop "$pkg"`, relaunch and check both slot values under the same package. State is synthetic JSON in donor-saves, separate from donor-v1. A bad palette should fail that slot and allow reselecting the other. Check the temporary-file replacement path on the device. Review logs locally for paths or identifiers before sharing.
5. Repeat with gles and vulkan using the same key and inputs. Record actual API, failures, artifacts and memory separately. No game performance conclusions follow from this tiny scene.

## Plugin choice and remaining work

The [upstream FastNoiseSIMD revision](https://github.com/Auburn/FastNoiseSIMD/tree/19dc220fba7500d3910cb18f22195b49f4d944cf) is deprecated and MIT licensed. Its notice accompanies both builds. We use its generation code to test the family identified in the APK. The probe exposes only LarnneireNoiseGrid and a JNI wrapper. The donor also stages the [experimental 32-entry FastNoiseSIMD_CLib implementation](scene-noise.md). At seed 1337 it compares against the probe and exercises vector and sampled calls. World-generation parity remains unverified.

Keep all game profiles disabled. Next compare managed and engine metadata across legitimate PC releases. If compatible portable assemblies exist, test preservation and generic instantiation on a licensed AOT build, then test platform asset conversion. An IL2CPP-only PC report needs separate feasibility review. No game patch or save migration has been tested.
