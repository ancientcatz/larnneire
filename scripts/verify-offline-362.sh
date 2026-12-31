#!/usr/bin/env bash
# Verify the Android staging delta without executing the game.
set -euo pipefail
umask 077
source scripts/env.sh
[[ $# == 3 ]] || { echo "Usage: $0 BASELINE_RUN OFFLINE_RUN PC_MANAGED_DIRECTORY" >&2; exit 2; }
before=$(realpath "$1")
after=$(realpath "$2")
source_dir=$(realpath "$3")
[[ $before != "$after" ]]
work=$(mktemp -d "$PWD/out/offline.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
tool=(dotnet out/managed/Metadata.dll)
for dll in Plugins.BaseCore Heathen.Steamworks Elin; do
  cmp "$source_dir/$dll.dll" "$before/input/$dll.dll"
  cmp "$after/adapted/$dll.dll" "$after/input/$dll.dll"
  if cmp -s "$before/input/$dll.dll" "$after/input/$dll.dll"; then exit 1; fi
done
# Reapplying the profile to already changed inputs must fail before writing.
data="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data"
if "${tool[@]}" --android-desktop-362 "$after/input" "$work/repeated" \
    "$data/PlaybackEngines/AndroidPlayer/Variations/il2cpp/Managed" \
    "$data/MonoBleedingEdge/lib/mono/unityaot-linux" 2>"$work/rejection"; then exit 1; fi
grep -q 'Unsupported input' "$work/rejection"
test ! -e "$work/repeated"
"${tool[@]}" --startup-imports "$before" >"$work/before.json"
"${tool[@]}" --startup-imports "$after" >"$work/after.json"
python3 -B scripts/check_android_imports.py "$work/after.json"
python3 - "$work" <<'PY'
import json
from pathlib import Path
import sys
before, after = (json.loads((Path(sys.argv[1]) / (tag + ".json")).read_text())
                 for tag in ("before", "after"))
def imports(report):
    return {(x["Library"].lower(), x["Entry"]) for x in report["Scene"]["Imports"]}
old, new = imports(before), imports(after)
desktop = {"user32.dll", "shell32.dll", "kernel32.dll", "steam_api64"}
if not desktop <= {lib for lib, entry in old}:
    sys.exit("baseline lacks expected desktop imports")
if new != {(lib, entry) for lib, entry in old if lib not in desktop}:
    sys.exit("unexpected change to other native references")
print("Offline startup delta verified against stable baseline")
PY
"${tool[@]}" "$after/trim/Plugins.NoiseSystem.dll" >"$work/noise.json"
python3 -B scripts/noise_abi.py --linked "$work/noise.json"
