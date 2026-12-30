"""Check the synthetic ARM64 build in place. No DLLs or ELF files are executed."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import struct
import subprocess
import sys


def metadata(data, assembly):
    if len(data) < 256 or struct.unpack_from("<III", data) != (0xfab11baf, 31, 256):
        raise ValueError("expected Unity 2021.3.45f2 metadata v31")
    for offset, size in struct.iter_unpack("<II", data[8:256]):
        if size and (offset < 256 or offset + size > len(data)):
            raise ValueError("invalid metadata table bounds")
    start, size = struct.unpack_from("<II", data, 24)
    strings = set(bytes(data[start:start+size]).split(b"\0"))
    required = {assembly.encode() + b".dll", b"AotSmoke", b"Verify", b"Sample",
                b"get_Value", b"set_Value", b"Identity", b"mscorlib.dll"}
    if assembly == "Android":
        required.update((b"ProbeScene", b"MobileTexture", b"NoiseSmoke", b"Start"))
    if not required <= strings:
        raise ValueError("missing fixture metadata " + str(required - strings))


def invokers(module, table, names):
    def entries(text, key):
        pattern = r"\b" + key + r"\[(\d+)\]\s*=\s*\{([^{}]*)\};"
        match = re.search(pattern, text)
        if not match:
            raise ValueError("missing generated table " + key)
        values = [x.strip() for x in match[2].strip().rstrip(",").split(",")]
        if len(values) != int(match[1]):
            raise ValueError("wrong table length " + key)
        return values

    pointers = entries(module, "s_methodPointers")
    indices = entries(module, "s_InvokerIndices")
    functions = entries(table, "g_Il2CppInvokerPointers")
    if len(pointers) != len(indices):
        raise ValueError("inconsistent method and invoker tables")
    for name in names:
        slots = [i for i, ptr in enumerate(pointers) if ptr.startswith(name + "_m")]
        if len(slots) != 1:
            raise ValueError("missing or ambiguous method " + name)
        index = int(indices[slots[0]])
        if not 0 <= index < len(functions) or not functions[index].startswith("RuntimeInvoker_"):
            raise ValueError("unavailable runtime invoker " + name)


def inspect(root, assembly, readelf):
    lib = root / "libil2cpp.so"
    data = root / "cpp/Data"
    meta = data / "Metadata/global-metadata.dat"
    metadata(meta.read_bytes(), assembly)
    with lib.open("rb") as f:
        hdr = f.read(20)
    if hdr[:6] != b"\x7fELF\x02\x01" or hdr[16:] != b"\x03\0\xb7\0":
        raise ValueError("expected an ARM64 shared library")
    symbols = subprocess.check_output([readelf, "-W", "--dyn-syms", str(lib)], text=True)
    exports = {cols[7] for line in symbols.splitlines() if len(cols := line.split()) >= 8
               and cols[3] == "FUNC" and cols[6] != "UND"}
    needed = {"il2cpp_init", "il2cpp_shutdown", "il2cpp_runtime_invoke",
              "il2cpp_domain_get", "il2cpp_class_from_name", "il2cpp_set_data_dir"}
    if not needed <= exports:
        raise ValueError("missing runtime exports " + str(needed - exports))
    dynamic = subprocess.check_output([readelf, "-W", "-d", str(lib)], text=True)
    deps = sorted(line.split("[")[1].split("]")[0] for line in dynamic.splitlines()
                  if "(NEEDED)" in line)
    if not deps or any("/" in name or not name.endswith(".so") for name in deps):
        raise ValueError("unexpected ELF dependencies")
    methods = ["AotSmoke_Verify", "Sample_get_Value", "Sample_set_Value"]
    if assembly == "Android":
        methods += ["ProbeScene_Start", "MobileTexture_Verify", "NoiseSmoke_Verify"]
    cpp = (root / "cpp" / (assembly + ".cpp")).read_text()
    if any(name + "_m" not in cpp for name in methods):
        raise ValueError("missing generated method")
    calls = ["AotSmoke_Verify"]
    if assembly == "Android":
        calls.extend(["Noise_Sample", "Noise_Digest", "NoiseSmoke_Verify"])
    invokers((root / "cpp" / (assembly + "_CodeGen.c")).read_text(),
             (root / "cpp/Il2CppInvokerTable.cpp").read_text(), calls)
    files = [lib, meta, data / "Resources/mscorlib.dll-resources.dat"]
    for path in files[1:]:
        if (root / path.relative_to(root / "cpp")).read_bytes() != path.read_bytes():
            raise ValueError("staged metadata or resources differ from generated data")
    hashes = {}
    for path in files:
        with path.open("rb") as stream:
            hashes[str(path.relative_to(root))] = hashlib.file_digest(stream, "sha256").hexdigest()
    return dict(assembly=assembly, abi="arm64-v8a", metadataVersion=31, dependencies=deps,
                methods=methods, sha256=hashes)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("assembly", choices=["Smoke", "Android"])
    cli.add_argument("--readelf", default="readelf")
    args = cli.parse_args()
    try:
        print(json.dumps(inspect(args.root, args.assembly, args.readelf), indent=2))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"IL2CPP validation failed. {exc}")
