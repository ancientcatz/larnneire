"""Inventory serialized component states without changing the player data."""
import json
from pathlib import Path
import sys

from .remap_scene import load, read_scene


def states(rows):
    return [dict(assembly=image, type=".".join(filter(None, (namespace, name))),
                 component=item.component, active=item.active, enabled=item.enabled)
            for item in rows for image, namespace, name in [item.identity]]


if __name__ == "__main__":
    scene, components = read_scene(*load(Path(sys.argv[1])))
    print(json.dumps(states(components), indent=2))
