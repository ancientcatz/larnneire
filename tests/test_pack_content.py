from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import pack_content as p


class PackTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name)
        self.root = self.out / "game"
        for name in ("User/start", "Custom/a", "Package/_Elona/地図", "unrelated.exe"):
            path = self.root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"fixture bytes")
        summary = p.content_summary(p.directory_files(self.root))
        self.assertEqual(summary["files"], 3)
        stub = patch.object(p, "profiles", return_value={("1", "unity"): summary})
        stub.start()
        self.addCleanup(stub.stop)

    def test_deterministic_and_tamper(self):
        a, b = self.out / "a", self.out / "b"
        report = p.write(self.root, a, "1", "unity")
        self.assertEqual(report, p.verify(a))
        p.write(self.root, b, "1", "unity")
        self.assertEqual(a.read_bytes(), b.read_bytes())
        a.write_bytes(a.read_bytes().replace(b"fixture bytes", b"changed bytes"))
        with self.assertRaises(ValueError):
            p.verify(a)
        with self.assertRaises(ValueError):
            p.write(self.root, b, "1", "unity")

    def test_refuse_unknown_changed_and_links(self):
        dest = self.out / "pack"
        with self.assertRaises(ValueError):
            p.write(self.root, dest, "2", "unity")
        (self.root / "User/save").write_bytes(b"private")
        with self.assertRaises(ValueError):
            p.write(self.root, dest, "1", "unity")
        (self.root / "User/linked").symlink_to(self.root / "unrelated.exe")
        with self.assertRaises(ValueError):
            p.write(self.root, dest, "1", "unity")
        self.assertFalse(dest.exists())

    def test_member_paths(self):
        for name in ("User/../other", "User//x", "/Custom/a", "Custom/x\\y", "Other/a"):
            with self.assertRaises(ValueError):
                p.safe(name)
