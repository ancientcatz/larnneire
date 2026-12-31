# Android startup for Elin 0.23.362.1

This page describes the original stable build. See [Android offline startup](android-offline-362.md) for the adapted conversion.

0.23.362.1 is the active target. Keep the 0.23.365.0 research for later. Resume work on that release after the stable release runs without errors on Android. Elin has not launched yet.

## Stable build findings

The scan used the linked PC 0.23.362.1 project assemblies throughout. The second column of results applies the Android reference's serialized component flags to those same methods. It does not describe the implementation of the reference APK.

| Measure | PC scene flags | Android reference flags |
|---|---:|---:|
| Active and enabled components out of 260 | 105 | 104 |
| Distinct initial scene methods | 57 | 56 |
| Project methods reached by explicit IL edges | 7,355 | 7,261 |
| Windows import methods | 5 | 5 |
| Steam import methods | 49 | 38 |
| FastNoise import methods | 22 | 22 |

FileDragAndDrop is enabled on an active object in both scenes. Its OnEnable method calls InstallHook, which has paths to GetCurrentThreadId, GetModuleHandle, EnumThreadWindows, SetWindowsHookEx and DragAcceptFiles. Check the runtime platform guard before treating these calls as executed. The Android implementation should not install a Windows desktop file hook.

The reference scene disables SteamworksBehaviour. A separate path remains from Core.Start through Steam.Init and SteamAPI.Init to SteamAPI_Init. Matching that component flag alone cannot establish Android compatibility. Platform integration, initialization requirements and failure handling need separate review.

The 22 project runtime initialization callbacks reached 78 methods and no direct native imports in this scan. An absence of explicit edges cannot rule out delayed calls. The traversal follows call, callvirt at its declared target, and newobj inside linked project modules. It does not evaluate conditions, virtual overrides, implicit static initialization, delegates, reflection, coroutine resumption, framework internals or runtime changes in component activity. Disabled components on active objects remain candidates for Awake.

All 23 retained noise import signatures matched the observed profile, including parameter marshalling. The ARM64 library exposed all 32 names in the full profile. Neither check exercises the game's native calls on a device.

## Reproduction

Use the [stable conversion directory](game-conversion.md) as RUN. Set PC to the stable PC root and APK to the matching private Android reference. Keep all reports private.

    source scripts/env.sh
    export PYTHONPATH=.local/assetpy
    dotnet build managed --no-restore -c Release -o out/managed
    scripts/startup-imports-test.sh
    python3 -B -m scripts.startup_state "$PC" >"$RUN/pc-state.json"
    python3 -B -m scripts.startup_state "$APK" >"$RUN/android-state.json"
    for profile in pc android; do
        dotnet out/managed/Metadata.dll --startup-imports "$RUN" "$RUN/$profile-state.json" >"$RUN/$profile-paths.json"
    done
    dotnet out/managed/Metadata.dll "$RUN/trim/Plugins.NoiseSystem.dll" >"$RUN/linked-noise.json"
    python3 -B scripts/noise_abi.py --linked "$RUN/linked-noise.json"
    python3 -B scripts/noise_abi.py --elf out/native-r30/noise/libFastNoiseSIMD_CLib.so
