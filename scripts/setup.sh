#!/usr/bin/env bash
# Linux x86_64. Use only after reviewing Google Android SDK/NDK terms.
set -euo pipefail
source scripts/env.sh
[[ $(uname -sm) == "Linux x86_64" ]] || { echo "Expected Linux x86_64"; exit 1; }
mkdir -p "$TOOLS"
install_archive() {
  local url=$1 digest=$2 marker=$3 archive="$TOOLS/${1##*/}"
  if [[ ! -f $archive ]]; then
    curl --proto '=https' --proto-redir '=https' --retry 3 -fsSL "$url" -o "$archive.part"
    mv "$archive.part" "$archive"
  fi
  echo "$digest  $archive" | sha256sum -c -
  if [[ ! -e "$TOOLS/$marker" ]]; then
    case "$archive" in
      *.zip) unzip -qo "$archive" -d "$TOOLS" ;;
      *.tar.gz) tar -xzf "$archive" -C "$TOOLS" ;;
    esac
    test -e "$TOOLS/$marker"
  fi
}
install_archive https://dl.google.com/go/go1.27.5.linux-amd64.tar.gz 174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91 go/bin/go
go mod download
go mod verify
if [[ ${1:-} == --cli ]]; then exit 0; fi
base=https://dl.google.com/android/repository
install_archive "$base/platform-33-ext5_r01.zip" 3d6189a18d0cebd4e518b8728de0e6b940d95c96b57316769dd56ee2d1708d10 android-33-ext5/android.jar
install_archive "$base/build-tools_r33.0.2-linux.zip" ff19ccbe3a5098b5dd10722063ebcd40218a30d23b50133e386fc39ea5240e79 android-13/d8
install_archive "$base/platform-tools_r37.0.4-linux.zip" dc3b78d8707b2163a510bc6a4715315e7735df71282d5112544fceeb96ad9ec8 platform-tools/adb
install_archive "$base/android-ndk-r30-linux.zip" 753611f410d002cfcd3f3dc2ef49aad532089d3180b436c060a90bf0fcb64df2 android-ndk-r30/build/cmake/android.toolchain.cmake
install_archive https://github.com/JetBrains/kotlin/releases/download/v2.2.21/kotlin-compiler-2.2.21.zip a623871f1cd9c938946948b70ef9170879f0758043885bbd30c32f024e511714 kotlinc/bin/kotlinc
if [[ ! -x "$TOOLS/buildpy/bin/ninja" || ! -x "$TOOLS/buildpy/cmake/data/bin/cmake" ]]; then
  python3 -m pip install --only-binary=:all: --require-hashes --target "$TOOLS/buildpy" -r scripts/tools.txt
fi
pin=8fae8ce254dfc1344527e05301e43f37dea2df80
if [[ ! -d "$TOOLS/adreno" ]]; then
  git clone --no-checkout https://github.com/bylaws/libadrenotools.git "$TOOLS/adreno"
  git -C "$TOOLS/adreno" checkout --detach "$pin"
  git -C "$TOOLS/adreno" submodule update --init
fi
[[ $(git -C "$TOOLS/adreno" rev-parse HEAD) == "$pin" ]]
[[ $(git -C "$TOOLS/adreno/lib/linkernsbypass" rev-parse HEAD) == aa3975893d83ef1bc84c321ec60c65fbf1287887 ]]
[[ -z $(git -C "$TOOLS/adreno" status --porcelain) ]]
sdk=dotnet-sdk-10.0.405-linux-x64.tar.gz
if [[ ! -f "$TOOLS/$sdk" ]]; then
  curl --proto '=https' --proto-redir '=https' --retry 3 -fsSL "https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.405/$sdk" -o "$TOOLS/$sdk.part"
  mv "$TOOLS/$sdk.part" "$TOOLS/$sdk"
fi
echo "04194d97c08e371b9a91fa0617ad23dc6b228d3f7c776201c01af1433d569f95f3f30c88c6617c3bbc70f54eb8b4c4333a8b02bdb3ec80fb684dce54e2a37da5  $TOOLS/$sdk" | sha512sum -c -
if [[ ! -x "$DOTNET_ROOT/dotnet" ]]; then
  mkdir -p "$DOTNET_ROOT"
  tar -xzf "$TOOLS/$sdk" -C "$DOTNET_ROOT"
fi
dotnet restore managed --locked-mode

noise_pin=19dc220fba7500d3910cb18f22195b49f4d944cf
if [[ ! -d "$TOOLS/FastNoiseSIMD" ]]; then
  git clone --no-checkout https://github.com/Auburn/FastNoiseSIMD.git "$TOOLS/FastNoiseSIMD"
  git -C "$TOOLS/FastNoiseSIMD" checkout --detach "$noise_pin"
fi
[[ $(git -C "$TOOLS/FastNoiseSIMD" rev-parse HEAD) == "$noise_pin" ]]
[[ -z $(git -C "$TOOLS/FastNoiseSIMD" status --porcelain) ]]
