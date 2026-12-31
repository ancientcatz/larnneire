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

The Android player needs a matching globalgamemanagers, scene, script catalog, startup tables, shader variants and player settings. The Android support templates alone do not contain this donor-specific data. Validate a legally generated synthetic player data set against the linked assembly names and serialization layout before packaging. The existing [portable kit](kit.md) provides an activated-host route for generating a comparison build. The updated kit puts runtime scripts in Android.dll and keeps editor code separate. The build script reopens Assets/Probe.unity and checks the active ProbeScene component before building. This editor check still needs an activated host. Matching names alone do not establish binary compatibility.

Check initialization, reflection results, native calls and shader readback on the Redmi 10C under GLES3 first. The game-specific assembly, content and shader conversion work remains separate. The reference APK is unnecessary for these compiler checks.

Local validation of the standalone donor followed the v31 metadata tables from Android.dll to Larnneire.ProbeScene and its parameterless instance Start method. The generated method also has a runtime invoker. These checks do not verify the serialized player scene or device startup.

## Editor-free startup experiment

The donor APK is optional for this experiment. Use a fresh standalone Android.dll build containing StartupProbe and the Python asset dependencies from scripts/asset-tools.txt. Choose a fresh output directory outside the player stage.

    source scripts/env.sh
    dotnet build managed --no-restore -c Release -o out/managed
    PYTHONPATH=.local/assetpy python3 -B scripts/startup_fixture.py "$donor" out/startup-v6

The generator checks the v31 metadata for Larnneire.ProbeScene.Start, then writes four synthetic Android serialized files in format 22. BuildSettings lists Assets/Probe.unity and GLES3. MonoManager and the enabled component in level0 point to the same MonoScript in globalgamemanagers.assets. Probe has a Transform and the script component. The fixture assumes no serialized custom fields.

UnityPy resolved the component back to Probe and Android.dll on Linux. This only establishes static readback. Through v6, type and script hashes were zero placeholders, runtime class and script hash maps are empty, and the fixture still lacks complete player settings, other engine managers and compiled shader resources. Keep this output out of APKs. The next experiment needs independently verified type identities and startup tables before testing initialization on a device.

The generator requires readelf and rechecks the saved build report. The registration.json research report compares the linked DLL names, metadata image ranges and generated native module table. The earlier build without StartupProbe has 32 linked assemblies plus __Generated. Android.dll owns 12 types starting at index 2474. Its assembly index is 8 while its native slot is 0. Match by name because the orders differ. This report is for inspection only.

The partial PlayerSettings object includes the synthetic product, version, landscape orientation and fullscreen settings. Tests compare the product, version and orientation with the Android manifest. Most remaining fields still use zero defaults. The installed Android default resources identify themselves as 2021.3.43f1, so their type hashes have not been adopted for the 2021.3.45f2 fixture.

### Runtime initialization callbacks

The metadata tool reads custom attributes with Mono.Cecil without loading game code. The generator scans the donor assembly and the original Android IL2CPP managed modules before comparing them with the linked assemblies. Use --engine to specify a different managed module directory for the same Unity version.

The original inputs declare three callbacks. StartupProbe.BeforeScene runs in the BeforeSceneLoad phase by declaration. NativeLeakDetection.Initialize and ScriptableRuntimeReflectionSystemSettings.ScriptingDirtyReflectionSystemInstance use the default AfterSceneLoad phase. Only the donor attribute survived trimming. All three methods have parameterless static definitions in v31 metadata and corresponding static void invokers in generated C++. ProbeScene.Start logs an error if the before-scene callback has not set the initialization flag.

RuntimeInitializeOnLoads.json is an experimental reconstruction for this synthetic profile. The player has not consumed it. Phase and class flags still need runtime validation. No callback was executed in the static checks. Keep the generated data separate from the Android shell.

### Texture resource and GLES test

