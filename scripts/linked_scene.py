"""Round-trip level0 components using field trees derived from linked assemblies."""
import json
import os
from pathlib import Path
import sys

from .remap_scene import load, match, read_scene
from .scene_references import managed_changes


def audit(run, pc, apk, stripped=False):
    src, left = read_scene(*load(pc))
    dst, right = read_scene(*load(apk))
    if (src.unity_version != dst.unity_version or
            (src.target_platform, dst.target_platform) != (19, 13) or
            [e.path for e in src.externals] != [e.path for e in dst.externals]):
        raise ValueError("expected paired Windows and Android scenes")
    pairs = match(left, right)
    # Only compare the field trees here. Shared asset identity is checked by
    # scene_references.audit with both full shared asset files available.
    def compare(folder):
        return managed_changes(pc, src, dst, pairs, lambda *_: None, linked=folder)

    original = compare(None)
    data = Path(os.getenv("UNITY_EDITOR", ".local/unity/Editor/Unity")).parent / "Data"
    folders = [run / "input", data / "PlaybackEngines/AndroidPlayer/Variations/il2cpp/Managed",
               data / "MonoBleedingEdge/lib/mono/unityaot-linux"]
    linked = compare([run / "trim"] if stripped else folders)
    if original != linked:
        raise ValueError("linked assemblies changed the observed field differences")
    return dict(stripped=stripped, components=len(pairs), **linked)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("run", "pc", "apk"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--stripped", action="store_true")
    args = parser.parse_args()
    result = audit(args.run, args.pc, args.apk, args.stripped)
    (args.run / ("stripped-scene.json" if args.stripped else "android-scene.json")).write_text(json.dumps(result, indent=2))
    print("Type trees round-tripped", result["components"], "components per scene")
