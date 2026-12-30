#!/usr/bin/env python3
"""Collect local PC evidence from a closed Elin installation. Writes only JSON to stdout."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

OUT = Path(__file__).resolve().parents[1] / "out"
PRIMARY = {
    "Elin", "Assembly-CSharp", "Plugins.BaseCore", "Plugins.UI", "Plugins.Networking",
    "Plugins.NoiseSystem", "Plugins.Dungen", "Plugins.Util",
}


def run(*args):
    return json.loads(subprocess.check_output(args))


def collect(root, unity):
    data = root / "Elin_Data"
    if not (data / "globalgamemanagers").is_file():
        raise ValueError("Expected an installation containing Elin_Data/globalgamemanagers")
    pc = run(OUT / "larnneire", "inspect", root)
    report = {"Installation": pc, "Assemblies": [], "OtherNoiseBindings": [], "UnreadableDLLs": 0}
    if unity:
        report["UnitySettings"] = run(sys.executable, Path(__file__).with_name("unity_report.py"), root)
    if pc["Backend"] != "Mono candidate":
        return report
    metadata = ("dotnet", OUT / "managed/Metadata.dll")
    for dll in sorted((data / "Managed").glob("*.dll")):
        if dll.stem in PRIMARY:
            report["Assemblies"].append(run(*metadata, dll))
        else:
            try:
                imports = run(*metadata, "--noise", dll)
            except subprocess.CalledProcessError as exc:
                if exc.returncode != 1:
                    raise
                report["UnreadableDLLs"] += 1
                continue
            if imports:
                report["OtherNoiseBindings"].append({"File": dll.name, "NoiseImports": imports})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--unity", action="store_true", help="include UnityPy settings and declared version")
    args = parser.parse_args()
    try:
        print(json.dumps(collect(args.root, args.unity), indent=2))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"PC report failed ({type(exc).__name__}). Check the installation and run scripts/check.sh first.")