ResourceManager now maps checkblocks to a TextAsset in resources.assets. UnityPy resolved the external pointer and recovered the 32 ETC2 bytes including embedded zeros. The texture generator, serialized fixture and native diagnostic share the same two-block test. The GLES host test checks the embedded bytes against a fresh conversion.

Run scripts/gles-test.sh with the project NDK, asset dependencies, g++ and Mesa EGL, GL and software drivers installed. The native GLES 3 shader samples an 8 by 4 ETC2 RGBA8 texture and exchanges red and blue. Mesa llvmpipe on Linux returned the expected colors at all 32 pixels. On Android select System OpenGL ES 3 in the diagnostic APK and look for ETC2 BGRA=32/32 passed. The [Redmi 10C device report](graphics.md#device-results-for-04) confirmed all 32 pixels passed on the Adreno 610.

The staged default resources have six built-in shaders. None supplies Larnneire/CheckTexture. The diagnostic compiles GLSL directly through GLES. The v7 experiment below tests a separate shader asset for the CheckTexture lookup.

### Template settings in the synthetic fixture

The generator reads the installed Unity 3D template 8.1.3 using PyYAML. Pass --template with the archive path if the installation is elsewhere. The expected SHA-256 is 53e8147cb93e29e75efbd92c8f6ab3ff9f8193b3602ee904b278b38aca8bd2e8. Only local generated data contains the imported settings.

The v6 global manager file contains nine objects. UnityPy read back TimeManager, AudioManager, InputManager, TagManager and QualitySettings alongside the four previous objects. The template supplies 18 input axes, 32 layers and six quality levels. Medium is the Android default at index 2. This selection has not been benchmarked on the Redmi. Two generations produced identical files.

The fixture maps legacy blendWeights to skinWeights and assumes physical keys disabled, zero realtime GI CPU usage and a null custom render pipeline. These choices need comparison with player output. The v7 experiment below supplies a synthetic graphics profile. Static decoding alone cannot confirm startup.

## Standalone tests on a phone without ADB

### Redmi 10C result for AOT 0.1

The user reported two successful IL2CPP loads and initializations on Xiaomi 220333QAG, Android API 33. Smoke.dll and Android.dll both reached AotSmoke.Verify. They both threw System.ExecutionEngineException for missing ahead-of-time code for `LightLambda.MakeRun1<Larnneire.AotSmoke+Sample,System.Int32>`. Both reached the shutdown marker and returned exit code 5. The shared failure occurred before the managed noise test. The native 0.4 NEON pass remains separate evidence.

The call is the one-argument getter factory returning Int32. The test had already created an instance and invoked the closed Identity method reflectively. The failure does not show that all reflection fails. In particular, the compiler can preserve the generic method definition without emitting callable code for a dynamically selected specialization.

### AOT 0.2 experiment

The compiler now requests `--generics-option=EnableFullSharingFallback`. The original AotSmoke.Verify expression trees remain unchanged. The new build check looks for shared implementations of MakeRun1, Run1, MakeRunVoid2 and RunVoid2 in the generic pointer table and follows their method table entries to runtime invokers. It also checks the generated image for both shared type markers required by this profile. Both 0.1 builds lack these markers. Static checks cannot establish that the device runtime chooses the fallback successfully.

After generating both fresh builds with scripts/il2cpp.sh, pass their output directories to scripts/aot-apk.sh, smoke first and donor second. Use the local debug keystore created by the standard diagnostic build. Install the resulting out/larnneire-aot-0.2.apk over AOT 0.1. Run all tests and keep the app open until Finished appears. Copy report includes the final stage of each subprocess. Review it before sharing. The last report is stored in private app preferences.

The app launches three independent ARM64 processes with private metadata directories and 90 second timeouts. It runs the expression test for Smoke.dll and Android.dll, then invokes Android.dll's noise bindings separately even if either expression test failed. The two runtime libraries share a SONAME, so each process opens just one by filename. A successful run includes PASS shutdown, PASS standalone IL2CPP and PASS exit 0 for each process. Check the seed-1337 digest separately against the earlier handset baseline.

No test loads a Unity scene, starts Elin or invokes the synthetic scene callbacks. Keep the APK and runtime files out of Git.

### Redmi 10C result for AOT 0.2

The user reported three passes on Xiaomi 220333QAG, API 33. All three processes loaded IL2CPP, initialized, completed their checks, returned from shutdown and exited 0.

| Test | Device observation |
|---|---|
| Smoke.dll reflection | AotSmoke.Verify passed, including the expression getter and setter. |
| Android.dll reflection | The same check passed with the Unity managed dependencies present. |
| Android.dll noise | Noise.Sample, Noise.Digest and NoiseSmoke.Verify passed. The seed-1337 SHA-256 matched the native diagnostic exactly. |

The matching digest was `b19cf5476db187a1bbe998294648da0a4e7983c7d7690d75f2aab05b59a24ad1`. Keep EnableFullSharingFallback for this profile. The result covers the tested generic calls on this handset. Other reflection patterns and desktop-to-ARM numerical equivalence remain open.

The local donor build build.NiZj6Fcf passed the startup fixture checks and all 12 shell stage checksums. Compared with v6, the four serialized files and callback list were byte-identical. The registration report changed only in the generated image, which grew from three types to five with the two generic sharing markers. The standalone process does not call UnityPlayerActivity or load the scene. The next acceptance test must observe Unity player startup and ProbeScene.Start separately.

## P2 graphics and serialization experiment v7

The v7 fixture uses the synthetic donor build that passed the AOT 0.2 device tests. Its ten global managers now include GraphicsSettings. This profile specifies forward rendering at all three tiers, no HDR, layer mask 1 and GLES3. The always-included shader pointer and the ResourceManager entry for checktexture resolve to the same Shader object in resources.assets. It deliberately omits unused deferred and shadow shaders. The tier defines are empty. These choices are experimental.

### Type signatures

The writer computes 15 native type signatures from the Unity 2021.3.45f2 release type trees. It visits each node in order and serializes its type, field name, size, original type flags, version and alignment bit. OpenSSL 3 with the legacy provider supplies MD4 for compatibility with this file format. File integrity checks continue to use SHA-256.

The calculated signatures matched all eight native types available in the installed Android default resources, which identify themselves as 2021.3.43f1. The comparison covers MonoScript, Shader, ComputeShader, Texture2D, Material, Font, Mesh and Sprite. Only Shader and MonoScript also appear in the synthetic fixture. The other native signatures in the fixture have no independent target-file comparison yet.

The remaining type is the scripted MonoBehaviour in level0. Its class-specific type hash and script ID, MonoScript properties hash and MonoManager runtime maps still need independent evidence for Larnneire.ProbeScene. A built-in behaviour or another game's script is not a valid source for that identity.

### Shader evidence

The installed UnityShaderCompiler expects a host connection. The generator instead builds an experimental GLES3 player record from original GLSL using the serialized Shader layout, a texture parameter record, an LZ4 program block and tier references. It assumes a unit quad with position at location 0 and UV0 at location 4. No Vulkan variant was generated.

The host test reads the serialized resources back, checks that the two shader references agree, decodes the program with UnityPy and passes its two stages to Mesa. The baseline triangle and the extracted quad shader both compiled, linked and passed 32 of 32 pixels on llvmpipe. The Redmi 10C's earlier native diagnostic tested only the baseline. Driver compilation on Linux does not establish Unity shader import, parameter binding, Graphics.Blit or handset rendering.

### Reproduction

Use the prepared workspace with the dependencies described above and a fresh output directory.

    source scripts/env.sh
    export PYTHONPATH="$TOOLS/assetpy"
    python3 -B scripts/startup_fixture.py out/il2cpp/donor/build.NiZj6Fcf out/startup-v7
    scripts/gles-test.sh out/startup-v7
    python3 -B -m unittest discover -s tests

Two generations matched byte for byte. All 44 tests passed, including rejection of a corrupted native signature and an invalid tier parameter index. Keep this data separate from the staged player until the outstanding identities and player-specific settings have been validated. The on-device acceptance criteria are successful scene startup, shader lookup, support, and the 32-pixel readback through Unity.

## Runtime attachment and Unity GLES3 test

The new test isolates the shader path from the unknown serialized ProbeScene identity. The original v7 scene remains a research fixture. The optional --attach profile writes only GameObject and Transform into level0. It clears the script catalog, MonoManager script references, scene script indices and external references. It rejects managed component records and zero native type hashes. This removes the need for a serialized ProbeScene hash in this particular test. It does not establish the identity of a pre-existing serialized component.

StartupProbe.AttachProbe is a static AfterSceneLoad callback. It looks up the active Probe object and calls AddComponent by managed type if the component is absent. The build checks the metadata and native invoker for the callback. Unity still has to accept the experimental settings and scripting assembly flags and actually invoke it. The assembly flags are provisional, particularly for the system libraries.

To reproduce locally with the prepared Android toolchain, debug signing key and managed audit tool, run the following from the source worktree.

    scripts/player-test-apk.sh out/il2cpp/donor/build.1fMuuwji

The script generates a fresh attachment fixture and exercises its extracted GLES3 stages with Mesa before packaging. The Android app uses a separate process for Unity and forces GLES3. On the device choose Start Unity test, then return to the report with Back. If the player disappears, reopen the app without starting another test. Refresh report and review the text before copying. The launcher reads selected log tags for its own player PID and the system exit record when available. Log visibility depends on the phone and messages can expire.

| Last evidence | What to investigate |
|---|---|
| Player activity entry only | Android resources, native loader or early startup |
| Unity initialization without callbacks | Player settings, scripting assemblies, metadata and callback catalog |
| After scene load without ProbeScene.Start | Probe lookup, type registration and attachment |
| CheckTexture lookup failed | Resource key and external object reference |
| Shader unsupported or missing _MainTex | GLES3 variant selection, pass layout and parameter binding |
| Blit returned but pixel mismatch | Texture format, UV mapping, target and channel order |
| Larnneire ETC2 shader passed | All 32 pixels passed through the Unity path |

The APK contains a synthetic diagnostic and local runtime binaries. Keep it private and out of Git. Even a successful blit would leave game-specific assembly and scene conversion open.

### Unity probe 0.1 crash and 0.2 collection

On Xiaomi 220333QAG API 33 the first player attempt returned exit reason 5 and status 11. UnityMain received SIGSEGV with SEGV_MAPERR at address zero. The supplied log contains no frame or scene marker. It does not identify a failing library, a missing manager, a script problem or a shader problem.

Install 0.2 over 0.1 without clearing app data. Open the report first, refresh and copy any native frames before running again. Android may discard the earlier tombstone. Version 0.2 reads the app's own ApplicationExitInfo trace when available and extracts up to 24 crashing-thread frames using the Android 13 debuggerd tombstone schema. Only module basenames, relative PCs, function names, offsets and build IDs are reported from the frames. A local stage file also records the last Java activity milestone.

Use the matching ARM64 symbol file and relative PC to locate the failure. The verified libunity build ID is bf7f2a416d2bd78fc444d43f7f2754ff29d9a69f and the libil2cpp build ID is 57fe9cbcd40d6d6cc17855f0b385986f724e308a. Both probes contain the same native libraries. The 0.2 change improves diagnostics. The startup failure remains unresolved.

### Extended 0.1 trace and 0.3 retest

The extended handset log supplied later includes 12 Unity frames under the CRASH tag. The release symbol file matches the reported build ID. The first frame at relative PC 0xd1cf50 resolves to PlayerSettings::AwakeFromLoad. The callers include PersistentManager::ReadObject, LoadManager, PlayerLoadSettingsAndInput and PlayerInitEngineNoGraphics. This particular crash precedes scene attachment and the GLES test. The earlier app report filtered out the CRASH tag.

The empty unity_app_guid warning concerns IL2CPP resource re-extraction. It does not establish the source of the null access. Version 0.3 supplies a 32-character cache identifier derived from the synthetic library, data files and serialized settings. The probe also populates the product GUID, screen dimensions, one color gamut and six stack trace modes. The last two arrays were empty in 0.1 and 0.2. The installed template uses one zero and six ones respectively. These corrections are a hypothesis pending device verification.

Compare the next top frame and the GUID warning separately. If loading progresses to a later manager, preserve that stack before investigating the next failure. Shader success still requires the explicit ETC2 shader passed marker.

### Unity Probe 0.4 manager layout

The 0.3 handset log shows a Unity initialization dialog followed by UnityPlayer.kill from nativeRender and SIGKILL. Neither the earlier SIGSEGV nor the cache GUID warning appears. There is no graphics result or explicit manager error in the log.

In the matching Android ARM64 release, ManagerContext::InitializeClasses (0x379a34) sets the type slots. PlayerLoadSettingsAndInput (0x379c94) requests slots 0, 1, 10, 6, 11 and 16. LoadManager (0x379d68) looks up the slot plus one as the serialized path ID. The required sequence is PlayerSettings (1), InputManager (2), BuildSettings (11), GraphicsSettings (7), QualitySettings (12) and RuntimeInitializeOnLoadManager (17). The 0.3 fixture had BuildSettings at 2 and omitted 11, 12 and 17. This is a concrete layout defect. Device confirmation of its role in the dialog is pending.

Version 0.4 assigns all 20 global slots, adds template physics, navigation and cluster settings, and places PreloadData at ID 1 in globalgamemanagers.assets. The scene still uses runtime component attachment. Local checks cover manager IDs, serialized readback, package integrity and Mesa GLES. Retest on Android and collect the full startup log even if the same dialog appears. Neither Unity shader execution on the handset nor Elin launch has been established.

### Unity Probe 0.4 result and offline startup checks

On the Redmi 10C, Unity reported the expected company and product and enumerated GLES extensions. The 0.3 initialization dialog did not recur. The matching ARM64 symbols place the crash in PlayerInitEngineGraphics → PlayerLoadGlobalManagers → MonoManager::AwakeFromLoad → MonoManager::LoadAssemblies → ScriptingInvocation::Invoke → scripting_method_invoke. IL2CPP received a null method pointer in GetParamCount. The log provides no evidence of scene execution or a Unity shader draw.

The call at libunity relative PC 0x5887a4 follows construction of an invocation for UnityEngine.UnhandledExceptionHandler.RegisterUECatcher through UnityEngine.dll. The packaged 0.4 metadata matches the original generated file byte for byte. It contains the implementation in UnityEngine.CoreModule.dll and a generated invoker, but lacks the UnityEngine.dll image that forwards this type. This explains a failed method lookup. Confirmation on device remains open.

Run the following from the source root with the same toolchain and OpenSSL settings as above, UnityPy installed, and out/managed/Metadata.dll built by the project checks.

    scripts/il2cpp.sh preflight

This mode explicitly includes the Android UnityEngine.dll in UnityLinker and converts synthetic IL to C++ without compiling a native library, opening Unity Editor or creating an APK. It checks the generated image and module lists, type forwarding, method ownership, static parameterless signatures, invokers, startup callbacks and shared expression factories. The two engine methods checked are RegisterUECatcher and UnitySynchronizationContext.InitializeSynchronizationContext. This check is specific to the pinned player. It cannot establish that every engine callback resolves.

The 0.4 metadata fails the forwarding check. The corrected local conversion has 62 images versus 33 previously and passes both lookups and all four startup callback checks. The larger module set may change build size. Never pair its metadata with the old native library. Before another device run, prioritize checking the required game assembly references against the Android modules and comparing scene script identities and serialized fields. Keep all game inputs private.
