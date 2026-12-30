# Elin Android 0.23.362.1 · static findings

**Decision:** Start with a Linux-built, version-specific IL2CPP APK using stock Unity. Keep the launcher and package registry independent. The port splits out some content, but its game code is AOT-compiled and its serialized assets still depend on that build. Replacing the content archive alone cannot implement upgrades or downgrades. No playable profile has been approved.

See the [subsequent PC comparison](pc-comparison.md) for matching-version evidence, scene bindings and release differences.

## Sample and scope

User-supplied GoFile sample, inspected offline on 2026-12-30. No installation or execution. Name and size match the earlier Quark listing, which alone does not establish identical bytes. No sender checksum or original PC release was provided. No source, assets, tokens or binaries from the sample belong in Git.

|Evidence|Result|
|---|---|
|APK|769,400,596 bytes, 8,078 entries. SHA-256 `2090323601faaab47b20b1f897b66cfffe9fa5838db135396592d1d0d25ef599`|
|Identity|com.Lafrontier.Elin, versionCode 17, versionName 0.23.362.1. Unity PlayerSettings.bundleVersion and DEX BuildConfig agree. PC correspondence unverified|
|ZIP and signer|Outer and nested archive CRC tests passed. apksigner verified v1/v2/v3. One certificate, SHA-256 `1bff7894068f6bdd59a8002975065b9fe8493ff8041c3465a77c312d162aa96d`. Self-asserted mod identity, no evidence of publisher endorsement|
|SDK|Min 22, target 28, compile 35. Larnneire retains API 33 and its own package and key|
|Architecture|All four ELF libraries are EM_AARCH64 in lib/arm64-v8a. No other ABI, Wine or Box64 runtime observed. IL2CPP metadata magic 0xFAB11BAF, format 31, 16,215,932 bytes|

**Do not use this APK as a launcher template.** It declares phone state, install packages, all-files access, query-all-packages, VPN binding and cleartext support. A declaration is not proof of a granted capability or behavior. An extra DEX, unrelated packages including com.cloudinject and an opaque asset also exist. No determination of malicious behavior. Keep these out of the new build. Use private storage and SAF.

## Stock engine comparison

The SerializedFile version 22 header at offset 48 in assets/bin/Data/globalgamemanagers, BuildSettings.m_Version and a libunity string agree on **2021.3.45f2**. The library also contains an older version string, so string-only detection would be ambiguous.

