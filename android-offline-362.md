# Stable Android offline startup

This optional conversion targets the reviewed 0.23.362.1 PC inputs. It requires the exact SHA-256 of each of the three affected assemblies. Use the normal conversion for the baseline. Never launch the staged DLLs on the desktop or distribute them.

## Android behavior

* CorePath.Init uses Application.persistentDataPath for Content/Package and Content. The installer leaves User and Custom alone.
* FileDragAndDrop skips installing and removing a Windows desktop window hook. Android file selection remains a separate feature.
* Steam.Init selects the game's offline state. The scene's SteamworksBehaviour no longer starts or tears down the desktop service. Achievement submission is inactive for this profile.
* When a new configuration needs a language, Core.StartCase follows the existing language picker branch without querying Steam. The existing saved configuration branch stays intact.

The changes are limited to private staging copies. They do not fabricate successful service calls, ownership or DLC status. There is no replacement storefront or Workshop implementation. The profile does not change the game's license requirements.

## Reproduction

Follow the [game conversion prerequisites](game-conversion.md). Set PC to the stable installation and APK to the matching Android reference. Set BASE and OFFLINE to the two printed run directories.

    source scripts/env.sh
    dotnet build managed --no-restore -c Release -o out/managed
    scripts/game-preflight.sh "$PC/Elin_Data/Managed"
    scripts/game-preflight.sh "$PC/Elin_Data/Managed" --android-offline-362
    scripts/verify-offline-362.sh "$BASE" "$OFFLINE" "$PC/Elin_Data/Managed"
    PYTHONPATH=.local/assetpy python3 -B -m scripts.linked_scene "$OFFLINE" "$PC" "$APK"

The preflight checks all level0 lifecycle roots, including components initially disabled in the serialized scene. The separate verification compares the original inputs with the baseline and confirms that a second application is rejected. It also compares the native import sets and checks the retained noise declarations. Keep the inputs and output directories private.

## Results

| Explicit startup call paths | Baseline | Android offline |
|---|---:|---:|
| Project initialization roots | 22 | 22 |
| Scene lifecycle roots | 69 | 69 |
| Windows import methods | 5 | 0 |
| Steam import methods | 49 | 0 |
| Noise import methods | 22 | 22 |

The Android-targeted IL2CPP conversion passed with 113 linked assemblies, 114 metadata images, 15,974 type definitions, 87 scene script identities and 24 generated startup invokers including the two engine callbacks. All 937 candidate fields were retained. The pre-strip schema still round-tripped 260 managed components per scene. All 23 linked noise declarations matched the expected signatures.

This is a static startup result. The linked game still declares 269 Steam imports and Windows dependencies outside the checked paths. The [startup analysis](stable-startup.md) explains the graph limits, including reflection, delegates and platform-dependent branches.

## Private ARM64 integration

Start with the offline run above. Use Python 3.11 or newer, an Android debug keystore created by scripts/apk.sh and the local Unity Android support modules. The build runs without opening Unity Editor. Set NATIVE to the directory printed by game-arm64.sh. Use a dedicated scratch filesystem with several GiB free for GAME_CPP_TMP and GAME_APK_TMP. Both default to /dev/shm.

    scripts/native.sh
    COMPACT_ARM64=1 scripts/game-arm64.sh "$OFFLINE"
    TEST_INSTALL=1 scripts/game-apk.sh "$NATIVE" "$APK"

The compact option strips the Debug library and stores it compressed until packaging. The packager verifies the checksums, ELF architecture, dynamic symbols against Android API 33, metadata, scene coverage and FastNoise exports. The host installer test rejects traversal, extracts 2,255 files totaling 840,811,366 bytes and verifies reuse without reopening the archive.

The reference APK must match the reviewed digest. It supplies serialized Android assets, compiled shader resources and external content. The build replaces managed metadata, resources, startup catalogs and the app GUID. It uses the local Unity player, freshly generated IL2CPP library, local noise plugin and project launcher. Reference DEX, native libraries and manifest permissions are excluded. The assembly catalog keeps 100 linked entries in reference order and the startup table includes 22 project callbacks. Two reference-specific callbacks are absent from the PC project. The two implicit engine callbacks are checked separately.

The private output is larnneire-362-integration.apk under NATIVE. Never publish it, the game files, private reports, keys or runtime libraries. This experiment still depends on matching Android assets. It does not establish independent shader conversion or runtime serialization compatibility.

## Device test

Use an ARM64 device on Android 13 or newer with room for the APK, extracted libraries and at least 1 GiB free after installation. The package uses separate app storage under io.github.ancientcatz.larnneire.stable.

    adb install -r "$NATIVE/larnneire-362-integration.apk"
    adb shell am start -n io.github.ancientcatz.larnneire.stable/.Report

Select **Start stable integration**. Keep the launcher open during extraction. If the player closes, reopen the launcher and copy the report before retrying. Check for initialization errors, missing scripts, shader failures and the first rendered scene. Preserve any existing user data before troubleshooting an incomplete Content directory. Elin has not launched on the test device.

## Local verification record

The stable build produced a 127,088,648-byte stripped AArch64 library. Bee rechecked the final target after the compiler stalled during shutdown and reported success with 796 items evaluated and zero updates. All 300 required imports resolved against the API 33 NDK stubs. Generated metadata matched preflight byte for byte.

| Identifier | Value |
|---|---|
| ELF build ID | `637a2fb760bb3409b0de507a1dd276577913ab19` |
| Metadata SHA-256 | `60d56c8868b84739f19923af5df440e7d8865894ccc33dc53e04fde0ba27a7d5` |
| Local debug APK SHA-256 | `e123a30c7e0dc2d59bf09cc28baefbc42ffa9b1f93eb33d04bd3e68ce1ca7032` |

The local debug APK passed signature verification, page alignment, ZIP integrity and byte checks for DEX, native libraries and managed data. Catalogs matched the reviewed build inputs. These checks do not exercise Android installation or Unity startup.
