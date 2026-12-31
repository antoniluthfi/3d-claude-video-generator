"""A phone in 3D whose glass shows the pictures made by ui.py.

In shots.py:
    sys.path.insert(0, os.environ["SKILL_SCRIPTS"]); import phone
    p = phone.phone()                      # faces -Y (a camera looking along +Y), centred on the origin
    phone.screen(p, "chat_sent")           # assets/ui/chat_sent.png of this project
    phone.screen(p, "offline", 1, alpha=True)        # a layer on top
    x, z = phone.px(648, 738)              # where a pixel of the 720x1520 drawing sits on the glass
The phone is 0.078 x 0.160 units: a camera about 0.35 away with a 45 mm lens frames it. Keep the part that
matters inside the safe area and above the caption (references/script.md). holding_hand(p) puts a hand around
it; viewer_arms.py is for hands that reach and point.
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


def rounded_slab(parent, w, h, thick, radius, material, y=0.0, z=0.0):
    """A plate facing -Y with truly round corners and softened edges (phone bodies, cards, buttons)."""
    bm = bmesh.new()
    pts = []
    for cx, cz, a0 in ((w / 2 - radius, h / 2 - radius, 0), (-w / 2 + radius, h / 2 - radius, 90),
                       (-w / 2 + radius, -h / 2 + radius, 180), (w / 2 - radius, -h / 2 + radius, 270)):
        pts += [(cx + radius * math.cos(math.radians(a0 + k * 9)), cz + radius * math.sin(math.radians(a0 + k * 9)))
                for k in range(11)]
    face = bm.faces.new([bm.verts.new((a, -thick / 2, b)) for a, b in pts])
    pushed = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, vec=(0, thick, 0), verts=[v for v in pushed["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("slab")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    for poly in me.polygons:
        poly.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(40))
    o = _link("slab", me, parent, (0, y, z))
    bevel = o.modifiers.new("edge", "BEVEL")
    bevel.width, bevel.segments, bevel.limit_method = min(0.0016, thick / 3), 3, "ANGLE"
    return o


def phone(parent=None, glass=(0.005, 0.008, 0.02)):
    root = _link("phone", parent=parent)
    rim = _paint((0.042, 0.048, 0.06), 0.22, 0.9)
    dark = _paint((0.003, 0.003, 0.004), 0.2)
    rounded_slab(root, PW, PH, 0.0084, 0.0125, rim)
    rounded_slab(root, PW - 0.0022, PH - 0.0022, 0.0006, 0.0115, _paint(glass, 0.4, 0.0, 0.7), y=-0.0044)
    rounded_slab(root, 0.020, 0.0052, 0.0004, 0.0025, dark, y=-0.0052, z=PH / 2 - 0.0095)  # camera cut-out
    for z in (0.035, 0.012):  # side buttons
        rounded_slab(root, 0.0016, 0.018, 0.004, 0.0006, rim).location = (-PW / 2 - 0.0006, 0, z)
    return root


def holding_hand(parent, sleeve=(0.045, 0.10, 0.09)):
    """A left hand modelled around the phone, for a first-person shot: palm behind it, thumb (with nail) on the
    left edge, four fingers round the right edge, wrist and sleeve leaving the frame at the lower left.
    Pass the phone() root as parent and move the phone: the hand goes with it. Returns the hand."""
    import realism as R
    import viewer_arms as arms  # imports shotkit, which empties the file: import either one before building

    skin = R.mottled("hand_skin", R.srgb("B57C5A"), R.srgb("C8916F"), 55.0, rough=0.52, bump=0.12)
    bsdf = skin.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Subsurface Weight"].default_value = 0.2
    bsdf.inputs["Subsurface Scale"].default_value = 0.006
    wrist = (-0.030, 0.030, -0.138)
    fingers, palm = [], []
    for z, reach, r in ((-0.022, 1.0, 0.0094), (-0.0425, 1.06, 0.0096), (-0.0625, 1.0, 0.0090), (-0.0805, 0.86, 0.0078)):
        knuckle = (0.016, 0.0185, z - 0.004)
        x = PW / 2 + 0.0085 * reach
        fingers.append([(knuckle, r * 1.18), ((0.032, 0.0150, z - 0.001), r), ((x - 0.001, 0.0105, z), r * 1.05),
                        ((x, -0.001, z + 0.002), r * 0.93), ((x - 0.0045, -0.0090, z + 0.003), r * 0.84)])
        palm.append([(wrist, 0.0245), (knuckle, r * 1.3)])
    thumb = [((-0.030, 0.016, -0.128), 0.0210), ((-0.0480, 0.004, -0.104), 0.0150), ((-0.0475, -0.008, -0.086), 0.0122),
             ((-0.0435, -0.0135, -0.069), 0.0112), ((-0.0360, -0.0145, -0.053), 0.0094)]
    palm += [[(wrist, 0.026), ((-0.033, 0.014, -0.112), 0.021), ((-0.044, 0.006, -0.103), 0.0135)],
             [(wrist, 0.027), ((-0.062, 0.042, -0.215), 0.0300)]]
    hand = arms.capsules("hand", fingers + [thumb] + palm, skin, 0.0011, 5)
    hand.parent = parent
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=1.0)
    nail = arms.obj("nail", arms.mesh_from(bm, R.mottled("nail", R.srgb("C98D80"), R.srgb("D6A193"), 40.0, rough=0.18)),
                    (-0.0378, -0.0236, -0.0572), (0, math.radians(24), 0))
    nail.parent, nail.scale = parent, (0.0058, 0.0016, 0.0092)
    cloth = arms.paint("sleeve_%02x%02x%02x" % tuple(int(v * 255) for v in sleeve), sleeve, 0.95, 1.0)
    cuff = arms.capsules("cuff", [[((-0.058, 0.040, -0.205), 0.0370), ((-0.070, 0.048, -0.232), 0.0395),
                                   ((-0.130, 0.085, -0.360), 0.0480)]], cloth, 0.003, 3)
    cuff.parent = parent
    return hand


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
    return picture(root, name, SW, SH, -0.0049 - 0.00025 * layer, radius=0.0095, alpha=alpha)


def px(x, y):
    return (x / 720 - 0.5) * SW, (0.5 - y / 1520) * SH
