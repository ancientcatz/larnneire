# Larnneire development notes

Larnneire aims to run a user-selected PC release of Elin on the Redmi 10C. Conversion happens on Linux. The Android device should only need to import prepared content, select a compatible runtime and run the game.

**Current status**
The Linux tools compile synthetic C# projects to ARM64, and the Android shell builds. We have not reached Elin’s main menu. The missing pieces include Unity scene data, mobile shaders and a working build of the game assemblies.

[Source code](https://github.com/ancientcatz/larnneire/tree/dev) | [Build instructions](building.md) | [Device tests](graphics.md)

## What works

| Area | Evidence | Still open |
|---|---|---|
| Redmi 10C | The phone reported GLES 3.2, Vulkan 1.1.128 and repeatable NEON noise output. | Unity rendering, Turnip, frame pacing and memory use |
| [Standalone IL2CPP](standalone-il2cpp.md) | Two synthetic projects produced ARM64 libraries and version 31 metadata without opening the Editor. Clean builds repeated the metadata hashes. | Native binary reproducibility and execution on the phone |
| Android shell | The stock activity compiled to DEX. Twelve staged files passed checksum checks. | Player initialization and a complete APK |
| [Scene and asset analysis](world-mobile.md) | All 260 script bindings resolved. Reference updates reproduced 259 managed objects for 0.23.362.1 and 258 for 0.23.365.0. | Remaining field differences and asset writing |
| [PC content](pc-comparison.md) | The Android reference matched 2,255 external files from PC 0.23.362.1. The packager recognizes two measured profiles. | Import, save isolation and version switching |

## Next steps

1. Run the standalone smoke and donor fixtures over ADB. Record initialization, reflection, plugin calls and shutdown separately.
2. Generate matching player settings, startup tables, scene and compiled shader resources for the synthetic donor. Test GLES3 first, then system Vulkan and compatible Turnip builds. Keep the system driver available for recovery.
3. Compile authorized 0.23.362.1 assemblies with the matching Unity libraries. Handle desktop APIs and AOT reflection while preserving ownership checks. Repeat with 0.23.365.0 to identify version-specific work.
4. Verify converted textures, materials and shaders on the phone. Reach the main menu, then test world creation, save restoration, touch input and background recovery.
5. Measure startup, frame times, peak memory and thermal behavior on the 4 GB device. Use those results to choose defaults before expanding the launcher and mod support.

## Research

- [Runtime design](runtime.md), [upstream projects](research.md) and [component inventory](inventory.md)
- [Android reference](elin-0.23.362.1.md) and [static inspection](reference.md)
- [Scene binding and noise ABI](scene-noise.md)
- [Unity donor](donor.md) and [portable build kit](kit.md)

The two GoFile shares supplied the Android reference and PC samples. The [comparison report](pc-comparison.md) identifies the inputs by digest. Keep the links and files private. Historical commit IDs in the research notes refer to the original local development history.
