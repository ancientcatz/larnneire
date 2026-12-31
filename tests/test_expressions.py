import struct
import unittest

from scripts.check_expressions import check, sharing_types


class ExpressionTests(unittest.TestCase):
    def test_detect_missing_aot_code(self):
        names = ("MakeRun1", "Run1", "MakeRunVoid2", "RunVoid2")
        pointers = "g_Il2CppGenericMethodPointers[4] = { " + ", ".join(
            f"(Il2CppMethodPointer)&LightLambda_{name}_TisIl2CppFullySharedGenericAny_"
            f"TisIl2CppFullySharedGenericAny_mABC_gshared/* {slot}*/"
            for slot, name in enumerate(names)) + " };"
        methods = "\n".join(f"{{ {i + 10}, {i}, 0, -1}}," for i in range(4))
        table = "g_Il2CppInvokerPointers[1] = { RuntimeInvoker_Test, };"
        check(pointers, methods, table)
        for name in names:
            with self.subTest(name=name), self.assertRaises(ValueError):
                check(pointers.replace("_" + name + "_", "_Other_"), methods, table)
        for bad in ("", methods.replace(", 0, -1", ", -1, -1"), methods.replace(", 0, -1", ", 1, -1")):
            with self.assertRaises(ValueError):
                check(pointers, bad, table)
        with self.assertRaises(ValueError):
            check(pointers, methods, table.replace("RuntimeInvoker_Test", "NULL"))

    def test_metadata_markers_belong_to_generated_image(self):
        names = (b"__Generated\0Unity.IL2CPP.Metadata\0__Il2CppFullySharedGenericType\0"
                 b"__Il2CppFullySharedGenericStructType\0")
        data = bytearray(472) + names
        struct.pack_into("<II", data, 0, 0xfab11baf, 31)
        struct.pack_into("<II", data, 24, 472, len(names))
        struct.pack_into("<II", data, 160, 296, 176)
        struct.pack_into("<II", data, 168, 256, 40)
        struct.pack_into("<I", data, 268, 2)
        for index, cls in enumerate((b"GenericType", b"GenericStructType")):
            struct.pack_into("<II", data, 296 + 88 * index,
                             names.index(b"__Il2CppFullyShared" + cls), names.index(b"Unity."))
        sharing_types(data)
        for offset, value in [(268, 1), (268, 3), (300, 0), (256, 1), (384, 255)]:
            broken = data.copy()
            broken[offset] = value
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                sharing_types(broken)
