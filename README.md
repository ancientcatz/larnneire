# Larnneire

Larnneire is a Linux toolchain for bringing a PC copy of Elin to ARM64 Android. The first target is the Redmi 10C with Android 13, an Adreno 610 and 4 GB of RAM.

**Elin is not playable yet.** The CLI can inspect a local installation, check its files and report compatibility information. The diagnostics APK tests graphics and native code. The separate [stable integration](https://github.com/ancientcatz/larnneire/blob/docs/android-offline-362.md) builds a private ARM64 test package from local inputs. Device startup remains unverified.

## Try the CLI

On Linux x86-64, install Bash, curl, Git, GNU tar, gzip and CA certificates. Run these commands from the repository root.

    scripts/setup.sh --cli
    scripts/check.sh --cli
    out/larnneire doctor

Close the game before inspecting it. Save the report outside the game directory.

    GAME="$HOME/Games/Elin"
    out/larnneire inspect "$GAME" > out/elin.json
    out/larnneire verify "$GAME" out/elin.json

## Development

[Build instructions](https://github.com/ancientcatz/larnneire/blob/docs/building.md) cover the Android SDK, NDK r30, managed tools and local tests. See the [progress report and roadmap](https://github.com/ancientcatz/larnneire/tree/docs) for device results and the remaining Unity work.

Use your own legally obtained game files. Keep game data, Unity binaries, signing keys and private reports out of Git. The repository contains no game or Unity runtime.

Original code is available under the [MIT license](LICENSE). Third-party components retain their own licenses. This is an independent project.
