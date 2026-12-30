"""Generate two small synthetic RGB fixtures. No game input required."""
import hashlib
from pathlib import Path
import sys


def generate(root):
    for slot, stops in enumerate((
        [(9, 25, 51), (18, 106, 138), (176, 219, 177), (255, 230, 169)],
        [(45, 15, 63), (156, 41, 87), (251, 131, 79), (255, 245, 188)]
    ), 1):
        path = root / "donor-v1" / f"slot-{slot}" / "palette.rgb"
        path.parent.mkdir(exist_ok=True, parents=True)
        rgb = bytearray()
        for i in range(256):
            left = min(i // 85, 2)
            t = i - left * 85
            for a, b in zip(stops[left], stops[left + 1]):
                rgb.append((a * (85 - t) + b * t) // 85)
        path.write_bytes(rgb)
        path.with_suffix(".rgb.sha256").write_text(hashlib.sha256(rgb).hexdigest() + "\n")


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
