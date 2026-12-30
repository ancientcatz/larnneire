#!/usr/bin/env python3
"""Resolve ResourceManager pointers and compare PC resources to Android shards."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys
import zipfile

if __package__:
    from .compare_builds import source
    from .mobile_assets import asset_file, SHARED, shader_contract
    from .remap_scene import serialized
    from .unity_report import bounded, DATA
else:
    from compare_builds import source
    from mobile_assets import asset_file, SHARED, shader_contract
    from remap_scene import serialized
    from unity_report import bounded, DATA


def compare(left, right):
    def groups(rows, fields):
        result = defaultdict(list)
        for row in rows:
            key = tuple(row[i] for i in fields)
            if all(key):
                result[key].append(row)
        return result

    def unique(fields):
        a, b = groups(left, fields), groups(right, fields)
        return {(a[k][0], b[k][0]) for k in a.keys() & b.keys() if len(a[k]) == len(b[k]) == 1}

    paths = unique((0, 1))
    named = unique((1, 2))
    exact = unique((0, 1, 2))
    return dict(commonPaths=len({r[0] for r in left} & {r[0] for r in right}),
                uniquePathAndClass=len(paths), uniqueClassAndName=len(named),
                uniquePathClassAndName=len(exact), uniqueNameDifferentPath=sum(
                    a[0] != b[0] for a, b in named))


def inventory(root):
    import UnityPy
    mobile = not root.is_dir()
    with source(root) as (read, _):
        gm = serialized(read("globalgamemanagers"))
        scripts = serialized(read("globalgamemanagers.assets"))
    if gm.target_platform != (13 if mobile else 19):
        raise ValueError("unexpected target")
    manager, = [o.read() for o in gm.objects.values() if o.type.name == "ResourceManager"]
    refs = defaultdict(list)
    nulls = 0
    for key, ptr in manager.m_Container:
        if (ptr.m_FileID, ptr.m_PathID) == (0, 0):
            nulls += 1
            continue
        if not 1 <= ptr.m_FileID <= len(gm.externals) or not ptr.m_PathID:
            raise ValueError("invalid resource pointer")
        refs[gm.externals[ptr.m_FileID - 1].path].append((key, ptr.m_PathID))

    rows, shader_interfaces, platforms = [], {}, Counter()
    def scan(name, sf, inspect_shaders=False):
        if (sf.unity_version, sf.target_platform) != (gm.unity_version, gm.target_platform):
            raise ValueError("resource file from incompatible build")
        for key, pid in refs.pop(name, []):
            obj = sf.objects[pid]
            rows.append((key, obj.type.name, obj.peek_name(), name, pid))
        if inspect_shaders:
            for obj in sf.objects.values():
                if obj.type.name == "Shader":
                    shader, contract = shader_contract(obj.read())
                    if not shader or shader in shader_interfaces:
                        raise ValueError("ambiguous resource shader")
                    shader_interfaces[shader] = contract[:3]
                    platforms[','.join(map(str, sorted(contract[3])))] += 1

    def scan_stream(name, stream, inspect_shaders=False):
        file, = UnityPy.load(stream).files.values()
        scan(name, file, inspect_shaders)

    scan("globalgamemanagers.assets", scripts)
    with asset_file(root) as stream:
        scan_stream(SHARED, stream)
    shards = 0
    if mobile:
        expected = {e.path for e in gm.externals if re.fullmatch("[0-9a-f]{32}", e.path)}
        with zipfile.ZipFile(root) as apk:
            for name in sorted(expected):
                with apk.open(DATA + name) as stream:
                    scan(name, serialized(bounded(stream, 128 << 20)), True)
                shards += 1
    else:
        path = root / "Elin_Data/resources.assets"
        if path.is_symlink() or not path.is_file():
            raise ValueError("missing or linked resources")
        with path.open("rb") as stream:
            scan_stream(path.name, stream, True)
    if refs or not rows:
        raise ValueError("unsupported external or empty resource index")
    return rows, shader_interfaces, dict(engine=gm.unity_version, resolved=len(rows), nulls=nulls,
                                    shards=shards, shaderPlatforms=dict(platforms))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("apk", type=Path)
    cli.add_argument("pc", type=Path, nargs="+")
    args = cli.parse_args()
    try:
        if not args.apk.is_file() or not all(p.is_dir() for p in args.pc):
            raise ValueError("expected reference APK followed by PC directories")
        target, shaders, summary = inventory(args.apk)
        comparisons = []
        for path in args.pc:
            rows, names, info = inventory(path)
            if info["engine"] != summary["engine"]:
                raise ValueError("engine mismatch")
            shared = names.keys() & shaders.keys()
            comparisons.append(dict(pc=info, **compare(rows, target), commonShaderNames=len(shared),
                                    matchingShaderInterfaces=sum(names[k] == shaders[k] for k in shared)))
        print(json.dumps(dict(android=summary, comparisons=comparisons), indent=2))
    except Exception as exc:
        sys.exit(f"Resource comparison failed ({type(exc).__name__}): {exc}")
