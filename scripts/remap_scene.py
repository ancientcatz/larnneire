#!/usr/bin/env python3
"""Match level0 MonoBehaviours and optionally rebind script references in an isolated copy."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

if __package__:
    from .compare_builds import source
else:
    from compare_builds import source


@dataclass(frozen=True)
class Binding:
    component: int
    owner: tuple
    identity: tuple
    layout: bytes
    script: int
    rect: tuple
    payload: bytes
    script_id: bytes = b""
    properties: bytes = b""
    execution_order: int = 0
    active: bool = True
    enabled: bool = True


HEADER_RULES = json.loads((Path(__file__).resolve().parents[1] /
                           "profiles/scene-headers.json").read_text())


def layout_issues(a, b):
    """Path IDs may move. Script identity and per-build hashes need separate checks."""
    issues = []
    if a.identity != b.identity:
        issues.append("identity")
    if (not a.script_id or len(a.script_id) != 16 or not any(a.script_id)
            or a.script_id != b.script_id):
        issues.append("script-id")
    for side, item in (("source", a), ("target", b)):
        if (not item.layout or len(item.layout) != 16 or not any(item.layout)
                or item.layout != item.properties):
            issues.append(side + "-properties")
    if a.layout != b.layout:
        issues.append("layout")
    return issues


def header_rule(sf, tf, a, b):
    """Only verified header-only instances can use the target's type metadata."""
    if (a.payload != hashlib.sha256(b"").digest() or a.payload != b.payload or
            layout_issues(a, b) != ["layout"] or a.owner != b.owner or
            a.execution_order != b.execution_order or
            sf.unity_version != tf.unity_version):
        return False
    return any((tuple(r["identity"]), tuple(r["owner"]), r["unity"], r["sourcePlatform"],
                r["targetPlatform"], r["scriptID"], r["sourceLayout"], r["targetLayout"]) ==
               (a.identity, a.owner, sf.unity_version, sf.target_platform, tf.target_platform,
                a.script_id.hex(), a.layout.hex(), b.layout.hex()) for r in HEADER_RULES)


def project_header(sf, tf, a, b):
    if not header_rule(sf, tf, a, b):
        return False
    src, dst = sf.objects[a.component], tf.objects[b.component]
    old, target = src.parse_monobehaviour_head(), dst.parse_monobehaviour_head()
    if header_bytes(src, old) != src.get_raw_data() or header_bytes(dst, target) != dst.get_raw_data():
        return False
    # Recreate the component with the destination's GameObject and MonoScript
    # pointers. Target SerializedType, properties hash and script table stay intact.
    old.m_GameObject, old.m_Script = target.m_GameObject, target.m_Script
    return header_bytes(dst, old) == dst.get_raw_data()


def match(left, right):
    """Refine duplicate groups without trusting cross-file numeric IDs or list order."""
    pairs = []
    def refine(a, b, depth):
        if depth and len(a) == len(b) == 1:
            pairs.append((a[0], b[0]))
            return
        if len(a) != len(b):
            raise ValueError("component group missing or changed in size")
        keys = (lambda x: (x.owner, x.identity), lambda x: x.rect, lambda x: x.payload)
        if depth == len(keys):
            raise ValueError("ambiguous duplicate component")
        def group(items):
            result = defaultdict(list)
            for item in items:
                result[keys[depth](item)].append(item)
            return result
        first, second = group(a), group(b)
        if first.keys() != second.keys():
            raise ValueError("component identities or duplicate discriminators differ")
        for key in first:
            refine(first[key], second[key], depth + 1)
    if not left or not right:
        raise ValueError("empty scene")
    refine(left, right, 0)
    for index in (0, 1):
        if len({p[index].component for p in pairs}) != len(pairs):
            raise ValueError("repeated component ID")
        links = {}
        for pair in pairs:
            src, dst = pair[index].script, pair[1-index].script
            if links.setdefault(src, dst) != dst:
                raise ValueError("inconsistent script mapping")
    return sorted(pairs, key=lambda p: p[0].component)


def serialized(blob):
    import UnityPy
    objects = UnityPy.load(blob).objects
    if not objects:
        raise ValueError("empty serialized file")
    sf = objects[0].assets_file
    if sf.header.version != 22 or sf.header.endian != "<" or len(objects) != len(sf.objects):
        raise ValueError("expected a single little-endian SerializedFile v22")
    return sf


def header_bytes(obj, mb):
    from UnityPy.helpers.Tpk import get_typetree_node
    from UnityPy.enums import ClassIDType
    from UnityPy.helpers.TypeTreeHelper import write_typetree
    from UnityPy.streams import EndianBinaryWriter
    node = get_typetree_node(ClassIDType.MonoBehaviour, obj.version)
    writer = EndianBinaryWriter(endian=obj.reader.endian)
    write_typetree(mb, node, writer, obj.assets_file)
    return writer.bytes