The [Unity release API](https://services.api.unity.com/unity/editor/release/v1/releases?version=2021.3.45f2) returns revision 88f88f591b2e. The Linux Editor entry lists an Android support PKG, 586,545,150 bytes. Checked size and vendor integrity field, recorded SHA-256 `0e4476332c902ab8800bafbb521f5893ec706daedbb639da07a8fe43e6e9bc49`. Read the package as an archive without running installers. Compared hashes under Variations/il2cpp/Release/Libs/arm64-v8a with the APK.

|Library|Bytes|Finding|
|---|---:|---|
|libmain.so|10,416|Identical official release, JNI_OnLoad 0x96c|
|libunity.so|25,765,728|Identical official release, JNI_OnLoad 0x6284e8|
|libil2cpp.so|82,440,600|Game-specific. JNI_OnLoad 0xf27394, il2cpp_init 0xf06d64|
|libFastNoiseSIMD_CLib.so|1,474,008|Procedural noise plugin. NewFastNoiseSIMD 0x1405c, NativeFillNoiseSetVector 0x14350. FastNoiseSIMD native declarations match export names. assets/licenses/FastNoiseSIMD.txt names Jordan Peck, MIT. Rebuild from audited source and compare seeded outputs|

SHA-256 values in table order:

    097674e040379d3e7e2d5c7905feb57f6baf4ff5d006fab4b8dd446fa3552f3e
    dab8b8d67f215b8f8c83870a3ef4b118e5a0e0e2c225eb1f48e23ba9f1bc582c
    d2234c373af4a49941b2c9039fadfc8601d5d83da8d52b56cd9e30fa4aa226f1
    f433160c3fded61827d481b67ea961e440c8a2deb9bb4e323ba07fe50f6d15ce

This module only supplies armeabi-v7a for the Mono player. Its Development ARM64 IL2CPP libraries differ from the sample. No reason to adopt a Mono bridge or patch Unity binaries for the first experiment. Use the licensed editor's supported toolchain for its export. The NDK r30 probe build does not establish that this editor accepts r30. The module comparison does not grant redistribution rights.

## Startup and compatibility map

Manifest android.app.Application → com.unity3d.player.UnityPlayerActivity.onCreate → UnityPlayer. The activity shows an extra toast, sets Unity arguments, installs the player view and requests focus. UnityPlayer loads main and calls NativeLoader.load then initJni. onStart, onStop, onPause, onResume, onDestroy, onConfigurationChanged and input callbacks forward into Unity. onLowMemory and onTrimMemory level 15 notify Unity. Native libraries are extracted. Preserve lifecycle handoff, omit third-party UI.

All addresses below are sample-relative virtual addresses in libil2cpp.so, **never patch offsets**. RuntimeInitializeOnLoads.json names the first two entry points. Il2CppDumper 6.7.46 parsed metadata v31 and chose binary layout 29 during registration search. It emitted a possible-protection warning on JNI_OnLoad. No forced version or protection changes used. Cross-checked selected mapped functions against direct AArch64 branch targets and Unity metadata. Method labels are inferred, not recovered C# implementations. Indirect calls, branches and runtime order need independent tests. JADX 1.5.7 reported two errors in the two-DEX analysis. No claims of complete coverage.

|Area|Evidence and action|
|---|---|
|JSON AOT|Assembly-CSharp.dll ElinAndroidJson.ConfigureAndroidPlayer 0x1098f70 checks platform and calls UseLateBoundReflection 0x1098ff8 at 0x1098fc4. Reflection field operations visible. Test JSON construction, type preservation and save round trips before adopting a workaround|
|Logs|Elin.dll AndroidDiagnostics.Initialize 0x16a0010 references Application.logMessageReceived, CorePath.PathLogs and BeginLogSession. UI.ToggleFeedback calls AndroidDiagnostics.Show. Java diagnostics panel and archive classes are present. Use independent opt-in sanitized export|
|Files|Plugins.BaseCore.dll CorePath.Init 0x3103160 calls AndroidContent.Install 0x30f43c0 at 0x310330c. Application.dataPath and CorePath.RootData supply path evidence. CorePath.get_RootData 0x3103d90 and get_RootSave 0x3103994 reference Application.persistentDataPath. Exact live save tree and migration untested|
|Touch|Plugins.UI.dll InputModuleEX.Process 0x31b6634 references UITouchGestures.Update 0x31e70b4 and StandaloneInputModule.Process. ReadAndroidPointer 0x31b64c0 references Touch finger ID, phase, position and mouse fallback|
|Actions|Elin.dll Scene.OnUpdate calls AndroidActionWheel.Update 0x169d108 at 0x149c770. References AM_Adv.QueueAndroidMapTap 0x1686f28 and ButtonAbility.UseFromTouchWheel 0x11b2298. AndroidInventoryDrag.OnBeginDrag 0x16a26f8 and Window.ApplyAndroidViewport 0x31ee024 indicate explicit drag and safe-area handling. Generic mouse emulation alone is a weak baseline|
|Focus|Core.OnApplicationFocus 0x123c9d8 references UnloadUnusedAssets, GC.Collect, audio volume and SpriteProvider.Rebuild. Profile resume stalls before mirroring that behavior|
|Plugins|ScriptingAssemblies.json names 123 assemblies. IL2CPP image map lists 97, including Elin, Plugins.BaseCore, Plugins.UI, Newtonsoft.Json and Steamworks-related images. Presence does not establish API use. Check missing mobile dependencies without altering ownership checks|

## Content and memory

assets/elin-content/content.zip is an uncompressed outer ZIP member of 334,019,659 bytes. Its SHA-256 matches the sibling content.sha256 after trimming CRLF, `bbe4131549fedd6d977c0e0f6a1093a6d4d9bb656d8434f95511d8f1921eeeab`. A self-contained checksum checks consistency, not authenticity. The 2,256 inner entries total 840,811,366 bytes. Package has 2,181 entries across _Elona, _Lang_Chinese and _ModdingKit. User has 66 and Custom 9. Never overwrite existing user directories during import.

AndroidContent.Install references ZipFile.OpenRead, RequireAsset, HasVersion (0x30f557c), CopyVerifiedArchive (0x30f5634), ExtractToDirectory and InstallDirectory (0x30f5cdc). SHA256.Create, incremental TransformBlock, file reads, moves, staging, a backup parameter and .elin-content-version are visible. This supports a digest receipt and staged install. It does not establish crash safety. Budget for archive and expanded data simultaneously on storage. Stream imports. Use a private per-version root with a separate writable overlay, verify then atomically switch. Treat disk usage separately from resident memory.

assets/bin/Data accounts for another 1,215,195,882 uncompressed bytes. Reassembled 585 numerically ordered sharedassets0.assets.splitN members (613,185,788 bytes) on Linux. There are also 6,915 files with 32-hex names, plus resource sidecars. This is not a generic external Unity data loader.

## Rendering on fog

BuildSettings.m_GraphicsAPIs = [21, 11] (Vulkan, GLES3). Manifest requires GLES 3.0, Vulkan optional. UnityPy 1.25.2 reported GLES3Plus and Vulkan compiler platforms [9, 18] on all 51 shaders in sharedassets0.assets and 32 in Resources/unity_builtin_extra. This is a presence test, not proof of working variants or actual driver selection. No bundled Turnip library or AdrenoTools hook identified. libunity depends on EGL and contains Vulkan loader strings. Actual selection requires a device trace.

The shared set contains 195 Texture2D objects, including 113 ETC2_RGBA8, 63 RGBA32, 13 ETC_RGB4, five RGB24 and one Alpha8. Of these, 76 are readable. Four external PNG headers report 4096 × 4096 each. At RGBA8 that is 64 MiB per decoded surface before mipmaps. Whether any coexist in memory is unknown. Measure decode peaks and CPU copies before changing readability. The shipped boot.config disables multithreaded rendering while PlayerSettings.m_MTRendering is true. Swappy is off in PlayerSettings. Verify actual thread behavior and compare both system backends before trying Turnip. No device results, frame timings or memory measurements.

## Next experiment

1. Compare the user's local reports for an available PC build. The same 0.23.362.1 release would isolate platform differences, but 0.23.365 or another legitimate build is useful for structural comparison. No repack is required.
2. Generate a minimal licensed Unity 2021.3.45f2 ARM64 IL2CPP donor with both backends and synthetic data. Establish boot, native noise ABI, JSON serialization, persistent paths and touch in isolation.
3. Only after identifying compatible authorized inputs, test a host AOT build of portable game assemblies and a representative converted scene. Validate stripping, generic instantiations, type IDs, shader bindings and save round trips. Keep the profile unsupported until proven on fog. Prefer per-version APK generation until an independent data root and compatible executable interface are demonstrated.
