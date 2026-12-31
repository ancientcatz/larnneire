"""Write a synthetic Unity v22 serialization experiment, never a player payload."""
import argparse
import hashlib
from functools import lru_cache
import tarfile
import json
import re
from pathlib import Path
import struct
import subprocess

import UnityPy
from UnityPy.helpers import Tpk
from UnityPy.helpers.Tpk import get_typetree_node
from UnityPy.helpers.TypeTreeHelper import write_typetree
from UnityPy.helpers.UnityVersion import UnityVersion
from UnityPy.streams import EndianBinaryWriter

if __package__:
    from . import probe_shader
    from .mobile_assets import check_blocks
    from .check_il2cpp import inspect, metadata, validate_header, invokers, startup_binding, engine_bindings
else:
    import probe_shader
    from mobile_assets import check_blocks
    from check_il2cpp import inspect, metadata, validate_header, invokers, startup_binding, engine_bindings

VERSION = "2021.3.45f2"
CATALOG = "globalgamemanagers.assets"


def schema(kind):
    return get_typetree_node(kind, UnityVersion.from_str(VERSION))


def blank(node):
    if node.m_Type == "string":
        return ""
    if not node.m_Children:
        return 0
    if node.m_Children[0].m_Type == "Array":
        return []
    return {c.m_Name: blank(c) for c in node.m_Children}


def ptr(path, file=0):
    return {"m_FileID": file, "m_PathID": path}


EXTERNALS = {"globalgamemanagers": [CATALOG, "resources.assets"], "level0": [CATALOG]}


TEMPLATE_SHA = "53e8147cb93e29e75efbd92c8f6ab3ff9f8193b3602ee904b278b38aca8bd2e8"
TEMPLATE = Path(".local/unity/Editor/Data/Resources/PackageManager/ProjectTemplates/"
                "com.unity.template.3d-8.1.3.tgz")


def release_value(node, value):
    """Project template fields into the release layout, including float32 rounding."""
    if node.m_Type == "string":
        return "" if value is None else str(value)
    if node.m_Type == "float":
        return struct.unpack("<f", struct.pack("<f", value))[0]
    if not node.m_Children:
        return value
    if node.m_Children[0].m_Type == "Array":
        item = node.m_Children[0].m_Children[1]
        return [release_value(item, entry) for entry in value]
    return {c.m_Name: release_value(c, value[c.m_Name]) for c in node.m_Children}


def android_quality(source):
    levels = source["m_QualitySettings"]
    index = source["m_PerPlatformDefaultQuality"]["Android"]
    if not 0 <= index < len(levels):
        raise ValueError("invalid Android quality index")
    kept = []
    current = None
    for i, level in enumerate(levels):
        if "Android" in level["excludedTargetPlatforms"]:
            continue
        if i == index:
            current = len(kept)
        # The bundled template predates the release skinWeights field.
        kept.append(dict(level, skinWeights=level["blendWeights"], realtimeGICPUUsage=0,
                         customRenderPipeline=ptr(0)))
    if current is None:
        raise ValueError("Android default quality was excluded")
    return dict(m_CurrentQuality=current, m_QualitySettings=kept,
                m_StrippedMaximumLODLevel=min(q["maximumLODLevel"] for q in kept))


