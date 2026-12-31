"""Verify shared LightLambda code and runtime invokers in Unity 2021.3.45f2 output."""
from pathlib import Path
import re
import sys
import struct


def sharing_types(data):
    """Runtime::Init locates the marker classes in the generated image."""
    if len(data) < 256 or struct.unpack_from("<II", data) != (0xfab11baf, 31):
        raise ValueError("expected v31 metadata")
    strings, length = struct.unpack_from("<II", data, 24)
    types, size = struct.unpack_from("<II", data, 160)
    images, span = struct.unpack_from("<II", data, 168)
    if (size % 88 or span % 40 or strings + length > len(data) or
            images + span > len(data) or types + size > len(data)):
        raise ValueError("invalid metadata bounds")

    def name(offset):
        end = data.find(b"\0", strings + offset, strings + length)
        if end < 0:
            raise ValueError("invalid metadata name")
        return bytes(data[strings + offset:end])

    required = {b"__Il2CppFullySharedGenericType", b"__Il2CppFullySharedGenericStructType"}
    for pos in range(images, images + span, 40):
        image, _, first, count = struct.unpack_from("<4I", data, pos)
        if name(image) != b"__Generated":
            continue
        if first + count > size // 88:
            raise ValueError("invalid generated type range")
        for index in range(first, first + count):
            cls, ns = struct.unpack_from("<II", data, types + 88 * index)
            if name(ns) == b"Unity.IL2CPP.Metadata":
                required.discard(name(cls))
    if required:
        raise ValueError("missing full sharing metadata markers")


def entries(text, name):
    match = re.search(r"\b" + name + r"\[(\d+)\]\s*=\s*\{([^{}]*)\};", text)
    if not match:
        raise ValueError("missing " + name)
    rows = [s.strip() for s in match[2].strip().rstrip(",").split(",")]
    if len(rows) != int(match[1]):
        raise ValueError("wrong entry count in " + name)
    return rows


def check(pointers, methods, invokers):
    code = entries(pointers, "g_Il2CppGenericMethodPointers")
    functions = entries(invokers, "g_Il2CppInvokerPointers")
    slots = {}
    for pointer, invoker in re.findall(r"\{\s*\d+,\s*(\d+),\s*(-?\d+),\s*-?\d+\s*\}", methods):
        slots.setdefault(int(pointer), set()).add(int(invoker))
    for method in ("MakeRun1", "Run1", "MakeRunVoid2", "RunVoid2"):
        prefix = "&LightLambda_" + method + "_TisIl2CppFullySharedGenericAny_TisIl2CppFullySharedGenericAny_m"
        indices = [i for i, entry in enumerate(code) if prefix in entry]
        if len(indices) != 1:
            raise ValueError("missing or ambiguous shared implementation for " + method)
        targets = slots.get(indices[0], set())
        if not targets or any(i < 0 or i >= len(functions) or
                              not functions[i].startswith("RuntimeInvoker_") for i in targets):
            raise ValueError("missing runtime invoker for " + method)


if __name__ == "__main__":
    cpp = Path(sys.argv[1]) / "cpp"
    try:
        sharing_types((cpp / "Data/Metadata/global-metadata.dat").read_bytes())
        check((cpp / "Il2CppGenericMethodPointerTable.c").read_text(),
              (cpp / "Il2CppGenericMethodTable.c").read_text(),
              (cpp / "Il2CppInvokerTable.cpp").read_text())
    except (OSError, ValueError) as error:
        sys.exit(f"Expression check failed. {error}")
    print("Verified shared expression getter and setter factories, runners and invokers")
