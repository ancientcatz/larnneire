import tempfile
import unittest
from xml.etree import ElementTree
from pathlib import Path

import UnityPy

from scripts.startup_fixture import CATALOG, objects, ptr, serialize, verify, validate_callbacks
from scripts.unity_report import settings


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.rows = objects()
        self.files = {name: serialize(rows, name) for name, rows in self.rows.items()}

    def test_incomplete_callback_profile(self):
        row = dict(assemblyName="Android", nameSpace="Larnneire", className="StartupProbe",
                   methodName="BeforeScene", loadTypes=1, isUnityClass=False)
        for rows in ([], [row], [row] * 3):
            with self.assertRaisesRegex(ValueError, "callback profile"):
                validate_callbacks(rows, b"", None)

    def test_android_settings(self):
        manifest = ElementTree.parse("android/player/AndroidManifest.xml").getroot()
        android = "{http://schemas.android.com/apk/res/android}"
        report = settings(self.files["globalgamemanagers"])
        player = report["PlayerSettings"]
        self.assertEqual(player["productName"], manifest.find("application").get(android + "label"))
        self.assertEqual(player["bundleVersion"], manifest.get(android + "versionName"))
        table, = UnityPy.load(self.files["globalgamemanagers"]).files.values()
        obj, = [o for o in table.objects.values() if o.class_id == 129]
        self.assertEqual(obj.read_typetree()["defaultScreenOrientation"], 3)
        fields = obj.read_typetree()
        self.assertEqual(fields["m_ColorGamuts"], [0])
        self.assertEqual(fields["m_StackTraceTypes"], [1] * 6)
        self.assertTrue(any(fields["productGUID"].values()))
        self.assertEqual(manifest.find("application/activity").get(android + "screenOrientation"),
                         "landscape")

    def test_resolve_scene(self):
        verify(self.files)
        build = settings(self.files["globalgamemanagers"])["BuildSettings"]
        self.assertEqual(build, {"m_Version": "2021.3.45f2", "m_GraphicsAPIs": [11]})
        with tempfile.TemporaryDirectory() as root:
            for name, data in self.files.items():
                (Path(root) / name).write_bytes(data)
            env = UnityPy.Environment()
            for path in Path(root).iterdir():
                env.load_file(path.read_bytes(), name=path.name)
            manager, = [o.read() for o in env.objects if o.class_id == 147]
            key, asset = manager.m_Container[0]
            self.assertEqual(key, "checkblocks")
            texture = asset.read()
            self.assertEqual(texture.m_Name, "CheckBlocks")
            self.assertEqual(texture.m_Script.encode("utf8", "surrogateescape"),
                             bytes.fromhex("ff00000000000000f800000200000000"
                                           "ff000000000000000000f80200000000"))
            behaviour, = [o.read() for o in env.objects if o.class_id == 114]
            self.assertEqual(behaviour.m_GameObject.read().m_Name, "Probe")
            script = behaviour.m_Script.read()
            self.assertEqual((script.m_AssemblyName, script.m_Namespace, script.m_ClassName),
                             ("Android.dll", "Larnneire", "ProbeScene"))

    def test_reject_inconsistent_scene(self):
        for name, index, change in [
            ("level0", 2, dict(m_Script=ptr(1))),
            ("level0", 2, dict(m_Enabled=0)),
            ("globalgamemanagers", 0, dict(bundleVersion="wrong")),
            ("globalgamemanagers", 1, dict(scenes=[])),
            ("globalgamemanagers", 2, dict(m_Scripts=[ptr(2, 1)])),
            ("globalgamemanagers", 3, dict(m_Container=[("checkblocks", ptr(1, 1))])),
            ("resources.assets", 0, dict(m_Script="corrupt")),
            (CATALOG, 0, dict(m_AssemblyName="Assembly-CSharp.dll")),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                rows = objects()[name]
                rows[index][1].update(change)
                verify(self.files | {name: serialize(rows, name)})


class ManagerTests(unittest.TestCase):
    def test_quality_remaps_android_default(self):
        from scripts.startup_fixture import android_quality
        levels = [dict(name=name, excludedTargetPlatforms=[], blendWeights=2, maximumLODLevel=0)
                  for name in ("Low", "Medium", "High")]
        source = dict(m_QualitySettings=levels, m_PerPlatformDefaultQuality={"Android": 1})
        levels[0]["excludedTargetPlatforms"] = ["Android"]
        quality = android_quality(source)
        self.assertEqual(quality["m_CurrentQuality"], 0)
        self.assertEqual(quality["m_QualitySettings"][0]["name"], "Medium")
        levels[1]["excludedTargetPlatforms"] = ["Android"]
        with self.assertRaisesRegex(ValueError, "excluded"):
            android_quality(source)
        source["m_PerPlatformDefaultQuality"]["Android"] = -1
        with self.assertRaisesRegex(ValueError, "index"):
            android_quality(source)

    def test_reject_unknown_template(self):
        from scripts.startup_fixture import template_managers
        with self.assertRaisesRegex(ValueError, "template"):
            template_managers(Path(__file__))

    def test_installed_template_readback(self):
        from scripts.startup_fixture import TEMPLATE, template_managers
        if not TEMPLATE.is_file():
            self.skipTest("Unity 3D template not installed")
        managers = template_managers(TEMPLATE)
        files = {name: serialize(rows, name) for name, rows in objects(managers).items()}
        verify(files, managers)
        env = UnityPy.load(files["globalgamemanagers"])
        parsed = {obj.type.name: obj.read() for obj in env.objects}
        quality = parsed["QualitySettings"]
        names = [q.name for q in quality.m_QualitySettings]
        self.assertEqual(names, parsed["PlayerSettings"].qualitySettingsNames)
        self.assertEqual(names[quality.m_CurrentQuality], "Medium")
        self.assertAlmostEqual(parsed["TimeManager"].m_TimeScale, 1)
        self.assertEqual(len(parsed["InputManager"].m_Axes), 18)
        self.assertEqual(len(parsed["TagManager"].layers), 32)
        self.assertEqual(parsed["AudioManager"].m_RealVoiceCount, 32)


class GraphicsTests(unittest.TestCase):
    def test_release_hashes(self):
        from scripts.startup_fixture import type_hash
        # Native type signatures observed in the installed Android default resources.
        for kind, expected in {
                115: "f46e8e30ecc293493f18ab27134210ee",
                48: "f0c184272a05e54447e36366ec4876a6",
                72: "abd9135b8ce83d043fef4e9ec7f53366",
                28: "0d08414cfd5bdb0d22792011bda9ab26",
                21: "c60098ac66a28b50aa0580db11bf018c",
                128: "6a15532222689268bc8a148f4e84e7ab",
                43: "b5516dd9b9d6b7d5643b75df1847c5c9",
                213: "7012a9da776ed53774e22013565dbbd2"}.items():
            self.assertEqual(type_hash(kind).hex(), expected)
        self.assertEqual(type_hash(114), bytes(16))

    def test_corrupt_type_signature(self):
        from scripts.startup_fixture import type_hash
        files = {name: serialize(rows, name) for name, rows in objects().items()}
        files[CATALOG] = files[CATALOG].replace(type_hash(115), bytes(16), 1)
        with self.assertRaisesRegex(ValueError, "type hash"):
            verify(files)

    def test_shader_bindings(self):
        from scripts import probe_shader
        with tempfile.TemporaryDirectory() as root:
            for name, rows in objects().items():
                (Path(root) / name).write_bytes(serialize(rows, name))
            env = UnityPy.Environment()
            for path in Path(root).iterdir():
                env.load_file(path.read_bytes(), name=path.name)
            settings, = [o.read() for o in env.objects if o.class_id == 30]
            resources, = [o.read() for o in env.objects if o.class_id == 147]
            for tier in range(1, 4):
                self.assertEqual(getattr(settings, f"m_TierSettings_Tier{tier}").renderingPath, 1)
            shader, = settings.m_AlwaysIncludedShaders
            self.assertEqual(shader.deref(), dict(resources.m_Container)["checktexture"].deref())
            asset = shader.read()
            self.assertEqual(probe_shader.extract(asset), (probe_shader.VERTEX, probe_shader.FRAGMENT))
            asset.m_ParsedForm.m_SubShaders[0].m_Passes[0].progVertex.m_ParameterBlobIndices[0][0] = 1
            with self.assertRaisesRegex(ValueError, "tier"):
                probe_shader.extract(asset)


class RuntimeAttachmentTests(unittest.TestCase):
    def test_player_manager_slots(self):
        from scripts.startup_fixture import TEMPLATE, template_managers
        if not TEMPLATE.is_file():
            self.skipTest("Unity 3D template not installed")
        managers = template_managers(TEMPLATE)
        files = {n: serialize(r, n, True) for n, r in objects(managers, True).items()}
        verify(files, managers, True)
        table, = UnityPy.load(files["globalgamemanagers"]).files.values()
        self.assertEqual([table.objects[i].class_id for i in (1, 2, 11, 7, 12, 17)],
                         [129, 13, 141, 30, 47, 300])
        self.assertEqual(set(table.objects), set(range(1, 21)))
        for i in (10, 15):
            self.assertEqual(len(table.objects[i].read_typetree()["m_LayerCollisionMatrix"]), 32)
        self.assertEqual(table.objects[17].byte_size, 0)

    def test_no_serialized_managed_identity(self):
        from scripts import probe_shader
        rows = objects(attach=True)
        files = {n: serialize(r, n, True) for n, r in rows.items()}
        verify(files, attach=True)
        self.assertEqual([k for k, _ in rows["level0"]], [1, 4])
        self.assertEqual(rows["level0"][0][1]["m_Component"], [{"component": ptr(2)}])
        self.assertEqual(rows[CATALOG], [(150, {})])
        self.assertEqual(dict(rows["globalgamemanagers"])[116]["m_Scripts"], [])
        self.assertEqual(len(probe_shader.read_resources(files)[0]), 32)
        for file in (CATALOG, "level0", "globalgamemanagers"):
            with self.subTest(file=file), self.assertRaises(ValueError):
                verify(files | {file: serialize(objects()[file], file)}, attach=True)

    def test_attachment_requires_callback(self):
        rows = [dict(assemblyName=a, nameSpace=n, className=c, methodName=m, loadTypes=t, isUnityClass=u)
                for a, n, c, m, t, u in (
                    ("Android", "Larnneire", "StartupProbe", "BeforeScene", 1, False),
                    ("UnityEngine.CoreModule", "Unity.Collections", "NativeLeakDetection", "Initialize", 0, True),
                    ("UnityEngine.CoreModule", "UnityEngine.Experimental.Rendering",
                     "ScriptableRuntimeReflectionSystemSettings", "ScriptingDirtyReflectionSystemInstance", 0, True))]
        with self.assertRaisesRegex(ValueError, "callback profile"):
            validate_callbacks(rows, b"", None, attach=True)
