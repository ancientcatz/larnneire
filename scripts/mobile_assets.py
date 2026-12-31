#!/usr/bin/env python3
"""Stage Android texture payloads and compare Unity shader contracts offline."""
import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import zipfile


SHARED = "sharedassets0.assets"
BC = {"DXT1": 1, "DXT5": 3, "DXT5Crunched": 3, "BC7": 7}
RAW = {"Alpha8", "RGB24", "RGBA32"}


@contextmanager
def asset_file(path):
    if path.is_dir():
        data = path / "Elin_Data"
        file = data / SHARED
        if data.is_symlink() or file.is_symlink() or not file.is_file():
            raise ValueError("missing or linked shared assets")
        with file.open("rb") as stream:
            yield stream
        return
    with zipfile.ZipFile(path) as apk, tempfile.NamedTemporaryFile(suffix=".assets") as stream:
        base = "assets/bin/Data/" + SHARED
        parts = [n for n in apk.namelist() if n == base or n.startswith(base + ".split")]
        expected = [base + ".split" + str(i) for i in range(len(parts))]
        if not parts or (parts != [base] and sorted(parts) != sorted(expected)):
            raise ValueError("missing or ambiguous shared asset segments")
        for name in ([base] if parts == [base] else expected):
            with apk.open(name) as src:
                while block := src.read(1 << 20):
                    if stream.tell() + len(block) > 4 << 30:
                        raise ValueError("shared file exceeds scan bound")
                    stream.write(block)
        stream.seek(0)
        yield stream


def texture_data(data_dir, t):
    if not 0 < t.m_CompleteImageSize <= 512 << 20:
        raise ValueError("invalid source texture size")
    if t.image_data:
        return bytes(t.image_data)
    loc = t.m_StreamData
    file = data_dir / (SHARED + ".resS")
    if (not loc or loc.path != file.name or file.is_symlink() or not file.is_file()
            or loc.offset < 0 or loc.size != t.m_CompleteImageSize
            or loc.offset + loc.size > file.stat().st_size):
        raise ValueError("invalid texture sidecar")
    with file.open("rb") as stream:
        stream.seek(loc.offset)
        raw = stream.read(loc.size)
    if len(raw) != loc.size:
        raise ValueError("short texture read")
    return raw


def shape(width, height, levels):
    if (min(width, height) < 1 or max(width, height) > 16384 or
            not 1 <= levels <= max(width, height).bit_length()):
        raise ValueError("invalid mip chain")
    for i in range(levels):
        yield max(1, width >> i), max(1, height >> i)


