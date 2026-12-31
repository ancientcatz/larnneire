import json
from pathlib import Path
import tempfile
import unittest

from scripts.game_package import catalogs


class CatalogTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        for folder in ("input", "trim"):
            (self.directory / folder).mkdir()
        self.names = ["UnityEngine.dll", "UnityEngine.UI.dll", "Elin.dll", "Assembly-CSharp-firstpass.dll"]
        for name in self.names:
            (self.directory / "trim" / name).touch()
        self.original = dict(names=self.names + ["ReferenceOnly.dll"], types=[2, 16, 16, 16, 16])
        self.rows = [dict(assemblyName="Elin", methodName=str(i)) for i in range(22)]
        self.write_rows()

    def write_rows(self):
        (self.directory / "callbacks.json").write_text(json.dumps(dict(root=self.rows)))

    def test_keep_order_and_types(self):
        result = catalogs(self.directory, self.original)
        self.assertEqual(result["ScriptingAssemblies.json"], dict(names=self.names, types=[2, 16, 16, 16]))
        self.assertEqual(result["RuntimeInitializeOnLoads.json"]["root"], self.rows)

    def test_reject_unavailable_callback(self):
        self.rows[0]["assemblyName"] = "ReferenceOnly"
        self.write_rows()
        with self.assertRaises(ValueError):
            catalogs(self.directory, self.original)

    def test_reject_unknown_project_assembly(self):
        for folder in ("input", "trim"):
            (self.directory / folder / "Extra.dll").touch()
        with self.assertRaises(ValueError):
            catalogs(self.directory, self.original)
