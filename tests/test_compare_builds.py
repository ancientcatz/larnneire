import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import zipfile

from scripts import compare_builds as builds


def fixture(name="Package/_Elona/a", bad_digest=False):
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as z:
        z.writestr(name, b"data")
    raw = content.getvalue()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as apk:
        apk.writestr(builds.CONTENT + "content.sha256",
                     "0" * 64 if bad_digest else hashlib.sha256(raw).hexdigest())
        apk.writestr(builds.CONTENT + "content.zip", raw)
    return zipfile.ZipFile(stream)


class ComparisonTests(unittest.TestCase):
    def test_matching_trees_and_release_delta(self):
        with tempfile.TemporaryDirectory() as tmp, fixture() as apk:
            root = Path(tmp)
            folder = root / "Package/_Elona"
            folder.mkdir(parents=True)
            (folder / "a").write_bytes(b"data")
            (root / "launcher.exe").write_bytes(b"ignored")
            base = builds.archive_files(apk)
            self.assertEqual(builds.content_summary(base),
                             builds.content_summary(builds.directory_files(root)))
            (folder / "a").write_bytes(b"diff")
            (folder / "b").write_bytes(b"new")
            self.assertEqual(builds.delta(base, builds.directory_files(root)),
                             dict(same=0, sameBytes=0, changed=1, added=1, removed=0))
            (folder / "b").unlink()
            (folder / "a").rename(folder / "b")
            self.assertEqual(builds.delta(base, builds.directory_files(root))["removed"], 1)

    def test_reject_unexpected_inputs(self):
        for name in ("User/../a", "/Custom/a", "User//a", "etc/b", "User/a\\b"):
            with fixture(name) as apk, self.assertRaises(ValueError):
                builds.archive_files(apk)
        with fixture(bad_digest=True) as apk, self.assertRaisesRegex(ValueError, "digest"):
            builds.archive_files(apk)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "Package").symlink_to(tmp)
            with self.assertRaises(ValueError):
                builds.directory_files(Path(tmp))

    def test_numeric_and_class_identity_are_independent(self):
        a = {1: (4, "Actor"), 2: (5, "Window")}
        b = {1: (6, "Actor"), 2: (5, "Other")}
        self.assertEqual(builds.compare_scene(a, b), dict(
            sharedObjectIDs=2, sharedScriptOccurrences=1, sameScriptIDAtObjectID=1,
            sameScriptIdentityAtObjectID=1))
