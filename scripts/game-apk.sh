#!/usr/bin/env bash
# Private stable integration only. Never publish the APK or its inputs.
set -euo pipefail
umask 077
source scripts/env.sh
[[ $# == 2 ]] || { echo "Usage: $0 ARM64_DIRECTORY REFERENCE_APK" >&2; exit 2; }
dest=$(realpath "$1")
[[ $dest == "$PWD"/private/preflight/run.*/arm64.* ]]
run=$(dirname "$dest")
(cd "$dest" && sha256sum --quiet -c SHA256SUMS)
strings -el "$run/trim/Plugins.BaseCore.dll" | grep -Fx '/Content/Package/'
if [[ -f "$dest/libil2cpp.so.gz" ]]; then
  gzip -dc "$dest/libil2cpp.so.gz" > "$dest/libil2cpp.so.tmp"
  mv "$dest/libil2cpp.so.tmp" "$dest/libil2cpp.so"
fi
python3 -B scripts/verify-game-arm64.py "$dest" > "$dest/verification.json"
player="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data/PlaybackEngines/AndroidPlayer"
release="$player/Variations/il2cpp/Release"
work=$(mktemp -d "${GAME_APK_TMP:-/dev/shm}/player.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
scripts/game-launcher.sh "$work"
if [[ ${TEST_INSTALL:-0} == 1 ]]; then
  mkdir "$work/files"
  cp_arg="$work/classes:$TOOLS/android-33-ext5/android.jar"
  "$player/OpenJDK/bin/javac" --release 8 -cp "$cp_arg" -d "$work/classes" tests/ContentTest.java
  "$player/OpenJDK/bin/java" -cp "$cp_arg" io.github.ancientcatz.larnneire.stable.ContentTest "$work/files" "$2"
fi
bin="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
"$bin/llvm-strip" --strip-unneeded -o "$work/libFastNoiseSIMD_CLib.so" out/native-r30/noise/libFastNoiseSIMD_CLib.so
python3 -B scripts/noise_abi.py --elf "$work/libFastNoiseSIMD_CLib.so" --nm "$bin/llvm-nm"
cp "$dest/libil2cpp.so" "$work/"
python3 -B scripts/game_package.py "$work" "$2" "$dest" "$release"
zipalign -p -f 4 "$work/base.apk" "$work/aligned.apk"
export SIGN_PASS=android
apk="$dest/larnneire-362-integration.apk"
apksigner sign --ks "$TOOLS/debug.keystore" --ks-pass env:SIGN_PASS --out "$apk" "$work/aligned.apk"
apksigner verify "$apk"
zipalign -c -p 4 "$apk"
aapt2 dump badging "$apk" > "$work/badging"
grep "^launchable-activity: name='io.github.ancientcatz.larnneire.stable.Report'" "$work/badging"
unzip -tqq "$apk"
python3 -B scripts/game_package.py "$work" "$2" "$dest" "$release" "$apk"
sha256sum "$apk" | tee "$apk.sha256"
