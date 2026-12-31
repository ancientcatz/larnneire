#!/usr/bin/env bash
# Build only synthetic data. Run from the repository root.
set -euo pipefail
umask 077
source scripts/env.sh
export LARNNEIRE_BACKEND=${1:-auto}
case "$LARNNEIRE_BACKEND" in
  auto|gles|vulkan|kit) ;;
  *) echo "Usage: scripts/donor.sh [auto|gles|vulkan|kit]" >&2; exit 2 ;;
esac
editor=${UNITY_EDITOR:-"$TOOLS/unity/Editor/Unity"}
[[ -x $editor ]] || { echo 'Set UNITY_EDITOR to the Unity 2021.3.45f2 Linux executable.' >&2; exit 1; }
scripts/compile-donor.sh
scripts/native.sh
python3 scripts/palettes.py out/palettes
mkdir -p out/donor
stage=$(mktemp -d "$PWD/out/donor/build.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
project=$stage/Project
mkdir -p "$project/Assets/Resources" "$project/Assets/Editor" "$project/Packages" "$project/ProjectSettings"
cp donor/Assets/Resources/*.shader "$project/Assets/Resources/"
PYTHONPATH="$TOOLS/assetpy${PYTHONPATH:+:$PYTHONPATH}" python3 -B scripts/donor-texture.py "$project/Assets/Resources/CheckBlocks.bytes"
mkdir "$project/Assets/Runtime"
cp donor/Assets/*.cs donor/Android.asmdef "$project/Assets/Runtime/"
cp donor/Assets/Editor/*.cs "$project/Assets/Editor/"
cp donor/Packages/manifest.json "$project/Packages/"
cp donor/ProjectSettings/ProjectVersion.txt "$project/ProjectSettings/"
mkdir -p "$project/Assets/Plugins/Android/arm64-v8a" "$project/Assets/StreamingAssets/licenses"
llvm="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
plugins="$project/Assets/Plugins/Android/arm64-v8a"
for lib in libLarnneireNoise.so libFastNoiseSIMD_CLib.so; do
  "$llvm/llvm-strip" --strip-unneeded -o "$plugins/$lib" "out/native-r30/noise/$lib"
done
python3 -B scripts/noise_abi.py --elf --nm "$llvm/llvm-nm" "$plugins/libFastNoiseSIMD_CLib.so"
cp "$TOOLS/FastNoiseSIMD/LICENSE" "$project/Assets/StreamingAssets/licenses/FastNoiseSIMD.txt"
cp LICENSE "$project/Assets/StreamingAssets/licenses/Larnneire.txt"
if [[ $LARNNEIRE_BACKEND == kit ]]; then
  cp scripts/build-donor.sh "$stage/build.sh"
  cp donor/KIT.md "$stage/README.md"
  (
    cd "$stage"
    find Project build.sh README.md -type f -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
    tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner --mode='u+rwX,go+rX' \
        --transform='s,^,larnneire-donor/,' -cf ../donor-kit.tar Project build.sh README.md SHA256SUMS
  )
  (cd out/donor && sha256sum donor-kit.tar | tee donor-kit.tar.sha256)
else
  UNITY_EDITOR="$editor" scripts/build-donor.sh "$LARNNEIRE_BACKEND" "$project" "$PWD/out/donor"
fi
