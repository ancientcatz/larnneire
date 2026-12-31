# Larnneire engineering progress report

**Project snapshot** · 30 December 2026 · Diagnostics 0.4 · Startup fixture v6
**Target** · Redmi 10C, Xiaomi 220333QAG, SM6225, Adreno 610, Android 13, SDK 33, ARM64
**Status** · P2 in progress. Elin has not launched. No playable build exists.

> **Device update after this snapshot.** All three AOT 0.2 tests passed on the Redmi 10C. Both builds passed the expression test that failed in 0.1. Managed NEON calls reproduced the earlier native digest. Every process shut down and exited 0. The first device milestone below is complete for the standalone APK. Unity scene startup remains unverified. See [the recorded results](standalone-il2cpp.md#redmi-10c-result-for-aot-02).

## 1. Executive summary

The Redmi 10C passed the native graphics and noise tests. Linux can compile synthetic managed code into an ARM64 IL2CPP library without opening Unity Editor. The project also generates a small scene, script catalog, runtime callback list, texture resource and nine global manager objects. Two local generations of the latest fixture were byte-identical.

The largest remaining uncertainty is whether the Unity player can consume the generated data. The diagnostic APK uses native graphics calls directly. The synthetic Unity scene has been decoded on Linux, but no Unity player has loaded it. Game assembly conversion and Elin startup have yet to be demonstrated.

**Recommended next decision.** Keep the Editor-built donor APK on hold. Run the two standalone IL2CPP tests on the phone before investing further in player packaging. They isolate managed runtime failures from scene and shader failures. In parallel, establish a trustworthy source for the missing serialization identifiers and graphics settings. Keep system GLES3 first for compatibility tests and system Vulkan available for comparison. No current evidence requires a custom driver.

### What each artifact proves

| Artifact | Evidence obtained | Boundary |
|---|---|---|
| ARM64 diagnostic APK | User ran GLES, Vulkan and NEON probes on the target handset | Does not run Unity or Elin |
| Standalone smoke and synthetic donor builds | Compiler produced ARM64 libraries and metadata. Both test executables linked | Device execution pending |
| Android player shell | Activity, DEX, Android resources, native libraries and supporting files staged | No complete Unity APK or startup result |
| Synthetic startup fixture v6 | Four Unity serialized files decoded and references resolved on Linux | Experimental data with missing hashes and shader resources |
| PC and Android comparison reports | Static evidence for two PC versions and one Android reference | No game execution or proof of a working port |

## 2. Project scope and source control

The objective is to prepare a user-selected, authorized PC installation on Linux and run it on the target phone. The planned Android work includes import, compatible runtime selection, isolated saves, input and recovery. The current deliverable is a research and diagnostics toolchain.

| Branch | Local commit | Role |
|---|---|---|
| main | `97a55db` | Unchanged base |
| dev | `7a2c980` | Source, based on snapshot `e1e266a` |
| docs | `7c672c1` | Independent documentation history, based on snapshot `ff6e028` |

Both original snapshots matched their Git trees. The archive checksum manifest failed its own entry. Every other entry verified. The obsolete download scripts and associated references were removed and the cleanup commits were published under the earlier instruction. All subsequent development and this report are local and uncommitted. The commit IDs alone do not reproduce the current work. Preserve the modified and untracked source files in both working trees.

Private research links, sample files, generated player assets and runtime binaries are excluded from this report. Keep them outside Git and public logs. The original reference samples have uncertain provenance. Treat historical comparisons as evidence about those specific samples only.

## 3. Target device results

The user supplied the following 0.4 results at 15:54 UTC on 30 December. The system graphics driver reported build `43fc279f3a, I58833f8ed4`, dated 24 March 2023. These are observations from one handset and one run per 0.4 probe.

| Probe | Elapsed | Result |
|---|---:|---|
| OpenGL ES 3.2 V@0502.41 | 55 ms | Red channel 255, GL error 0. All 32 texture pixels matched. |
| Vulkan 1.1.128 | 107 ms | One device, queue 0, zero mismatches across 4,096 pixels. Pipeline creation took 31,709 µs. |
| FastNoiseSIMD NEON | 11 ms | Seed 1337, 64 × 64 grid, repeat passed. Digest matched both earlier 0.3 runs. |

The GLES test converts two synthetic BC1 blocks to ETC2 RGBA8, samples an 8 × 4 texture, swaps red and blue, and checks every output pixel. The Linux Mesa software renderer passed the same workload. The Android result establishes a working native ETC2 path on Adreno 610.

The Vulkan test draws a 64 × 64 pattern into an offscreen image and validates the readback. The driver advertised swapchain support. The test did not present a frame to the screen. No Turnip result was supplied. The two graphics probes do different work, so their durations cannot rank renderer speed or predict game FPS.

**Device noise SHA-256**

`b19cf5476db187a1bbe998294648da0a4e7983c7d7690d75f2aab05b59a24ad1`

The Linux x86-64 digest differs. Before relying on cross-platform world generation, compare the grids numerically and measure whether any deviations change generated terrain or saves. A stable phone digest establishes repeatability only for this test.

## 4. Editor-free compiler and Android shell

The target engine version is Unity 2021.3.45f2. The standalone path uses the installed Unity toolchain, Android support files, managed libraries and NDK. It avoids launching Unity Editor. The normal Editor build stopped because this host lacked an active license. The optional portable project remains a comparison route if an activated environment becomes available. No activation bypass was used.

Two synthetic projects exercise different failure points. The smoke build tests managed code, reflection and generic calls. The larger project adds Unity references, a startup callback, a scene component, texture checks and native noise calls. A runtime assembly definition aligns the portable project's scripts with `Android.dll`. Editor code compiles separately. Its saved-scene check has not run inside an activated Editor.

The latest synthetic build contains 32 linked DLLs and one generated metadata image, covering 2,677 types. The metadata format is v31. In this build, `Android.dll` has assembly index 8, native module slot 0 and 13 types beginning at index 2475. The validator joins modules by name. Positional matching would associate the wrong entries. These indices are build-specific.

The compiler stalled during shutdown after the final target was written. The build wrapper checked the completion trace and reran the Bee final target. Bee reported success with zero updates across 336 evaluated items. The resulting library and metadata subsequently passed the local checks. Native binary reproducibility across clean builds remains unproven.

The stage includes UnityPlayerActivity, DEX, linked Android resources, metadata, managed resources, default engine resources, licenses and five ARM64 libraries. All 12 checksum entries verified. The staging script ends before packaging. The separate diagnostic APK is signed and aligned.

## 5. P2 startup fixture

The working definition of P2 is the second documented milestone, producing sufficient player data to initialize a synthetic Android Unity scene. This milestone remains open.

| Output | Contents and validation |
|---|---|
| `globalgamemanagers` | Nine serialized objects. BuildSettings lists Assets/Probe.unity and GLES3. |
| `globalgamemanagers.assets` | MonoScript identifying Larnneire.ProbeScene in Android.dll |
| `level0` | Active Probe object, Transform and enabled component. UnityPy followed the references back to the owner and script. |
| `resources.assets` | CheckBlocks TextAsset. The resource lookup recovered the same 32 ETC2 bytes used by the native test. |
| `RuntimeInitializeOnLoads.json` | Experimental three-callback list reconstructed from managed attributes |
| `registration.json` | Local analysis of linker, metadata and native module agreement. This is a research report. |

### Manager settings

The fixture includes PlayerSettings, BuildSettings, MonoManager and ResourceManager. Five more objects come from the pinned Unity 3D template 8.1.3. TimeManager uses a time scale of 1. AudioManager specifies 32 real voices. InputManager contains 18 axes. TagManager contains 32 layers. QualitySettings contains six presets, with Android selecting Medium at index 2. The player and quality manager agree on preset names.

Medium is a template default. No performance measurement supports recommending it for gameplay yet. The conversion maps legacy blend weights to skin weights and assumes physical keys disabled, zero realtime GI CPU usage and a null custom render pipeline. Several player fields still have zero defaults. The input axes do not demonstrate usable touch controls.

### Initialization callbacks

The original assemblies declared three callbacks. Only the synthetic callback retained its attribute after trimming. The generator inspects the originals, then checks method ownership, signatures and native invokers against the linked build.

| Declaring type and method | Expected phase |
|---|---|
| Larnneire.StartupProbe.BeforeScene | Before scene load |
| Unity.Collections.NativeLeakDetection.Initialize | After scene load |
| UnityEngine.Experimental.Rendering.ScriptableRuntimeReflectionSystemSettings.ScriptingDirtyReflectionSystemInstance | After scene load |

The synthetic component logs an error if its before-scene flag is missing at Start. Static checks confirm the methods are present. Actual callback ordering, engine class flags and player acceptance of the JSON are unverified.

### Why the fixture is still research-only

- Serialized type and script hashes are placeholders. Runtime class and script hash maps remain empty. The installed Android default resources identify themselves as 2021.3.43f1, while the target is 2021.3.45f2. Their hashes have not been adopted.
- Complete graphics settings, tier definitions, shader references and remaining required manager data are unresolved. The registration report cannot substitute for Unity's scripting assembly catalog.
- None of the six shaders in the staged default resources supplies the synthetic CheckTexture shader. The diagnostic directly compiles GLSL. Unity needs a compatible serialized shader and its compiled variants for its own lookup and blit path.
- The fixture assumes a component without serialized custom fields. The generator and Linux reader share UnityPy schemas. Successful round trips can preserve a shared mistake. An independent player test is necessary.

Do not package the current fixture as a working Unity application.

## 6. Elin-specific research

The following findings come from earlier static inspection documented in the local research notes. The original samples were not reprocessed for this report.

PC 0.23.362.1 is the primary comparison for Android 0.23.362.1. PC 0.23.365.0 is the regression case. The samples report Unity 2021.3.45f2. The PC releases use managed Mono assemblies. The Android reference uses ARM64 IL2CPP. The earlier study matched 2,255 external content files from PC 0.23.362.1 against the Android reference. That evidence supports local content preparation but does not establish runtime compatibility.

| Static scene comparison | PC 0.23.362.1 | PC 0.23.365.0 |
|---|---:|---:|
| Managed behaviours resolved | 260/260 | 260/260 |
| Script identities | 87 | 87 |
| Changed native objects reproduced in memory | 62/62 | 62/62 |
| Managed objects reproduced by reference changes | 259/260 | 258/260 |
| Remaining differences | SteamworksBehaviour.m_Enabled | Same plus Core.version |

WorldInspector was a header-only component in the samples. Its narrow mapping reproduced the target bytes with explicit identity and layout checks. This does not authorize general conversion of unknown layouts. Cross-platform whole-scene writes remain blocked. The residual platform and version fields require semantic review. Preserve ownership checks and platform integration.

Shader conversion is a separate problem. Among 51 matched shared shader names, 26 agreed on ordered properties, pass descriptions and keywords. Among 337 matched resource shader names, 282 agreed on those measures. Windows used D3D11 and Android used GLES3Plus and Vulkan. Matching names or descriptors cannot supply mobile GPU programs.

## 7. Verification and reproducibility

Checks repeated during report preparation included 39 passing Python tests, byte comparison of both v6 outputs, verification of all 12 staged files, host linking of the smoke and current donor runners, the Mesa GLES test, and signature and alignment verification of the diagnostic APK. Earlier project checks also covered Go tests and vet, Kotlin driver tests, managed compilation and CLI packaging. The entire historical workflow was not rerun for this report.

### Local artifact inventory

Paths are relative to the source worktree. Generated outputs are private and may change after rebuilding.

| Path | Purpose |
|---|---|
| `out/larnneire-gles-probe.apk` | Locally verified native diagnostic |
| `out/il2cpp/smoke/build.DdrHGYMo` | Minimal standalone compiler fixture |
| `out/il2cpp/donor/build.j4vLGtb1` | Current synthetic ARM64 build with startup callback |
| `out/player.UZLtevWl` | Android shell stage |
| `out/startup-v6` and `out/startup-v6-repeat` | Identical synthetic data sets |

**Local SHA-256 identifiers**

- Diagnostic APK — `d9fa1c18742284c585368762c09608f3187369448199277d9c72eae76afa62c1`
- Current synthetic libil2cpp.so — `b27661fa85cb8b068cb0f6fc62de8098003f72325e490c96ac2264fbfa15428d`
- Current global-metadata.dat — `c4e3053543581d6e869f724e37fdc6b55f767c80953c3b93611ced04f902d25f`

The handset report did not contain an APK checksum. The local digest identifies the file retained in this workspace.

### Repeat the local checks

Run from the prepared source worktree with its installed dependencies. The startup generator requires a fresh output directory, the managed metadata tool, the pinned template and the Unity Android managed modules.

```bash
source scripts/env.sh
export PYTHONPATH="$TOOLS/assetpy"
smoke=out/il2cpp/smoke/build.DdrHGYMo
donor=out/il2cpp/donor/build.j4vLGtb1

python3 -B -m unittest discover -s tests
scripts/gles-test.sh
scripts/aot-run.sh "$smoke"
scripts/aot-run.sh "$donor"
(cd out/player.UZLtevWl && sha256sum -c SHA256SUMS)
apksigner verify out/larnneire-gles-probe.apk
zipalign -c 4 out/larnneire-gles-probe.apk

dotnet build managed --no-restore -c Release -o out/managed
work=$(mktemp -d "$PWD/out/recheck.XXXXXXXX")
python3 -B scripts/startup_fixture.py "$donor" "$work/fixture"
diff -qr out/startup-v6 "$work/fixture"
```

## 8. Recommended sequence and acceptance criteria

| Order | Work | Evidence required to proceed |
|---|---|---|
| 1 | Execute standalone smoke, then donor, on authorized ARM64 Android hardware | Record initialization, managed return values, reflection, native plugin calls and shutdown separately. Capture the first failing stage. |
| 2 | Complete the smallest synthetic player data set | Establish version-matched identities, hash tables and scripting catalog. Validate graphics settings and every required external reference. |
| 3 | Supply one Unity-compatible GLES3 shader | Resolve CheckTexture and CheckBlocks through Unity and reproduce the 32-pixel result through Graphics.Blit. |
| 4 | Launch the synthetic scene | Confirm player initialization, before-scene marker, ProbeScene.Start, screen presentation and clean restart on the phone. |
| 5 | Compile authorized Elin 0.23.362.1 assemblies | Identify desktop dependencies, native calls, stripping and reflection failures. Resolve the remaining scene differences explicitly. |
| 6 | Test game startup and regression | Record an actual main menu launch, then world creation, save and reload, touch controls, background recovery and repeatability. Repeat on 0.23.365.0. |
| 7 | Tune for the 4 GB device | Measure memory peaks, sustained frame times and thermal behavior on equivalent workloads before selecting quality or driver defaults. |

On an authorized ADB connection, the first two device commands are `scripts/aot-run.sh "$smoke" --device` and `scripts/aot-run.sh "$donor" --device` using the variables above. They stage temporary private binaries on the device. These runs have not been performed. They exercise standalone IL2CPP independently of Unity scene loading.

### Supporting local notes

The docs worktree contains the detailed evidence in `standalone-il2cpp.md`, `graphics.md`, `pc-comparison.md`, `world-mobile.md`, `scene-noise.md`, `runtime.md` and `kit.md`. The principal source entry points are `scripts/il2cpp.sh`, `scripts/check_il2cpp.py`, `scripts/aot-run.sh`, `scripts/stage-player.sh`, `scripts/startup_fixture.py`, `managed/StartupAudit.cs` and `android/gles.h`.

**Bottom line.** The phone supports the tested native workloads. The remaining risk lies in managed runtime execution, Unity data compatibility and game-specific conversion. A successful synthetic launch would be a meaningful milestone. Only an observed Elin launch can establish game startup.
