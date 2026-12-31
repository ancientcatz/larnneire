import unittest
from scripts.check_android_imports import SCHEMA, verify


class ImportTests(unittest.TestCase):
    def setUp(self):
        entries = ["NewFastNoiseSIMD", "NativeSetSeed", "NativeFillNoiseSet"]
        entries += sorted(SCHEMA["signatures"].keys() - set(entries))[:19]
        self.report = {"Filtered": False}
        for stage, count in (("Callbacks", 22), ("Scene", 69)):
            self.report[stage] = dict(Roots=count, Methods=100, Unresolved=[], ExternalCallSites={},
                                      Imports=[])
        self.report["Scene"]["Imports"] = [
            dict(Library=SCHEMA["library"], Entry=name) for name in entries]

    def test_offline(self):
        verify(self.report)

    def test_desktop(self):
        for stage in ("Scene", "Callbacks"):
            for lib in ("user32.dll", "steam_api64", "KERNEL32.DLL"):
                with self.subTest(stage=stage, lib=lib), self.assertRaises(ValueError):
                    self.report[stage]["Imports"].append(dict(Library=lib, Entry="Init"))
                    try:
                        verify(self.report)
                    finally:
                        self.report[stage]["Imports"].pop()

    def test_incomplete(self):
        for change in (dict(Roots=68), dict(Imports=[]), dict(Unresolved=["Unknown"]),
                       dict(ExternalCallSites={"System.Windows.Forms": 1})):
            with self.assertRaises(ValueError):
                verify(self.report | {"Scene": self.report["Scene"] | change})
        with self.assertRaises(ValueError):
            verify(self.report | {"Filtered": True})
