# Larnneire development notes

[Android offline startup](android-offline-362.md) documents the optional stable staging changes and the verified startup import comparison.

[Game assembly conversion](game-conversion.md) records the two Android IL2CPP conversion runs and remaining platform dependencies.

[Offline Android compatibility checks](offline-compatibility.md) cover managed references, scene hashes and shader records.

Larnneire aims to run a user-selected PC release of Elin on the Redmi 10C. Conversion happens on Linux. The Android device should only need to import prepared content, select a compatible runtime and run the game.

**Current status**

[Elin 0.23.362.1](stable-startup.md) is the Android priority. Work on 0.23.365.0 is paused until the stable release runs without errors on Android. The [private integration build](android-offline-362.md#private-arm64-integration) combines the stable ARM64 game library with matching Android player data. Device startup remains unverified. Elin has not launched.

[Source code](https://github.com/ancientcatz/larnneire/tree/dev) | [Build instructions](building.md) | [Device tests](graphics.md)

## What works

| Area | Evidence | Still open |
|---|---|---|
| Redmi 10C | The [0.4 device tests](graphics.md#device-results-for-04) passed GLES ETC2 readback, the Vulkan offscreen grid and NEON repeatability. | Unity rendering, Turnip, frame pacing and memory use |
| [Standalone IL2CPP](standalone-il2cpp.md#redmi-10c-result-for-aot-02) | AOT 0.2 passed both expression tests and managed NEON calls on the Redmi 10C. All three processes shut down and exited 0. | Unity scene startup and game assembly compatibility |
| Android shell | The stable launcher installs 2,255 files in a host test and starts a separate Unity process on Android. | Device installation and player initialization |
| [Scene and asset analysis](world-mobile.md) | All 260 script bindings resolved. Reference updates reproduced 259 managed objects for 0.23.362.1 and 258 for 0.23.365.0. | Remaining field differences and asset writing |
| [PC content](pc-comparison.md) | The Android reference matched 2,255 external files from PC 0.23.362.1. The packager recognizes two measured profiles. | Import, save isolation and version switching |

## Next steps

1. Install the stable test package on the Redmi 10C. Capture the first startup log and verify that the player can read content and enter the scene.
2. Check for missing callbacks, serialization errors, desktop calls, AOT exceptions and shader failures. Verify the language picker and main menu before testing saves.
3. Test world creation, save restoration, touch input and background recovery.
4. Measure startup, frame times, peak memory and thermal behavior on the 4 GB device. Use those results to choose defaults before expanding the launcher and mod support.

## Research

- [Runtime design](runtime.md), [upstream projects](research.md) and [component inventory](inventory.md)
- [Android reference](elin-0.23.362.1.md) and [static inspection](reference.md)
- [Scene binding and noise ABI](scene-noise.md)
- [Unity donor](donor.md) and [portable build kit](kit.md)

The two GoFile shares supplied the Android reference and PC samples. The [comparison report](pc-comparison.md) identifies the inputs by digest. Keep the links and files private. Historical commit IDs in the research notes refer to the original local development history.