def template_managers(path):
    import yaml

    result = []
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != TEMPLATE_SHA:
            raise ValueError("expected Unity 3D template 8.1.3 from 2021.3.45f2")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:gz") as tar:
            for kind in (5, 11, 13, 78, 47, 55, 19, 126, 236):
                node = schema(kind)
                stem = {55: "DynamicsManager", 126: "NavMeshAreas"}.get(kind, node.m_Type)
                filename = "package/ProjectData~/ProjectSettings/" + stem + ".asset"
                with tar.extractfile(filename) as asset:
                    lines = asset.read().decode().splitlines()
                if lines[2] != f"--- !u!{kind} &1":
                    raise ValueError("unexpected manager class in " + filename)
                source = yaml.safe_load("\n".join(lines[3:]))[node.m_Type]
                if kind in (19, 55):
                    source["m_DefaultMaterial"] = ptr(0)
                    source["m_LayerCollisionMatrix"] = list(struct.unpack(
                        "<32I", bytes.fromhex(source["m_LayerCollisionMatrix"])))
                if kind == 19:
                    source["m_SimulationMode"] = 0
                if kind == 55:
                    source.update(m_DefaultMaxDepenetrationVelocity=10,
                                  m_DefaultMaxAngularSpeed=source["m_DefaultMaxAngluarSpeed"],
                                  m_ClothGravity=source["m_Gravity"], m_SolverType=0,
                                  m_ImprovedPatchFriction=False)
                if kind == 126:
                    for agent in source["m_Settings"]:
                        agent.update(maxJobWorkers=0, preserveTilesOutsideBounds=False)
                if kind == 47:
                    source = android_quality(source)
                if kind == 13:
                    source["m_UsePhysicalKeys"] = False
                result.append((kind, release_value(node, source)))
    return result


@lru_cache(maxsize=None)
def type_hash(kind):
    """Unity release type signature. MD4 is required by this legacy file format."""
    if kind == 114:
        # The built-in tree omits the managed class-specific data.
        return bytes(16)
    db = Tpk.TPKTYPETREE
    root = db.ClassInformation[kind].getVersionedClass(UnityVersion.from_str(VERSION)).ReleaseRootNode
    payload = bytearray()

    def visit(index):
        node = db.NodeBuffer[index]
        payload.extend(db.StringBuffer[node.TypeName].encode())
        payload.extend(db.StringBuffer[node.Name].encode())
        # Preserve array flags omitted by the high-level UnityPy node converter.
        payload.extend(struct.pack("<iiii", node.ByteSize, node.TypeFlags,
                                   node.Version, node.MetaFlag & 0x4000))
        for sub in node.SubNodes:
            visit(sub)

    visit(root)
    return subprocess.check_output(["openssl", "dgst", "-provider", "legacy", "-md4", "-binary"],
                                   input=payload)


def graphics():
    # Synthetic forward-only profile. No references to editor built-in assets.
    values = blank(schema(30))
    values["m_DefaultRenderingLayerMask"] = 1
    values["m_TransparencySortAxis"]["z"] = 1
    values["m_AlwaysIncludedShaders"] = [ptr(2, 2)]
    for tier in range(1, 4):
        values[f"m_TierSettings_Tier{tier}"]["renderingPath"] = 1
    values["m_ShaderDefinesPerShaderCompiler"] = [
        dict(shaderPlatform=probe_shader.GLES3_PLUS, defines_Tier1=[], defines_Tier2=[], defines_Tier3=[])]
    return values


# ManagerContext::InitializeClasses in the pinned ARM64 player. LoadManager
# uses the slot plus one as the path ID, even when some classes are absent.
MANAGER_CLASSES = (129, 13, 78, 11, 94, 116, 30, 5, 98, 55, 141, 47, 147, 126,
                   19, 236, 300, 310, 1403656975, 937362698)


def object_id(name, kind, index):
    if name == "globalgamemanagers":
        return MANAGER_CLASSES.index(kind) + 1
    return index + 1


