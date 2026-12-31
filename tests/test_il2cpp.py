from pathlib import Path
import struct
import tempfile
import unittest

from scripts.check_il2cpp import metadata, startup_binding
from scripts.run_il2cpp import finished


class CompilerTests(unittest.TestCase):
    def test_android_startup_ownership(self):
        strings = (b"Android.dll\0ProbeScene\0Larnneire\0Start\0MobileTexture\0NoiseSmoke\0"
                   b"AotSmoke\0Verify\0Sample\0get_Value\0set_Value\0Identity\0mscorlib.dll\0")
        blob = bytearray(420) + strings
        struct.pack_into("<III", blob, 0, 0xfab11baf, 31, 256)
        for header, offset, size in [(24, 420, len(strings)), (168, 256, 40),
                                     (160, 296, 88), (48, 384, 36)]:
            struct.pack_into("<II", blob, header, offset, size)
        struct.pack_into("<I", blob, 268, 1)  # image type count
        struct.pack_into("<II", blob, 296, strings.index(b"ProbeScene"), strings.index(b"Larnneire"))
        struct.pack_into("<H", blob, 360, 1)  # type method count
        struct.pack_into("<I", blob, 384, strings.index(b"Start"))
        metadata(blob, "Android")
        callback = blob.copy()
        callback[412] = 16
        startup_binding(callback, 420, len(strings), static=True)
        for wrong in (dict(static=False), dict(static=True, namespace_name=b"Other"),
                      dict(static=True, image_name=b"Other.dll"), dict(static=True, method_name=b"Other")):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                startup_binding(callback, 420, len(strings), **wrong)
        # Keep the strings intact while breaking each link in the startup chain.
        for offset, value in [(256, 1), (268, 2), (300, 0), (332, 1), (384, 0),
                              (388, 1), (412, 16), (418, 1)]:
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                broken = blob.copy()
                broken[offset] = value
                metadata(broken, "Android")

    def test_forwarded_engine_type(self):
        strings = b"Core.dll\0UnityEngine.dll\0UnityEngine\0Handler\0Register\0"
        data = bytearray(464) + strings
        for header, offset, size in [(168, 256, 80), (160, 336, 88),
                                     (48, 424, 36), (248, 460, 4)]:
            struct.pack_into("<II", data, header, offset, size)
        struct.pack_into("<I", data, 268, 1)
        struct.pack_into("<I", data, 296, strings.index(b"UnityEngine.dll"))
        struct.pack_into("<I", data, 316, 1)
        struct.pack_into("<II", data, 336, strings.index(b"Handler"), strings.index(b"UnityEngine\0"))
        struct.pack_into("<H", data, 400, 1)
        struct.pack_into("<I", data, 424, strings.index(b"Register"))
        struct.pack_into("<H", data, 452, 16)

        def check(blob):
            startup_binding(blob, 464, len(strings), b"Handler", b"Register", True,
                            b"Core.dll", b"UnityEngine", via_image=b"UnityEngine.dll")

        check(data)
        for offset, value in [(296, 0), (312, 1), (316, 0), (460, 1), (452, 0)]:
            broken = data.copy()
            broken[offset] = value
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                check(broken)

    def test_tables_and_fixture(self):
        strings = b"Smoke.dll\0AotSmoke\0Verify\0Sample\0get_Value\0set_Value\0Identity\0mscorlib.dll\0"
        blob = bytearray(256) + strings
        struct.pack_into("<III", blob, 0, 0xfab11baf, 31, 256)
        struct.pack_into("<II", blob, 24, 256, len(strings))
        metadata(blob, "Smoke")
        with self.assertRaises(ValueError):
            metadata(blob, "Android")
        with self.assertRaises(ValueError):
            metadata(blob[:-1], "Smoke")
        blob[4] = 29
        with self.assertRaises(ValueError):
            metadata(blob, "Smoke")

    def test_shutdown_requires_current_trace_state_and_binary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lib = root / "libil2cpp.so"
            trace = root / "backend_profiler1.traceevents"
            (root / "TundraBuildState.state").touch()
            trace.write_bytes(b'"FinalProgram"')
            self.assertFalse(finished(root, lib, 0))
            lib.touch()
            self.assertFalse(finished(root, lib, 0))
            trace.write_bytes(b'"FinalProgram" "ProfilerWriteOutput"')
            self.assertFalse(finished(root, lib, trace.stat().st_mtime_ns + 1))
            self.assertTrue(finished(root, lib, 0))

    def test_runtime_invokers(self):
        from scripts.check_il2cpp import invokers
        module = "s_methodPointers[2] = {NULL, Test_Verify_m123,}; s_InvokerIndices[2] = {0,1,};"
        table = "g_Il2CppInvokerPointers[2] = {NULL, RuntimeInvoker_FalseVoid,};"
        invokers(module, table, ["Test_Verify"])
        signature = table.replace("FalseVoid", "FalseVoid_t" + "A" * 40)
        invokers(module, signature, ["Test_Verify"], static_void=True)
        with self.assertRaisesRegex(ValueError, "signature"):
            invokers(module, signature.replace("FalseVoid", "TrueVoid"), ["Test_Verify"], static_void=True)
        for bad in (module.replace("0,1", "0,0"), module.replace("0,1", "0,-1"),
                    module.replace("0,1", "0,2"), module.replace("NULL", "Test_Verify_m456"),
                    module.replace("[2]", "[3]"), module.replace("Verify", "Other")):
            with self.assertRaises(ValueError):
                invokers(bad, table, ["Test_Verify"])
