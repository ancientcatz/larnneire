from importlib.util import find_spec
from pathlib import Path
import hashlib
import struct
import tempfile
from types import SimpleNamespace as Obj
import unittest
import zipfile

from scripts import mobile_assets as mobile


class AssetTests(unittest.TestCase):
    def test_split_order_and_gaps(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "sample.apk"
            base = "assets/bin/Data/sharedassets0.assets.split"
            with zipfile.ZipFile(path, "w") as z:
                for i in reversed(range(11)):
                    z.writestr(base + str(i), bytes([i]))
            with mobile.asset_file(path) as f:
                self.assertEqual(f.read(), bytes(range(11)))
            with zipfile.ZipFile(path, "a") as z:
                z.writestr(base + "12", b"")
            with self.assertRaises(ValueError), mobile.asset_file(path):
                pass

    def test_sidecar(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / (mobile.SHARED + ".resS")
            path.write_bytes(b"012")
            loc = Obj(offset=1, size=2, path=path.name)
            t = Obj(image_data=b"", m_StreamData=loc, m_CompleteImageSize=2)
            self.assertEqual(mobile.texture_data(path.parent, t), b"12")
            for name, offset in [("../" + path.name, 0), (path.name, -1), (path.name, 2)]:
                loc.path, loc.offset = name, offset
                with self.assertRaises(ValueError):
                    mobile.texture_data(path.parent, t)


@unittest.skipUnless(find_spec("UnityPy"), "install scripts/asset-tools.txt")
class CodecTests(unittest.TestCase):
    red = struct.pack("<HHI", 0xf800, 0, 0)
    blue = struct.pack("<HHI", 0x001f, 0, 0)

    def test_rows_channels_and_alpha(self):
        import texture2ddecoder
        raw = self.red + self.blue
        rgba, = mobile.convert(raw, "DXT1", 4, 8, 1, "RGBA32")
        self.assertEqual(rgba, bytes([255, 0, 0, 255])*16 + bytes([0, 0, 255, 255])*16)
        etc, = mobile.convert(raw, "DXT1", 4, 8, 1, "ETC2_RGBA8")
        bgra = texture2ddecoder.decode_etc2a8(etc, 4, 8)
        self.assertGreater(bgra[2], 240)
        self.assertGreater(bgra[-4], 240)
        dxt5 = bytes([64]) + bytes(7) + self.red
        etc, = mobile.convert(dxt5, "DXT5", 3, 2, 1, "ETC2_RGBA8")
        self.assertAlmostEqual(texture2ddecoder.decode_etc2a8(etc, 4, 4)[3], 64, delta=3)

    def test_cache_mips_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            raw = self.red + self.blue + self.red
            recipe = dict(format="DXT1", width=4, height=4, levels=3, target="ETC2_RGBA8",
                          source=hashlib.sha256(raw).hexdigest())
            cache = Path(d)
            result, hit = mobile.cached(cache, raw, recipe)
            self.assertFalse(hit)
            self.assertEqual(result["sizes"], [16]*3)
            self.assertEqual(mobile.cached(cache, raw, recipe), (result, True))
            (cache / (result["sha256"] + ".bin")).write_bytes(bytes(48))
            self.assertEqual(mobile.cached(cache, raw, recipe), (result, False))
            self.assertFalse(mobile.cached(cache, raw, dict(recipe, schema=2))[1])
            for src, levels in [(raw[1:], 3), (raw, 4)]:
                with self.assertRaises(ValueError):
                    list(mobile.convert(src, "DXT1", 4, 4, levels, "ETC2_RGBA8"))

    def test_shader_segments(self):
        directory = struct.pack("<4I", 1, 0, 4, 1)
        self.assertEqual(mobile.shader_records(directory, [16, 4]), 1)
        for args in [(0, 0, 4, 1), (2, 0, 4, 1), (1, 0, 1, 0), (1, 0, 0, 1),
                     (1, 1, 4, 1), (1, 0, 1, 2)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                mobile.shader_records(struct.pack("<4I", *args), [16, 4])

    def test_installed_shader_directories(self):
        import UnityPy
        from collections import Counter
        path = Path(".local/unity/AndroidPlayer/Data/unity default resources")
        if not path.is_file():
            self.skipTest("Android player data unavailable")
        counts = Counter()
        for obj in UnityPy.load(str(path)).objects:
            if obj.type.name == "Shader":
                counts.update(mobile.shader_contract(obj.read())[1][4])
        self.assertEqual(counts, {5: 18, 9: 41, 18: 46})

    def test_shader_chunks(self):
        from lz4.block import compress
        raw = struct.pack("<4I", 1, 16, 4, 0) + b"test"
        blob = compress(raw, store_size=False)
        form = Obj(m_Name="Simple", m_PropInfo=Obj(m_Props=[]), m_SubShaders=[], m_KeywordNames=[])
        shader = Obj(m_ParsedForm=form, compressedBlob=blob, platforms=[9], offsets=[[0]],
                     compressedLengths=[[len(blob)]], decompressedLengths=[[len(raw)]])
        self.assertEqual(mobile.shader_contract(shader)[1][3], {9})
        shader.offsets = [[1]]
        with self.assertRaises(ValueError):
            mobile.shader_contract(shader)


class ResourceTests(unittest.TestCase):
    def test_duplicate_path_ids_and_subassets(self):
        from scripts.resource_index import compare
        a = [("sheet", "Sprite", "icon", "resources.assets", 1),
             ("sheet", "Sprite", "item", "resources.assets", 2),
             ("old", "Texture2D", "atlas", "resources.assets", 3)]
        b = [("sheet", "Sprite", "item", "first", 1),
             ("sheet", "Sprite", "icon", "second", 1),
             ("new", "Texture2D", "atlas", "third", 1)]
        result = compare(a, b)
        self.assertEqual(result["uniquePathAndClass"], 0)
        self.assertEqual(result["uniquePathClassAndName"], 2)
        self.assertEqual(result["uniqueNameDifferentPath"], 1)
        self.assertEqual(compare(a, b + [b[0]])["uniquePathClassAndName"], 1)
