#!/usr/bin/env bash
# Private Unity runtime experiment. Never copy the serialized-component fixture.
set -euo pipefail
umask 077
source scripts/env.sh
[[ $# == 1 ]] || { echo "Usage: $0 DONOR_BUILD_DIRECTORY" >&2; exit 2; }
build=$(realpath "$1")
[[ $build == "$PWD"/out/il2cpp/donor/build.* ]] || exit 2
export PYTHONPATH="$TOOLS/assetpy${PYTHONPATH:+:$PYTHONPATH}"
work=$(mktemp -d "$PWD/out/attach.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
python3 -B scripts/check_expressions.py "$build"
python3 -B scripts/startup_fixture.py "$build" "$work/scene" --attach
scripts/gles-test.sh "$work/scene"
scripts/stage-player.sh "$build" | tee "$work/stage.log"
stage=$(sed -n 's/^Private inputs staged in //p' "$work/stage.log")
[[ $stage == "$PWD"/out/player.* ]]
(cd "$stage" && sha256sum -c --quiet SHA256SUMS)
cp "$stage/resources.ap_" "$work/base.apk"
cp -R "$stage"/{lib,assets,classes.dex} "$work/"
for name in globalgamemanagers globalgamemanagers.assets level0 resources.assets \
            ScriptingAssemblies.json RuntimeInitializeOnLoads.json boot.config unity_app_guid; do
    cp "$work/scene/$name" "$work/assets/bin/Data/"
done
(cd "$work" && zip -q -0 -r base.apk classes.dex lib assets)
zipalign -p -f 4 "$work/base.apk" "$work/aligned.apk"
export SIGN_PASS=android
apk="$work/signed.apk"
apksigner sign --ks "$TOOLS/debug.keystore" --ks-pass env:SIGN_PASS --out "$apk" "$work/aligned.apk"
apksigner verify "$apk"
zipalign -c -p 4 "$apk"
python3 -B scripts/unity_report.py "$apk"
python3 -B - "$apk" <<'PY'
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED
import sys
with ZipFile(sys.argv[1]) as archive:
    for name in archive.namelist():
        if name.startswith(("assets/", "lib/")) and not name.endswith("/"):
            path = Path(sys.argv[1]).parent / name
            if archive.getinfo(name).compress_type != ZIP_STORED or archive.read(name) != path.read_bytes():
                sys.exit("Unexpected packaged input " + name)
    dex = archive.read("classes.dex")
    for cls in ("Player", "Report"):
        if f"Lio/github/ancientcatz/larnneire/donor/{cls};".encode() not in dex:
            sys.exit("Missing " + cls)
PY
mv "$apk" out/larnneire-unity-probe-0.4.apk
sha256sum out/larnneire-unity-probe-0.4.apk | tee out/larnneire-unity-probe-0.4.apk.sha256