def objects(managers=(), attach=False):
    quality = dict(managers).get(47, {}).get("m_QualitySettings", [])
    script = ptr(1, 1)
    files = {
        "resources.assets": [(49, dict(m_Name="CheckBlocks",
                                       m_Script=check_blocks().decode("utf8", "surrogateescape"))),
                             (48, probe_shader.shader(schema(48), blank))],
        CATALOG: [(115, dict(m_Name="ProbeScene", m_ClassName="ProbeScene",
                             m_Namespace="Larnneire", m_AssemblyName="Android.dll"))],
        "globalgamemanagers": [
            (129, dict(companyName="Larnneire", productName="Larnneire Donor",
                       bundleVersion="0.4.0", defaultScreenOrientation=3,
                       # Packed int arrays in the 3D template's ProjectSettings.asset.
                       m_StackTraceTypes=[1] * 6, m_ColorGamuts=[0],
                       defaultScreenWidth=1920, defaultScreenHeight=1080,
                       productGUID={f"data[{i}]": v for i, v in enumerate(struct.unpack(
                           "<4I", hashlib.sha256(b"io.github.ancientcatz.larnneire.donor").digest()[:16]))},
                       qualitySettingsNames=[q["name"] for q in quality],
                       defaultIsNativeResolution=True, androidStartInFullscreen=True,
                       m_ShowUnitySplashScreen=True, m_SplashScreenOverlayOpacity=1.0)),
            (141, dict(scenes=["Assets/Probe.unity"], m_Version=VERSION, m_GraphicsAPIs=[11])),
            (116, dict(m_Scripts=[script])),
            (147, dict(m_Container=[("checkblocks", ptr(1, 2)), ("checktexture", ptr(2, 2))])),
            (30, graphics()), *managers],
        "level0": [
            (1, dict(m_Name="Probe", m_IsActive=True,
                     m_Component=[dict(component=ptr(i)) for i in (2, 3)])),
            (4, dict(m_GameObject=ptr(1), m_LocalRotation=dict(x=0, y=0, z=0, w=1),
                     m_LocalScale=dict(x=1, y=1, z=1))),
            (114, dict(m_GameObject=ptr(1), m_Enabled=1, m_Script=script))],
    }


    if attach:
        # AttachProbe adds the component by type after scene load. No managed
        # component, MonoScript, script index, or properties hash is serialized.
        files[CATALOG] = [(150, {})]
        files["globalgamemanagers"][2] = (116, dict(m_Scripts=[]))
        files["globalgamemanagers"].extend((kind, {}) for kind in
                                           (94, 98, 300, 310, 1403656975, 937362698))
        files["globalgamemanagers"].sort(key=lambda row: MANAGER_CLASSES.index(row[0]))
        files["level0"] = files["level0"][:2]
        files["level0"][0][1]["m_Component"] = [dict(component=ptr(2))]
    return files


def external_files(name, attach):
    if name == "level0" and attach:
        return []
    return EXTERNALS.get(name, [])


def serialize(records, name, attach=False):
    # One object per type in this fixture. Leave unknown hashes zero for research.
    meta = bytearray(VERSION.encode() + b"\0")
    meta.extend(struct.pack("<i?i", 13, False, len(records)))
    for kind, _ in records:
        meta.extend(struct.pack("<i?h", kind, False, 0 if kind == 114 else -1))
        if kind == 114:
            meta.extend(bytes(16))
        meta.extend(type_hash(kind))
    data = bytearray()
    meta.extend(struct.pack("<i", len(records)))
    for index, (kind, fields) in enumerate(records):
        node = schema(kind)
        writer = EndianBinaryWriter(endian="<")
        if node.m_ByteSize != 0:
            write_typetree(blank(node) | fields, node, writer)
        payload = writer.bytes
        data.extend(bytes(-len(data) % 8))
        meta.extend(bytes(-len(meta) % 4))
        meta.extend(struct.pack("<qqIi", object_id(name, kind, index), len(data), len(payload), index))
        data.extend(payload)
    scripted = any(kind == 114 for kind, _ in records)
    meta.extend(struct.pack("<i", int(scripted)))
    if scripted:
        meta.extend(struct.pack("<i", 1))
        meta.extend(bytes(-len(meta) % 4))
        meta.extend(struct.pack("<q", 1))
    externals = external_files(name, attach)
    meta.extend(struct.pack("<i", len(externals)))
    for external in externals:
        meta.extend(bytes(21) + external.encode() + b"\0")
    meta.extend(bytes(5))  # no reference types or user information
    start = max(4096, (48 + len(meta) + 15) & ~15)
    header = struct.pack(">5IIqqq", 0, 0, 22, 0, 0, len(meta), start + len(data), start, 0)
    return (header + meta).ljust(start, b"\0") + data


