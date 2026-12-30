#!/usr/bin/env bash
set -euo pipefail
source scripts/env.sh
mkdir -p out
go test ./...
go vet ./...
go build -trimpath -buildvcs=false -o out/larnneire ./cmd/larnneire
out/larnneire doctor
if [[ ${1:-} == --cli ]]; then exit 0; fi
PYTHONPATH="$TOOLS/assetpy${PYTHONPATH:+:$PYTHONPATH}" python3 -B -m unittest discover -s tests -p "test_*.py"
dotnet build managed --no-restore -c Release -o out/managed
dotnet out/managed/Metadata.dll out/managed/Metadata.dll >out/managed-self.json
python3 -c 'import json; r=json.load(open("out/managed-self.json")); assert r["Assembly"]=="Metadata" and r["Methods"]>0 and "Mono.Cecil" in r["References"]'
kotlinc android/Driver.kt tests/DriverTest.kt -include-runtime -d out/tests.jar
java -jar out/tests.jar
scripts/noise-test.sh
scripts/apk.sh
out/larnneire inspect out/larnneire.apk >out/probe.json
out/larnneire verify out/larnneire.apk out/probe.json
(cd out && sha256sum larnneire larnneire.apk > SHA256SUMS && sha256sum -c SHA256SUMS)
out/larnneire reference out/larnneire.apk >out/reference.json
python3 - <<'PY'
import hashlib, json, zipfile
with open("out/reference.json") as source:
    report = json.load(source)
probe = next(x for x in report["Components"] if x["Path"] == "lib/arm64-v8a/libprobe.so")
assert probe["Machine"] == "EM_AARCH64" and "libEGL.so" in probe["Needed"]
assert "vkGetInstanceProcAddr" in probe["Signals"]
plugin = next(x for x in report["Components"] if x["Path"] == "lib/arm64-v8a/libLarnneireNoise.so")
assert plugin["Machine"] == "EM_AARCH64"
with open("out/native-r30/noise/libLarnneireNoise.so","rb") as lib:
    assert plugin["SHA256"] == hashlib.file_digest(lib, "sha256").hexdigest()
with zipfile.ZipFile("out/larnneire.apk") as apk:
    assert b"Jordan Peck" in apk.read("assets/notices/FastNoiseSIMD")
PY
