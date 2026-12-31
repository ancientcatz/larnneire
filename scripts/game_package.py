"""Assemble a private 362 test APK. Keep reference code and permissions out."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile, ZIP_STORED

DATA = "assets/bin/Data/"
CONTENT = "assets/elin-content/"
REFERENCE = "2090323601faaab47b20b1f897b66cfffe9fa5838db135396592d1d0d25ef599"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def catalogs(run, original):
    linked = {p.name for p in (run / "trim").glob("*.dll")}
    entries = [(n, t) for n, t in zip(original["names"], original["types"], strict=True) if n in linked]
    names = [n for n, _ in entries]
    if len(set(names)) != len(names) or not {"UnityEngine.dll", "UnityEngine.UI.dll", "Elin.dll",
                                              "Assembly-CSharp-firstpass.dll"} <= set(names):
        raise ValueError("unexpected assembly catalog")
    missing = {p.name for p in (run / "input").glob("*.dll")} & linked - set(names)
    if missing:
        raise ValueError("unclassified linked project assemblies")
    rows = json.loads((run / "callbacks.json").read_text())["root"]
    if len(rows) != 22 or any(row["assemblyName"] + ".dll" not in names for row in rows):
        raise ValueError("unavailable project callback")
    # The Android player supplies its own engine callbacks. Keep only project
    # methods verified against the new game metadata, including nested classes.
    return {"ScriptingAssemblies.json": dict(names=names, types=[t for _, t in entries]),
            "RuntimeInitializeOnLoads.json": dict(root=rows)}


def assemble(work, reference, dest, release):
    if digest(reference) != REFERENCE:
        raise ValueError("expected the reviewed 0.23.362.1 Android data")
    run = dest.parent
    with ZipFile(reference) as source, ZipFile(work / "base.apk", "a", compresslevel=3) as apk:
        catalog = catalogs(run, json.loads(source.read(DATA + "ScriptingAssemblies.json")))
        for item in source.infolist():
            name = item.filename
            if item.is_dir() or not (name.startswith(DATA) or name in (CONTENT+"content.zip", CONTENT+"content.sha256")):
                continue
            if name.startswith(DATA+"Managed/") or name in {DATA + k for k in (*catalog, "unity_app_guid")}:
                continue
            with source.open(item) as inp, apk.open(copy_info(item), "w") as out:
                shutil.copyfileobj(inp, out, 1024 * 1024)
        for name, obj in catalog.items():
            apk.writestr(DATA + name, json.dumps(obj, separators=(",", ":")))
        apk.writestr(DATA + "unity_app_guid", digest(work / "libil2cpp.so")[:32])
        for path in sorted((dest / "Data").glob("*/*")):
            apk.write(path, DATA + "Managed/" + path.relative_to(dest / "Data").as_posix())
        apk.write(work / "classes.dex", "classes.dex")
        for name in ("libunity.so", "libmain.so", "libil2cpp.so", "libFastNoiseSIMD_CLib.so"):
            path = release / "Libs/arm64-v8a" / name if name in ("libunity.so", "libmain.so") else work / name
            apk.write(path, "lib/arm64-v8a/" + name, ZIP_STORED)
        apk.write("LICENSE", "assets/licenses/Larnneire.txt")
        apk.write(Path(os.environ["TOOLS"]) / "FastNoiseSIMD/LICENSE", "assets/licenses/FastNoiseSIMD.txt")


def copy_info(item):
    from zipfile import ZipInfo
    info = ZipInfo(item.filename)
    info.compress_type = item.compress_type
    info.file_size = item.file_size
    return info


def verify_apk(work, reference, dest, release, signed):
    with ZipFile(reference) as source, ZipFile(signed) as apk:
        names = set(apk.namelist())
        if len(names) != len(apk.infolist()):
            raise ValueError("duplicate APK entry")
        expected = {"classes.dex": work / "classes.dex"}
        for name in ("libunity.so", "libmain.so", "libil2cpp.so", "libFastNoiseSIMD_CLib.so"):
            base = release / "Libs/arm64-v8a" if name in ("libunity.so", "libmain.so") else work
            expected["lib/arm64-v8a/" + name] = base / name
        for path in (dest / "Data").glob("*/*"):
            expected[DATA + "Managed/" + path.relative_to(dest / "Data").as_posix()] = path
        actual = {n for n in names if n.startswith(("lib/", DATA + "Managed/")) or n.endswith(".dex")}
        if actual != set(expected):
            raise ValueError("unexpected executable or managed payload")
        for name, path in expected.items():
            with apk.open(name) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest(path):
                    raise ValueError("packaged file mismatch " + name)
        catalog = catalogs(dest.parent, json.loads(source.read(DATA + "ScriptingAssemblies.json")))
        for name, obj in catalog.items():
            if json.loads(apk.read(DATA + name)) != obj:
                raise ValueError("unexpected startup table")
        for name in (CONTENT + "content.zip", DATA + "level0", DATA + "globalgamemanagers"):
            if apk.getinfo(name).CRC != source.getinfo(name).CRC:
                raise ValueError("reference data mismatch " + name)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 5:
        verify_apk(*args)
    else:
        assemble(*args)
