#!/usr/bin/env bash
set -euo pipefail
source scripts/env.sh
cmake -S android -B out/native-r30 -G Ninja -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_PLATFORM=android-33 -DANDROID_ABI=arm64-v8a -DCMAKE_BUILD_TYPE=Release
cmake --build out/native-r30 --parallel "$GOMAXPROCS" --target probe main_hook LarnneireNoise FastNoiseSIMD_CLib
python3 -B scripts/noise_abi.py --elf --nm "$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-nm" \
    out/native-r30/noise/libFastNoiseSIMD_CLib.so
