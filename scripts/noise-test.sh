#!/usr/bin/env bash
set -euo pipefail
source scripts/env.sh
cmake -S native/noise -B out/noise-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build out/noise-host --parallel "$GOMAXPROCS"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
python3 scripts/palettes.py "$stage"
dotnet build tests/noise -c Release -o out/noise-host
dotnet out/noise-host/NoiseTest.dll "$stage"
# Run the full local PC collection path with synthetic managed inputs.
if [[ -x out/larnneire && -f out/managed/Metadata.dll ]]; then
  dotnet out/managed/Metadata.dll --aot out/noise-host NoiseTest > out/noise-host/aot.json
  if dotnet out/managed/Metadata.dll --aot out/noise-host Absent > /dev/null; then
    echo 'Missing AOT root accepted' >&2
    exit 1
  fi
  data="$stage/Elin_Data"
  mkdir -p "$data/Managed"
  printf '\0%.0s' {1..20} > "$data/globalgamemanagers"
  cp out/noise-host/NoiseTest.dll "$data/Managed/Elin.dll"
  cp out/noise-host/NoiseTest.dll "$data/Managed/Secondary.dll"
  python3 scripts/pc-report.py "$stage" > out/noise-host/pc.json
  python3 - <<'PY'
import json
with open("out/noise-host/aot.json") as source:
    audit = json.load(source)
module, = audit["Modules"]
assert module["Name"] == "NoiseTest" and "System.Runtime" in audit["Missing"]
assert module["NativeDeclarations"]["Unrelated"] == 1
assert module["CandidateCallSites"]["activation"] >= 1
assert "local-native Declarations.NeverInvoke -> Declarations.IgnoreMe" in module["CandidateCallers"]
with open("out/noise-host/pc.json") as source:
    report = json.load(source)
assert report["Installation"]["Backend"] == "Mono candidate"
imports = report["Assemblies"][0]["NoiseImports"]
with open("profiles/noise-imports.json") as source:
    signatures = json.load(source)["signatures"]
fixture, = [x for x in imports if x["EntryPoint"] == "FixtureGrid"]
assert len(imports) == len(signatures) + 1
assert {x["EntryPoint"]: [x["Result"], *[p["Type"] for p in x["Parameters"]]]
        for x in imports if x != fixture} == signatures
assert [p["Type"] for p in fixture["Parameters"]] == ["System.Int32", "System.Single[]"]
assert report["OtherNoiseBindings"] == [{"File": "Secondary.dll", "NoiseImports": imports}]
assert report["UnreadableDLLs"] == 0
PY
fi
