#!/usr/bin/env python3
"""Compare local PC or Android Elin builds without extracting or running game code."""
import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import stat
import sys
import tempfile
import zipfile

if __package__:
    from .unity_report import CONTENT, DATA, bounded, settings
else:
    from unity_report import CONTENT, DATA, bounded, settings

# Scope of the observed external archive. Never import mods or launchers by default.
ROOTS = ("Package/_Elona", "Package/_Lang_Chinese", "Package/_ModdingKit", "User", "Custom")
MAX_CONTENT = 4 << 30


def directory_files(root):
    if root.is_symlink():
        raise ValueError("linked root")
    result = {}
    for name in ROOTS:
        folder = root
        for part in name.split("/"):
            folder /= part
            if folder.is_symlink():
                raise ValueError("linked content directory")
        if not folder.exists():
            continue
        if not folder.is_dir():
            raise ValueError("expected content directory")
        for path in folder.rglob("*"):
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            if not stat.S_ISREG(mode):
                raise ValueError("links and special files unsupported")
            with path.open("rb") as stream:
                result[path.relative_to(root).as_posix()] = (
                    path.stat().st_size, hashlib.file_digest(stream, "sha256").digest())
    return result


def archive_files(apk):
    with apk.open(CONTENT + "content.sha256") as src:
        expected = bounded(src, 128).decode("ascii").strip().lower()
    # A nested ZIP requires seeking. Bound both disk use and expansion.
    with tempfile.TemporaryFile() as tmp:
        digest = hashlib.sha256()
        with apk.open(CONTENT + "content.zip") as src:
            while chunk := src.read(1 << 20):
                if tmp.tell() + len(chunk) > MAX_CONTENT:
                    raise ValueError("nested ZIP too large")
                tmp.write(chunk)
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ValueError("content digest mismatch")
        result = {}
        with zipfile.ZipFile(tmp) as inner:
            total = 0
            for item in inner.infolist():
                name = item.filename
                if (name != item.orig_filename or "\\" in name or
                        any(s in ("", ".", "..") for s in name.removesuffix("/").split("/"))):
                    raise ValueError("invalid archive path")
                if item.is_dir():
                    continue
                if name in result or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG):
                    raise ValueError("duplicate or special file")
                if not any(name.startswith(r + "/") for r in ROOTS):
                    raise ValueError("unsupported content root")
                total += item.file_size
                if total > MAX_CONTENT:
                    raise ValueError("expanded content too large")
                with inner.open(item) as src:
                    result[name] = (item.file_size, hashlib.file_digest(src, "sha256").digest())
        return result


def content_summary(files):
    fingerprint = hashlib.sha256()
    for name, (size, digest) in sorted(files.items()):
        key = name.encode()
        fingerprint.update(len(key).to_bytes(4, "big") + key + size.to_bytes(8, "big") + digest)
    return {"files": len(files), "bytes": sum(s for s, _ in files.values()),
            "treeSHA256": fingerprint.hexdigest()}


def delta(left, right):
    common = left.keys() & right.keys()
    same = [k for k in common if left[k] == right[k]]
    return {"same": len(same), "sameBytes": sum(left[k][0] for k in same),
            "changed": len(common) - len(same), "removed": len(left) - len(common),
            "added": len(right) - len(common)}


def compare_scene(left, right):
    common = left.keys() & right.keys()
    # A reused object number alone does not establish semantic identity.
    shared = Counter(v[1] for v in left.values()) & Counter(v[1] for v in right.values())
    return {"sharedObjectIDs": len(common), "sharedScriptOccurrences": sum(shared.values()),
            "sameScriptIDAtObjectID": sum(left[k][0] == right[k][0] for k in common),
            "sameScriptIdentityAtObjectID": sum(left[k][1] == right[k][1] for k in common)}


def scene(read):
    import UnityPy
    scripts = {}
    managers = UnityPy.load(read("globalgamemanagers.assets"))
    for obj in managers.objects:
        if obj.type.name == "MonoScript":
            t = obj.read_typetree()
            scripts[obj.path_id] = tuple(t[k] for k in ("m_AssemblyName", "m_Namespace", "m_ClassName"))
    level = UnityPy.load(read("level0"))
    bindings = {}
    for obj in level.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        ref = obj.read(check_read=False).m_Script
        externals = obj.assets_file.externals
        if (not 1 <= ref.m_FileID <= len(externals) or
                externals[ref.m_FileID - 1].path != "globalgamemanagers.assets" or
                ref.m_PathID not in scripts):
            raise ValueError("unsupported level0 script reference")
        bindings[obj.path_id] = (ref.m_PathID, scripts[ref.m_PathID])
    if not bindings:
        raise ValueError("no level0 script bindings")
    return bindings


@contextmanager
def source(root):
    if root.is_dir():
        data = root / "Elin_Data"
        def read(name):
            path = data / name
            if data.is_symlink() or path.is_symlink() or not path.is_file():
                raise ValueError("missing or linked metadata")
            with path.open("rb") as stream:
                return bounded(stream)
        yield read, lambda: directory_files(root)
    else:
        with zipfile.ZipFile(root) as apk:
            if len(set(apk.namelist())) != len(apk.infolist()):
                raise ValueError("duplicate APK entry")
            def read(name):
                with apk.open(DATA + name) as stream:
                    return bounded(stream)
            yield read, lambda: archive_files(apk)


def inspect(path):
    with source(path) as (read, collect):
        metadata = settings(read("globalgamemanagers"))
        if metadata.get("PlayerSettings", {}).get("productName") != "Elin":
            raise ValueError("unrecognized product")
        bindings = scene(read)
        files = collect()
        if not files:
            raise ValueError("no recognized external content")
        metadata.update({"content": content_summary(files), "level0Bindings": len(bindings)})
        return metadata, files, bindings


def report(paths):
    base, original, scripts = inspect(paths[0])
    result = {"baseline": base, "comparisons": []}
    for path in paths[1:]:
        details, files, bindings = inspect(path)
        details["contentDelta"] = delta(original, files)
        details["level0Delta"] = compare_scene(scripts, bindings)
        result["comparisons"].append(details)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("builds", type=Path, nargs="+", help="baseline first, then optional comparison builds")
    try:
        print(json.dumps(report(cli.parse_args().builds), indent=2))
    except ModuleNotFoundError:
        sys.exit("Install UnityPy==1.25.2 and its dependencies")
    except Exception as exc:
        sys.exit(f"Cannot compare inputs ({type(exc).__name__}): {exc}")
