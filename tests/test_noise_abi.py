import unittest
from scripts.noise_abi import SCHEMA, managed


class NoiseTests(unittest.TestCase):
    def setUp(self):
        imports = [
            dict(EntryPoint=name, Result=result, Library=SCHEMA["library"], Flags=256,
                 Parameters=[dict(Type=t, Flags=0, MarshalAs=None) for t in params])
            for name, (result, *params) in SCHEMA["signatures"].items()
        ]
        self.asm = dict(Assembly=SCHEMA["assembly"], NoiseImports=imports,
                        SignatureSha256=SCHEMA["methodSignatureSha256"])

    def test_known(self):
        self.assertEqual(managed(dict(Assemblies=[self.asm])), 32)

    def test_linked_subset_is_explicit_and_nonempty(self):
        subset = dict(self.asm, NoiseImports=self.asm["NoiseImports"][:2])
        with self.assertRaises(ValueError):
            managed(subset)
        self.assertEqual(managed(subset, linked=True), 2)
        subset["NoiseImports"][0]["Result"] = "Other"
        with self.assertRaises(ValueError):
            managed(subset, linked=True)
        with self.assertRaises(ValueError):
            managed(dict(subset, NoiseImports=[]), linked=True)

    def test_changed(self):
        self.asm["NoiseImports"][1]["Parameters"][0]["Type"] = "System.UInt32"
        with self.assertRaises(ValueError):
            managed(self.asm)

    def test_duplicate(self):
        self.asm["NoiseImports"].append(self.asm["NoiseImports"][0])
        with self.assertRaises(ValueError):
            managed(self.asm)

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            managed(dict(Assemblies=[self.asm], UnreadableDLLs=1))