def verify(files, managers=(), attach=False):
    for name, records in objects(managers, attach).items():
        table, = UnityPy.load(files[name]).files.values()
        if (table.unity_version, table.target_platform, len(table.objects)) != (VERSION, 13, len(records)):
            raise ValueError("unexpected serialized file " + name)
        if [e.path for e in table.externals] != external_files(name, attach):
            raise ValueError("incorrect catalog reference")
        if attach and any(t.class_id in (114, 115) or not any(t.old_type_hash) or
                          t.script_type_index != -1 for t in table.types):
            raise ValueError("unexpected script or missing native type hash")
        ids = [(s.local_serialized_file_index, s.local_identifier_in_file) for s in table.script_types]
        if ids != ([(1, 1)] if name == "level0" and not attach else []):
            raise ValueError("incorrect script table")
        for index, (kind, fields) in enumerate(records):
            path = object_id(name, kind, index)
            obj = table.objects[path]
            if obj.serialized_type.old_type_hash != type_hash(kind):
                raise ValueError(f"unexpected type hash {name}/{path}")
            node = schema(kind)
            if obj.class_id != kind or (obj.byte_size != 0 if node.m_ByteSize == 0 else
                                        obj.read_typetree(nodes=node) != blank(node) | fields):
                raise ValueError(f"unexpected object {name}/{path}")


def registrations(build, data, *, synthetic=True):
    """Cross-check v31 image ownership against the linker and native module list."""
    if synthetic:
        metadata(data, "Android")
    else:
        validate_header(data)
    strings, size = struct.unpack_from("<II", data, 24)
    _, types = struct.unpack_from("<II", data, 160)
    start, length = struct.unpack_from("<II", data, 168)
    images = {}
    cursor = 0
    for pos in range(start, start + length, 40):
        index, assembly, first, count = struct.unpack_from("<4I", data, pos)
        end = data.find(b"\0", strings + index, strings + size)
        if end <= strings + index or assembly != len(images) or first != cursor:
            raise ValueError("inconsistent image table")
        name = data[strings + index:end].decode()
        if name in images:
            raise ValueError("duplicate metadata image")
        images[name] = dict(assembly=assembly, firstType=first, typeCount=count)
        cursor += count
    linked = {p.name for p in (build / "trim").glob("*.dll")}
    if cursor * 88 != types or set(images) != linked | {"__Generated"}:
        raise ValueError("linked assemblies or type ranges differ from metadata")

    cpp = build / "cpp"
    source = (cpp / "Il2CppCodeRegistration.cpp").read_text()
    table = re.search(r"g_CodeGenModules\[(\d+)\]\s*=\s*\{([^}]+)\}", source)
    if not table or int(table[1]) != len(images):
        raise ValueError("wrong native module count")
    symbols = re.findall(r"\(&([\w]+_CodeGenModule)\)", table[2])
    modules = {}
    for path in cpp.glob("*_CodeGen.c"):
        match = re.search(r'Il2CppCodeGenModule (\w+)\s*=\s*\{\s*"([^"]+)"', path.read_text())
        if not match or match[1] in modules:
            raise ValueError("invalid module declaration")
        modules[match[1]] = match[2]
    if (len(symbols) != len(images) or set(symbols) != set(modules)
            or len(modules) != len(images) or set(modules.values()) != set(images)):
        raise ValueError("native registration differs from metadata")
    for slot, symbol in enumerate(symbols):
        images[modules[symbol]]["nativeSlot"] = slot
    return images


def startup_rows(build, engine):
    """Read before stripping. UnityLinker can remove attributes but retain methods."""
    def scan(directory):
        command = ["dotnet", "out/managed/Metadata.dll", "--startup", str(directory)]
        return json.loads(subprocess.check_output(command))["root"]

    original = scan(build) + scan(engine)
    linked = scan(build / "trim")
    if any(row not in original for row in linked):
        raise ValueError("linked callback differs from source")
    return original


