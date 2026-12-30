# WorldInspector, scene references and mobile assets

Static comparison and Linux conversion experiments passed on the [three previously fingerprinted samples](pc-comparison.md). Both PC profiles remain disabled for play. The reference is evidence for the porting process. A fresh Android build still needs a licensed Unity player, platform integrations, game AOT compilation and mobile shaders. No game executable, repack launcher, extracted native plugin or script ran during this study.

## WorldInspector

The object under `Editor/World Inspector` is a header-only MonoBehaviour in all three scenes. Its Unity script ID is `28a4f14206446d9ce055846a49f0c7a7`. Each SerializedType.old_type_hash equals its own MonoScript.m_PropertiesHash.

|Unity 2021.3.45f2 sample|level0 component|MonoScript path ID|Type hash|
|---|---:|---:|---|
|Windows 0.23.362.1|667|1218|`8ed4b0932678fc7b50dda42f67e0ae0c`|
|Windows 0.23.365.0|667|1225|`8ed4b0932678fc7b50dda42f67e0ae0c`|
|Android 0.23.362.1|667|1008|`3cb3e3ecc88f04307f7704e2e5210f41`|

Mono.Cecil 0.11.6 inspected both PC Elin.dll files and the Android metadata declarations. WorldInspector declares only a constructor and no fields. Its base EMono has one static field, zero instance fields and derives from UnityEngine.MonoBehaviour. Android type definition 3695 has a constructor at reported RVA 0x164DEBC. The Android declarations came from [Il2CppDumper 6.7.46](https://github.com/Perfare/Il2CppDumper/releases/tag/v6.7.46) on lib/arm64-v8a/libil2cpp.so and assets/bin/Data/Managed/Metadata/global-metadata.dat. The .NET 6 tool archive had SHA-256 `db9bbbc538e33abfb057c7757ae5d6c1f16a05fdc0d13af8a5a67ea31faaba0c`. Used .NET 10 major roll-forward. Automatic detection reported metadata 31 and binary layout 29 with a possible protection warning. No overrides. Treat these as declarations, without inferring code behavior from dummy methods.

The cause of the differing hash generation remains unknown. The actionable question was whether payload bytes needed migration. Serializing the standard header exhausts **all 32 bytes** in each case. Using the destination GameObject and MonoScript references reproduces the Android object exactly. The [narrow profile](https://github.com/ancientcatz/larnneire/blob/dev/profiles/scene-headers.json) checks engine, direction, owner, identity and both hashes. The tool also checks empty payloads, matching execution order, properties, script ID and serialized bytes. It retains target type metadata. A new field, unknown layout or inconsistent reference blocks the map. Whole-scene writes across platforms remain prohibited by the tool.

## Paired scene audit

Each source resolved all 260 behaviours, 87 script identities and one projected header with no unresolved layout conflicts. The Windows 362 → 365 → 362 research round trip recovered the original level0 byte for byte. An attempted Android write failed as intended.

|Comparison against Android 0.23.362.1|PC 0.23.362.1|PC 0.23.365.0|
|---|---:|---:|
|Changed native objects reproduced in memory|62/62|62/62|
|Native local / shared pointer changes|3 / 74|3 / 72|
|Managed objects with differing post-header bytes|94|91|
|Managed script / local / shared pointer changes|260 / 2 / 384|260 / 2 / 381|
|Managed objects reproduced using only reference updates|259/260|258/260|
|Remaining fields|SteamworksBehaviour.m_Enabled|Same and Core.version|

The audit reads the PC field trees using TypeTreeGeneratorAPI 0.0.10. Its original MonoBehaviour header omitted alignment after m_Enabled, yielding a bogus script file ID of 16777216. A simple read/write round trip missed this error. Use UnityPy's engine-specific header and check both decoded script pointers against the separate scene catalog before accepting a round trip. Reconstruct only identified pointers in memory and compare the resulting bytes. Keep ownership checks intact and retain each installation's actual version. No changes to Steamworks, scalar fields or game files were made.

For changed shared references the tool requires a one-to-one mapping, matching Unity class and matching name, using the shader name or component owner when necessary. These pairs depend on a specific target scene. Similar names can hide different content. Unchanged IDs, nested dependencies and runtime behavior still need independent validation. The map cannot synthesize a new target on its own.

## Resources and rendering

The Android globalgamemanagers ResourceManager directs file IDs through its external table. UnityPy resolved 7,816 non-null references and seven nulls. The index opened all 6,915 referenced hex-named SerializedFiles, one at a time. Windows uses resources.assets alongside sharedassets0.assets and globalgamemanagers.assets. There were 8,000 and 8,009 resolved Windows entries respectively, plus 11 nulls each. Each comparison had 3,834 overlapping non-null paths and 3,980 unique path/class/name matches. Paths repeat for subassets. Matching class and name alone also suggests 2,707 and 2,706 candidates with changed paths. Do not automatically bind these.

|Shader scope, both comparisons|Names matched|Same ordered properties, pass descriptors and keyword set|Windows|Android|
|---|---:|---:|---|---|
|sharedassets0.assets|51|26|D3D11|GLES3Plus and Vulkan|
|resources.assets vs Android shards|337|282|D3D11|GLES3Plus and Vulkan|

Verified bounds and LZ4 expansion of platform chunks. In the shared set, 27 property lists, 50 pass lists and 41 keyword sets match. Fifty Color properties became Vector properties. Custom/CopyActor gained one property, Custom/Obj gained two and Custom/Additive has one Android subshader compared with three on PC. CameraFilterPack/Distortion_Dream2 repeats a property name in resources, so ordered comparison preserves duplicates. Interface equality says nothing about variant coverage, rendering, required Vulkan features or Adreno performance. No game shader source or bytecode was copied into the project. Test authorized shader builds under GLES3 and system Vulkan before evaluating Turnip. This evidence gives no reason to require Vulkan 1.3.

The Linux staging tool processed 59 shared textures per release, comprising 39 DXT5, ten BC7, nine DXT1 and one single-mip crunched DXT5. It left 136 raw textures alone. The experimental policy produced 57 ETC2 RGBA8 chains and two RGBA32 linear maps to avoid further lossy compression on those maps. Each release generated 24,528,512 payload bytes before deduplication. Each supplied mip is decoded in storage order, padded at block edges if necessary, encoded and checked for expected size and ETC2 decodability. Source hashes, settings, tool versions and a recipe revision select cache entries. A 362 → 365 run reused 57/59 and warm repeats reused 59/59 with identical records. Six inputs were readable by the CPU. Preserve those flags in the future writer. This step stages private mip bytes only. Unity object writing, pixel fidelity, native GPU use and peak memory remain untested.

## Managed AOT preflight

The new Cecil reader walks assembly references by simple name from Elin and Assembly-CSharp. It never invokes the assemblies. Both samples resolved all names from those roots, 140 and 141 respectively. Plugins.Networking accounts for the extra assembly in 365. Its ENetV1.ParseVotes and ToMeta reference reflection-based construction. This scan cannot detect every dynamically loaded dependency or validate versions, stripping, branch reachability or successful AOT execution. Review Missing even when the command succeeds. A missing root, unreadable assembly or identity mismatch fails the command.

* Elin has three expression compilation calls through DramaInvokeDetail.BuildDelegate and ElinGameIOPropertyAttribute's getter and setter factories. Probe those patterns with the donor. Also test the generic method construction in DramaInvokeDetail.GetTryParseMethod and ClassCache's expression delegate in Plugins.BaseCore.
* Newtonsoft.Json contains 84 candidate Emit sites and seven expression compilation sites. Establish which paths run on IL2CPP before selecting a preservation or interpreter strategy.
* Plugins.BaseCore has WinForms dialog and Win32 drag-and-drop calls. Separate Android file selection from desktop-only paths. Plugins.Util references keyboard state APIs. Plugins.NoiseSystem declares the [32 native noise imports](scene-noise.md).
* Plugins.Modding and Plugins.Scripting reference runtime assembly loading. Keep arbitrary managed mods outside the baseline. Resolve authorized platform service requirements before enabling play.

## Reproduce locally

Use a private, isolated Linux x86-64 workspace with Python 3.12. Run the [normal setup](building.md) and use closed, authorized inputs. Set GAME to the directory above Elin_Data and APK to the paired reference file. Each command below is independent except for setup. Only the comparisons need an APK. Use a new destination for each map. The command set runs from the repository root.

    source scripts/env.sh
    umask 077
    mkdir -p private
    python3 -m venv .local/analysis
    py=.local/analysis/bin/python
    "$py" -m pip install --only-binary=:all: -r scripts/asset-tools.txt
    dotnet build managed --no-restore -c Release -o out/managed
    dotnet out/managed/Metadata.dll --aot "$GAME/Elin_Data/Managed" > private/aot.json
    "$py" scripts/mobile_assets.py "$GAME" --textures private/cache > private/textures.json
    "$py" scripts/remap_scene.py "$GAME" "$APK" --binding-map private/scene.json
    "$py" scripts/scene_references.py "$GAME" "$APK" --managed
    "$py" scripts/mobile_assets.py "$GAME" --compare-shaders "$APK" > private/shaders.json
    "$py" scripts/resource_index.py "$APK" "$GAME"
    PYTHONPATH=$PWD/.local/analysis/lib/python3.12/site-packages scripts/check.sh

For multiple releases append PC paths to the resource index command. Run each texture job with the same cache and a separate JSON output. Keep the cache local because it contains game data. Review all metadata before sharing. The scene reference and resource index tools print aggregate results and selected field names. All asset tooling runs on Linux. Host dependencies are pinned in [asset-tools.txt](https://github.com/ancientcatz/larnneire/blob/dev/scripts/asset-tools.txt), including UnityPy, TypeTreeGeneratorAPI, etcpak, texture2ddecoder, Pillow and lz4. The optional metadata generator uses its Linux x86-64 wheel. No third-party wheels or reference files are bundled.

## Verification and next steps

* **Local research history.** Commits e65d7d5 (header rule), fa41da8 (texture and shader tools), ae601cd (managed audit), 6478962 (resource index), 0204fb4 and 182beb0 (reference checks). The full Linux check passed Go tests and vet, 25 Python tests including codec fixtures, managed builds, Kotlin checks, host noise tests and NDK r30 ARM64 diagnostic APK signing and inspection. The diagnostic APK contains no game runtime.
* **Blocked** A fresh `scripts/donor.sh gles` attempt passed C# API compilation and native preparation, then stopped at Unity Editor activation before project import. Run the [synthetic donor](donor.md) with an activated 2021.3.45f2 Editor and Android IL2CPP support. Test the AOT call patterns above and regenerate asset references against that independent target. Validate actual mobile shader compilation and the texture writer before building game profiles.
* **Device and graphics** No new Redmi 10C, driver, FPS, thermal or RAM results. No game APK or main-menu test. Prior system graphics probe results remain separate from gameplay. No new device test is requested until a donor build is available.
