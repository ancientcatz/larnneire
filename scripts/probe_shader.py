"""Experimental Unity 2021.3 GLES3 player shader for the synthetic 8x4 blit."""
import struct

import lz4.block

NAME = "Larnneire/CheckTexture"
VERSION = 202012090
GLES3_PLUS = 9
GLES3 = 4

# Graphics.Blit supplies a unit quad. Bind position and UV0 explicitly.
VERTEX = """#version 300 es
layout(location=0) in highp vec4 in_POSITION0;
layout(location=4) in highp vec2 in_TEXCOORD0;
out highp vec2 probeUV;
void main() {
    gl_Position = vec4(in_POSITION0.xy * 2.0 - 1.0, 0.0, 1.0);
    probeUV = in_TEXCOORD0;
}
"""
FRAGMENT = """#version 300 es
precision highp float;
uniform sampler2D _MainTex;
in highp vec2 probeUV;
layout(location=0) out vec4 result;
void main() { result = texture(_MainTex, probeUV).bgra; }
"""


def words(*values):
    return struct.pack("<" + "I" * len(values), *values)


def string(value):
    raw = value.encode("ascii")
    return words(len(raw)) + raw + bytes(-len(raw) % 4)


def program_blob():
    # A parameter record followed by one combined vertex/fragment program.
    params = (words(VERSION, 2, 0, 0, 0, 0) + string("$Globals") + words(0, 0, 0, 1)
              + string("_MainTex") + words(0, 0, 0, 4))
    source = f"#ifdef VERTEX\n{VERTEX}#endif\n#ifdef FRAGMENT\n{FRAGMENT}#endif\n"
    program = words(VERSION, GLES3, 0, 0, 0, 0, 0) + string(source) + words(17, 0)
    return words(2, 28, len(params), 0, 28 + len(params), len(program), 0) + params + program


def shader(root, blank):
    def item(node, field):
        vector = next(c for c in node.m_Children if c.m_Name == field)
        return vector.m_Children[0].m_Children[1]

    def child(node, field):
        return next(c for c in node.m_Children if c.m_Name == field)

    result = blank(root)
    form = result["m_ParsedForm"]
    form["m_Name"] = NAME
    node = child(root, "m_ParsedForm")
    prop = blank(item(child(node, "m_PropInfo"), "m_Props"))
    prop.update(m_Name="_MainTex", m_Description="Input", m_Type=4,
                m_DefTexture=dict(m_DefaultName="white", m_TexDim=2))
    form["m_PropInfo"]["m_Props"] = [prop]
    subnode = item(node, "m_SubShaders")
    sub = blank(subnode)
    form["m_SubShaders"] = [sub]
    passnode = item(subnode, "m_Passes")
    draw = blank(passnode)
    sub["m_Passes"] = [draw]
    draw.update(m_ProgramMask=6, m_Platforms=[GLES3_PLUS],
                m_EditorDataHash=[blank(item(passnode, "m_EditorDataHash"))])
    state = draw["m_State"]
    state["fogMode"] = -1
    for key, val in (("zClip", 1), ("zTest", 8), ("stencilReadMask", 255), ("stencilWriteMask", 255)):
        state[key]["val"] = val
    for key in ("stencilOp", "stencilOpFront", "stencilOpBack"):
        state[key]["comp"]["val"] = 8
    for i in range(8):
        blend = state[f"rtBlend{i}"]
        for key in ("srcBlend", "srcBlendAlpha", "colMask"):
            blend[key]["val"] = 15 if key == "colMask" else 1
    variant = dict(m_BlobIndex=1, m_KeywordIndices=[], m_ShaderRequirements=33, m_GpuProgramType=GLES3)
    draw["progVertex"].update(m_PlayerSubPrograms=[[variant], [variant], [variant], []],
                              m_ParameterBlobIndices=[[0], [0], [0], []])
    raw = program_blob()
    packed = lz4.block.compress(raw, store_size=False)
    result.update(platforms=[GLES3_PLUS], offsets=[[0]], compressedLengths=[[len(packed)]],
                  decompressedLengths=[[len(raw)]], compressedBlob=list(packed),
                  stageCounts=[1], m_ShaderIsBaked=True)
    return result


def extract(asset):
    """Read back the single GLES variant through UnityPy's program decoder."""
    from UnityPy.export.ShaderConverter import ShaderSubProgram
    from UnityPy.streams import EndianBinaryReader

    if asset.m_ParsedForm.m_Name != NAME or list(asset.platforms) != [GLES3_PLUS]:
        raise ValueError("wrong probe shader")
    packed = bytes(asset.compressedBlob)
    if asset.compressedLengths != [[len(packed)]] or asset.offsets != [[0]]:
        raise ValueError("wrong packed shader range")
    raw = lz4.block.decompress(packed, uncompressed_size=asset.decompressedLengths[0][0])
    if raw != program_blob():
        raise ValueError("unexpected parameter or shader data")
    draw = asset.m_ParsedForm.m_SubShaders[0].m_Passes[0]
    for tier in range(3):
        variant, = draw.progVertex.m_PlayerSubPrograms[tier]
        if (variant.m_BlobIndex != 1 or variant.m_GpuProgramType != GLES3 or
                draw.progVertex.m_ParameterBlobIndices[tier] != [0]):
            raise ValueError("unexpected GLES tier")
    start, length, segment = struct.unpack_from("<III", raw, 16)
    if segment or start + length != len(raw):
        raise ValueError("invalid program table")
    code = ShaderSubProgram(EndianBinaryReader(raw[start:], endian="<"))
    if code.m_Version != VERSION or int(code.m_ProgramType) != GLES3:
        raise ValueError("unexpected GLES program")
    combined = bytes(code.m_ProgramCode).decode("ascii")
    return tuple(combined.split("#ifdef " + stage + "\n")[1].split("#endif")[0]
                 for stage in ("VERTEX", "FRAGMENT"))


def read_resources(files):
    import UnityPy

    env = UnityPy.Environment()
    for name, data in files.items():
        env.load_file(data, name=name)
    manager, = [o.read() for o in env.objects if o.class_id == 147]
    graphics, = [o.read() for o in env.objects if o.class_id == 30]
    resources = dict(manager.m_Container)
    linked, = graphics.m_AlwaysIncludedShaders
    if linked.deref() is not resources["checktexture"].deref():
        raise ValueError("graphics and resource shader references disagree")
    blocks = resources["checkblocks"].read().m_Script.encode("utf8", "surrogateescape")
    return blocks, extract(linked.read())


if __name__ == "__main__":
    from pathlib import Path
    import sys
    files = {name: (Path(sys.argv[1]) / name).read_bytes()
             for name in ("globalgamemanagers", "resources.assets")}
    blocks, (vertex, fragment) = read_resources(files)
    dest = Path(sys.argv[2])
    (dest / "blocks").write_bytes(blocks)
    (dest / "probe.vert").write_text(vertex)
    (dest / "probe.frag").write_text(fragment)
