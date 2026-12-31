#!/usr/bin/env bash
# Host Mesa test using the same GLES 3 probe as the Android diagnostic APK.
set -euo pipefail
source scripts/env.sh
mkdir -p out/gles
work=$(mktemp -d "$PWD/out/gles/test.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
export PYTHONPATH="$TOOLS/assetpy${PYTHONPATH:+:$PYTHONPATH}"
python3 -B scripts/donor-texture.py "$work/blocks"
# Expose only Khronos headers, leaving host libc headers untouched.
for dir in EGL GLES3 KHR; do
  ln -s "$NDK/toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/include/$dir" "$work/$dir"
done
g++ -std=c++20 -Wall -Wextra -Iandroid -I"$work" tests/gles.cpp \
  -l:libEGL.so.1 -l:libGL.so.1 -o "$work/test"
MESA_SHADER_CACHE_DISABLE=true EGL_PLATFORM=surfaceless LIBGL_ALWAYS_SOFTWARE=1 timeout 30 "$work/test" "$work/blocks"

if [[ $# == 1 ]]; then
  python3 -B scripts/probe_shader.py "$1" "$work"
  MESA_SHADER_CACHE_DISABLE=true EGL_PLATFORM=surfaceless LIBGL_ALWAYS_SOFTWARE=1 \
    timeout 30 "$work/test" "$work/blocks" "$work/probe.vert" "$work/probe.frag"
fi
