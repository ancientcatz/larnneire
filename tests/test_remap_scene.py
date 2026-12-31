from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from scripts.remap_scene import Binding, match, preserve_padding, publish


class RemapTests(unittest.TestCase):
    def setUp(self):
        self.base = Binding(1, ("Root", "View"), ("UI", "", "Panel"), b"hash", 5, (), b"data")

    def test_reordered_components(self):
        a = self.base
        b = replace(a, component=2, identity=("Core", "", "Clock"), script=6)
        pairs = match([a, b], [replace(b, component=1, script=31), replace(a, component=2, script=32)])
        self.assertEqual([(x.component, y.script) for x, y in pairs], [(1, 32), (2, 31)])

    def test_duplicate_refinement(self):
        for discriminator in (dict(rect=((1, 0),)), dict(payload=b"different")):
            a = self.base
            b = replace(a, component=2, **discriminator)
            self.assertEqual(match([a, b], [b, a]), [(a, a), (b, b)])

    def test_ambiguous_or_missing(self):
        a = self.base
        b = replace(a, component=2)
        for left, right in [([a, b], [b, a]), ([a], []), ([a], [replace(b, owner=("other",))])]:
            with self.assertRaises(ValueError):
                match(left, right)

    def test_inconsistent_script_table(self):
        a = self.base
        b = replace(a, component=2, owner=("Other",))
        with self.assertRaises(ValueError):
            match([a, b], [a, replace(b, script=9)])

    def test_writer_normalization(self):
        def file(n, value):
            return bytes(24) + n.to_bytes(8, "big") + bytes(16) + value + bytes(n - 52)
        self.assertEqual(preserve_padding(file(52, b"abcd"), file(56, b"abcd"), file(56, b"1234")),
                         file(52, b"1234"))
        with self.assertRaises(ValueError):
            preserve_padding(file(52, b"abcd"), file(56, b"abcz"), file(56, b"1234"))

    def test_existing_output_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "copy"
            publish(path, b"first")
            with self.assertRaises(FileExistsError):
                publish(path, b"second")
            self.assertEqual(path.read_bytes(), b"first")


class HeaderProjectionTests(unittest.TestCase):
    def setUp(self):
        import hashlib
        from types import SimpleNamespace
        from scripts.remap_scene import HEADER_RULES
        r = HEADER_RULES[0]
        self.pc = SimpleNamespace(target_platform=19, unity_version="2021.3.45f2")
        self.android = SimpleNamespace(target_platform=13, unity_version="2021.3.45f2")
        def binding(layout):
            return Binding(7, ("Editor", "World Inspector"), ("Elin.dll", "", "WorldInspector"),
                           bytes.fromhex(layout), 8, (), hashlib.sha256(b"").digest(),
                           bytes.fromhex(r["scriptID"]), bytes.fromhex(layout))
        self.left, self.right = binding(r["sourceLayout"]), binding(r["targetLayout"])

    def test_equal_layout_alone_is_insufficient(self):
        from scripts.remap_scene import layout_issues
        left = self.left
        moved = replace(left, component=101, script=500)
        self.assertEqual(layout_issues(left, moved), [])
        self.assertEqual(layout_issues(left, self.right), ["layout"])
        for changes, expected in [
                (dict(script_id=bytes(16)), "script-id"),
                (dict(properties=bytes(16)), "target-properties"),
                (dict(identity=("Other", "", "WorldInspector")), "identity")]:
            with self.subTest(changes=changes):
                self.assertEqual(layout_issues(left, replace(moved, **changes)), [expected])
        for bad in [b"", bytes(16), b"too short"]:
            broken = replace(left, layout=bad, properties=bad, script_id=bad)
            self.assertEqual(layout_issues(broken, broken),
                             ["script-id", "source-properties", "target-properties"])

    def test_execution_order_is_independent_of_layout(self):
        from scripts.remap_scene import layout_issues, order_changes
        other = replace(self.left, execution_order=10)
        self.assertEqual(layout_issues(self.left, other), [])
        change, = order_changes([(self.left, other)])
        self.assertEqual((change["source"], change["target"]), (0, 10))

    def test_rule_is_narrow(self):
        from scripts.remap_scene import header_rule
        self.assertTrue(header_rule(self.pc, self.android, self.left, self.right))
        for edit in (dict(payload=b"field"), dict(script_id=b"other"), dict(properties=b"other"),
                     dict(execution_order=1), dict(owner=("Other",)), dict(identity=("Other", "", "WorldInspector")),
                     dict(layout=b"new", properties=b"new")):
            self.assertFalse(header_rule(self.pc, self.android, self.left, replace(self.right, **edit)))
        self.assertFalse(header_rule(self.android, self.pc, self.right, self.left))
        self.android.unity_version = "2021.3.46f1"
        self.assertFalse(header_rule(self.pc, self.android, self.left, self.right))

    def test_target_pointers_and_payload_guard(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from scripts.remap_scene import project_header
        def encode(obj, mb):
            return bytes([mb.m_GameObject, mb.m_Script, mb.m_Enabled])
        def obj(owner, script, enabled, extra=b""):
            return SimpleNamespace(parse_monobehaviour_head=lambda: SimpleNamespace(
                m_GameObject=owner, m_Script=script, m_Enabled=enabled),
                get_raw_data=lambda: bytes([owner, script, enabled]) + extra)
        self.pc.objects = {7: obj(5, 9, 1)}
        with patch("scripts.remap_scene.header_bytes", encode):
            for enabled, extra, expected in [(1, b"", True), (0, b"", False), (1, b"field", False)]:
                self.android.objects = {7: obj(3, 4, enabled, extra)}
                self.assertEqual(project_header(self.pc, self.android, self.left, self.right), expected)


class ReferenceTests(unittest.TestCase):
    def test_only_typed_reference_changes(self):
        from scripts.scene_references import project
        left = [{"m_FileID": 2, "m_PathID": 5}, 5]
        right = [{"m_FileID": 2, "m_PathID": 9}, 9]
        changes = []
        project(left, right, lambda *args: changes.append(args))
        self.assertEqual(changes, [(2, 5, 9)])
        self.assertEqual(left[1], 5)
        right[0]["m_FileID"] = 3
        for invalid in (right, [], [1, 2], [{"m_FileID": 2}, 5]):
            with self.assertRaises(ValueError):
                project(left, invalid, lambda *args: None)
