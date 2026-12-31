"""Check the private ARM64 conversion without loading the game or runtime."""
import os
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

from check_il2cpp import engine_bindings
from check_android_imports import verify


def inspect(dest):
    run = dest.parent
    verify(json.loads((run / "imports.json").read_text()))
    data = (dest / "Data/Metadata/global-metadata.dat").read_bytes()
    if data != (run / "cpp/Data/Metadata/global-metadata.dat").read_bytes():
        raise ValueError("metadata differs from verified preflight")
    engine_bindings(run / "cpp", data)
    coverage = json.loads((run / "coverage.json").read_text())
    if (coverage["sceneScripts"] != 87 or coverage["callbacks"] != 24 or
            coverage["missingScripts"] or coverage["missingCallbacks"]):
        raise ValueError("startup coverage changed")
    lib = dest / "libil2cpp.so"
    with lib.open("rb") as stream:
        header = stream.read(20)
    if header[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<HH", header, 16) != (3, 183):
        raise ValueError("expected AArch64 shared object")

    def elf(option):
        return subprocess.check_output(["readelf", "-W", option, str(lib)], text=True)

    exports = {cols[7] for line in elf("--dyn-syms").splitlines()
               if len(cols := line.split()) >= 8 and cols[3] == "FUNC" and cols[6] != "UND"}
    for api in ("init", "shutdown", "domain_get", "class_from_name", "runtime_invoke",
                "method_get_param_count", "set_data_dir"):
        if "il2cpp_" + api not in exports:
            raise ValueError("missing IL2CPP export " + api)
    dependencies = sorted(re.findall(r"\(NEEDED\).*?\[(.*?)\]", elf("-d")))
    if dependencies != ["libc.so", "libdl.so", "liblog.so", "libm.so"]:
        raise ValueError("review native dependencies")
    stubs = Path(os.environ["NDK"]) / "toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/lib/aarch64-linux-android/33"
    required = {c[7] for line in elf("--dyn-syms").splitlines()
                if len(c := line.split()) >= 8 and c[4] == "GLOBAL" and c[6] == "UND"}
    supplied = set()
    for name in dependencies:
        symbols = subprocess.check_output(["readelf", "-W", "--dyn-syms", str(stubs / name)], text=True)
        for line in symbols.splitlines():
            c = line.split()
            if len(c) < 8 or c[4] not in ("GLOBAL", "WEAK") or c[6] == "UND":
                continue
            supplied.add(c[7].replace("@@", "@"))
            if "@@" in c[7]:
                supplied.add(c[7].split("@@")[0])
    if not required or required - supplied:
        raise ValueError("unresolved API 33 imports: " + str(sorted(required - supplied)))
    build = re.search(r"Build ID: ([0-9a-f]+)", elf("-n"))
    if not build or not (dest / "Data/Resources/mscorlib.dll-resources.dat").stat().st_size:
        raise ValueError("missing build ID or runtime resources")
    return dict(abi="arm64-v8a", buildId=build[1], dependencies=dependencies,
                libraryBytes=lib.stat().st_size, metadataSHA256=hashlib.sha256(data).hexdigest(),
                api33Imports=len(required), coverage=coverage)


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1]).resolve()), indent=2))
