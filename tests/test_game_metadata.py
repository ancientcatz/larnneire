import struct
import unittest

from scripts.game_metadata import method_slot, type_index


class SceneRootTests(unittest.TestCase):
    def test_exact_assembly_and_type(self):
        from scripts.scene_roots import descriptor
        doc = descriptor({("First.dll", "", "Water"), ("First.dll", "UI", "Label")})
        self.assertEqual(len(doc.findall("assembly")), 1)
        module = doc.find("assembly")
        self.assertEqual(module.get("fullname"), "First")
        self.assertEqual([(t.get("fullname"), t.get("preserve")) for t in module],
                         [("Water", "all"), ("UI.Label", "all")])
        for invalid in [set(), {("First.dll", "", "*")}, {("../First.dll", "", "Water")}]:
            with self.assertRaises(ValueError):
                descriptor(invalid)


class GameMetadataTests(unittest.TestCase):
    def setUp(self):
        strings = b"\0Game\0Outer\0Inner\0Init\0"
        self.data = data = bytearray(472) + strings
        struct.pack_into("<III", data, 0, 0xfab11baf, 31, 256)
        for header, first, size in ((24, 472, len(strings)), (160, 256, 176),
                                    (128, 432, 4), (48, 436, 36)):
            struct.pack_into("<II", data, header, first, size)
        struct.pack_into("<II", data, 256, 6, 1)
        struct.pack_into("<H", data, 256 + 72, 1)
        struct.pack_into("<II", data, 344, 12, 0)
        struct.pack_into("<H", data, 344 + 64, 1)
        struct.pack_into("<I", data, 432, 1)
        struct.pack_into("<II16xIH4xH", data, 436, 18, 1, 0x06000007, 16, 0)
        self.images = {"Game.dll": dict(firstType=0, typeCount=2)}

    def test_nested_callback_uses_method_token(self):
        types = type_index(self.data, self.images)
        owner = types["Game.dll", "Game", "Outer/Inner"]
        self.assertEqual(method_slot(self.data, owner, "Init"), 6)
        self.assertIsNone(method_slot(self.data, 0, "Init"))
        for pos, value in ((440, 0), (464, 0), (470, 1)):
            data = self.data.copy()
            data[pos] = value
            self.assertIsNone(method_slot(data, owner, "Init"))

    def test_invalid_ranges_and_cycles(self):
        for pos, value in ((432, 0), (432, 2), (328, 2), (256, 255)):
            data = self.data.copy()
            data[pos] = value
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                type_index(data, self.images)
        for pos, value in ((408, 2), (463, 4)):
            data = self.data.copy()
            data[pos] = value
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                method_slot(data, 1, "Init")
