# Scene rebinding and the noise interface

This milestone tests two parts of the [PC comparison](pc-comparison.md). The original samples were reopened temporarily, verified against the recorded SHA-256 values and read as data. Only selected Unity files, assembly metadata and the reference noise library were needed. All runnable tests used Larnneire code, synthetic data and the pinned open-source implementation. No game executable, repack bootstrap, mod or original plugin was loaded as code.

## Original scene results

The [follow-up analysis](world-mobile.md) verified the one header-only layout difference for both PC releases. The original table counts raw type hash differences. Current reports distinguish resolved headers from unresolved conflicts.

|Original → target|Resolved components|Component IDs moved|Script references changed|Serialized type hash conflicts|Write|
|---|---:|---:|---:|---|---|
|PC 0.23.362.1 → PC 0.23.365.0|260|0|260|0|Reopened and verified|
|PC 0.23.362.1 → Android 0.23.362.1|260|3|260|1|Blocked|
|PC 0.23.365.0 → Android 0.23.362.1|260|3|260|1|Blocked|

All three comparisons resolved 87 script identities. The matching key is the GameObject hierarchy plus assembly, namespace and class. A numeric path ID only has meaning inside its own scene. Five pairs needed disambiguation. RectTransform anchors, position and size distinguished the two Image objects. Four pairs of Outline components were on shared owners and needed payload digests. The reader measures the header by serializing it with UnityPy and checking its bytes. An earlier attempt to infer the boundary from the stream cursor failed because the reader advanced past the property data.

The same-version Android comparison found a serialized type hash difference for **Elin.dll / WorldInspector**. Both objects occupy 32 bytes and their standard MonoBehaviour headers consume 32 bytes. There is no demonstrated field conversion to apply. The reason for the different hashes remains open. Preserve the Android target's own serialized type metadata in a future licensed build. Never assume a PC type hash or script index is valid on Android.

### Scope and reproduction

From the repository root, use the [UnityPy environment in the README](building.md). Each input is a closed installation directory or an authorized APK containing the expected uncompressed scene layout after ZIP decoding. One input may be an isolated directory containing only Elin_Data/level0 and Elin_Data/globalgamemanagers.assets.

    py=.local/analysis/bin/python
    "$py" scripts/remap_scene.py "$PC362" "$PC365"
    "$py" scripts/remap_scene.py "$PC362" "$APK"

The default mode reports matches and conflicts. An explicit output request writes a new research file only when platform, engine version, script identities and layouts agree. Missing, ambiguous or conflicting bindings fail closed. Keep scratch output separate from game installations. Never launch a game with these test files.

    mkdir -p private
    stage=$(mktemp -d "$PWD/private/rebind.XXXXXXXX")
    mkdir -p "$stage/Elin_Data"
    cp "$PC365/Elin_Data/globalgamemanagers.assets" "$stage/Elin_Data/"
    "$py" scripts/remap_scene.py "$PC362" "$PC365" --output "$stage/Elin_Data/level0"
    "$py" scripts/remap_scene.py "$stage" "$PC362" --output "$stage/roundtrip"
    cmp "$PC362/Elin_Data/level0" "$stage/roundtrip"

The writer changes local MonoBehaviour script pointers and corresponding metadata table entries, preserving source component IDs, other fields and external file order. It rereads the result against the target script catalog and compares all serialized objects before publishing without overwriting. UnityPy originally appended four alignment bytes. The writer checks for that class of EOF normalization before preserving original length. The 417,220-byte round trip returned the exact original SHA-256 `3e933e1b8b980ed67bcffc3d1e83ffff21ff33a49bfb799f225565fd06a14d27`. The intermediate file hashed to `271168f2a1cc2a32c783818051518f75b6bea7713b7d79d06210a2bf401818e6`.

This is a narrow SerializedFile v22 experiment. It does not convert textures, shaders, resources, arbitrary pointers or game logic. The two PC scenes can differ in those respects despite matching script layouts. A reversible rewrite does not establish in-game compatibility.

## FastNoiseSIMD

Reused [Auburn/FastNoiseSIMD](https://github.com/Auburn/FastNoiseSIMD/tree/19dc220fba7500d3910cb18f22195b49f4d944cf) under MIT. The [C++/CLI wrapper reviewed](https://github.com/starandserpent/FastNoiseSIMD-wrapper/tree/45c613e473b999ec0729a43a20373bd88572fcf7) lacks the required C interface. Larnneire supplies the C boundary in native/noise/bindings.cpp. The synthetic donor stages the small independent comparison probe alongside the 32-entry library so it can compare results. This duplicates the algorithm for testing only.

The two PC assemblies agree on parameter order, five relevant enums, all 32 declarations and the method signature digest. The [interface inventory](noise-imports.json) lists results and parameter types. The managed NewVectorSet takes the complete float count, sampling scale and three sample dimensions. Static inspection of the supplied ARM64 NewVectorSet at 0x141e4 confirmed three successive X, Y and Z spans. The new implementation copies those spans to owned aligned storage, pads lanes, and returns only logical values to managed arrays. Handle owners must provide correct array lengths and release each handle exactly once. The original interface carries no output capacity. Only trusted, validated call sites should use it.

Run the [full build](building.md), then check a local managed assembly without executing it.

    source scripts/env.sh
    dotnet out/managed/Metadata.dll "$GAME/Elin_Data/Managed/Plugins.NoiseSystem.dll" > out/noise.json
    python3 scripts/noise_abi.py out/noise.json
    scripts/noise-test.sh
    scripts/native.sh

The checker also accepts the combined PC report. Unknown managed wrapper digests require review even when the exported names match. The NDK r30 build checks the ARM64 ELF header and every expected function name. The [donor build](donor.md) repeats this check after stripping. For the standalone development archive, verify the checksums from the extracted directory with `sha256sum -c SHA256SUMS`. It contains a native test library, no Android application.

### Verification and outstanding work

* Linux x86-64 executed all 32 entry points through managed P/Invoke. The 64×64 seed-1337 simplex field matched the independent probe using the same upstream library. The vector tests cover non-SIMD-sized coordinates, sentinel preservation and sampled interpolation. Sampled vectors require a half-cell offset for comparison against a regular grid because the upstream implementation subtracts 0.5 per axis. Configured fractal and cellular smoke tests produced finite, changed fields.
* The full project check passed, including Go tests and vet, 16 Python tests, managed inspection, driver archive checks, native compilation and diagnostic APK verification. The two real managed noise reports passed. The real scene tests above were local only. CI uses synthetic fixtures.
* Both donor C# builds compiled against Unity 2021.3.45f2 references. The GLES batch attempt stopped at Editor activation before Unity imported the project. No IL2CPP build, new phone results, graphics benchmarks or memory measurements were obtained. The previous phone noise test covered only the independent probe.
* Next run the licensed donor with seed 1337 on fog. Compare sampled and vector results on ARM64. Verify original game numerics with authorized ground truth before sharing generated worlds. Validate the WorldInspector rule on an independent donor and verify asset dependencies before any cross-platform scene write. Keep both releases disabled for play.
