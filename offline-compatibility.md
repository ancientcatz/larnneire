# Offline Android compatibility checks

## Elin reference results

All three private downloads obtained with gofile-dl a21b54e matched the [previous sample SHA-256 records](pc-comparison.md). Inspected the Android 0.23.362.1 APK and two PC releases as data only. No game assemblies or installers were executed. Elin launch remains unverified.

| Static check | PC 0.23.362.1 | PC 0.23.365.0 |
|---|---:|---:|
| PC assemblies reachable from Elin by assembly reference | 139 | 140 |
| Missing dependencies within each PC set | 0 | 0 |
| Missing UnityEngine.UI references with stock Android modules | 904 | 904 |
| Unity type / member references with candidate UI package | 1,607 / 5,088 | 1,618 / 5,137 |
| Unresolved checked references with that package | 0 | 0 |
| Matched level0 behaviours | 260 | 260 |
| Managed objects reproduced by reference changes alone | 259 | 258 |
| Shared shader interfaces matching the Android reference | 26 / 51 | 26 / 51 |

Run the following additional check with the same paths as below.

    dotnet out/managed/Metadata.dll --engine-refs "$android" "$PC/Elin_Data/Managed" --with-ugui

This includes the release's own UnityEngine.UI.dll as a candidate dependency and inspects its references. Six multidimensional Sprite array method references per release are CLR intrinsics, excluded from engine declaration lookup. Both the full player and the synthetic trimmed modules resolved the checked references with this package. The [game conversion checks](game-conversion.md) subsequently verified the package in Android IL2CPP conversion. PC dependency closure does not establish Android availability. Windows imports, reflection and dynamic code paths remain separate risks.

Both comparisons found execution-order changes in the script catalog. Core changes from −10000 to 0 and SteamworksBehaviour from −1100 to 0. The tools now report execution order separately and block map and scene writes on differences. The recorded WorldInspector header exception applied with no other unresolved layout conflicts. The remaining field difference is SteamworksBehaviour.m_Enabled, plus Core.version on the newer release. No scalar fields were changed.

All 51 shared Android shaders had GLES3Plus and Vulkan data. Directory validation covered 1,320 GLES3Plus and 1,545 Vulkan program and parameter records. This result covers sharedassets0 only. Matching a shader name or validating record bounds cannot establish rendering equivalence.

## Managed references

Run from the source root after setup. The Cecil reader inspects metadata without executing the input assemblies. Keep generated reports local.

    source scripts/env.sh
    scripts/engine-test.sh
    android=.local/unity/AndroidPlayer/Variations/il2cpp/Managed
    desktop=.local/unity/Editor/Data/PlaybackEngines/LinuxStandaloneSupport/Variations/mono/Managed
    dotnet out/managed/Metadata.dll --engine-api "$android" "$desktop" >out/engine-api.json
    dotnet out/managed/Metadata.dll --engine-refs "$android" "$PC/Elin_Data/Managed" >out/game-refs.json

The first argument after the flag is the target directory. Exit 0 means no findings, 2 means review the JSON and 1 means the scan failed. Use a managed-only input directory. The reader rejects symlinks and malformed inputs. The references mode checks direct UnityEngine type and member references across non-engine DLLs. It cannot prove reachability, accessibility, generic instantiation coverage, reflection, native plugin compatibility or behavior. Run the existing --aot analysis separately for those risk indicators.

Compare the same consumer directory against the full Android modules and a game-specific linked trim directory. Investigate findings common to both as platform gaps. If only the linked output fails, inspect stripping and preservation. Never substitute the synthetic trim output for a game build.

| Check | Result |
|---|---|
| Linux Mono and Android IL2CPP each compared with itself | Zero differences |
| Linux Mono public declarations against Android IL2CPP | 433 findings across eight modules, including types and their members |
| Full Android public declarations against synthetic linked modules | 155 findings across Substance, TextRendering, IMGUI and UnityWebRequestAudio |
| Synthetic Android assembly against both Android sets | 32 type and 75 member references resolved in each |
| Desktop negative control | Input.IsJoystickPreconfigured resolved on desktop and failed on Android. Application.productName resolved on both. |

Declaration comparisons use the same module, declaring type, name and signature. A moved declaration may still resolve through inheritance or forwarding. Linux Mono is a desktop control. The counts cannot establish which Windows Elin calls require changes.

## Scene and shader checks

Both scene readers now check nonzero 16-byte script IDs, execution order and consistency between serialized layout and catalog properties hashes. The binding report identifies conflicts per component. Different path IDs alone are acceptable. The existing WorldInspector exception still requires its recorded hashes, exact identity and owner, empty payloads and byte-verified target header. These checks use supplied hashes and do not generate new managed hashes.

The shader reader checks the Unity 2021.3 directory within the first decompressed segment and validates every record against its declared segment. The installed Android default resources contain six shaders with 18 GLES2, 41 GLES3Plus and 46 Vulkan records. These include parameter records. They do not count rendered variants or demonstrate a successful Unity draw.

For the next comparison use one matching PC and Android release. The minimum PC inputs for assembly and scene analysis are Elin_Data/Managed, level0 and globalgamemanagers.assets. Include sharedassets0.assets for shared shader analysis. The Android comparison needs the corresponding serialized files or an authorized reference APK. Keep them out of Git. See [scene matching](scene-noise.md) and [resource comparison](world-mobile.md).
