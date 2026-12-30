#!/usr/bin/env bash
# Host-only software Vulkan test. Requires Mesa Lavapipe and Vulkan headers.
set -euo pipefail
source scripts/env.sh
mkdir -p out/vulkan
for stage in vert frag; do
  "$NDK/shader-tools/linux-x86_64/glslc" --target-env=vulkan1.1 -mfmt=c \
    "android/vulkan/grid.$stage" -o "out/vulkan/grid.$stage.inc"
done
g++ -std=c++20 -Iandroid -Iout/vulkan tests/vulkan.cpp -ldl -o out/vulkan/test
if [[ -z ${VK_DRIVER_FILES:-} ]]; then
  files=(/usr/share/vulkan/icd.d/lvp*.json)
  export VK_DRIVER_FILES=${files[0]}
fi
test -f "$VK_DRIVER_FILES"
timeout 30 out/vulkan/test
