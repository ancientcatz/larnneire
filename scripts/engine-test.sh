#!/usr/bin/env bash
# Exercise the offline metadata reader on matching and mismatched player modules.
set -euo pipefail
source scripts/env.sh
players="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data/PlaybackEngines"
desktop="$players/LinuxStandaloneSupport/Variations/mono/Managed"
android="$players/AndroidPlayer/Variations/il2cpp/Managed"
work=$(mktemp -d "$PWD/out/engine.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
dotnet build managed --no-restore -c Release -o out/managed
audit=(dotnet out/managed/Metadata.dll)
"${audit[@]}" --engine-api "$desktop" "$desktop" > "$work/self.json"
mkdir "$work/input"
cat >"$work/Input.cs" <<'CS'
public static class InputCheck {
    public static bool Read(string name) => UnityEngine.Input.IsJoystickPreconfigured(name);
    public static string Product() => UnityEngine.Application.productName;
}
CS
dotnet "$DOTNET_ROOT/sdk/10.0.405/Roslyn/bincore/csc.dll" -nologo -noconfig -nostdlib+ \
  -target:library -r:"$players/../MonoBleedingEdge/lib/mono/unityaot-linux/mscorlib.dll" \
  -r:"$desktop/UnityEngine.CoreModule.dll" -r:"$desktop/UnityEngine.InputLegacyModule.dll" \
  -out:"$work/input/InputCheck.dll" "$work/Input.cs"
"${audit[@]}" --engine-refs "$desktop" "$work/input" > "$work/desktop.json"
status=0
"${audit[@]}" --engine-refs "$android" "$work/input" > "$work/android.json" || status=$?
test "$status" = 2
python3 - "$work/android.json" <<'PY'
import json, sys
report = json.load(open(sys.argv[1]))
assert report["Issues"] == 1 and "Input::IsJoystickPreconfigured" in report["Findings"][0], report
print("Desktop control passed and Android-only mismatch detected")
PY
