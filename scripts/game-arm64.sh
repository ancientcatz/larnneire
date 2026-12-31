#!/usr/bin/env bash
set -euo pipefail
umask 077
ulimit -c 0
source scripts/env.sh
repo=$PWD
run=$(realpath "${1:?offline preflight directory required}")
[[ $run == "$repo"/private/preflight/run.* ]]
python3 -B scripts/check_android_imports.py "$run/imports.json"
data="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data"
android="$data/PlaybackEngines/AndroidPlayer"
base="$android/Variations/il2cpp/Release/StaticLibs/arm64-v8a"
work=$(mktemp -d "${GAME_CPP_TMP:-/dev/shm}/arm64.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
dest=$(mktemp -d "$run/arm64.XXXXXXXX")
echo "$dest"
export ANDROID_NDK_ROOT="$android/NDK" ANDROID_NDK_HOME="$android/NDK" DOTNET_PROCESSOR_COUNT="$GOMAXPROCS"
export LD_LIBRARY_PATH="$run/ssl${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
cd "$work"
python3 -B "$repo/scripts/run_il2cpp.py" "$work/cache" "$GOMAXPROCS" "$data/il2cpp/build/deploy/il2cpp" \
 --convert-to-cpp --compile-cpp --platform=Android --architecture=ARM64 \
 --generics-option=EnableFullSharingFallback --configuration=Debug --dotnetprofile=unityaot-linux \
 --directory="$run/trim" --generatedcppdir="$work/cpp" --outputpath="$work/libil2cpp.so" \
 --tool-chain-path="$android/NDK" --baselib-directory="$base" \
 --cachedirectory="$work/cache" --jobs="$GOMAXPROCS" >"$dest/build.log" 2>&1
if [[ ${COMPACT_ARM64:-0} == 1 ]]; then
  "$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip" --strip-unneeded -o player.so libil2cpp.so
  gzip -n -6 -c player.so >"$dest/libil2cpp.so.gz"
else
  cp libil2cpp.so "$dest/"
fi
cp -R cpp/Data "$dest/"
cmp "$dest/Data/Metadata/global-metadata.dat" "$run/cpp/Data/Metadata/global-metadata.dat"
cd "$dest"
readelf -h "$work/libil2cpp.so" |grep AArch64
sha256sum libil2cpp.so* Data/*/* >SHA256SUMS
