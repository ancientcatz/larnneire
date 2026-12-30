# Building Android ARM64 code without starting the Unity Editor

UnityLinker and IL2CPP from Unity 2021.3.45f2 produced two synthetic ARM64 libraries on Linux. Neither run started the Editor. The second build includes the donor's Unity callbacks, texture readback, noise and reflection code. No Elin files were used.

## Reproduce

Use an authorized local installation of revision 88f88f591b2e with Android Build Support and Unity's NDK r21d. Run the normal repository setup first. Set UNITY_EDITOR to the absolute executable path if Unity lives outside .local/unity. The script uses this path to locate the installed toolchain. Keep the output private. A successful tool invocation does not establish license eligibility or redistribution rights.

    source scripts/env.sh
    export JOBS=4
    scripts/il2cpp.sh smoke
    scripts/il2cpp.sh donor

The bundled .NET 5 tools require OpenSSL 1.1. On this Debian 13 workspace, set the following before running either command.

    export UNITY_SSL_DIR=/opt/slicer/5.12.4/lib/Slicer-5.12

On another host use a trusted directory containing libssl.so.1.1 and libcrypto.so.1.1 if the system lacks them. Only those two libraries are linked into the private build directory. Never alias OpenSSL 3 to 1.1.

Each run prints a fresh output directory. Use only a successful run with report.json. Keep libil2cpp.so, Data/Metadata/global-metadata.dat and Data/Resources/mscorlib.dll-resources.dat together. The report records hashes, imports and method checks. The compiler log and linker warnings stay in the same directory. To recheck the original workspace outputs, run the following from the repository root.

    python3 -B scripts/check_il2cpp.py out/p0 Smoke
    python3 -B scripts/check_il2cpp.py out/p1 Android

## Evidence and limits

|Check|Smoke|Unity donor|
|---|---:|---:|
|Bee targets evaluated on recheck|274|336|
|Metadata version|31|31|
|Metadata bytes|1,287,696|1,983,772|
|Library SHA-256|3a27970f4925a3150dbc64df216777f9f9f3c5699441337a0aa9170d5198b58d|8691ded1c815ffeaf12904f3005b57f4f14946230bb36fb96e482e8b3e1348a7|

Both debug builds use the Android ARM64 release baselib and depend on libc, libdl, liblog and libm. Unity's NDK handled IL2CPP. The noise plugins continue to use r30. The verifier checks ELF class, machine, six API exports, generated method names, metadata tables and byte equality of generated and staged data. This establishes build provenance and structure. Device initialization remains untested.

The first attempts omitted System.Configuration or mscorlib. Linking the unityaot-linux class libraries with explicit core linking resolved the dependency set. Keep Unity engine search paths limited to the donor. Adding them to the smoke build pulled in unnecessary engine modules. The synthetic builds omit optional internationalization assemblies. Revisit encodings, reflection warnings IL2060 and IL2072, generic preservation and native bindings before attempting any game conversion.

Bee stalled during shutdown after writing the libraries. The original runs required manual termination and a separate successful Bee recheck with zero updated items. The wrapper waits for a fresh final target trace, saved build state and library, allows another 20 seconds, then stops its own stalled group and requires a successful direct Bee evaluation. Normal compiler errors still fail. The final wrapper passed a cached smoke recheck and fresh end-to-end builds for both modes. Both clean builds needed automatic recovery. Metadata and resource hashes matched the original runs for each mode. The debug ELF hashes differed, so byte-for-byte native reproducibility remains open.

## Run the managed test without a scene

Use the two output directories printed by the compiler. These examples refer to the clean runs in this workspace.

    smoke=out/il2cpp/smoke/build.DdrHGYMo
    donor=out/il2cpp/donor/build.bLh68NTa
    scripts/aot-run.sh "$smoke"
    scripts/aot-run.sh "$donor"

Both commands linked an ARM64 executable with NDK r30 and verified the staged files. They check the original build report, generated method pointers and invoker indices before linking. The default mode discards the temporary runner. No device was attached during development.

To execute the test, use a Linux host with an authorized Android 13 or newer ARM64 device connected over ADB. Set ANDROID_SERIAL if needed. Keep the build outputs private.

    scripts/aot-run.sh "$smoke" --device
    scripts/aot-run.sh "$donor" --device

Each invocation uses a new directory under /data/local/tmp, checks the transferred bytes, runs the fixed synthetic entry points with a 90 second timeout and attempts to remove the directory on exit. No package installation or root is needed. Review device.log in each build directory. Look for `PASS reflection` followed by `PASS standalone IL2CPP`. The donor additionally checks ARM NEON and both native noise plugins. Compare its printed seed 1337 digest to the [device baseline](graphics.md). The runner has no Android Activity or Java VM. A failure here could be specific to shell execution. A pass would establish managed execution independently of player startup, rendering and input.

## Stage the Android player

    scripts/stage-player.sh "$donor"

The script built UnityPlayerActivity from the installed module with OpenJDK, converted the activity and Unity player classes to DEX, and linked API 33 Android resources. It verified the launcher name, checked all five native libraries for AArch64 and recorded checksums for 12 staged files. The stock Java source emitted a deprecated API warning. The script prints a private directory under out. Run `sha256sum -c SHA256SUMS` inside that directory to check it again.

The linked Android resources describe the activity and theme. Unity still needs its own serialized assets and compiled shaders. The staging command deliberately stops before APK creation.

## Next build

The Android player needs a matching globalgamemanagers, scene, script catalog, startup tables, shader variants and player settings. The Android support templates alone do not contain this donor-specific data. Validate a legally generated synthetic player data set against the linked assembly names and serialization layout before packaging. The existing [portable kit](kit.md) provides an activated-host route for generating a comparison build. Its default Unity assembly name differs from Android.dll, so do not swap binaries into it.

Check initialization, reflection results, native calls and shader readback on the Redmi 10C under GLES3 first. The game-specific assembly, content and shader conversion work remains separate. The reference APK is unnecessary for these compiler checks.
