# Foundation review · 2026-12-29

Scope is public repository metadata, README claims and selected source paths. No end-to-end build of a third-party game port. A repository with releases or a GitHub license label does not establish complete source or redistribution rights. See [inventory](inventory.md) for links, activity and license signals. For all entries unless explicitly stated, Elin compatibility, exact supported versions, device issues, alternate drivers, peak memory, CPU, GPU and benchmark numbers are unknown. Host tools add no Android runtime dependency when confined to conversion. The two excluded port families and derivatives are out of scope for reuse. No code imported from catalog entries.

## Four candidates

* **Primary conversion candidate** [wild1walker](https://github.com/wild1walker/portmaster-unity/tree/25eb093c27cb64c64f53ccf24fede6190bc75273). MIT project plus separately licensed vendored codecs, shaders and submodules (audit THIRD_PARTY.md before distributing). Source tree includes setup-rs/crates/{convert,unityfs,shaderx,texcodec,check,androiddata,il2cpp}, pmu, C/C++ host, regression harness. convert/src/lib.rs describes in-place steps and journal. Run a pinned Rust/Cargo + native compiler build on a disposable host staging copy only. Evaluate check and shaders first, compare against a matching **Android** donor. Never run its Linux host, Box64 route or first-launch converter on Android. README results span 5.x through modern Unity with gaps. Its Windows Mono route translates D3D11 to GLES and replaces Windows class libraries for 2021.2+. Linux hand-held Cuphead 2017.4 Mono 55–60 fps is their measurement. Neither this nor their 2022.3 URP title screens predict Elin performance. Engine, donor, plugins and commercial game absent. Desktop IL2CPP machine code cannot be transplanted.
* **Component fallback** [Producdevity](https://github.com/Producdevity/portmaster-unity-toolkit/tree/6a243dc6eb41396efbe9e42bd9b31ebec747f3ca). Related MIT tree still includes convert/ alongside Rust setup and runtime. Same Linux target and overlapping results, not independent corroboration. Compare older Python pipeline if Rust loses a required asset type. Reject automatic player acquisition pending rights and version match.
* **Architecture only** [PortHub](https://github.com/PepePondo/PortHub/tree/12ac0c6cd81d58e861b7e2fa48108175eabeaa90). Android Gradle/Kotlin, tools/unity-runner, Native AOT Cecil patcher, prebuilt libraries in app/src/main. See java/dev/porthub/ports/UnityBuilder.kt under app/src/main for Windows Unity 2022 class libraries, HLSLcc GLES translation and a Mono64 bridge presented as libil2cpp.so. A filename alone cannot identify the backend. THIRD_PARTY_NOTICES describes a separate GPU probe. No assurance all shipped binaries reproduce. GPL-3.0, mixed catalog including an excluded port, account integration and heavy device builds preclude adoption. No derived work used.
* **Unsuitable** [nx2Arm](https://github.com/zFitness/nx2arm/tree/767da3b16dc2bb5e50d01d28816fb9b99906348c). GPL-3.0 source includes porter, nxnative, Android, tests and packaging. Android 8+ and ARM Linux, Python and native build tools. Host emulates Switch services for ARM64 guest code, translates NVN. Wrong input ABI and graphics pipeline. On-phone processing also conflicts with the memory goal.

## Discovery and reproducibility

[PortMaster](https://portmaster.games/) links PortsMaster/PortMaster-New for Linux ports. Its separation of install recipes from purchased inputs transfers to Android. [NAPL](https://fe2rr.github.io/) home.js loads js/lib/data.js and js/lib/community-summary.js. The [source](https://github.com/fe2rr/fe2rr.github.io/tree/ce2de4a9349f357b2109ec2e93b6d045dbe9f5e8) is distinct from live data. Fetch both public snapshots below. Join ports by portId, inspect developer, githubRepo, url and files. A developer name or free link alone is insufficient. Vwing's Android DFU README links the upstream Unity project and community feedback channels. alexbatalov's Fallout engine has restrictive terms. No exact Elin catalog entry found. Developer attribution comes from catalog records, not verified identities.

    curl -fsSLO https://fe2rr.github.io/assets/data/catalog.json
    curl -fsSLO https://fe2rr.github.io/assets/data/community-summary.json
    python3 scripts/napl.py catalog.json community-summary.json

Snapshot SHA-256 in order

    4b5a4c5b52fa0dea4ff32111b9276646cc87405286e95a813b589b251aedfe54
    9bea071bb93232e27b373eef6e43e65db4fef474a179a4b79bf4e3fe0fa7532b

1,801 games, 2,231 ports, 922 distinct developer field values. Community summary generated Dec 28, catalog Dec 29. Self-reports can repeat users, titles or builds. Report fields do not establish Android version, driver, GPU, actual frame times, or failure cause.

|Filter|playable_60|playable_30|low_fps|crash|
|---|---:|---:|---:|---:|
|Redmi 10C|19|24|9|2|
|Snapdragon 680|30|40|14|8|
|RAM exactly 4 or 4GB|5|4|2|1|

Black for Android includes playable_60. Frontline-Commando-D-Day- and elden-native have 10C crashes. Do not infer Vulkan faults or MIUI kills from these. Filtering is by explicit names, not proof of unrelated lineage. No generic substring search for 610 (includes Unisoc T610).

## Licensing decision

Retain original MIT for original work. pflag 1.1.0 (f8a990678a6d44385313e9b19e40737f889f9b14) BSD-3-Clause, AdrenoTools and its namespace dependency BSD-2-Clause, Kotlin stdlib Apache-2.0. Preserve notices. Review SDK, NDK runtime, upstream transitive dependencies and every binary before release. No GPL code integrated. No Unity, driver or Elin redistribution authorization established. Use official licensed editor modules locally. No public images with proprietary tooling. No claim of legal clearance.
