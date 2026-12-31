"""Read-only v31 startup and scene coverage audit. Never load a game assembly."""
from collections import Counter
import json
from pathlib import Path
import re
import struct
import sys

from .check_il2cpp import engine_bindings, generated_table, validate_header
from .startup_fixture import registrations
from .scene_roots import identities


def type_index(data, images):
    validate_header(data)
    strings, size = struct.unpack_from("<II", data, 24)
    types, length = struct.unpack_from("<II", data, 160)
    nested, extent = struct.unpack_from("<II", data, 128)

    def text(i):
        end = data.find(b"\0", strings + i, strings + size)
        if end < 0:
            raise ValueError("invalid string")
        return data[strings+i:end].decode()

    result = {}
    for image, info in images.items():
        first, count = info["firstType"], info["typeCount"]
        if (first + count) * 88 > length:
            raise ValueError("invalid image range")
        parents, names = {}, {}
        for i in range(first, first + count):
            pos = types + i * 88
            name, ns = struct.unpack_from("<II", data, pos)
            names[i] = text(ns), text(name)
            start, total = struct.unpack_from("<I20xH", data, pos + 48)
            if total and (start + total) * 4 > extent:
                raise ValueError("invalid nested range")
            for j in range(start, start + total):
                child, = struct.unpack_from("<I", data, nested + j * 4)
                if not first <= child < first + count or child in parents:
                    raise ValueError("invalid nested owner")
                parents[child] = i
        for i, (ns, name) in names.items():
            j, seen = i, set()
            while j in parents:
                if j in seen:
                    raise ValueError("nested type cycle")
                seen.add(j)
                j = parents[j]
                ns, outer = names[j]
                name = outer + "/" + name
            key = (image, ns, name)
            if key in result:
                raise ValueError("duplicate managed type")
            result[key] = i
    return result


def method_slot(data, owner, method):
    strings, size = struct.unpack_from("<II", data, 24)
    types, length = struct.unpack_from("<II", data, 160)
    methods, extent = struct.unpack_from("<II", data, 48)
    if not 0 <= owner < length // 88:
        raise ValueError("invalid callback type")
    start, count = struct.unpack_from("<I24xH", data, types + 88 * owner + 36)
    if count and (start + count) * 36 > extent:
        raise ValueError("invalid method range")
    found = []
    for i in range(start, start + count):
        name, declaring, token, flags, args = struct.unpack_from("<II16xIH4xH", data, methods + i*36)
        if (declaring == owner and flags & 16 and not args and name < size
                and data.startswith(method.encode() + b"\0", strings + name)):
            if token >> 24 != 6 or not token & 0xffffff:
                raise ValueError("invalid method token")
            found.append((token & 0xffffff) - 1)
    return found[0] if len(found) == 1 else None


def audit(run, scene):
    cpp = run / "cpp"
    data = (cpp / "Data/Metadata/global-metadata.dat").read_bytes()
    images = registrations(run, data, synthetic=False)
    if not {"Elin.dll", "Assembly-CSharp.dll", "UnityEngine.UI.dll"} <= images.keys():
        raise ValueError("missing game or UI image")
    engine_bindings(cpp, data)
    types = type_index(data, images)
    scripts = identities(scene)
    callbacks = [r for file in ("callbacks.json", "engine.json")
                 for r in json.loads((run / file).read_text())["root"]]
    invokers = generated_table((cpp / "Il2CppInvokerTable.cpp").read_text(), "g_Il2CppInvokerPointers")
    modules, missing = {}, []
    for row in callbacks:
        image = row["assemblyName"]
        key = (image + ".dll", row["nameSpace"], row["className"])
        slot = method_slot(data, types[key], row["methodName"]) if key in types else None
        if slot is not None:
            if image not in modules:
                src = (cpp / (image + "_CodeGen.c")).read_text()
                modules[image] = generated_table(src, "s_methodPointers"), generated_table(src, "s_InvokerIndices")
            ptrs, indices = modules[image]
            if slot >= min(len(ptrs), len(indices)):
                raise ValueError("invalid method slot")
            index = int(indices[slot])
            if (ptrs[slot] not in ("NULL", "0") and 0 <= index < len(invokers)
                    and re.fullmatch(r"RuntimeInvoker_FalseVoid_t[0-9A-F]{40}", invokers[index])):
                continue
        missing.append(row)
    report = dict(images=len(images), types=len(types), sceneScripts=len(scripts),
                  missingScripts=sorted(scripts - types.keys()), callbacks=len(callbacks),
                  callbackAssemblies=Counter(r["assemblyName"] for r in callbacks),
                  missingCallbacks=missing)
    (run / "coverage.json").write_text(json.dumps(report, indent=2))
    print("Images, types, scripts, callbacks:", len(images), len(types), len(scripts), len(callbacks))
    if missing or report["missingScripts"]:
        raise ValueError(f"missing {len(report['missingScripts'])} scene types and {len(missing)} callbacks")


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