def read_scene(level, managers):
    sf, gm = serialized(level), serialized(managers)
    if (sf.unity_version, sf.target_platform) != (gm.unity_version, gm.target_platform):
        raise ValueError("scene and script catalog do not belong to the same build type")
    scripts = {}
    for obj in gm.objects.values():
        if obj.type.name == "MonoScript":
            t = obj.read()
            scripts[obj.path_id] = t
    owners, names, parents, geometry, active = {}, {}, {}, {}, {}
    for obj in sf.objects.values():
        if obj.type.name == "GameObject":
            go = obj.read()
            names[obj.path_id] = go.m_Name
            active[obj.path_id] = bool(go.m_IsActive)
            for item in go.m_Component:
                ref = item.component
                if ref.m_FileID or ref.m_PathID in owners:
                    raise ValueError("invalid component ownership")
                owners[ref.m_PathID] = obj.path_id
        elif obj.type.name in ("Transform", "RectTransform"):
            t = obj.read()
            if t.m_GameObject.m_FileID or t.m_Father.m_FileID:
                raise ValueError("external transform")
            owner = t.m_GameObject.m_PathID
            if owner in parents:
                raise ValueError("multiple transforms")
            parents[owner] = (obj.path_id, t.m_Father.m_PathID)
            if obj.type.name == "RectTransform":
                geometry[owner] = tuple((v.x, v.y) for v in (
                    t.m_AnchorMin, t.m_AnchorMax, t.m_AnchoredPosition, t.m_SizeDelta))

    def hierarchy(owner):
        path, seen = [], set()
        while owner:
            if owner in seen or owner not in parents:
                raise ValueError("missing or cyclic transform")
            seen.add(owner)
            path.append(names[owner])
            transform, father = parents[owner]
            if owners[transform] != owner:
                raise ValueError("invalid transform owner")
            if not father:
                break
            owner = owners[father]
            if parents[owner][0] != father:
                raise ValueError("parent is not a transform")
        return tuple(reversed(path)), all(active[i] for i in seen)

    result = []
    used = set()
    for obj in sf.objects.values():
        if obj.type.name != "MonoBehaviour":
            continue
        mb = obj.parse_monobehaviour_head()
        header = header_bytes(obj, mb)
        if not obj.get_raw_data().startswith(header):
            raise ValueError("header round trip failed")
        size = len(header)
        ref = mb.m_Script
        owner = owners[obj.path_id]
        if mb.m_GameObject.m_FileID or mb.m_GameObject.m_PathID != owner:
            raise ValueError("invalid behaviour owner")
        index = obj.serialized_type.script_type_index
        if not 0 <= index < len(sf.script_types):
            raise ValueError("invalid script table index")
        used.add(index)
        entry = sf.script_types[index]
        if (not 1 <= ref.m_FileID <= len(sf.externals) or
                sf.externals[ref.m_FileID-1].path != "globalgamemanagers.assets" or
                (entry.local_serialized_file_index, entry.local_identifier_in_file)
                != (ref.m_FileID, ref.m_PathID)):
            raise ValueError("external script and metadata disagree")
        payload = hashlib.sha256(obj.get_raw_data()[size:]).digest()
        script = scripts[ref.m_PathID]
        properties = bytes(getattr(script.m_PropertiesHash, f"bytes_{i}_") for i in range(16))
        identity = (script.m_AssemblyName, script.m_Namespace, script.m_ClassName)
        path, in_hierarchy = hierarchy(owner)
        result.append(Binding(obj.path_id, path, identity,
                              obj.serialized_type.old_type_hash, ref.m_PathID,
                              geometry.get(owner, ()), payload,
                              obj.serialized_type.script_id, properties, script.m_ExecutionOrder,
                              in_hierarchy, bool(mb.m_Enabled)))
    if len(used) != len(sf.script_types):
        raise ValueError("unresolved script table entries")
    return sf, result


def load(root):
    with source(root) as read_pair:
        read, _ = read_pair
        return read("level0"), read("globalgamemanagers.assets")


def rewrite(sf, pairs):
    for old, new in pairs:
        if old.layout != new.layout or not any(old.layout):
            raise ValueError("unverified component layout")
        obj = sf.objects[old.component]
        raw = obj.get_raw_data()
        mb = obj.parse_monobehaviour_head()
        length = len(header_bytes(obj, mb))
        mb.m_Script.m_PathID = new.script
        header = header_bytes(obj, mb)
        if len(header) != length:
            raise ValueError("header size changed")
        obj.set_raw_data(header + raw[length:])
        sf.script_types[obj.serialized_type.script_type_index].local_identifier_in_file = new.script
    return sf.save()


