"""A phone in 3D whose glass shows the pictures made by ui.py.

In shots.py:
    sys.path.insert(0, os.environ["SKILL_SCRIPTS"]); import phone
    p = phone.phone()                      # faces -Y (a camera looking along +Y), centred on the origin
    phone.screen(p, "chat_sent")           # assets/ui/chat_sent.png of this project
    phone.screen(p, "offline", 1, alpha=True)        # a layer on top
    x, z = phone.px(648, 738)              # where a pixel of the 720x1520 drawing sits on the glass
The phone is 0.078 x 0.160 units: a camera about 0.35 away with a 45 mm lens frames it. Keep the part that
matters inside the safe area and above the caption (references/script.md). Add a hand with viewer_arms.py.
"""
import math
import os
import sys

import bmesh
import bpy

PW, PH = 0.078, 0.160
SW, SH = PW - 0.006, PH - 0.008  # glass
_args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
UI = os.path.join(_args[_args.index("--project") + 1], "assets", "ui") if "--project" in _args else "assets/ui"


def _link(name, data=None, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location = parent, loc
    return o


def _paint(color, rough, metal=0.0, emit=0.0):
    m = bpy.data.materials.new("phone")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def _slab(parent, size, loc, material, bevel):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.bevel(bm, geom=bm.edges, offset=bevel, segments=3, affect="EDGES")
    me = bpy.data.meshes.new("phone")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    return _link("phone_part", me, parent, loc)


def phone(parent=None, glass=(0.005, 0.008, 0.02)):
    root = _link("phone", parent=parent)
    dark = _paint((0.01, 0.01, 0.012), 0.25, 0.6)
    _slab(root, (PW, 0.008, PH), (0, 0, 0), dark, 0.0038)
    _slab(root, (SW, 0.0006, SH), (0, -0.0044, 0), _paint(glass, 0.4, 0.0, 0.7), 0.0002)
    _slab(root, (0.020, 0.0004, 0.005), (0, -0.0049, PH / 2 - 0.009), dark, 0.0002)  # camera cut-out
    return root


def picture(parent, name, w, h, y, x=0.0, z=0.0, radius=0.006, strength=0.92, alpha=False):
    """A rounded, self-lit plane showing assets/ui/<name>.png. Returns (object, material, mapping node)."""
    pts = []
    for cx, cz, a0 in ((w / 2 - radius, h / 2 - radius, 0), (-w / 2 + radius, h / 2 - radius, 90),
                       (-w / 2 + radius, -h / 2 + radius, 180), (w / 2 - radius, -h / 2 + radius, 270)):
        pts += [(cx + radius * math.cos(math.radians(a0 + k * 15)), cz + radius * math.sin(math.radians(a0 + k * 15)))
                for k in range(7)]
    me = bpy.data.meshes.new("screen")
    me.from_pydata([(a, 0, b) for a, b in pts], [], [list(range(len(pts)))])
    uv = me.uv_layers.new()
    for loop, (a, b) in zip(uv.data, pts):
        loop.uv = (a / w + 0.5, b / h + 0.5)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0, 0, 0, 1)
    shader.inputs["Specular IOR Level"].default_value = 0.0
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(UI, name + ".png"), check_existing=True)
    tex.extension = "EXTEND"
    mapping, coord = nodes.new("ShaderNodeMapping"), nodes.new("ShaderNodeTexCoord")
    links.new(coord.outputs["UV"], mapping.inputs["Vector"])
    links.new(mapping.outputs[0], tex.inputs["Vector"])
    links.new(tex.outputs["Color"], shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = strength
    if alpha:
        links.new(tex.outputs["Alpha"], shader.inputs["Alpha"])
        m.surface_render_method = "BLENDED"
    me.materials.append(m)
    return _link("screen", me, parent, (x, y, z)), m, mapping


def screen(root, name, layer=0, alpha=False):
    """Fill the glass. To scroll a tall picture (feed.png) of height `tall`: on the returned mapping node set
    inputs["Scale"] = (1, 1520 / tall, 1) and keyframe inputs["Location"] = (0, 1 - (offset + 1520) / tall, 0)."""
    return picture(root, name, SW, SH, -0.0049 - 0.00025 * layer, alpha=alpha)


def px(x, y):
    return (x / 720 - 0.5) * SW, (0.5 - y / 1520) * SH
