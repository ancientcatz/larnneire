#!/usr/bin/env bash
# Compile-only API check. Does not open the editor, import assets or run IL2CPP.
set -euo pipefail
source scripts/env.sh
data="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data"
android="$data/PlaybackEngines/AndroidPlayer"
mkdir -p out/donor-api
csc="$DOTNET_ROOT/sdk/10.0.405/Roslyn/bincore/csc.dll"
compile() {
  local refs=$1 output=$2
  shift 2
  local args=()
  for module in CoreModule IMGUIModule JSONSerializeModule; do
    args+=("-r:$refs/UnityEngine.$module.dll")
  done
  dotnet "$csc" -nologo -noconfig -nostdlib+ -target:library -langversion:9.0 \
    -r:"$data/NetStandard/compat/2.1.0/shims/netfx/mscorlib.dll" -r:"$data/NetStandard/ref/2.1.0/netstandard.dll" "${args[@]}" -out:"out/donor-api/$output.dll" "$@"
}
compile "$android/Variations/il2cpp/Managed" Android donor/Assets/*.cs
compile "$data/Managed/UnityEngine" Editor -r:"$data/Managed/UnityEngine/UnityEditor.CoreModule.dll" \
  -r:out/donor-api/Android.dll donor/Assets/Editor/*.cs