def publish(path, data):
    # A hard link publishes the finished copy only if the destination does not exist.
    with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
        tmp.write(data)
        tmp.flush()
        os.link(tmp.name, path)


def preserve_padding(original, baseline, changed):
    # UnityPy aligns even the last object to 8 bytes. Keep the source v22
    # big-endian size field and EOF if that is the only normalization.
    size = len(original)
    if (len(changed) != len(baseline) or not 0 <= len(baseline) - size < 8 or
            baseline[:24] != original[:24] or baseline[32:size] != original[32:] or
            int.from_bytes(original[24:32], "big") != size or
            int.from_bytes(baseline[24:32], "big") != len(baseline) or
            changed[:48] != baseline[:48] or any(baseline[size:]) or any(changed[size:])):
        raise ValueError("unrecognized serialization differences")
    return original[:48] + changed[48:size]


def order_changes(pairs):
    return [dict(identity=a.identity, component=a.component, targetComponent=b.component,
                 source=a.execution_order, target=b.execution_order)
            for a, b in pairs if a.execution_order != b.execution_order]


def run(original, target, output=None, binding_map=None):
    from dataclasses import replace
    left, right = load(original), load(target)
    sf, src = read_scene(*left)
    tf, dst = read_scene(*right)
    if sf.unity_version != tf.unity_version:
        raise ValueError("engine mismatch")
    pairs = match(src, dst)
    mismatches = [(a, b) for a, b in pairs if layout_issues(a, b)]
    resolved = {a.component for a, b in mismatches if project_header(sf, tf, a, b)}
    conflicts = sorted({a.identity for a, _ in mismatches if a.component not in resolved})
    orders = order_changes(pairs)
    if orders and (output or binding_map):
        raise ValueError("write blocked by script execution order differences")
    report = dict(unity=sf.unity_version, components=len(pairs), executionOrderChanges=orders,
                  changedComponentIDs=sum(a.component != b.component for a, b in pairs),
                  changedScriptIDs=sum(a.script != b.script for a, b in pairs),
                  scripts=len({a.script for a, _ in pairs}), layoutConflicts=conflicts,
                  conflictDetails=[dict(component=a.component, targetComponent=b.component,
                                        identity=a.identity, reasons=layout_issues(a, b))
                                   for a, b in mismatches if a.component not in resolved],
                  projectedHeaders=[a.identity for a, _ in mismatches if a.component in resolved],
                  verifiedCopy=False)
    if binding_map:
        if conflicts:
            raise ValueError("cannot emit map with unresolved layouts")
        def hashes(files):
            return {key: hashlib.sha256(raw).hexdigest()
                    for key, raw in zip(("level0", "globalgamemanagers.assets"), files)}
        plan = {"schema": 1, "unity": sf.unity_version, "source": hashes(left), "target": hashes(right),
                "bindings": [{"component": a.component, "targetComponent": b.component,
                              "script": a.script, "targetScript": b.script,
                              "useTargetHeader": a.component in resolved} for a, b in pairs]}
        publish(binding_map, (json.dumps(plan, indent=2) + "\n").encode())
    if output:
        if conflicts or sf.target_platform != tf.target_platform:
            raise ValueError("write blocked by platform or layout mismatch")
        baseline = sf.save()
        blob = preserve_padding(left[0], baseline, rewrite(sf, pairs))
        check, bindings = read_scene(blob, right[1])
        expected = {a.component: replace(a, script=b.script) for a, b in pairs}
        if expected != {x.component: x for x in bindings} or sf.objects.keys() != check.objects.keys():
            raise ValueError("script binding verification failed")
        for key, obj in sf.objects.items():
            if (obj.data if obj.data is not None else obj.get_raw_data()) != check.objects[key].get_raw_data():
                raise ValueError("object bytes changed on save")
        publish(output, blob)
        report.update(verifiedCopy=True, sha256=hashlib.sha256(blob).hexdigest())
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("original", type=Path)
    cli.add_argument("target", type=Path)
    outputs = cli.add_mutually_exclusive_group()
    outputs.add_argument("--binding-map", type=Path, help="write verified source and destination IDs to new JSON")
    outputs.add_argument("--output", type=Path, help="new research file only, requires same platform and matching type hashes")
    args = cli.parse_args()
    try:
        print(json.dumps(run(args.original, args.target, args.output, args.binding_map), indent=2))
    except Exception as exc:
        sys.exit(f"Cannot remap scene ({type(exc).__name__}): {exc}")
