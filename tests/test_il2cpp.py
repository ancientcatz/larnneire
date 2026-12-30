from pathlib import Path
import struct
import tempfile
import unittest

from scripts.check_il2cpp import metadata
from scripts.run_il2cpp import finished


class CompilerTests(unittest.TestCase):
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
        for bad in (module.replace("0,1", "0,0"), module.replace("0,1", "0,-1"),
                    module.replace("0,1", "0,2"), module.replace("NULL", "Test_Verify_m456"),
                    module.replace("[2]", "[3]"), module.replace("Verify", "Other")):
            with self.assertRaises(ValueError):
                invokers(bad, table, ["Test_Verify"])
