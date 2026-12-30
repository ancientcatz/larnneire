# Source from the repository root
export TOOLS="${TOOLS:-$PWD/.local}"
export PATH="$TOOLS/go/bin:$TOOLS/kotlinc/bin:$TOOLS/android-13:$TOOLS/platform-tools:$TOOLS/buildpy/cmake/data/bin:$TOOLS/buildpy/bin:$PATH"
export GOCACHE="$TOOLS/gocache" GOPATH="$TOOLS/gopath" GOTOOLCHAIN=local
export GOMAXPROCS="${JOBS:-3}"
export NDK="$TOOLS/android-ndk-r30"
export DOTNET_ROOT="$TOOLS/dotnet" DOTNET_CLI_HOME="$TOOLS/dotnethome" NUGET_PACKAGES="$TOOLS/nuget"
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 PATH="$TOOLS/dotnet:$PATH"
