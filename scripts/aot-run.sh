#!/usr/bin/env bash
# Build a private shell test from a verified synthetic IL2CPP run.
set -euo pipefail
umask 077
source scripts/env.sh
if [[ $# -lt 1 || $# -gt 2 || (${2:-} != '' && $2 != --device) ]]; then
  echo "Usage: $0 BUILD_DIRECTORY [--device]" >&2
  exit 2
fi
build=$(realpath "$1")
case "$build" in
  "$PWD"/out/il2cpp/smoke/build.*) assembly=Smoke ;;
  "$PWD"/out/il2cpp/donor/build.*) assembly=Android ;;
  *) echo 'Expected a local scripts/il2cpp.sh build directory' >&2; exit 2 ;;
esac
bin="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
data="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data"
stage=$(mktemp -d "$PWD/out/aot.XXXXXXXX")
remote=''
cleanup() {
  if [[ $remote =~ ^/data/local/tmp/larnneire\.[a-zA-Z0-9]+$ ]]; then
    adb shell "rm -rf '$remote'" || echo "Remove temporary device directory $remote" >&2
  fi
  rm -rf "$stage"
}
trap cleanup EXIT
mkdir -p "$stage/Data/Metadata" "$stage/Data/Resources"
python3 -B scripts/check_il2cpp.py "$build" "$assembly" --readelf "$bin/llvm-readelf" > "$stage/current.json"
cmp "$stage/current.json" "$build/report.json"
cp "$build/libil2cpp.so" "$stage/"
cp "$build/Data/Metadata/global-metadata.dat" "$stage/Data/Metadata/"
cp "$build/Data/Resources/mscorlib.dll-resources.dat" "$stage/Data/Resources/"
if [[ $assembly == Android ]]; then
  scripts/native.sh
  for lib in libFastNoiseSIMD_CLib.so libLarnneireNoise.so; do
    "$bin/llvm-strip" --strip-unneeded -o "$stage/$lib" "out/native-r30/noise/$lib"
  done
  cp "$TOOLS/FastNoiseSIMD/LICENSE" "$stage/FastNoiseSIMD.txt"
fi
"$bin/aarch64-linux-android33-clang++" -std=c++17 -nostdlib++ -fno-exceptions -fno-rtti \
  -Wall -Wextra -Werror -I"$data/il2cpp/libil2cpp" native/aot/run.cpp \
  -L"$stage" -lil2cpp -Wl,--no-undefined -o "$stage/run"
cp LICENSE "$stage/Larnneire.txt"
(
  cd "$stage"
  sha256sum run *.so Data/*/* >SHA256SUMS
  sha256sum -c SHA256SUMS
)
if [[ ${2:-} != --device ]]; then
  echo "ARM64 runner linked for $assembly. Pass --device to run on an attached Android device."
  exit 0
fi
adb get-state | grep -qx device
abi=$(adb shell getprop ro.product.cpu.abilist64 | tr -d '\r')
sdk=$(adb shell getprop ro.build.version.sdk | tr -d '\r')
[[ ",$abi," == *,arm64-v8a,* && $sdk =~ ^[0-9]+$ && $sdk -ge 33 ]] || {
  echo "Need Android 13 or newer with arm64-v8a userspace" >&2
  exit 1
}
remote=$(adb shell 'mktemp -d /data/local/tmp/larnneire.XXXXXXXX' | tr -d '\r')
[[ $remote =~ ^/data/local/tmp/larnneire\.[a-zA-Z0-9]+$ ]] || exit 1
adb push "$stage/." "$remote/"
log="$build/device.log"
adb shell "cd '$remote' && sha256sum -c SHA256SUMS && chmod 700 run && LD_LIBRARY_PATH='$remote' timeout 90 ./run '$assembly.dll'" \
  | tr -d '\r' | tee "$log"
grep -qx 'PASS standalone IL2CPP' "$log"
