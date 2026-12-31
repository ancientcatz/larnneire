"""Build a private UnityLinker descriptor from the actual level0 script catalog."""
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET

from .remap_scene import read_scene


def identities(scene):
    _, components = read_scene(*[(scene / name).read_bytes()
                                 for name in ("level0", "globalgamemanagers.assets")])
    return {component.identity for component in components}


def descriptor(scripts):
    if not scripts:
        raise ValueError("empty scene")
    root = ET.Element("linker")
    modules = {}
    for image, namespace, name in sorted(scripts):
        if (not re.fullmatch(r"[\w.-]+\.dll", image) or not re.fullmatch(r"\w+", name)
                or (namespace and not re.fullmatch(r"\w+(?:\.\w+)*", namespace))):
            raise ValueError("unsupported scene type identity")
        if image not in modules:
            modules[image] = ET.SubElement(root, "assembly", fullname=image[:-4])
        full = namespace + "." + name if namespace else name
        ET.SubElement(modules[image], "type", fullname=full, preserve="all")
    return ET.ElementTree(root)


if __name__ == "__main__":
    scripts = identities(Path(sys.argv[1]))
    descriptor(scripts).write(sys.argv[2], encoding="utf-8", xml_declaration=True)
    print("Scene types marked for preservation:", len(scripts))
