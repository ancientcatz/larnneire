#!/usr/bin/env bash
# Synthetic Linux -> Android ARM64 compilation using installed Unity tools.
set -euo pipefail
umask 077
ulimit -c 0
source scripts/env.sh
repo=$PWD
verify=$PWD/scripts/check_il2cpp.py
expressions=$PWD/scripts/check_expressions.py
runner=$PWD/scripts/run_il2cpp.py
mode=${1:-smoke}
case "$mode" in smoke|donor|preflight) ;; *) echo "Usage: $0 [smoke|donor|preflight]" >&2; exit 2;; esac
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
  # MonoManager looks up engine callbacks through this forwarding assembly.
  managed="$android/Variations/il2cpp/Managed"
  extra=(--search-directory="$managed" --include-assembly="$managed/UnityEngine.dll")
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
convert=(--convert-to-cpp --platform=Android --architecture=ARM64
  --generics-option=EnableFullSharingFallback --configuration=Debug --dotnetprofile=unityaot-linux --directory="$run/trim"
  --generatedcppdir="$run/cpp")
if [[ $mode == preflight ]]; then
  "$compiler/il2cpp" "${convert[@]}" >build.log 2>&1
  python3 -B "$expressions" "$run"
  cd "$repo"
  PYTHONPATH="$TOOLS/assetpy${PYTHONPATH:+:$PYTHONPATH}" python3 -B - "$run" "$managed" <<'CHECK'
from pathlib import Path
import sys
from scripts.startup_fixture import engine_bindings, registrations, startup_rows, validate_callbacks

root, engine = map(Path, sys.argv[1:])
cpp = root / "cpp"
data = (cpp / "Data/Metadata/global-metadata.dat").read_bytes()
engine_bindings(cpp, data)
images = registrations(root, data)
callbacks = startup_rows(root, engine)
validate_callbacks(callbacks, data, cpp, attach=True)
print(f"Verified {len(images)} images, {len(callbacks)} startup callbacks and engine bindings")
CHECK
  exit 0
fi
python3 -B "$runner" "$run/cache" "$GOMAXPROCS" "$compiler/il2cpp" "${convert[@]}" --compile-cpp --outputpath="$run/libil2cpp.so" \
  --tool-chain-path="$android/NDK" --baselib-directory="$base" \
  --cachedirectory="$run/cache" --jobs="$GOMAXPROCS" >build.log 2>&1
python3 -B "$verify" "$run" "$assembly" --readelf "$ANDROID_NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf" > report.tmp
python3 -B "$expressions" "$run"
mv report.tmp report.json
cat report.json
