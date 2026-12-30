#!/usr/bin/env bash
# Assemble the synthetic player inputs we can validate independently of the scene.
set -euo pipefail
umask 077
source scripts/env.sh
[[ $# == 1 ]] || { echo "Usage: $0 DONOR_BUILD_DIRECTORY" >&2; exit 2; }
build=$(realpath "$1")
[[ $build == "$PWD"/out/il2cpp/donor/build.* ]] || { echo "Expected a donor build" >&2; exit 2; }
player="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data/PlaybackEngines/AndroidPlayer"
release="$player/Variations/il2cpp/Release"
platform="$TOOLS/android-33-ext5/android.jar"
bin="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
stage=$(mktemp -d "$PWD/out/player.XXXXXXXX")
work=$(mktemp -d "$stage/work.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
python3 -B scripts/check_il2cpp.py "$build" Android --readelf "$bin/llvm-readelf" > "$work/current.json"
cmp "$work/current.json" "$build/report.json"
jar="$release/Classes/classes.jar"
mkdir -p "$work/classes"
"$player/OpenJDK/bin/javac" --release 8 -cp "$platform:$jar" -d "$work/classes" \
  "$player/Source/com/unity3d/player/UnityPlayerActivity.java"
"$player/OpenJDK/bin/jar" cf "$work/activity.jar" -C "$work/classes" .
d8 --release --lib "$platform" --min-api 33 --output "$stage" "$jar" "$work/activity.jar"
aapt2 compile --dir "$player/Apk/res" -o "$work/res.zip"
aapt2 link -I "$platform" --manifest android/player/AndroidManifest.xml -o "$stage/resources.ap_" "$work/res.zip"
aapt2 dump badging "$stage/resources.ap_" > "$work/badging"
grep -q "^launchable-activity: name='com.unity3d.player.UnityPlayerActivity'" "$work/badging"
for class in UnityPlayerActivity UnityPlayer; do
  grep -aFq "Lcom/unity3d/player/$class;" "$stage/classes.dex"
done
scripts/native.sh
lib="$stage/lib/arm64-v8a"
data="$stage/assets/bin/Data"
mkdir -p "$lib" "$data/Managed" "$stage/assets/licenses"
cp "$release"/Libs/arm64-v8a/lib{main,unity}.so "$build/libil2cpp.so" "$lib/"
cp -R "$build/Data/Metadata" "$build/Data/Resources" "$data/Managed/"
cp "$player/Data/unity default resources" "$data/"
cp LICENSE "$stage/assets/licenses/Larnneire.txt"
cp "$TOOLS/FastNoiseSIMD/LICENSE" "$stage/assets/licenses/FastNoiseSIMD.txt"
for name in libLarnneireNoise.so libFastNoiseSIMD_CLib.so; do
  "$bin/llvm-strip" --strip-unneeded -o "$lib/$name" "out/native-r30/noise/$name"
done
for file in "$lib"/*.so; do
  "$bin/llvm-readelf" -h "$file" > "$work/header"
  grep -q 'Machine:.*AArch64' "$work/header"
done
(cd "$stage" && sha256sum resources.ap_ classes.dex lib/arm64-v8a/*.so assets/bin/Data/Managed/*/* \
  "assets/bin/Data/unity default resources" assets/licenses/* > SHA256SUMS && sha256sum -c SHA256SUMS)
echo "Private inputs staged in $stage"
echo "No APK built. Missing matching Unity player settings, scene, scripts and compiled resources."
