#!/usr/bin/env bash
# Synthetic Linux -> Android ARM64 compilation using installed Unity tools.
set -euo pipefail
umask 077
ulimit -c 0
source scripts/env.sh
verify=$PWD/scripts/check_il2cpp.py
runner=$PWD/scripts/run_il2cpp.py
mode=${1:-smoke}
case "$mode" in smoke|donor) ;; *) echo "Usage: $0 [smoke|donor]" >&2; exit 2;; esac
data="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data"
android="$data/PlaybackEngines/AndroidPlayer"
compiler="$data/il2cpp/build/deploy"
profile="$data/MonoBleedingEdge/lib/mono/unityaot-linux"
base="$android/Variations/il2cpp/Release/StaticLibs/arm64-v8a"
root="$PWD/out/il2cpp/$mode"
mkdir -p "$root"
run=$(mktemp -d "$root/build.XXXXXXXX")
echo "Local build directory: $run"
trap 'echo "Build failed. Check $run for logs." >&2' ERR
extra=()
if [[ $mode == smoke ]]; then
  assembly=Smoke
  dotnet "$DOTNET_ROOT/sdk/10.0.405/Roslyn/bincore/csc.dll" -nologo -noconfig -nostdlib+ \
    -target:library -r:"$profile/mscorlib.dll" -r:"$profile/System.Core.dll" \
    -r:"$profile/System.dll" -out:"$run/Smoke.dll" donor/Assets/AotSmoke.cs
else
  extra=(--search-directory="$android/Variations/il2cpp/Managed")
  assembly=Android
  scripts/compile-donor.sh
  cp out/donor-api/Android.dll "$run/"
fi
cd "$run"
if [[ -n ${UNITY_SSL_DIR:-} ]]; then
  mkdir ssl
  for lib in libcrypto.so.1.1 libssl.so.1.1; do
    test -f "$UNITY_SSL_DIR/$lib"
    ln -s "$(realpath "$UNITY_SSL_DIR/$lib")" "ssl/$lib"
  done
  export LD_LIBRARY_PATH="$run/ssl${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
export ANDROID_NDK_ROOT="$android/NDK" ANDROID_NDK_HOME="$android/NDK"
export DOTNET_PROCESSOR_COUNT="$GOMAXPROCS"
"$compiler/UnityLinker" --platform=Android --dotnetprofile=unityaot-linux \
  --dotnetruntime=il2cpp --rule-set=conservative --core-action=link --i18n=none \
  --search-directory="$profile" --search-directory="$profile/Facades" \
  "${extra[@]}" \
  --include-assembly="$run/$assembly.dll" --out="$run/trim" >link.log 2>&1
test -s trim/mscorlib.dll
python3 -B "$runner" "$run/cache" "$GOMAXPROCS" "$compiler/il2cpp" --convert-to-cpp --compile-cpp --platform=Android --architecture=ARM64 \
  --configuration=Debug --dotnetprofile=unityaot-linux --directory="$run/trim" \
  --generatedcppdir="$run/cpp" --outputpath="$run/libil2cpp.so" \
  --tool-chain-path="$android/NDK" --baselib-directory="$base" \
  --cachedirectory="$run/cache" --jobs="$GOMAXPROCS" >build.log 2>&1
python3 -B "$verify" "$run" "$assembly" --readelf "$ANDROID_NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf" > report.tmp
mv report.tmp report.json
cat report.json
