#!/usr/bin/env bash
set -euo pipefail
umask 077
source scripts/env.sh
bash scripts/native.sh
platform="$TOOLS/android-33-ext5/android.jar"
kotlinc android/*.kt -classpath "$platform" -jvm-target 1.8 -d out/app.jar
stage=$(mktemp -d "$PWD/out/package.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
lib="$stage/lib/arm64-v8a"
mkdir -p "$lib" "$stage/assets/notices"
cp out/native-r30/noise/libLarnneireNoise.so "$lib/"
cp "$TOOLS/FastNoiseSIMD/LICENSE" "$stage/assets/notices/FastNoiseSIMD"
cp out/native-r30/libprobe.so out/native-r30/adreno/src/hook/lib{main_hook,hook_impl}.so "$lib/"
cp "$TOOLS/adreno/LICENSE" "$stage/assets/notices/AdrenoTools"
cp "$TOOLS/adreno/lib/linkernsbypass/LICENSE" "$stage/assets/notices/namespace"
cp "$TOOLS/kotlinc/license/"{LICENSE,NOTICE}.txt "$stage/assets/notices/"
cp "$NDK/NOTICE"* "$stage/assets/notices/"
cp LICENSE "$stage/assets/notices/Larnneire"
d8 --release --min-api 33 --lib "$platform" --output "$stage" out/app.jar "$TOOLS/kotlinc/lib/kotlin-stdlib.jar"
aapt2 link -I "$platform" --manifest android/AndroidManifest.xml -o "$stage/base.apk"
(cd "$stage"; zip -qrX base.apk classes.dex lib assets)
zipalign -f 4 "$stage/base.apk" "$stage/aligned.apk"
if [[ -z ${KEYSTORE:-} ]]; then
  KEYSTORE="$TOOLS/debug.keystore"
  export SIGN_PASS=android
  if [[ ! -f $KEYSTORE ]]; then
    keytool -genkeypair -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 3650 \
      -keystore "$KEYSTORE" -storepass:env SIGN_PASS -dname "CN=Android Debug"
  fi
fi
: "${SIGN_PASS:?Set the keystore password via SIGN_PASS}"
apksigner sign --ks "$KEYSTORE" --ks-pass env:SIGN_PASS --out out/larnneire.apk "$stage/aligned.apk"
apksigner verify --verbose --print-certs out/larnneire.apk
zipalign -c 4 out/larnneire.apk
aapt2 dump badging out/larnneire.apk | grep -E "^(package|native-code|launchable-activity|sdkVersion|targetSdkVersion)"
sha256sum out/larnneire.apk > out/larnneire.apk.sha256
