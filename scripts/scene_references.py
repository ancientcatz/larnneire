#!/usr/bin/env python3
"""Verify candidate level0 reference changes against a paired Android scene."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

if __package__:
    from .mobile_assets import asset_file, SHARED
    from .remap_scene import load, match, read_scene, project_header, layout_issues, order_changes
else:
    from mobile_assets import asset_file, SHARED
    from remap_scene import load, match, read_scene, project_header, layout_issues, order_changes


def project(left, right, check):
    """Change only decoded PPtr fields on a temporary source tree."""
    if type(left) is not type(right):
        raise ValueError("node type changed")
    if isinstance(left, dict):
        if left.keys() != right.keys():
            raise ValueError("field set changed")
        if set(left) == {"m_FileID", "m_PathID"}:
            if left != right:
                if left["m_FileID"] != right["m_FileID"]:
                    raise ValueError("reference file changed")
                check(left["m_FileID"], left["m_PathID"], right["m_PathID"])
                left["m_PathID"] = right["m_PathID"]
        else:
            for k in left:
                project(left[k], right[k], check)
    elif isinstance(left, (list, tuple)):
        for a, b in zip(left, right, strict=True):
            project(a, b, check)
    # Scalars stay untouched. Verify the resulting bytes against the target.


def identities(root, wanted, expected):
    import UnityPy
    with asset_file(root) as stream:
        table, = UnityPy.load(stream).files.values()
        if (table.unity_version, table.target_platform) != (expected.unity_version, expected.target_platform):
            raise ValueError("wrong shared assets build")
        result = {}
        for pid in wanted:
            obj = table.objects[pid]
            name = obj.read().m_ParsedForm.m_Name if obj.type.name == "Shader" else obj.peek_name()
            if not name and obj.type.name in ("MonoBehaviour", "Transform"):
                parent = (obj.parse_monobehaviour_head() if obj.type.name == "MonoBehaviour"
                          else obj.read()).m_GameObject
                if not parent.m_FileID and parent.m_PathID:
                    owner = table.objects[parent.m_PathID]
                    if owner.type.name != "GameObject":
                        raise ValueError("invalid component owner")
                    owner_name = owner.peek_name()
                    name = ("owner", owner_name) if owner_name else None
            result[pid] = (obj.type.name, name)
        return result


def managed_changes(pc, src, dst, pairs, check, *, linked=None):
    from UnityPy.enums import ClassIDType
    from UnityPy.helpers.Tpk import get_typetree_node
    from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

    generator = TypeTreeGenerator(src.unity_version)
    folders = linked if linked is not None else [pc / "Elin_Data/Managed"]
    loaded = set()
    for folder in folders:
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError("need a local Managed directory")
        for dll in sorted(folder.glob("*.dll")):
            if dll.is_symlink() or not dll.is_file() or dll.name in loaded:
                raise ValueError("linked, special or duplicate assembly")
            loaded.add(dll.name)
            generator.load_dll(dll.read_bytes())

    script_file = [e.path for e in src.externals].index("globalgamemanagers.assets") + 1
    differences = []
    for a, b in pairs:
        if layout_issues(a, b) and not project_header(src, dst, a, b):
            raise ValueError("unknown managed layout")
        obj, target = src.objects[a.component], dst.objects[b.component]
        assembly, namespace, name = a.identity
        node = generator.get_nodes_up(assembly, ".".join(filter(None, (namespace, name))))
        # The generator omits alignment after m_Enabled. Use Unity's standard
        # versioned header, then independently verify the decoded script IDs.
        header = get_typetree_node(ClassIDType.MonoBehaviour, obj.version)
        if [c.m_Name for c in node.m_Children[:4]] != [c.m_Name for c in header.m_Children]:
            raise ValueError("unexpected managed header")
        node.m_Children = header.m_Children + node.m_Children[4:]
        left, right = obj.read_typetree(nodes=node), target.read_typetree(nodes=node)
        if (left["m_Script"] != {"m_FileID": script_file, "m_PathID": a.script}
                or right["m_Script"] != {"m_FileID": script_file, "m_PathID": b.script}
                or obj.save_typetree(left, nodes=node) != obj.get_raw_data()
                or target.save_typetree(right, nodes=node) != target.get_raw_data()):
            raise ValueError("managed serialization mismatch")
        left["m_Script"] = right["m_Script"]
        project(left, right, check)
        if obj.save_typetree(left, nodes=node) != target.get_raw_data():
            fields = sorted(k for k in left if left[k] != right[k])
            if not fields:
                raise ValueError("unexplained managed object bytes")
            differences.append(dict(identity=a.identity, fields=fields))
    return dict(reproduced=len(pairs) - len(differences), remainingDifferences=differences)


def audit(pc, apk, managed=False):
    src, left = read_scene(*load(pc))
    dst, right = read_scene(*load(apk))
    pairs = match(left, right)
    links = {a.component: b.component for a, b in pairs}
    files = [e.path for e in src.externals]
    if (src.target_platform != 19 or dst.target_platform != 13 or
            src.unity_version != dst.unity_version or files != [e.path for e in dst.externals] or
            src.objects.keys() != dst.objects.keys() or files.count(SHARED) != 1):
        raise ValueError("expected paired PC and Android scenes with the same external table")
    shared = files.index(SHARED) + 1
    uses = Counter()
    mapping, inverse = {}, {}

    def check(file, old, new):
        if not file and links.get(old) == new:
            uses["component"] += 1
        elif file == shared and old and new:
            if mapping.setdefault(old, new) != new or inverse.setdefault(new, old) != old:
                raise ValueError("inconsistent shared reference mapping")
            uses["shared"] += 1
        else:
            raise ValueError("unknown pointer change")

    changed = Counter()
    for pid, obj in src.objects.items():
        target = dst.objects[pid]
        if obj.type != target.type:
            raise ValueError("object class changed at paired ID")
        if obj.type.name == "MonoBehaviour" or obj.get_raw_data() == target.get_raw_data():
            continue
        tree = obj.read_typetree()
        if obj.save_typetree(tree) != obj.get_raw_data():
            raise ValueError("source serialization mismatch")
        project(tree, target.read_typetree(), check)
        if obj.save_typetree(tree) != target.get_raw_data():
            raise ValueError("unexplained native object bytes")
        changed[obj.type.name] += 1

    report = dict(executionOrderChanges=order_changes(pairs), verifiedNativeChanges=dict(changed), nativeReferences=dict(uses),
                  managedPayloadDifferences=sum(x.payload != y.payload for x, y in pairs))
    if managed:
        uses.clear()
        report["managed"] = managed_changes(pc, src, dst, pairs, check)
        report["managedReferences"] = dict(uses, script=sum(x.script != y.script for x, y in pairs))
    a = identities(pc, mapping, src)
    b = identities(apk, inverse, dst)
    if any(not a[i][1] or a[i] != b[j] for i, j in mapping.items()):
        raise ValueError("shared object class or name mismatch")
    report["distinctSharedPairs"] = dict(Counter(t for t, name in a.values()))
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pc", type=Path)
    cli.add_argument("apk", type=Path)
    cli.add_argument("--managed", action="store_true", help="also derive managed field trees from PC DLLs")
    args = cli.parse_args()
    try:
        print(json.dumps(audit(args.pc, args.apk, args.managed), indent=2))
    except Exception as exc:
        sys.exit(f"Reference audit failed ({type(exc).__name__}): {exc}")
