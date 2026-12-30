#!/usr/bin/env python3
"""Static Unity settings and content evidence for a local PC tree or Android APK."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile

DATA = "assets/bin/Data/"
CONTENT = "assets/elin-content/"
LIMIT = 32 << 20
FIELDS = {
    "PlayerSettings": ("productName", "bundleVersion", "m_MTRendering", "androidUseSwappy"),
    "BuildSettings": ("m_Version", "m_GraphicsAPIs"),
}


def bounded(stream, limit=LIMIT):
    data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("metadata exceeds scan bound")
    return data


def settings(blob):
    import UnityPy
    env = UnityPy.load(blob)
    result = {}
    for obj in env.objects:
        kind = obj.type.name
        if kind not in FIELDS:
            continue
        if kind in result:
            raise ValueError("ambiguous Unity settings")
        decoded = obj.read_typetree()
        result[kind] = {k: decoded[k] for k in FIELDS[kind] if k in decoded}
    if not result.get("BuildSettings", {}).get("m_Version"):
        raise ValueError("no readable Unity build version")
    return result


def content_report(apk):
    # This port stores a digest alongside a large archive. Treat both as untrusted.
    with apk.open(CONTENT + "content.sha256") as stream:
        expected = bounded(stream, 128).strip().decode("ascii").lower()
    info = apk.getinfo(CONTENT + "content.zip")
    if info.file_size > 4 << 30:
        raise ValueError("content exceeds scan bound")
    digest = hashlib.sha256()
    with apk.open(info) as stream:
        while block := stream.read(1 << 20):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError("embedded content SHA-256 mismatch")
    return {"Bytes": info.file_size, "SHA256": expected, "Stored": info.compress_type == 0}


def android(apk):
    names = set(apk.namelist())
    if len(names) != len(apk.infolist()):
        raise ValueError("duplicate APK member")
    if "AndroidManifest.xml" not in names:
        raise ValueError("missing Android manifest")
    with apk.open(DATA + "globalgamemanagers") as stream:
        report = settings(bounded(stream))
    if CONTENT + "content.sha256" in names:
        report["EmbeddedContent"] = content_report(apk)
    meta = DATA + "Managed/Metadata/global-metadata.dat"
    if meta in names:
        with apk.open(meta) as stream:
            magic, version = struct.unpack("<II", stream.read(8))
        if magic == 0xFAB11BAF:
            report["IL2CPPMetadataVersion"] = version
    config = DATA + "RuntimeInitializeOnLoads.json"
    if config in names:
        with apk.open(config) as stream:
            entries = json.loads(bounded(stream))["root"]
        report["GameInitializers"] = [
            {k: entry.get(k) for k in ("assemblyName", "className", "methodName", "loadTypes")}
            for entry in entries if entry.get("assemblyName") in ("Elin", "Assembly-CSharp")
        ]
    return report


def inspect(source):
    if source.is_dir():
        root = source / "Elin_Data"
        with (root / "globalgamemanagers").open("rb") as stream:
            return settings(bounded(stream))
    with zipfile.ZipFile(source) as apk:
        return android(apk)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.source), indent=2))
    except ModuleNotFoundError as exc:
        sys.exit(f"Missing {exc.name}. Install UnityPy==1.25.2 in a private virtual environment.")
    except Exception as exc:
        sys.exit(f"Cannot inspect Unity data ({type(exc).__name__}): {exc}")
