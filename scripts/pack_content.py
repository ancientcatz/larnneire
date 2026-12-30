#!/usr/bin/env python3
"""Build or verify a private external-content TAR for a known Elin sample."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile

if __package__:
    from .compare_builds import ROOTS, MAX_CONTENT, directory_files, content_summary, source
    from .unity_report import settings
else:
    from compare_builds import ROOTS, MAX_CONTENT, directory_files, content_summary, source
    from unity_report import settings


def profiles():
    path = Path(__file__).resolve().parents[1] / "profiles/external-content.json"
    return {(item["version"], item["unity"]): item["content"]
            for item in json.loads(path.read_text())}


def manifest(version, engine, files):
    summary = content_summary(files)
    if profiles().get((version, engine)) != summary:
        raise ValueError("unknown release or changed content, including User and Custom seeds")
    return dict(schema=1, kind="external-content", version=version, unity=engine, **summary)


def encoded(report):
    return (json.dumps(report, sort_keys=True) + "\n").encode()


def safe(name):
    if ("\\" in name or any(ord(c) < 32 for c in name)
            or any(p in ("", ".", "..") for p in name.split("/"))
            or not any(name.startswith(r + "/") for r in ROOTS)):
        raise ValueError("unsafe or unsupported content path")


def verify(path):
    files, total = {}, 0
    with tarfile.open(path, "r:") as archive:
        first = archive.next()
        if (not first or first.name != "manifest.json" or first.type != tarfile.REGTYPE
                or not 0 < first.size <= 4096):
            raise ValueError("missing content manifest")
        raw = archive.extractfile(first).read()
        report = json.loads(raw)
        expected = profiles().get((report["version"], report["unity"]))
        if not expected:
            raise ValueError("unknown profile")
        while item := archive.next():
            if not item.name.startswith("data/") or item.type != tarfile.REGTYPE or item.issparse():
                raise ValueError("unexpected archive entry")
            name = item.name[5:]
            safe(name)
            total += item.size
            if (name in files or len(files) >= expected["files"] or item.size < 0
                    or total > min(MAX_CONTENT, expected["bytes"])):
                raise ValueError("duplicate file or excessive content")
            with archive.extractfile(item) as stream:
                files[name] = (item.size, hashlib.file_digest(stream, "sha256").digest())
    result = manifest(report["version"], report["unity"], files)
    if encoded(result) != raw:
        raise ValueError("manifest mismatch")
    return result


def write(root, output, version, engine):
    if output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError("choose a new TAR outside the installation")
    files = directory_files(root)
    report = manifest(version, engine, files)
    raw = encoded(report)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        tmp = Path(scratch) / "pack"
        with tmp.open("xb") as file, tarfile.open(fileobj=file, mode="w") as archive:
            os.fchmod(file.fileno(), 0o600)
            info = tarfile.TarInfo("manifest.json")
            info.size = len(raw)
            archive.addfile(info, io.BytesIO(raw))
            for name, (size, _) in sorted(files.items()):
                safe(name)
                info = tarfile.TarInfo("data/" + name)
                info.size = size
                info.mode = 0o600
                with (root / name).open("rb") as stream:
                    archive.addfile(info, stream)
        if verify(tmp) != report:
            raise ValueError("content changed while packaging")
        os.link(tmp, output)
    return report


def pack(root, output):
    if not root.is_dir():
        raise ValueError("expected a closed PC installation directory")
    with source(root) as (read, _):
        meta = settings(read("globalgamemanagers"))
    player = meta["PlayerSettings"]
    if player["productName"] != "Elin":
        raise ValueError("unexpected product")
    return write(root, output, player["bundleVersion"], meta["BuildSettings"]["m_Version"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path, help="closed PC installation or existing pack to verify")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("-o", "--output", type=Path, help="new TAR outside installation")
    mode.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    try:
        result = verify(args.path) if args.verify else pack(args.path, args.output)
        print(json.dumps(result, indent=2))
    except Exception as exc:
        sys.exit(f"Content check failed ({type(exc).__name__}): {exc}")
