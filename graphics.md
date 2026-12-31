# Redmi 10C graphics experiments

## First device baseline

User-reported Larnneire 0.3 export, 2026-12-30 03:31–03:35 UTC. Xiaomi 220333QAG, SM6225, Android 13 (SDK 33), Adreno 610. The report does not identify the firmware or kernel build. These are observations on one handset. No independent reproduction.

|Probe|Observed ms, oldest first|Result|
|---|---|---|
|System Vulkan|122, 35, 99|3/3 enumerated one device with result 0. Vulkan 1.1.128, vendor 20803, device 100728833, driverVersion 2149539840, Qualcomm driver ID 8|
|System GLES|40, 78, 48|3/3 created an ES 3 context and returned red 255 with error 0 on a 1×1 pbuffer. Reported ES 3.2 V@0502.41|
|FastNoiseSIMD|17, 19|2/2 passed the ARM64 NEON check, including identical repeats at seed 1337 and different output at 1338|

Both graphics APIs reported build 43fc279f3a, I58833f8ed4 dated 2023-03-24. Vulkan reported compiler EV031.32.02.17. The 0.3 probe flags a missing VK_KHR_swapchain or a failed extension query. Neither warning appeared. It never created a logical device or a swapchain. No custom driver result was present.

Both 64×64 seed-1337 grids hashed to `b19cf5476db187a1bbe998294648da0a4e7983c7d7690d75f2aab05b59a24ad1`. Use this for comparison with the [donor](donor.md) on this phone and plugin build. The Linux x86-64 digest differs. This merits a numerical comparison before relying on cross-platform world generation. The hashes alone cannot reveal the magnitude or cause of differences.

Times include library loading and different validation work. They cannot rank renderers or estimate game FPS, memory or thermal stability. Use system GLES as the first donor smoke test because it already returned a pixel. Keep system Vulkan as a candidate. The 0.4 results below cover offscreen drawing and readback. Surface presentation and Unity shaders remain open. Test Turnip separately with a trusted compatible build before considering an override.

## Vulkan 0.4 acceptance test

The system and custom tests use the same Vulkan 1.1 shader workload. A graphics queue draws a full-screen triangle into a 64×64 RGBA8 attachment. The fragment shader generates quadrants with a blue checker pattern. After a transfer to a coherent host buffer and a fence wait, the CPU compares all four channels of each pixel. The fence wait has a five-second limit. A driver that hangs inside another API call may still require a force-stop. Pipeline creation time in microseconds includes driver work and cache effects. It cannot establish gameplay FPS or shader compilation time in Unity.

1. Run **System Vulkan · shader test** first. Look for a v0.4 entry, the driver name, swapchain support and `grid=PASS mismatches=0/4096`. Older entries can remain in the report.
2. Only with an independently trusted Android ARM64 KGSL driver supporting Adreno 610, use the import steps below and **Test custom Vulkan once**. A successful run should say `Turnip confirmed` and pass the same grid. That label means the driver reports VK_DRIVER_ID_MESA_TURNIP. It does not authenticate the binary. An unconfirmed or fallback driver is reported and the custom draw is skipped. The system probe remains available regardless of custom results.
3. If both work, compare three runs per driver with the same APK, recording errors and time separately. Use **Review & export results**. No driver ZIP or raw log is needed. If the custom test exits early, keep the interruption entry and use the recovery commands below.

### Linux verification

After full setup on Debian or Ubuntu, run the host test on the CPU.

    sudo apt-get install -y libvulkan-dev mesa-vulkan-drivers vulkan-validationlayers
    VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation scripts/vulkan-test.sh

The script selects the installed Lavapipe ICD by default. The second call intentionally asks for Turnip while supplying the same software driver. Its rejection is the expected negative test. On Debian 13, Mesa 25.0.7 Lavapipe passed three consecutive draws with zero mismatches and no Khronos validation errors. A separate deliberately altered shader moved one color boundary by a pixel and produced exactly 64 mismatches. Driver archive JVM tests passed. No Adreno hardware, KGSL, Android loader, presentation or Unity rendering was exercised on Linux.

## Device results for 0.4