def validate_callbacks(rows, data, cpp, attach=False):
    # Freeze the tested donor profile. Never silently omit a stripped callback.
    expected = {
        ("Android", "Larnneire", "StartupProbe", "BeforeScene", 1, False),
        ("UnityEngine.CoreModule", "Unity.Collections", "NativeLeakDetection", "Initialize", 0, True),
        ("UnityEngine.CoreModule", "UnityEngine.Experimental.Rendering",
         "ScriptableRuntimeReflectionSystemSettings", "ScriptingDirtyReflectionSystemInstance", 0, True),
    }
    hook = ("Android", "Larnneire", "StartupProbe", "AttachProbe", 0, False)
    if attach or any(row.get("methodName") == "AttachProbe" for row in rows):
        expected.add(hook)
    fields = ("assemblyName", "nameSpace", "className", "methodName", "loadTypes", "isUnityClass")
    if len(rows) != len(expected) or {tuple(row[k] for k in fields) for row in rows} != expected:
        raise ValueError("unexpected startup callback profile")
    table = (cpp / "Il2CppInvokerTable.cpp").read_text()
    strings, length = struct.unpack_from("<II", data, 24)
    for assembly, namespace, cls, method, _, _ in sorted(expected):
        startup_binding(data, strings, length, cls.encode(), method.encode(), True,
                        assembly.encode() + b".dll", namespace.encode())
        module = (cpp / (assembly + "_CodeGen.c")).read_text()
        invokers(module, table, [cls + "_" + method], static_void=True)


def generate(build, output, engine, template=TEMPLATE, attach=False):
    if inspect(build, "Android", "readelf") != json.loads((build / "report.json").read_text()):
        raise ValueError("donor build changed since compilation")
    data = (build / "Data/Metadata/global-metadata.dat").read_bytes()
    if attach:
        engine_bindings(build / "cpp", data)
    images = registrations(build, data)
    callbacks = startup_rows(build, engine)
    validate_callbacks(callbacks, data, build / "cpp", attach)
    managers = template_managers(template)
    files = {name: serialize(rows, name, attach) for name, rows in objects(managers, attach).items()}
    verify(files, managers, attach)
    blocks, stages = probe_shader.read_resources(files)
    if blocks != check_blocks() or stages != (probe_shader.VERTEX, probe_shader.FRAGMENT):
        raise ValueError("serialized shader or texture mismatch")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    (output / "RuntimeInitializeOnLoads.json").write_text(json.dumps({"root": callbacks}, indent=2) + "\n")
    (output / "registration.json").write_text(json.dumps(images, indent=2) + "\n")
    if attach:
        names = [name for name in images if name.endswith(".dll")]
        # Experimental Unity 2021 assembly flags for engine modules and user code.
        kinds = [2 if name.startswith("UnityEngine.") else 16 if name == "Android.dll" else 1
                 for name in names]
        (output / "ScriptingAssemblies.json").write_text(json.dumps(
            {"names": names, "types": kinds}, separators=(",", ":")))
        # Refresh Android extracted data when the binary or its resources change.
        cache_id = hashlib.sha256()
        for path in [build / "libil2cpp.so", *sorted((build / "Data").glob("*/*"))]:
            if path.is_file():
                cache_id.update(path.name.encode())
                cache_id.update(hashlib.sha256(path.read_bytes()).digest())
        cache_id.update(files["globalgamemanagers"])
        (output / "unity_app_guid").write_text(cache_id.hexdigest()[:32], encoding="ascii")
        (output / "boot.config").write_text("gfx-enable-gfx-jobs=0\nwait-for-native-debugger=0\n")
    else:
        (output / "RESEARCH_ONLY.txt").write_text(
            "Synthetic fixture. Missing managed hashes and complete settings. GLES shader is experimental. Do not package.\n")
    for name, blob in files.items():
        (output / name).write_bytes(blob)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--engine", type=Path, default=Path(
        ".local/unity/Editor/Data/PlaybackEngines/AndroidPlayer/Variations/il2cpp/Managed"))
    parser.add_argument("--template", type=Path, default=TEMPLATE)
    parser.add_argument("--attach", action="store_true", help="create ProbeScene in AfterSceneLoad")
    args = parser.parse_args()
    generate(args.build, args.output, args.engine, args.template, args.attach)
