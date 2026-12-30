# Comparing the two Elin PC releases with Android

Use PC 0.23.362.1 as the paired reference for Android 0.23.362.1. Use PC 0.23.365.0 as a regression case. The external files can be sourced directly from a matching installation. The Unity player, compiled game logic, scenes and shaders still require a matching Android build. Neither PC release has a playable profile.

## Inputs and evidence

Static inspection only, 2026-12-30. The user supplied both shares. The PC files are repack samples of unknown provenance. Their metadata supports a version comparison but cannot establish a pristine store installation. No game, launcher, plugin, installer or bundled script was executed. No archive URL, individual asset inventory, extracted binary or private game data is tracked.

|Sample|Bytes|SHA-256|
|---|---:|---|
|Elin.v23.362.tar|949,555,200|`e27567e94d592ec0c1e9d28c1b977fc954e678a247e0429d4a0621533721c3b7`|
|Elin.v23.365.rar|1,003,157,359|`55a789f52d508d073653101eedc489f83ff5dbf57d623145640c779ed2ae729f`|
|[Android reference](elin-0.23.362.1.md)|769,400,596|`2090323601faaab47b20b1f897b66cfffe9fa5838db135396592d1d0d25ef599`|

Used [gofile-dl](https://github.com/martadams89/gofile-dl/tree/c6e4f978dd06c32870a714c06425225169221079) as a temporary guest download client with logging suppressed. [lain-upload](https://github.com/NecRaul/lain-upload/tree/b0f07e22a976333cc01a35afd5503d3526cdced6) is an uploader. Checked each size and GoFile MD5 for transfer consistency and computed SHA-256 independently. The APK matched the previous sample. No new tool dependency for runtime or build.

Used only the inner Elin.7z tree from the TAR and the game subtree from the RAR. Excluded the separate mod archive and wrapper files. The samples include desktop bootstrap files, BepInEx, Win32 libraries and Steam-related artifacts. Never package these from the repacks or assume these layouts in an importer. Preserve legitimate ownership checks. Steamworks assembly names occur in both platforms' metadata. This study does not establish which services are required at runtime.

## Version and backend

|Signal|PC 0.23.362.1|PC 0.23.365.0|Android 0.23.362.1|
|---|---|---|---|
|Unity BuildSettings|2021.3.45f2|2021.3.45f2|2021.3.45f2|
|Scripting|Mono, managed IL|Mono, managed IL|ARM64 IL2CPP, metadata v31|
|Graphics APIs|D3D11 [2]|D3D11 [2]|Vulkan then GLES3 [21, 11]|
|ScriptingAssemblies.json names|121|122|123|
|Elin.dll methods via Cecil|22,360|22,611|Compiled into native player-side game code|
|Plugins.BaseCore.dll methods|1,081|1,099|Android-specific installer present|

PC version.json and Unity PlayerSettings.bundleVersion agree in each sample. Both have MonoBleedingEdge, Elin_Data/Managed and identical UnityPlayer.dll hashes. Both boot.config files enable graphics jobs and native graphics jobs. The APK sets gfx-disable-mt-rendering=1. Test actual behavior on fog. Do not transplant desktop settings.

## External data

Streamed each regular member of assets/elin-content/content.zip and compared case-sensitive relative path, length and SHA-256 against each PC tree. Verified the nested archive receipt. The APK contains 2,255 files and one directory entry. All **840,811,366 bytes across 2,255 files** match PC 0.23.362.1. ZIP metadata and compression were outside this comparison.

|Root|APK files|Identical in PC 362.1|Changed in PC 365.0|Added in PC 365.0|
|---|---:|---:|---:|---:|
|Package/_Elona|1,925|1,925|13|0|
|Package/_Lang_Chinese|195|195|82|0|
|Package/_ModdingKit|60|60|10|1|
|User|66|66|0|0|
|Custom|9|9|0|0|

PC 365.0 retains 2,150 exact matches totaling 588,395,982 bytes. It changes 105 files, removes none and adds a localization spreadsheet. Large image changes make the byte delta significant. Deduplicate by content hash. Treat User and Custom as seed data only. Never overwrite existing saves or edits. Package/Mod_Slot and third-party mods fall outside the observed APK payload. This scope describes one port and language selection. Future profiles need their own content rules.

## Unity data and reference integrity

UnityPy 1.25.2 decoded the serialized files. The APK shared file was read in numeric split order. The following counts use sharedassets0.assets only.

|Evidence|PC 362.1|PC 365.0|APK|
|---|---:|---:|---:|
|Serialized bytes|580,090,048|580,113,424|613,185,788|
|Objects|2,895|2,897|2,700|
|Sprites|609|611|416|
|Shaders|51 × D3D [4]|51 × D3D [4]|51 × GLES3Plus and Vulkan [9, 18]|
|Texture2D / readable|195 / 76|195 / 76|195 / 76|

All 51 shader names and all 195 texture name/width/height combinations match as multisets between paired builds. This gives a matching strategy, without proving variant or pixel equivalence. Both PC sets contain 131 RGBA32, 39 DXT5, 10 BC7, nine DXT1, four RGB24, one crunched DXT5 and one Alpha8. Android has 113 ETC2 RGBA8, 63 RGBA32, 13 ETC RGB4, five RGB24 and one Alpha8. Preserve alpha, color space, mipmaps and CPU readability during conversion. A direct file swap would carry the wrong shader platforms and texture formats.

PC resources.assets has 91,027 objects in 362.1 and 92,220 in 365.0. Both include another 337 D3D shaders. The APK lacks a same-path resources.assets and has thousands of hex-named files. The [subsequent resource index](world-mobile.md) resolves Android ResourceManager pointers and compares these files with PC resources. Avoid assuming the 51 shared shaders cover the whole game.

**Scene experiment.** All three level0 files are 417,220 bytes with 916 objects, including 260 MonoBehaviours. Their first external reference resolves to globalgamemanagers.assets. Compared m_Script via assembly, namespace and class. All 260 script occurrences match as a multiset. For the matched PC and APK releases, zero numeric script references match at the same component ID. The resolved class agrees for 257 of 260. At IDs 657–659 PC lists Core, SteamworksBehaviour, EventSystem and Android lists EventSystem, Core, SteamworksBehaviour. Even between the two PC releases all 260 numeric script references differ while the class at each component ID agrees. **Never patch by path ID alone.** Resolve the external file and type identity, check the owning object and field layout, and reject ambiguous matches. No references were rewritten.

## Managed and native boundary

Compared declarations, targeted IL call operands and dependencies with Mono.Cecil 0.11.6, then checked the [APK method evidence](elin-0.23.362.1.md). IL2CPP stripping and compilation limit attribution. Missing declarations in these PC files do not identify how the port author built Android.

|Finding|Implication|
|---|---|
|Both PC Plugins.BaseCore CorePath getters already reference Application.persistentDataPath. CorePath.Init references dataPath, streamingAssetsPath, directory creation and backup paths. Android additionally calls AndroidContent.Install.|Keep the existing path behavior where compatible. Test an independent staged content installer and separate save roots.|
|Neither PC startup list registers ElinAndroidJson.ConfigureAndroidPlayer or AndroidDiagnostics.Initialize. Both appear on Android.|Test AOT JSON reflection, type preservation and diagnostics at startup before choosing a patch.|
|PC Plugins.UI InputModuleEX derives from StandaloneInputModule and declares no Process override in either sample. Android adds Process, ReadAndroidPointer and touch gesture handling. PC Scene.OnUpdate changes across releases.|Use structural anchors for input and test tap, drag, viewport and action selection separately.|
|PC Core.OnApplicationFocus already references UnloadUnusedAssets, GC.Collect and SpriteProvider.Rebuild.|Measure resume costs before adding any more cleanup.|
|Elin and Plugins.Dungen import RtlZeroMemory. Plugins.BaseCore and Plugins.Util declare desktop window, drag/drop and keyboard imports. BaseCore contains Windows file dialog and process-launch calls.|Trace reachable paths. Replace required platform services with supported APIs. Declarations alone do not show execution.|
|PC 365.0 adds Plugins.Networking to the scripting list and Elin references it. BaseCore gains an Ionic.Zip.Unity reference. The earlier PC build already contains that ZIP library.|Recompute dependency closure and AOT preservation per release. Do not reuse 362.1 game code for 365.0.|

**Noise ABI.** Elin references Plugins.NoiseSystem. Its assembly file hashes differ between PC releases. All 90 method signatures have the same aggregate digest and the 32 FastNoiseSIMD_CLib import records agree, including the reported parameter and marshalling fields. Both Windows plugin files have the same SHA-256. All 32 entry-point names occur in the APK ARM64 library's exported symbols, including NewFastNoiseSIMD, NativeFillNoiseSetVector and NativeFreeVectorSet. The [interface inventory](noise-imports.json) records the managed result type followed by ordered parameter types for each export. The flags describe PC metadata only. Name matching cannot prove layout, allocator ownership or numerical parity. The existing LarnneireNoiseGrid probe is a test interface. No proprietary plugin was imported.

## Reproduce and continue

See the [aggregate report](pc-comparison.json) in baseline, PC 362.1, PC 365.0 order. The comparison accepts one local installation without any APK. To compare multiple builds, pass directories or authorized APKs as successive arguments. Use closed copies, no symlinks and a private temporary directory. APK inspection temporarily spools the nested archive to disk. The 4 GiB archive and 32 MiB metadata scan bounds are host input safeguards. No uploads occur.

    .local/analysis/bin/python scripts/compare_builds.py "$GAME" > out/comparison.json
    .local/analysis/bin/python scripts/compare_builds.py "$APK" "$PC362" "$PC365" > out/comparison.json

The content fingerprint streams sorted UTF-8 relative names with a four-byte big-endian length, then eight-byte big-endian file size and raw SHA-256 for each. The aggregate intentionally excludes other installation files. A personal User or Custom change affects it. Never use this as ownership verification or a universal version key.

Rebuild the small reference scene with synthetic classes in an activated 2021.3.45f2 editor, test type-based rebinding and validate dependency preservation. Independently qualify an authorized noise ABI implementation. Hold game packaging until shader conversion, serialized references, ARM64 AOT and legitimate platform dependencies are validated. No gameplay, save migration, device timing or memory results were obtained from these samples.
