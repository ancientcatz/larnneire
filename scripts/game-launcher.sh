#!/usr/bin/env bash
set -euo pipefail
source scripts/env.sh
work=${1:?scratch directory required}
player="$(dirname "${UNITY_EDITOR:-$TOOLS/unity/Editor/Unity}")/Data/PlaybackEngines/AndroidPlayer"
release="$player/Variations/il2cpp/Release"
platform="$TOOLS/android-33-ext5/android.jar"
jar="$release/Classes/classes.jar"
mkdir -p "$work/classes"
for file in android/player/*.java android/player/AndroidManifest.xml; do
  sed -e 's/larnneire\.donor/larnneire.stable/g' \
      -e 's/Larnneire Donor/Larnneire Stable/' \
      -e 's/versionCode="4"/versionCode="36201"/;s/versionName="0.4.0"/versionName="0.23.362.1"/' \
      -e 's/Start Unity test/Start stable integration/' \
      -e 's/Synthetic scene only./Experimental offline build./' \
      -e 's/Larnneire Unity 0.4/Larnneire Stable 0.23.362.1/' \
      -e 's/startActivity(new Intent(this, Player.class));/Content.start(this, start, report);/' \
      "$file" > "$work/${file##*/}"
done
grep -Fq 'Content.start(this, start, report);' "$work/Report.java"
"$player/OpenJDK/bin/javac" --release 8 -cp "$platform:$jar" -d "$work/classes" \
  "$player/Source/com/unity3d/player/UnityPlayerActivity.java" "$work"/*.java android/game/Content.java
"$player/OpenJDK/bin/jar" cf "$work/activity.jar" -C "$work/classes" .
d8 --release --lib "$platform" --min-api 33 --output "$work" "$jar" "$work/activity.jar"
aapt2 compile --dir "$player/Apk/res" -o "$work/res.zip"
aapt2 link -I "$platform" --manifest "$work/AndroidManifest.xml" -o "$work/base.apk" "$work/res.zip"
