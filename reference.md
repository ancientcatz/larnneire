# Reference files and static inspection

The Android reference and two PC builds came from temporary GoFile shares. The [sample inventory](pc-comparison.md) records file sizes and SHA-256 digests. Download URLs are kept private. Only inspect files you have permission to use.

[OpenList](https://github.com/OpenListTeam/OpenList/tree/4df9d8dbb9023b534bb9a8763a6da35a6e0e03a9/drivers/quark_uc) integrates account storage. [quarkpan-cli](https://github.com/deepinfan/quarkpan-cli/tree/4dad033286ccf9e37a99dba36207f4be49438e03) documents a temporary save to the signed-in user's drive before download. For **authorized shares only**, Linux x86-64, reviewed upstream Rust source, current stable Cargo, git, build-essential, pkg-config, libssl-dev. Procedure from upstream, untested here. Log in at pan.quark.cn in your own browser, use its developer network panel on a successful drive request. Enter the full Cookie header value at the hidden local prompt only. It grants account access. Use a private machine, review the client before trusting it and sign out afterwards. Never submit cookies or logs containing URLs with tokens.

    umask 077
    git clone https://github.com/deepinfan/quarkpan-cli
    cd quarkpan-cli
    git checkout --detach 4dad033286ccf9e37a99dba36207f4be49438e03
    cargo build --release --bin quarkpan
    tool="$PWD/target/release/quarkpan"
    cd "$(mktemp -d)"
    read -rp 'Authorized share URL: ' share
    (read -rsp 'Cookie: ' QUARK_COOKIE; export QUARK_COOKIE; "$tool" share-download "$share")
    find . -name '*.apk' -exec sha256sum {} +

Prefer local reports. For an authorized sample with transfer rights only, private expiring signed HTTPS storage is preferable. [Pixeldrain](https://pixeldrain.com/api) and [file.io](https://www.file.io/) offer large-file transfers (check current >733 MiB quota, link privacy, limits and one-time expiry). Unlisted links are bearer access. Example Pixeldrain upload using local netrc credentials if required, then alternative HTTPS intake on Linux outside Git. Never post proprietary files publicly.

    id=$(curl -fsS --netrc-optional -T sample.apk https://pixeldrain.com/api/file/sample.apk | jq -er .id)
    printf 'https://pixeldrain.com/api/file/%s\n' "$id"
    read -rp 'Authorized direct HTTPS URL: ' url
    curl --proto '=https' --proto-redir '=https' -fL -C - -o sample.apk "$url"
    sha256sum sample.apk
    printf '%s  sample.apk\n' "$EXPECTED_SHA256" | sha256sum -c -

After verifying provenance and digest use an isolated, resource-limited static workspace. Never install the sample. Use Android build-tools apksigner verify --verbose --print-certs and aapt2 dump badging, then JADX for Application/Activity, loadLibrary order, surface, input, scoped storage and lifecycle. Inspect lib/arm64-v8a with llvm-readelf -h -d -Ws and Ghidra JNI_OnLoad, RegisterNatives, vkGetInstanceProcAddr xrefs. Check all ABIs for translators. Inspect assets/bin/Data, boot.config, Managed, Metadata, bundles, shader program types and player settings. Correlate symbols, RVAs and method signatures with call sites. Compare only matching PC builds using ilspycmd and Cecil signature/IL diffs. Record evidence per hash, no executable dumps. [REA installation](https://github.com/morluto/rea/blob/HEAD/docs/getting-started/installation.md) documents npx rea-agents setup and CLI/MCP, optional Ghidra provider. No need to install without a sample. Verify all findings independently.

## Quick Linux download for an authorized share

Save [quark-download.sh](https://github.com/ancientcatz/larnneire/blob/dev/scripts/quark-download.sh) to ~/Downloads. Use Bash, curl, CA certificates, GNU tar, gzip, findutils and coreutils on Linux x86-64. Only use a third-party client you trust with full account access. The script pins the [v0.1.0 release](https://github.com/deepinfan/quarkpan-cli/releases/tag/v0.1.0) and verifies its SHA-256 before use. Login and transfer require your local session and have not been tested here.

    mkdir -m 700 ~/quark-reference
    cd ~/quark-reference
    bash ~/Downloads/quark-download.sh

Use the base URL for an unpassworded share. Enter one exact filename to write sample.apk. Sign in on the Quark website, open developer tools → Network, refresh and select a successful drive-pc.quark.cn request. Paste only the Cookie request header value into the hidden terminal prompt. Never send the cookie. For a dropped transfer rerun from the same directory with the same unchanged file. Use a new folder for a different file. Verify size and digest before transfer. The CLI stages a copy on your Quark drive. Check for quack-download-* folders afterwards and remove only your own temporary copies. Sign out and clear the clipboard. Account and web login restrictions still apply.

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