def level_bytes(w, h, fmt):
    if fmt == "RGBA32":
        return w * h * 4
    return ((w+3)//4) * ((h+3)//4) * (8 if fmt == "DXT1" else 16)


def convert(raw, fmt, width, height, levels, target):
    import etcpak
    import texture2ddecoder as decoder
    from PIL import Image
    from UnityPy.export.Texture2DConverter import pad_image

    dims = list(shape(width, height, levels))
    if fmt == "DXT5Crunched":
        if levels != 1:
            raise ValueError("multi-level crunch unsupported")
        raw = decoder.unpack_unity_crunch(raw)
    if len(raw) != sum(level_bytes(w, h, fmt) for w, h in dims):
        raise ValueError("unexpected source mip length")
    start = 0
    for w, h in dims:
        end = start + level_bytes(w, h, fmt)
        # Work in Unity row order. Preserve each artist-supplied mip independently.
        image = Image.frombytes("RGBA", (w, h), raw[start:end], "bcn", BC[fmt])
        start = end
        if target == "RGBA32":
            payload = image.tobytes()
        elif target == "ETC2_RGBA8":
            pw, ph = (w + 3) & ~3, (h + 3) & ~3
            padded = pad_image(image, pw, ph) if (w, h) != (pw, ph) else image
            payload = etcpak.compress_etc2_rgba(padded.tobytes(), pw, ph)
            if len(payload) != level_bytes(w, h, target):
                raise ValueError("invalid ETC2 block count")
            decoded = decoder.decode_etc2a8(payload, pw, ph)
            if len(decoded) != pw * ph * 4:
                raise ValueError("ETC2 verification failed")
        else:
            raise ValueError("unknown target")
        yield payload


def check_blocks():
    """Two BC1 blocks converted through the same path used for mobile assets."""
    import struct
    import texture2ddecoder

    source = struct.pack("<HHIHHI", 0xf800, 0, 0, 0x001f, 0, 0)
    payload, = convert(source, "DXT1", 8, 4, 1, "ETC2_RGBA8")
    pixels = texture2ddecoder.decode_etc2a8(payload, 8, 4)
    for i, (b, g, r, a) in enumerate(struct.iter_unpack("BBBB", pixels)):
        high, low = (r, b) if i % 8 < 4 else (b, r)
        if high < 230 or max(g, low) > 24 or a < 240:
            raise ValueError("Unexpected ETC2 fixture")
    return payload


def cached(cache, raw, recipe):
    key = hashlib.sha256(json.dumps(recipe, sort_keys=True).encode()).hexdigest()
    receipt = cache / (key + ".json")
    sizes = [level_bytes(w, h, recipe["target"]) for w, h in
             shape(recipe["width"], recipe["height"], recipe["levels"])]
    if receipt.is_file() and not receipt.is_symlink():
        try:
            info = json.loads(receipt.read_text())
            digest = info["sha256"]
            if (isinstance(digest, str) and len(digest) == 64 and
                    all(c in "0123456789abcdef" for c in digest) and info["sizes"] == sizes):
                file = cache / (digest + ".bin")
                if not file.is_symlink() and file.stat().st_size == sum(sizes):
                    with file.open("rb") as stream:
                        if hashlib.file_digest(stream, "sha256").hexdigest() == digest:
                            return info, True
        except (ValueError, TypeError, KeyError, OSError):
            pass
    with tempfile.TemporaryDirectory(dir=cache) as stage:
        file = Path(stage) / "payload"
        h = hashlib.sha256()
        with file.open("wb") as out:
            for payload in convert(raw, recipe["format"], recipe["width"], recipe["height"],
                                   recipe["levels"], recipe["target"]):
                out.write(payload)
                h.update(payload)
            if out.tell() != sum(sizes):
                raise ValueError("incorrect output size")
        info = {"sha256": h.hexdigest(), "sizes": sizes}
        file.replace(cache / (info["sha256"] + ".bin"))
        tmp = Path(stage) / "receipt"
        tmp.write_text(json.dumps(info))
        tmp.replace(receipt)
        return info, False


def textures(root, cache):
    import UnityPy
    from UnityPy.enums import TextureFormat
    from importlib.metadata import version

    tools = {k: version(k) for k in ("UnityPy", "Pillow", "etcpak", "texture2ddecoder")}
    if not root.is_dir() or cache.resolve().is_relative_to(root.resolve()):
        raise ValueError("use a PC directory and separate private cache")
    cache.mkdir(exist_ok=True, parents=True, mode=0o700)
    records, raw_count, hits = [], 0, 0
    with asset_file(root) as stream:
        for obj in UnityPy.load(stream).objects:
            if obj.type.name != "Texture2D":
                continue
            if obj.assets_file.target_platform != 19:
                raise ValueError("expected Windows x64 assets")
            t = obj.read()
            fmt = TextureFormat(t.m_TextureFormat).name
            if fmt in RAW:
                raw_count += 1
                continue
            if (fmt not in BC or t.m_TextureDimension != 2 or t.m_ImageCount != 1
                    or t.m_ColorSpace not in (0, 1)):
                raise ValueError("unsupported texture layout")
            raw = texture_data(root / "Elin_Data", t)
            if len(raw) != t.m_CompleteImageSize:
                raise ValueError("unexpected source length")
            # Avoid another lossy compression pass on linear data maps.
            recipe = dict(engine=obj.assets_file.unity_version, schema=1, tools=tools,
                          source=hashlib.sha256(raw).hexdigest(), format=fmt,
                          width=t.m_Width, height=t.m_Height, levels=t.m_MipCount,
                          readable=t.m_IsReadable, colorSpace=t.m_ColorSpace,
                          target="ETC2_RGBA8" if t.m_ColorSpace == 1 else "RGBA32")
            info, hit = cached(cache, raw, recipe)
            hits += int(hit)
            records.append(dict(id=obj.path_id, recipe=recipe, **info))
    if not records and not raw_count:
        raise ValueError("no textures")
    return dict(staged=len(records), existingRaw=raw_count, hits=hits,
                outputBytes=sum(sum(item["sizes"]) for item in records), records=records)


def shader_records(first, lengths):
    """Bounds-check Unity 2021.3 program and parameter records across segments."""
    if len(first) < 4 or not lengths or lengths[0] != len(first):
        raise ValueError("missing shader directory")
    count, = struct.unpack_from("<I", first)
    end = 4 + 12 * count
    if count == 0 or end > len(first):
        raise ValueError("invalid shader directory size")
    for offset, size, segment in struct.iter_unpack("<III", memoryview(first)[4:end]):
        if (segment >= len(lengths) or not size or (segment == 0 and offset < end)
                or offset + size > lengths[segment]):
            raise ValueError("invalid shader record range")
    return count


def shader_contract(s):
    from lz4.block import decompress
    p = s.m_ParsedForm
    properties = tuple((x.m_Name, x.m_Type, x.m_DefTexture.m_TexDim) for x in p.m_PropInfo.m_Props)
    passes = tuple(tuple((x.m_Name, x.m_Type, x.m_UseName, x.m_ProgramMask) for x in sub.m_Passes)
                   for sub in p.m_SubShaders)
    blob = bytes(s.compressedBlob)
    platforms = set()
    records = {}
    for platform, offsets, sizes, lengths in zip(s.platforms, s.offsets, s.compressedLengths,
                                                 s.decompressedLengths, strict=True):
        if not offsets or platform in platforms:
            raise ValueError("missing or duplicate shader platform data")
        for index, (offset, size, length) in enumerate(zip(offsets, sizes, lengths, strict=True)):
            if (offset < 0 or size <= 0 or offset + size > len(blob) or
                    not 0 < length <= 128 << 20):
                raise ValueError("invalid shader chunk")
            raw = decompress(blob[offset:offset+size], uncompressed_size=length)
            if len(raw) != length:
                raise ValueError("invalid shader chunk length")
            if index == 0:
                records[platform] = shader_records(raw, lengths)
        platforms.add(platform)
    if not platforms:
        raise ValueError("missing shader platforms")
    return p.m_Name, (properties, passes, frozenset(p.m_KeywordNames), platforms, records)


def shaders(root, platform):
    import UnityPy
    items = {}
    with asset_file(root) as stream:
        for obj in UnityPy.load(stream).objects:
            if obj.type.name == "Shader":
                if obj.assets_file.target_platform != platform:
                    raise ValueError("unexpected shader asset platform")
                name, contract = shader_contract(obj.read())
                if not name or name in items:
                    raise ValueError("ambiguous shader name")
                items[name] = contract
    if not items:
        raise ValueError("no shaders")
    return items


def compare_shaders(pc, android):
    left, right = shaders(pc, 19), shaders(android, 13)
    counts = Counter()
    differences = {}
    totals = Counter()
    for name in sorted(left.keys() & right.keys()):
        a, b = left[name], right[name]
        for i, key in enumerate(("properties", "passes", "keywords")):
            counts[key] += int(a[i] == b[i])
        counts["matchingInterfaces"] += int(a[:3] == b[:3])
        if a[:3] != b[:3]:
            src, dst = ({n: (t, d) for n, t, d in props} for props in (a[0], b[0]))
            if len(src) != len(a[0]) or len(dst) != len(b[0]):
                raise ValueError("ambiguous shader property names")
            differences[name] = dict(
                changed={n: [src[n], dst[n]] for n in sorted(src.keys() & dst.keys())
                         if src[n] != dst[n]},
                added=sorted(dst.keys() - src.keys()), removed=sorted(src.keys() - dst.keys()),
                propertyOrderMatches=list(src) == list(dst),
                passesMatch=a[1] == b[1], keywordChanges=len(a[2] ^ b[2]))
        totals.update(b[4])
        counts["bothMobileBackends"] += int({9, 18} <= b[3])
        counts["desktopOnly"] += int(a[3] == {4})
    return dict(source=len(left), target=len(right), matchedNames=len(left.keys() & right.keys()),
                **counts, androidRecordsByPlatform=dict(totals), differences=differences, absentOnAndroid=sorted(left.keys() - right.keys()),
                onlyOnAndroid=sorted(right.keys() - left.keys()))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pc", type=Path)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--textures", type=Path, metavar="PRIVATE_CACHE")
    mode.add_argument("--compare-shaders", type=Path, metavar="ANDROID_BUILD")
    args = cli.parse_args()
    try:
        result = (textures(args.pc, args.textures) if args.textures else
                  compare_shaders(args.pc, args.compare_shaders))
        print(json.dumps(result, indent=2))
    except Exception as exc:
        sys.exit(f"Asset study failed ({type(exc).__name__}): {exc}")
