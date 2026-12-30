# ARM64 Unity build kit

Use an activated Unity 2021.3.45f2 Linux x86-64 Editor with Android Build Support, SDK platform 33, Android build tools, Unity's NDK and OpenJDK. Bash, Python 3 and coreutils are required. This kit contains a synthetic Unity project and two stripped ARM64 noise plugins with their licenses. No game or Unity binaries are included.

From the unpacked directory, run the GLES3 build first.

    export UNITY_EDITOR="$HOME/Unity/Hub/Editor/2021.3.45f2/Editor/Unity"
    ./build.sh gles
    sha256sum -c out/gles.apk.sha256

The script checks the kit, builds a temporary project and verifies the APK. Check its exit status before using any output. Unity writes a private build log under out. A failed build can leave a previous APK in place. Use `./build.sh vulkan` for a separate system Vulkan build.

With a USB-authorized Android 13 ARM64 phone and adb on PATH, run the following commands after a successful build.

    adb install -r out/gles.apk
    adb shell am start -W -n io.github.ancientcatz.larnneire.donor/com.unity3d.player.UnityPlayerActivity
    adb logcat -s Unity:I AndroidRuntime:E

Look for the actual graphics API, "Larnneire AOT passed", "Larnneire ETC2 shader passed", and the noise grid. The AOT test covers reflection, closed generics and expression compilation. The shader swaps red and blue in two host-converted ETC2 blocks and checks the GPU readback. Each test logs failures independently. A visible grid alone is insufficient. Keep raw logs private and review any excerpts before sharing.
