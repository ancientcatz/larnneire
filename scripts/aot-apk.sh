#!/usr/bin/env bash
# Private standalone tests. No game content, Unity player or project credentials.
set -euo pipefail
umask 077
source scripts/env.sh
[[ $# == 2 ]] || { echo "Usage: $0 SMOKE_BUILD DONOR_BUILD" >&2; exit 2; }
data="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data"
bin="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
jdk="$data/PlaybackEngines/AndroidPlayer/OpenJDK/bin"
platform="$TOOLS/android-33-ext5/android.jar"
stage=$(mktemp -d "$PWD/out/aot-apk.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
lib="$stage/lib/arm64-v8a"
mkdir -p "$lib" "$stage/assets/licenses" "$stage/classes"
for mode in smoke donor; do
    if [[ $mode == smoke ]]; then build=$(realpath "$1"); name=Smoke
    else build=$(realpath "$2"); name=Android; fi
    [[ $build == "$PWD/out/il2cpp/$mode/build."* ]] || exit 2
    python3 -B scripts/check_expressions.py "$build"
    scripts/aot-run.sh "$build"
    cp "$build/libil2cpp.so" "$lib/lib$mode.so"
    dst="$stage/assets/$name"
    mkdir -p "$dst/Metadata" "$dst/Resources"
    cp "$build/Data/Metadata/global-metadata.dat" "$dst/Metadata/"
    cp "$build/Data/Resources/mscorlib.dll-resources.dat" "$dst/Resources/"
done
for plugin in libLarnneireNoise.so libFastNoiseSIMD_CLib.so; do
    "$bin/llvm-strip" --strip-unneeded -o "$lib/$plugin" "out/native-r30/noise/$plugin"
done
cp LICENSE "$stage/assets/licenses/Larnneire.txt"
cp "$TOOLS/FastNoiseSIMD/LICENSE" "$stage/assets/licenses/FastNoiseSIMD.txt"
cp "$NDK/NOTICE"* "$stage/assets/licenses/"
"$bin/aarch64-linux-android33-clang++" -DAOT_APK -std=c++17 -nostdlib++ -fno-exceptions -fno-rtti \
    -Wall -Wextra -Werror -I"$data/il2cpp/libil2cpp" native/aot/run.cpp -ldl -o "$lib/libaotrun.so"
"$jdk/javac" --release 8 -cp "$platform" -d "$stage/classes" android/aot/Main.java
"$jdk/jar" cf "$stage/app.jar" -C "$stage/classes" .
d8 --release --min-api 33 --lib "$platform" --output "$stage" "$stage/app.jar"
aapt2 link -I "$platform" --manifest android/aot/AndroidManifest.xml -o "$stage/base.apk"
(cd "$stage"; zip -q -r base.apk classes.dex lib assets)
zipalign -f 4 "$stage/base.apk" "$stage/aligned.apk"
export SIGN_PASS=android
apk="$stage/aot.apk"
apksigner sign --ks "$TOOLS/debug.keystore" --ks-pass env:SIGN_PASS --out "$apk" "$stage/aligned.apk"
apksigner verify "$apk"
zipalign -c 4 "$apk"
aapt2 dump badging "$apk" > "$stage/badging"
grep -E "^(package|native-code|launchable-activity|sdkVersion|targetSdkVersion)" "$stage/badging"
grep -qx "native-code: 'arm64-v8a'" "$stage/badging"
grep -q "^launchable-activity: name='io.github.ancientcatz.larnneire.aot.Main'" "$stage/badging"
python3 - "$stage" "$bin/llvm-nm" <<'PY'
from pathlib import Path
import re, subprocess, sys, zipfile
root = Path(sys.argv[1])
api = set(re.findall(r'X\((il2cpp_\w+)\)', Path('native/aot/run.cpp').read_text()))
if not api:
    sys.exit('Missing API list')
with zipfile.ZipFile(root/'aot.apk') as apk:
    for name in ('smoke', 'donor'):
        lib = root/'lib/arm64-v8a'/('lib' + name + '.so')
        symbols = subprocess.check_output([sys.argv[2], '-D', '--defined-only', lib], text=True)
        missing = api - set(symbols.split())
        if missing:
            sys.exit(f'{name} missing {missing}')
    for folder in ('lib', 'assets'):
        for path in (root/folder).rglob('*'):
            if path.is_file() and apk.read(str(path.relative_to(root))) != path.read_bytes():
                sys.exit('Packaged file changed: ' + path.name)
    print(f'Both libraries export {len(api)} required IL2CPP functions')
PY
mv "$apk" out/larnneire-aot-0.2.apk
sha256sum out/larnneire-aot-0.2.apk | tee out/larnneire-aot-0.2.apk.sha256