The user reported one run per probe on 2026-12-30 at 15:54 UTC on the Xiaomi 220333QAG (SM6225, Android 13, SDK 33). The Adreno 610 driver build matches the 0.3 baseline.

| Probe | Elapsed | Result |
|---|---:|---|
| System GLES 3.2 | 55 ms | Red 255, GL error 0. All 32 pixels passed ETC2 sampling and the BGRA channel swap. |
| System Vulkan 1.1.128 | 107 ms | Queue 0 rendered the offscreen grid with 0 mismatches in 4,096 pixels. Pipeline creation took 31,709 µs. |
| ARM64 NEON | 11 ms | The 64×64 seed-1337 grid repeated successfully. The full digest matched both 0.3 runs above. |

The Vulkan driver advertised swapchain support. The test did not present a frame. The two graphics tests use different workloads, so these times cannot establish which renderer is faster. Unity rendering and custom drivers remain untested.

## Driver candidates

|Path|Evidence|Decision on fog|
|---|---|---|
|System GLES 3|ETC2 shader passed 32/32 pixels on the phone|First compatibility test. Requires GLES variants in a real build|
|System Vulkan|Offscreen shader passed 4,096/4,096 pixels. [Android loader](https://source.android.com/docs/core/graphics/implement-vulkan) lives at /system/lib64/libvulkan.so on ARM64|Test second. Check presentation and Unity requirements|
|Mesa Turnip|[Freedreno](https://docs.mesa3d.org/drivers/freedreno.html) describes Vulkan 1.3 for 6xx. [Device table](https://github.com/chaotic-cx/mesa-mirror/blob/f31412a27a9ffe69ea54b7d2c1c8a3651e1ab39d/src/freedreno/common/freedreno_devices.py#L286) includes GPUId(610), gen1_low, 132 KiB GMEM, one CCU|Source candidate only. No inferred API level on MIUI|
|[MrPurple666](https://github.com/MrPurple666/purple-turnip/releases)|Unified 24.0.0-devel T-Alpha-12 notes claim merged A610 support, Android 11+, experimental. T31v2 release exists. No repo license identified|Historical candidate only. No firmware or build-specific certification|
|[K11MCH1](https://github.com/K11MCH1/AdrenoToolsDrivers/releases)|Binary builds. No explicit A610 evidence from latest 50 release descriptions reviewed. No repo license detected|Hold pending per-build evidence|

[Mesa upstream](https://gitlab.freedesktop.org/mesa/mesa) licensing varies by file, generally MIT-style. No driver binaries downloaded, approved or bundled. Check KGSL build options, /dev/kgsl-3d0 access, GPU ID, vendor firmware, UBWC and memory ioctls. src/freedreno/vulkan/tu_knl_kgsl.cc queries KGSL_PROP_DEVICE_INFO and includes ion_4.19.h, which does not guarantee Xiaomi kernel compatibility. Firmware requirements, working versions, compiler defects and corruption risks need real tests. Never replace firmware, system files or SELinux policy.

[AdrenoTools](https://github.com/bylaws/libadrenotools/tree/8fae8ce254dfc1344527e05301e43f37dea2df80) plus [namespace dependency](https://github.com/bylaws/liblinkernsbypass/tree/aa3975893d83ef1bc84c321ec60c65fbf1287887) are linked from pinned source. See include/adrenotools/driver.h, src/driver.cpp and src/hook/hook_impl.cpp. Use extracted app libraries for hooks and private storage for drivers. Resolve vkGetInstanceProcAddr from the returned handle. A valid handle can silently fall back. Compare driverID (VK_DRIVER_ID_MESA_TURNIP), driverInfo, driverVersion and system results. ID alone cannot prove the package revision. Treat missing properties as inconclusive. System Vulkan runs in :probe and custom Vulkan in :driverprobe. Both processes exit on finish. A vendor change could break namespace support.

Unity may link directly or resolve Vulkan internally. Inspect DT_NEEDED and symbol resolution in an authorized donor, then instrument before UnityPlayer construction. Confirm driver identity from Unity's own VkPhysicalDevice. A separately opened handle does not redirect Unity. If unsupported, retain the system path. No global replacement. Turnip does not change GLES.

## Sharing results without ADB

Install 0.4 over the previous diagnostic build and tap **Run all tests**. The app runs system Vulkan, OpenGL ES 3 and FastNoiseSIMD in sequence. To add a fourth test, choose **Include in Run all** under one trusted imported driver on a Qualcomm device and confirm once. The button shows the selected digest prefix. Selection persists until replaced, excluded or removed. Importing a ZIP alone never authorizes execution.

The report opens automatically after the last result. Reported errors allow the sequence to continue. Back or an interrupted probe stops the sequence and retains the attempted entry. To reopen the report later, tap **Review & export results** and check the preview. Choose **Copy** to paste into chat, **Share** for the Android chooser or **Save TXT** to pick a destination. Back dismisses the preview.

The last 12 attempts survive restarts, newest first. Reports include model, SoC, Android version, UTC times, probe output and custom driver package digest when applicable. Each result is capped at 4096 characters. Interrupted probes can appear without a crash cause. No PC reports, game files, credentials or logcat buffers are collected by this export. Nothing uploads automatically.

## Device runbook

Use a trusted development phone, developer options and USB debugging. Authorize the host. Check the APK digest from the build separately before installing. Use the same signing key for upgrades. If an existing install has a different key, back up its data before considering removal.

    source scripts/env.sh
    pkg=io.github.ancientcatz.larnneire
    adb devices
    adb shell getprop ro.product.device
    adb shell getprop ro.build.version.sdk
    adb shell getprop ro.soc.manufacturer
    adb shell uname -r
    adb shell ls -l /dev/kgsl-3d0
    adb install -r out/larnneire.apk
    adb shell am start -W -n "$pkg/.Main"
    adb logcat -v threadtime -s Larnneire:I > probe.log

Tap System OpenGL ES 3 then System Vulkan. Stop capture with Ctrl+C. Look for red 255 with error 0, then enumerate=0 and grid=PASS mismatches=0/4096. The time shown covers loading and probing, not game startup. Save separate runs. A missing Qualcomm manufacturer string disables the custom path even on some Qualcomm phones.

Only if an independently verified, trusted Adreno 610 build is available, transfer with `adb push driver.zip /sdcard/Download/`. Use Import driver ZIP, enter the trusted package digest and pick the file. Format is a flat ZIP up to 256 MiB with meta.json (schemaVersion 1, minApi, name, libraryName) and one ARM64 ET_DYN .so. Bounds are intake safeguards. Header checks cannot establish safety, dependencies or firmware compatibility. Manual confirmation runs native code with app privileges, including access to private app data. Use only a disposable diagnostic installation. Never enter a checksum obtained solely from the same untrusted download. No automatic execution at import or startup and no automatic retries. Remove unused packages in the launcher. If stuck:

    adb shell am force-stop "$pkg"
    adb shell am start -W -n "$pkg/.Main"
    adb shell dumpsys activity exit-info "$pkg" > exits-local.txt
    adb shell dumpsys meminfo "$pkg" > memory-local.txt
    adb shell dumpsys gfxinfo "$pkg" framestats > ui-local.txt
    adb logcat -b crash -d -t 120 > crashes-local.txt

Review locally. Send only sanitized probe lines, error codes, actual driver identifiers, device model, firmware and relevant crash frames. Raw logs may include other apps, identifiers or paths. No credentials, game files or full log buffers.

## Benchmark gate

After gameplay works, record same build, save, camera, scene, brightness, refresh, battery, ambient conditions, settings and cache state. Alternate drivers across at least three cold and warm runs with cooldowns. Measure first frame, menu, load and fixed traversal separately. Collect Perfetto FrameTimeline, scheduling and memory counters, Unity frame and GC markers if available, PSS, RSS and peak, shader timings, thermalservice samples and GPU counters only where supported. Report mean FPS, p50/p95/p99 frame times, missed deadlines, visual errors and failures. gfxinfo of this launcher cannot measure Unity. Distinguish JNI failures, no Vulkan device, missing extensions, shader errors, VK_ERROR_DEVICE_LOST, allocation failures, managed exceptions, pause/resume faults and OS low-memory exits. Test suspend/resume, screen rotation and long sessions before recommending any change.
