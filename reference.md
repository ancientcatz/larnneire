# Reference files and static inspection

The Android reference and two PC builds came from temporary GoFile shares. The [sample inventory](pc-comparison.md) records file sizes and SHA-256 digests. Download URLs are kept private. Only inspect files you have permission to use.

Prefer local reports. For an authorized sample with transfer rights only, private expiring signed HTTPS storage is preferable. [Pixeldrain](https://pixeldrain.com/api) and [file.io](https://www.file.io/) offer large-file transfers (check current >733 MiB quota, link privacy, limits and one-time expiry). Unlisted links are bearer access. Example Pixeldrain upload using local netrc credentials if required, then alternative HTTPS intake on Linux outside Git. Never post proprietary files publicly.

    id=$(curl -fsS --netrc-optional -T sample.apk https://pixeldrain.com/api/file/sample.apk | jq -er .id)
    printf 'https://pixeldrain.com/api/file/%s\n' "$id"
    read -rp 'Authorized direct HTTPS URL: ' url
    curl --proto '=https' --proto-redir '=https' -fL -C - -o sample.apk "$url"
    sha256sum sample.apk
    printf '%s  sample.apk\n' "$EXPECTED_SHA256" | sha256sum -c -

After verifying provenance and digest use an isolated, resource-limited static workspace. Never install the sample. Use Android build-tools apksigner verify --verbose --print-certs and aapt2 dump badging, then JADX for Application/Activity, loadLibrary order, surface, input, scoped storage and lifecycle. Inspect lib/arm64-v8a with llvm-readelf -h -d -Ws and Ghidra JNI_OnLoad, RegisterNatives, vkGetInstanceProcAddr xrefs. Check all ABIs for translators. Inspect assets/bin/Data, boot.config, Managed, Metadata, bundles, shader program types and player settings. Correlate symbols, RVAs and method signatures with call sites. Compare only matching PC builds using ilspycmd and Cecil signature/IL diffs. Record evidence per hash, no executable dumps. [REA installation](https://github.com/morluto/rea/blob/HEAD/docs/getting-started/installation.md) documents npx rea-agents setup and CLI/MCP, optional Ghidra provider. No need to install without a sample. Verify all findings independently.

## Local report in one command

From a Linux x86-64 CLI distribution, use a disposable offline environment with a read-only input file. Do not install the sample. Keep each APK separate.

    ./larnneire reference "/path/to/sample.apk" > reference.json

Review the JSON before sharing. It includes internal component paths, hashes, ELF machine types and dependencies, selected export virtual addresses, known strings and the count of .bundle/.unity3d names. It omits raw assets, arbitrary strings and code. Markers are leads only. A version string inside libunity.so may refer to another release. A call site or loaded driver cannot be inferred from a symbol alone. Analyze matching hashes together. The scanner stages one .so at a time under TMPDIR using generated private filenames. Allow temporary disk space for the largest library. The selected component limit is 2 GiB total and 4096 files. Parsers are not a security sandbox. Embedded archives and encrypted payloads remain opaque.

Optional Android build-tools checks after repository setup, in the same isolated environment:

    source scripts/env.sh
    apk=/absolute/path/to/sample.apk
    apksigner verify --verbose --print-certs "$apk" > signer-local.txt
    aapt2 dump badging "$apk" | grep -E '^(package:|sdkVersion:|targetSdkVersion:|launchable-activity:|native-code:)' > manifest.txt

Compare the package SHA-256 with sha256sum and the expected sender digest. Keep signing identities private. Only send reviewed metadata. A valid signature proves neither safety nor distribution rights.
