#!/usr/bin/env bash
# Local metadata and C++ conversion only. Never run or package game inputs.
set -euo pipefail
umask 077
ulimit -c 0
source scripts/env.sh
[[ $# == 1 || ( $# == 2 && $2 == --android-offline-362 ) ]] || { echo "Usage: $0 PC_MANAGED_DIRECTORY [--android-offline-362]" >&2; exit 2; }
src=$(realpath "$1")
repo=$PWD
data="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data"
android="$data/PlaybackEngines/AndroidPlayer"
engine="$android/Variations/il2cpp/Managed"
profile="$data/MonoBleedingEdge/lib/mono/unityaot-linux"
compiler="$data/il2cpp/build/deploy"
mkdir -p private/preflight
run=$(mktemp -d "$PWD/private/preflight/run.XXXXXXXX")
echo "Private work directory: $run"
PYTHONPATH="$TOOLS/assetpy${PYTHONPATH:+:$PYTHONPATH}" python3 -B -m scripts.scene_roots "$src/.." "$run/scene.xml"
cd "$run"
mkdir input
for file in "$src"/*.dll; do
  [[ -f $file && ! -L $file ]] || exit 2
  name=${file##*/}
  # Resolve framework dependencies from Unity's AOT profile, never from PC Mono.
  case $name in
    UnityEngine.UI.dll) ;;
    UnityEngine*.dll|UnityEditor*.dll|mscorlib.dll|netstandard.dll) continue ;;
  esac
  if [[ -f "$profile/$name" || -f "$profile/Facades/$name" || -f "$engine/$name" ]]; then continue; fi
  cp "$file" input/
done
for name in Elin Assembly-CSharp UnityEngine.UI; do test -s "input/$name.dll"; done
if [[ ${2:-} == --android-offline-362 ]]; then
  dotnet "$repo/out/managed/Metadata.dll" --android-desktop-362 input adapted "$engine" "$profile"
  cp adapted/*.dll input/
fi
if [[ -n ${UNITY_SSL_DIR:-} ]]; then
  mkdir ssl
  for lib in libcrypto.so.1.1 libssl.so.1.1; do
    ln -s "$(realpath -e "$UNITY_SSL_DIR/$lib")" "ssl/$lib"
  done
  export LD_LIBRARY_PATH="$run/ssl${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
export DOTNET_PROCESSOR_COUNT="$GOMAXPROCS" ANDROID_NDK_ROOT="$android/NDK" ANDROID_NDK_HOME="$android/NDK"
"$compiler/UnityLinker" --platform=Android --dotnetprofile=unityaot-linux \
  --dotnetruntime=il2cpp --rule-set=conservative --core-action=link --i18n=none \
  --search-directory="$profile" --search-directory="$profile/Facades" \
  --search-directory="$engine" --search-directory="$run/input" \
  --include-assembly="$engine/UnityEngine.dll" --include-assembly="$run/input/UnityEngine.UI.dll" \
  --include-assembly="$run/input/Elin.dll" --include-assembly="$run/input/Assembly-CSharp.dll" \
  --include-link-xml="$run/scene.xml" --out="$run/trim" >link.log 2>&1
for name in Elin Assembly-CSharp UnityEngine.UI UnityEngine; do test -s "trim/$name.dll"; done
echo "Linked $(find trim -name '*.dll' | wc -l) assemblies"
cpp=$(mktemp -d "${GAME_CPP_TMP:-/dev/shm}/larnneire.XXXXXXXX")
# Keep only the tables needed for offline verification. Generated game
# translation units stay in a fresh private scratch directory for this run.
trap 'rm -rf -- "$cpp"' EXIT
"$compiler/il2cpp" --convert-to-cpp --platform=Android --architecture=ARM64 \
  --generics-option=EnableFullSharingFallback --configuration=Debug --dotnetprofile=unityaot-linux \
  --directory="$run/trim" --generatedcppdir="$cpp" >convert.log 2>&1
test -s "$cpp/Data/Metadata/global-metadata.dat"
mkdir -p cpp/Data/Metadata
cp "$cpp/Data/Metadata/global-metadata.dat" cpp/Data/Metadata/
cp "$cpp"/*_CodeGen.c "$cpp/Il2CppCodeRegistration.cpp" "$cpp/Il2CppInvokerTable.cpp" cpp/
du -sh "$cpp"
dotnet "$repo/out/managed/Metadata.dll" --startup-inventory input >callbacks.json
dotnet "$repo/out/managed/Metadata.dll" --startup-inventory "$engine" >engine.json
cd "$repo"
PYTHONPATH="$TOOLS/assetpy${PYTHONPATH:+:$PYTHONPATH}" python3 -B -m scripts.game_metadata "$run" "$src/.."
if [[ ${2:-} == --android-offline-362 ]]; then
  dotnet out/managed/Metadata.dll --startup-imports "$run" > "$run/imports.json"
  python3 -B scripts/check_android_imports.py "$run/imports.json"
fi
