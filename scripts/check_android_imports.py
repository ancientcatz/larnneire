"""Fail closed on unexpected explicit native calls in the 362 offline startup graph."""
import json
from pathlib import Path
import sys

if __package__:
    from .noise_abi import SCHEMA
else:
    from noise_abi import SCHEMA


def verify(report):
    if report["Filtered"] is not False:
        raise ValueError("all scene components must be included")
    for stage, expected in (("Callbacks", 22), ("Scene", 69)):
        scan = report[stage]
        if scan["Roots"] != expected or scan["Methods"] < expected or scan["Unresolved"]:
            raise ValueError("incomplete graph for " + stage)
        for library in ("System.Windows.Forms", "Mono.WebBrowser"):
            if scan["ExternalCallSites"].get(library):
                raise ValueError("desktop framework call in " + stage)
        for hit in scan["Imports"]:
            if (stage != "Scene" or hit["Library"] != SCHEMA["library"] or
                    hit["Entry"] not in SCHEMA["signatures"]):
                raise ValueError("unexpected native dependency in " + stage + ": " + hit["Library"])
    noise = {hit["Entry"] for hit in report["Scene"]["Imports"]}
    if len(noise) != 22 or not {"NewFastNoiseSIMD", "NativeSetSeed", "NativeFillNoiseSet"} <= noise:
        raise ValueError("unexpected noise coverage")


if __name__ == "__main__":
    verify(json.loads(Path(sys.argv[1]).read_text()))
    print("Verified 22 callback roots, 69 scene roots and 22 noise imports")
