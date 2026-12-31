# Elin managed conversion for Android ARM64

For the later stable native build, see [Android integration](android-offline-362.md#private-arm64-integration).

## Scope

The private PC 0.23.362.1 and 0.23.365.0 inputs were read as managed metadata. The target is the Unity 2021.3.45f2 Android IL2CPP player. These checks stop at generated C++ and metadata. They do not compile a game shared library, create an APK or demonstrate engine startup.

## Reproduction

Use the [standalone prerequisites](standalone-il2cpp.md) and the Python asset tools from the repository root. Set PC to the local installation directory. The input needs Elin_Data/Managed, level0 and globalgamemanagers.assets. Keep inputs and outputs private. The machine needs scratch space for C++ generation. GAME_CPP_TMP defaults to /dev/shm.

    source scripts/env.sh
    dotnet build managed --no-restore -c Release -o out/managed
    scripts/game-preflight.sh "$PC/Elin_Data/Managed"

Set RUN to the printed private run directory. Each invocation uses a new directory. The conversion keeps only metadata and generated registration and invoker tables from the C++ scratch directory. Recheck them with the following command.

    PYTHONPATH=.local/assetpy python3 -B -m scripts.game_metadata "$RUN" "$PC/Elin_Data"

Use these checks to investigate stripping and remaining platform dependencies.

    dotnet out/managed/Metadata.dll --scene-fields "$PC/Elin_Data/Managed" "$RUN/trim" "$RUN/scene.xml" > "$RUN/fields.json"
    dotnet out/managed/Metadata.dll --aot "$RUN/trim" Elin > "$RUN/linked-aot.json"

The assembly search path uses the installed Android engine and AOT profile. UnityEngine.UI is the release-specific project package. The script generates exact preservation rules for level0 from MonoScript identities. The generated rules do not cover every dynamically loaded resource. Startup inventory accepts nested classes for inspection only. The synthetic player still uses its strict callback list.

## Controls and interpretation

The initial runs without scene preservation linked 112 and 113 assemblies respectively. Both dropped Assembly-CSharp-firstpass.dll, which contains CameraFilterPack_Light_Water. This left one of the 87 scene script identities without a generated type. The preflight now checks type ownership, native module registration, the engine forwarding assembly, callback method tokens and static void invokers. Missing required entries fail the check.

The game callback inventory contains 21 Heathen Steamworks methods and one UniTask method. Two additional callbacks come from the Android engine. A generated invoker means the method has a dispatch entry. It does not mean calling a PC platform service on Android is safe.

## Results with scene preservation

| Check | 0.23.362.1 | 0.23.365.0 |
|---|---:|---:|
| Linked assemblies | 113 | 114 |
| Metadata images including the generated image | 114 | 115 |
| Generated type definitions | 15,974 | 16,084 |
| Scene script identities present | 87/87 | 87/87 |
| Startup invokers present | 24/24 | 24/24 |
| UnityLinker warnings | 331 | 331 |
| Shared library compilation | Pending | Pending |

Both conversions passed the two early engine callback checks, including the forwarding assembly missing from the 0.4 probe. The warnings include dynamic type discovery and reflection in game data loading and JSON handling. A successful static scan cannot prove that every method used by reflection has AOT code.

## Serialization

Use the project input DLLs and Android engine modules **before stripping** to derive field trees. Compare with the PC field trees and verify both original scenes independently. Set APK to the private Android reference.

    PYTHONPATH=.local/assetpy python3 -B -m scripts.linked_scene "$RUN" "$PC" "$APK"

In each release, all 260 managed objects in each scene decoded and reserialized to their original bytes using the pre-strip Android inputs. The separate cross-platform comparison reproduced 259 objects for 362.1 and 258 for 365.0 after reference updates alone. SteamworksBehaviour.m_Enabled differs in both comparisons, and Core.version also differs for 365.0. Execution order and the WorldInspector header exception are covered in [the compatibility report](offline-compatibility.md). No scene data was rewritten on disk.

The optional --stripped diagnostic exposed a 44 versus 56 byte read on 362.1. Fourteen script trees differed on that release. In both releases the declaration audit found all 937 candidate fields across 113 scene, base and Unity event types, but 84 serialization annotations disappeared during linking. These included 69 on Beautify, one on UserGeneratedContentQueryManager and 14 on Unity event internals. Field retention alone cannot recover an authoring schema. The checks do not compute new Unity-managed serialization hashes or prove that the player will deserialize the scenes.

## Remaining Android boundary

With the corrected descriptors, the Elin-rooted dependency scan found 111 and 112 linked assemblies respectively with no missing managed references. Both retain a kernel32 declaration in Elin and 13 Windows declarations in Plugins.BaseCore. The Steamworks binding retains 270 and 272 steam_api64 imports respectively. Plugins.NoiseSystem retains 23 FastNoiseSIMD_CLib declarations in each run. These are declarations, not observed calls.

Prioritize identifying calls reachable from startup and platform-specific code paths before native compilation. Check the native noise signatures against the actual retained set. Keep persistent storage, input, shader execution and device startup as independent verification tasks. Elin has not launched.
