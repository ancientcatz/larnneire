"""Use the production conversion path for a two-block synthetic GPU test."""
from pathlib import Path
import struct
import sys

import texture2ddecoder
from mobile_assets import convert

source = struct.pack("<HHIHHI", 0xf800, 0, 0, 0x001f, 0, 0)
payload, = convert(source, "DXT1", 8, 4, 1, "ETC2_RGBA8")
pixels = texture2ddecoder.decode_etc2a8(payload, 8, 4)
for i, (b, g, r, a) in enumerate(struct.iter_unpack("BBBB", pixels)):
    high, low = (r, b) if i % 8 < 4 else (b, r)
    if high < 230 or max(g, low) > 24 or a < 240:
        sys.exit("Unexpected ETC2 fixture")
Path(sys.argv[1]).write_bytes(payload)
