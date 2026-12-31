#!/usr/bin/env python3
"""Check static managed declarations or ELF exports against the observed noise interface."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "profiles/noise-imports.json").read_text())


def managed(report, *, linked=False):
    if "Assemblies" in report:
        if report.get("UnreadableDLLs") or report.get("OtherNoiseBindings"):
            raise ValueError("incomplete or unexpected native bindings")
        if any(x.get("NoiseImports") and x["Assembly"] != SCHEMA["assembly"] for x in report["Assemblies"]):
            raise ValueError("additional noise importer")
        report, = [x for x in report["Assemblies"] if x["Assembly"] == SCHEMA["assembly"]]
    if report["Assembly"] != SCHEMA["assembly"]:
        raise ValueError("unexpected assembly")
    found = {}
    for item in report["NoiseImports"]:
        name = item["EntryPoint"]
        if (name in found or item["Flags"] != SCHEMA["importFlags"] or
                item["Library"] != SCHEMA["library"]):
            raise ValueError("unexpected native declaration")
        params = item["Parameters"]
        if any(p["Flags"] != SCHEMA["parameterFlags"] or p["MarshalAs"] != SCHEMA["parameterMarshalAs"]
               for p in params):
            raise ValueError("unexpected parameter marshalling")
        found[name] = [item["Result"], *(p["Type"] for p in params)]
    if linked:
        if not found or any(SCHEMA["signatures"].get(k) != v for k, v in found.items()):
            raise ValueError("unknown or changed linked declaration")
        return len(found)
    if found != SCHEMA["signatures"]:
        raise ValueError("missing, changed or extra entry points")
    if report["SignatureSha256"] != SCHEMA["methodSignatureSha256"]:
        raise ValueError("managed wrapper changed, review before enabling")
    return len(found)


def exports(path, nm):
    with path.open("rb") as stream:
        header = stream.read(20)
    if header[:6] != b"\x7fELF\x02\x01" or header[16:] != b"\x03\0\xb7\0":
        raise ValueError("expected an ARM64 shared library")
    symbols = subprocess.check_output([nm, "-D", "--defined-only", str(path.resolve())], text=True)
    names = {row.split()[-1] for row in symbols.splitlines() if " T " in row}
    missing = SCHEMA["signatures"].keys() - names
    if missing:
        raise ValueError("missing exports " + ", ".join(sorted(missing)))
    return len(SCHEMA["signatures"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path, help="Metadata.dll output or combined PC report")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--linked", action="store_true", help="check retained imports only, without certifying the full wrapper")
    mode.add_argument("--elf", action="store_true", help="check an ARM64 library instead of JSON")
    cli.add_argument("--nm", default="nm")
    args = cli.parse_args()
    try:
        count = exports(args.input, args.nm) if args.elf else managed(json.loads(args.input.read_text()), linked=args.linked)
        print(f"Matched {count} noise " + ("export names" if args.elf else "managed declarations"))
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Unsupported noise interface ({exc})")
