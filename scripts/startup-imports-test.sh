#!/usr/bin/env bash
# Synthetic metadata test. The fake native method must never be executed.
set -euo pipefail
source scripts/env.sh
umask 077
work=$(mktemp -d "$PWD/out/startup-imports.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir "$work"/{input,trim}
profile="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data/MonoBleedingEdge/lib/mono/unityaot-linux"
cp "$profile/mscorlib.dll" "$work/trim/"
cat >"$work/Example.cs" <<'CS'
using System.Runtime.InteropServices;
public class Base {
    [DllImport("desktop")] static extern void EnableNative();
    protected void OnEnable() { EnableNative(); }
}
public class Example : Base {
    [DllImport("desktop")] static extern void AwakeNative();
    void Awake() { Check(); }
    void Check() { AwakeNative(); }
    public static void Boot() {}
}
CS
dotnet "$DOTNET_ROOT/sdk/10.0.405/Roslyn/bincore/csc.dll" -nologo -nostdlib+ -noconfig -target:library \
    -r:"$work/trim/mscorlib.dll" -out:"$work/trim/Example.dll" "$work/Example.cs"
cp "$work/trim/Example.dll" "$work/input/"
echo '<linker><assembly fullname="Example"><type fullname="Example"/></assembly></linker>' >"$work/scene.xml"
echo '{"root":[{"assemblyName":"Example","className":"Example","nameSpace":"","methodName":"Boot"}]}' >"$work/callbacks.json"
python3 - "$work" <<'PY'
import json, subprocess, sys
from pathlib import Path
root = Path(sys.argv[1])
for enabled in (True, False):
    path = root / "states.json"
    path.write_text(json.dumps([dict(assembly="Example.dll", type="Example", active=True, enabled=enabled)]))
    report = json.loads(subprocess.check_output(
        ["dotnet", "out/managed/Metadata.dll", "--startup-imports", root, path]))
    assert report["Callbacks"]["Roots"] == 1 and not report["Callbacks"]["Imports"]
    hits = {h["Entry"]: len(h["Path"]) for h in report["Scene"]["Imports"]}
    assert hits == ({"AwakeNative": 3, "EnableNative": 2} if enabled else {"AwakeNative": 3}), hits
print("Startup import paths and component state passed")
PY
