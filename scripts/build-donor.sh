#!/usr/bin/env bash
set -euo pipefail
umask 077
export LARNNEIRE_BACKEND=${1:-gles}
case "$LARNNEIRE_BACKEND" in auto|gles|vulkan) ;; *) echo "Expected auto, gles or vulkan" >&2; exit 2;; esac
base=$(cd "$(dirname "$0")" && pwd)
if [[ $# -le 1 ]]; then
  (cd "$base" && sha256sum --quiet -c SHA256SUMS)
  source_project="$base/Project"
  destdir="$base/out"
elif [[ $# == 3 ]]; then
  source_project=$2
  destdir=$3
else
  exit 2
fi
editor=${UNITY_EDITOR:-"$HOME/Unity/Hub/Editor/2021.3.45f2/Editor/Unity"}
[[ -x "$editor" ]] || { echo "Set UNITY_EDITOR to the Unity 2021.3.45f2 executable." >&2; exit 1; }
android="$(dirname "$editor")/Data/PlaybackEngines/AndroidPlayer"
export JAVA_HOME="${JAVA_HOME:-$android/OpenJDK}"
sdk=${ANDROID_SDK_ROOT:-"$android/SDK"}
build_tools=$(find "$sdk/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)
export PATH="$JAVA_HOME/bin:$build_tools:$PATH"
for tool in apksigner zipalign aapt2 java python3; do
  command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
mkdir -p "$destdir"
stage=$(mktemp -d "$destdir/run.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
project=$stage/Project
cp -R "$source_project" "$project"
export LARNNEIRE_OUTPUT="$stage/donor.apk"
GOMAXPROCS=${JOBS:-3}
log="$destdir/$LARNNEIRE_BACKEND.log"
: >"$log"
if ! "$editor" -batchmode -nographics -quit -projectPath "$project" -buildTarget Android \
    -job-worker-count "$GOMAXPROCS" -executeMethod Larnneire.DonorBuild.Build -logFile "$log"; then
  if grep -q 'No valid Unity Editor license found' "$log"; then
    echo 'Unity requires an activated Editor on this host.' >&2
  fi
  echo "Unity failed. Inspect $log locally." >&2
  exit 1
fi
test -s "$LARNNEIRE_OUTPUT"
apksigner verify "$LARNNEIRE_OUTPUT"
zipalign -c 4 "$LARNNEIRE_OUTPUT"
aapt2 dump badging "$LARNNEIRE_OUTPUT" > "$stage/badging"
grep -q "^package: name='io.github.ancientcatz.larnneire.donor'" "$stage/badging"
grep -qx "native-code: 'arm64-v8a'" "$stage/badging"
python3 - "$LARNNEIRE_OUTPUT" <<'PY'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as apk:
    for name in ["libmain.so", "libunity.so", "libil2cpp.so", "libLarnneireNoise.so", "libFastNoiseSIMD_CLib.so"]:
        with apk.open("lib/arm64-v8a/" + name) as stream:
            header = stream.read(20)
            if header[:6] != b"\x7fELF\x02\x01" or header[16:20] != b"\x03\0\xb7\0":
                raise SystemExit("Invalid ARM64 library: " + name)
    with apk.open("assets/bin/Data/Managed/Metadata/global-metadata.dat") as meta:
        if meta.read(4) != bytes.fromhex("af1bb1fa"):
            raise SystemExit("Missing IL2CPP metadata signature")
    with apk.open("assets/bin/Data/globalgamemanagers") as stream:
        settings = stream.read(80)
        if not any(settings[offset:].startswith(b"2021.3.45f2\0") for offset in (20, 48)):
            raise SystemExit("Unexpected player version")
    apk.getinfo("assets/licenses/FastNoiseSIMD.txt")
PY
dest="$destdir/$LARNNEIRE_BACKEND.apk"
mv "$LARNNEIRE_OUTPUT" "$dest"
sha256sum "$dest" | tee "$dest.sha256"
