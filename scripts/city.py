"""Detailed buildings and street furniture. Parts share one mesh per material, so hundreds stay cheap.

In shots.py:  sys.path.insert(0, os.environ["SKILL_SCRIPTS"]); import city
              city.building(x, y, w, h, rng); city.home(...); city.tree / pole / wires / motorbike / person
              city.textured("asphalt", city.rgb("2A2D36")) for surfaces; call city.flush() once at the end
The front of a building faces -Y. Shop names are Indonesian: replace city.SIGNS for another audience.
"""
import math
import random

import os

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector as V

FONTS = [r"C:\Windows\Fonts\arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]

_cache = {}
_mats = {}  # by value: Blender cuts names at 63 characters, so they cannot be the key
_pending = {}  # material -> [verts, faces, smooth] of still parts not yet turned into objects


def _new(name, data, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    if parent is None and isinstance(data, bpy.types.Mesh):  # still part: collect it, no object
        verts, faces, smooth = _pending.setdefault(data.materials[0], [[], [], []])
        base, m = len(verts), Matrix.LocRotScale(V(loc), Euler(rot), V(scale))
        verts += [m @ v.co for v in data.vertices]
        for p in data.polygons:
            faces.append([base + i for i in p.vertices])
            smooth.append(p.use_smooth)
        return None
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location, o.rotation_euler, o.scale = parent, loc, rot, scale
    return o


def _shared(kind, material):
    key = (kind, material.name)
    if key not in _cache:
        bm = bmesh.new()
        if kind == "cube":
            bmesh.ops.create_cube(bm, size=1)
        elif kind == "cyl":
            bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=0.5, radius2=0.5, depth=1)
        elif kind == "ball":
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.5)
        elif kind == "leaf":
            bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.5)
            rng = random.Random(1)
            for v in bm.verts:
                v.co *= 1 + rng.uniform(-0.18, 0.22)
        elif kind == "gable":  # unit roof: width x, depth y, ridge along x
            p = [bm.verts.new(c) for c in ((-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0), (-.5, 0, 1),
                                           (.5, 0, 1))]
            for f in ((0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (0, 3, 2, 1)):
                bm.faces.new([p[i] for i in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(kind)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(material)
        _cache[key] = me
    return _cache[key]


def cube(loc, size, m, parent=None, rot=(0, 0, 0)):
    return _new("c", _shared("cube", m), parent, loc, rot, size)


def cyl(loc, d, height, m, parent=None, rot=(0, 0, 0)):
    return _new("y", _shared("cyl", m), parent, loc, rot, (d, d, height))


def ball(loc, size, m, parent=None, kind="ball"):
    return _new("b", _shared(kind, m), parent, loc, (0, 0, 0), size)


def rod(a, b, d, m, parent=None):
    a, b = V(a), V(b)
    return cyl((a + b) / 2, d, (b - a).length, m, parent, (b - a).to_track_quat("Z", "Y").to_euler())


def flush():
    """Turn the collected parts into one object per material."""
    for material, (verts, faces, smooth) in _pending.items():
        me = bpy.data.meshes.new("still")
        me.from_pydata(verts, [], faces)
        me.materials.append(material)
        me.polygons.foreach_set("use_smooth", smooth)
        me.set_sharp_from_angle(angle=math.radians(40))
        _new("still", me, rot=(0, 0, 0), parent=bpy.data.objects.get("_world") or _anchor())
    _pending.clear()


def _anchor():
    o = bpy.data.objects.new("_world", None)
    bpy.context.scene.collection.objects.link(o)
    return o


def text(body, loc, size, m, parent=None):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, "CENTER", "CENTER"
    path = next((f for f in FONTS if os.path.isfile(f)), None)
    if path:  # otherwise Blender's own font
        cu.font = bpy.data.fonts.load(path, check_existing=True)
    cu.materials.append(m)
    return _new("t", cu, parent, loc, (math.pi / 2, 0, 0))


# ---------------------------------------------------------------- materials
def plain(color, rough=0.6, metal=0.0, emit=0.0):
    name = ("p", tuple(color), rough, metal, emit)
    m = _mats.get(name)
    if not m:
        m = _mats[name] = bpy.data.materials.new("p")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if emit:
            b.inputs["Emission Color"].default_value = (*color, 1)
            b.inputs["Emission Strength"].default_value = emit
    return m


def textured(kind, color, rough=0.8):
    """World-space procedural surface: "plaster", "brick", "asphalt", "paving", "tile", "wood"."""
    name = (kind, tuple(color), rough)
    m = _mats.get(name)
    if m:
        return m
    m = _mats[name] = bpy.data.materials.new(kind)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    pos = N.new("ShaderNodeNewGeometry").outputs["Position"]

    def stretch(vec, s):
        n = N.new("ShaderNodeVectorMath")
        n.operation = "MULTIPLY"
        L.new(vec, n.inputs[0])
        n.inputs[1].default_value = s
        return n.outputs[0]

    def noise(vec, scale, detail=6):
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        L.new(vec, n.inputs["Vector"])
        return n.outputs["Fac"]

    def shade(fac, lo, hi):
        r = N.new("ShaderNodeValToRGB")
        e = r.color_ramp.elements
        e[0].position, e[0].color = 0.32, (*[c * lo for c in color], 1)
        e[1].position, e[1].color = 0.70, (*[min(1, c * hi) for c in color], 1)
        L.new(fac, r.inputs[0])
        return r.outputs[0]

    height = None
    if kind in ("brick", "paving", "tile"):
        sep, com = N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeCombineXYZ")
        L.new(pos, sep.inputs[0])
        if kind == "brick":  # walls: along x+y, rows up z
            add = N.new("ShaderNodeMath")
            L.new(sep.outputs["X"], add.inputs[0])
            L.new(sep.outputs["Y"], add.inputs[1])
            L.new(add.outputs[0], com.inputs["X"])
            L.new(sep.outputs["Z"], com.inputs["Y"])
        else:
            L.new(sep.outputs["X"], com.inputs["X"])
            L.new(sep.outputs["Y"], com.inputs["Y"])
        b = N.new("ShaderNodeTexBrick")
        L.new(com.outputs[0], b.inputs["Vector"])
        b.inputs["Color1"].default_value = (*color, 1)
        b.inputs["Color2"].default_value = (*[c * 0.65 for c in color], 1)
        b.inputs["Mortar"].default_value = (*[c * 0.35 for c in color], 1)
        b.inputs["Scale"].default_value = 1.0
        w, h = {"brick": (0.2, 0.075), "paving": (0.34, 0.34), "tile": (0.14, 0.11)}[kind]
        b.inputs["Brick Width"].default_value, b.inputs["Row Height"].default_value = w, h
        b.inputs["Mortar Size"].default_value = 0.008
        L.new(b.outputs["Color"], bsdf.inputs["Base Color"])
        height = b.outputs["Fac"]
    elif kind == "plaster":
        L.new(shade(noise(stretch(pos, (1.6, 1.6, 0.45)), 1.0), 0.6, 1.12), bsdf.inputs["Base Color"])
        height = noise(pos, 30, 3)
    elif kind == "asphalt":
        L.new(shade(noise(pos, 22, 4), 0.55, 1.7), bsdf.inputs["Base Color"])
        height = noise(pos, 45, 2)
    elif kind == "wood":
        L.new(shade(noise(stretch(pos, (1.0, 1.0, 14.0)), 1.2), 0.5, 1.35), bsdf.inputs["Base Color"])
        height = noise(stretch(pos, (1.0, 1.0, 14.0)), 2.5)
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.35, 0.03
    L.new(height, bump.inputs["Height"])
    L.new(bump.outputs[0], bsdf.inputs["Normal"])
    return m


def rgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v < 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


WALLS = [("plaster", "B9AE98"), ("plaster", "8FA3A0"), ("brick", "9A5B45"), ("plaster", "A8746A"),
         ("plaster", "7E8598"), ("brick", "7F6A5E"), ("plaster", "C4BFB2"), ("plaster", "8C7A9A")]
SIGNS = [("TOKO MAJU", "C0392B"), ("APOTEK", "1E8449"), ("FOTOKOPI", "1F4E99"), ("BAKSO PAK DE", "B9770E"),
         ("LAUNDRY", "117A8B"), ("BENGKEL", "4A4E57"), ("KOPI KITA", "6E4224"), ("PULSA", "8E44AD")]


def window(x, y, z, w, h, rng, lit, parent=None):
    frame = plain(rgb("3A3F48"), 0.5, 0.4)
    cube((x, y + 0.005, z), (w + 0.06, 0.05, h + 0.06), frame, parent)
    r = rng.random()
    if r < lit:
        glass = plain(rgb(rng.choice(("FFC978", "FFD89A", "FFB55E", "BFE3FF"))), 0.4, 0.0,
                      rng.choice((0.55, 0.85, 1.15)))
    else:
        glass = plain(rgb("1B2A3E"), 0.08, 0.6)
    cube((x, y - 0.022, z), (w, 0.012, h), glass, parent)
    if r < lit and rng.random() < 0.5:  # curtain
        cube((x - w * 0.3, y - 0.03, z), (w * 0.34, 0.006, h), plain(rgb("9C5A52"), 0.9, 0, 0.18), parent)
    cube((x, y - 0.032, z), (0.022, 0.008, h), frame, parent)
    cube((x, y - 0.032, z + h * 0.14), (w, 0.008, 0.02), frame, parent)
    cube((x, y - 0.05, z - h / 2 - 0.045), (w + 0.1, 0.1, 0.03), plain(rgb("9AA0A8"), 0.6), parent)


def shopfront(x, y, w, rng, parent=None):
    name, color = rng.choice(SIGNS)
    dark = plain(rgb("23262E"), 0.5, 0.5)
    cube((x, y - 0.02, 0.36), (w * 0.86, 0.05, 0.66), dark, parent)
    cube((x - w * 0.14, y - 0.05, 0.36), (w * 0.5, 0.01, 0.56), plain(rgb("FFD9A0"), 0.3, 0.0, 0.55), parent)
    for i in range(3):  # shelves seen through the glass
        cube((x - w * 0.14, y - 0.058, 0.18 + i * 0.16), (w * 0.46, 0.006, 0.02), dark, parent)
        for k in range(int(w * 0.46 / 0.09)):
            cube((x - w * 0.36 + 0.05 + k * 0.09, y - 0.06, 0.23 + i * 0.16), (0.05, 0.006, rng.uniform(0.05, 0.09)),
                 plain(rgb(rng.choice(("D64545", "E5B13A", "3C9A6B", "3A7BD5", "DDDDDD"))), 0.5, 0, 0.3), parent)
    for i in range(12):  # rolling shutter
        cube((x + w * 0.27, y - 0.05, 0.08 + i * 0.05), (w * 0.28, 0.012, 0.04), plain(rgb("737A86"), 0.4, 0.7), parent)
    cube((x, y - 0.06, 0.82), (w * 0.9, 0.05, 0.2), plain(rgb(color), 0.6, 0.0, 0.45), parent)
    text(name, (x, y - 0.09, 0.82), min(0.13, w * 1.3 / len(name)), plain(rgb("FFFFFF"), 0.5, 0, 0.9), parent)
    stripes = (plain(rgb(color), 0.7), plain(rgb("E8E4DA"), 0.7))
    n = max(4, int(w * 0.9 / 0.14))
    for i in range(n):
        cube((x - w * 0.45 + (i + 0.5) * w * 0.9 / n, y - 0.19, 0.695), (w * 0.9 / n, 0.32, 0.015), stripes[i % 2],
             parent, (math.radians(17), 0, 0))


def tank(x, y, z, parent=None):
    """The orange water tank on every other roof."""
    steel = plain(rgb("70757E"), 0.4, 0.8)
    for sx in (-0.14, 0.14):
        for sy in (-0.14, 0.14):
            rod((x + sx, y + sy, z), (x + sx, y + sy, z + 0.2), 0.03, steel, parent)
    orange = plain(rgb("D9752B"), 0.55, 0.0, 0.06)
    cyl((x, y, z + 0.4), 0.38, 0.38, orange, parent)
    for dz in (0.3, 0.45):
        cyl((x, y, z + dz), 0.4, 0.02, orange, parent)
    cyl((x, y, z + 0.62), 0.16, 0.06, orange, parent)


def building(x, y, w, h, rng, lit=0.45, parent=None, depth=1.0):
    kind, color = rng.choice(WALLS)
    wall = textured(kind, rgb(color))
    trim = textured("plaster", rgb("8E9096"))
    front = y - depth / 2
    cube((x, y, h / 2), (w, depth, h), wall, parent)
    cube((x, front - 0.01, 0.03), (w + 0.04, 0.08, 0.06), trim, parent)
    shopfront(x, front, w, rng, parent)
    floor = 0.62
    floors = max(0, int((h - 1.0) / floor))
    cols = max(2, int(w / 0.5))
    balcony = rng.random() < 0.35
    iron = plain(rgb("2B2E36"), 0.4, 0.7)
    for j in range(floors):
        z = 1.0 + j * floor
        cube((x, front - 0.015, z), (w + 0.04, 0.06, 0.05), trim, parent)
        for i in range(cols):
            wx = x - w / 2 + (i + 0.5) * w / cols
            window(wx, front, z + 0.33, min(0.3, w / cols * 0.62), 0.34, rng, lit, parent)
            if not balcony and rng.random() < 0.12:  # air conditioner
                cube((wx + 0.02, front - 0.08, z + 0.09), (0.22, 0.12, 0.13), plain(rgb("D5D8DC"), 0.5), parent)
                cyl((wx + 0.06, front - 0.145, z + 0.09), 0.1, 0.01, iron, parent, (math.pi / 2, 0, 0))
        if balcony:
            cube((x, front - 0.12, z + 0.07), (w * 0.92, 0.24, 0.035), trim, parent)
            cube((x, front - 0.235, z + 0.27), (w * 0.92, 0.016, 0.022), iron, parent)
            for k in range(int(w * 0.92 / 0.08) + 1):
                cube((x - w * 0.46 + k * 0.08, front - 0.235, z + 0.175), (0.01, 0.01, 0.18), iron, parent)
    cube((x, y, h + 0.04), (w + 0.1, depth + 0.1, 0.08), trim, parent)
    for dx, sx, sy in ((0, w + 0.1, 0.05), (0, w + 0.1, 0.05)):
        cube((x + dx, front - 0.03, h + 0.13), (sx, sy, 0.11), wall, parent)
    if rng.random() < 0.55:
        tank(x + rng.uniform(-w / 4, w / 4), y, h + 0.08, parent)
    if rng.random() < 0.4:
        rod((x + w * 0.32, y, h), (x + w * 0.32, y, h + 0.9), 0.025, iron, parent)
        for dz in (0.55, 0.7, 0.85):
            cube((x + w * 0.32, y, h + dz), (0.26, 0.012, 0.012), iron, parent)


def home(x, y, w, h, rng, lit=0.8, parent=None, depth=1.2):
    """A single-storey house with a terracotta tile roof."""
    wall = textured("plaster", rgb(rng.choice(("D8CBB0", "A9C1B4", "C9A79A", "AEB6CC"))))
    front = y - depth / 2
    cube((x, y, h / 2), (w, depth, h), wall, parent)
    cube((x, front - 0.02, 0.12), (w + 0.02, 0.06, 0.24), textured("brick", rgb("8A6A58")), parent)
    roof = textured("tile", rgb("A4523A"), 0.7)
    r = _new("roof", _shared("gable", roof), parent, (x, y, h), (0, 0, 0), (w + 0.35, depth + 0.45, h * 0.45))
    cube((x, y, h + h * 0.45), (w + 0.37, 0.09, 0.07), textured("plaster", rgb("7A3A2A")), parent)
    cube((x, front - 0.22, h + 0.005), (w + 0.35, 0.03, 0.05), textured("wood", rgb("6A4528")), parent)
    wood = textured("wood", rgb("7A4E2E"))
    cube((x - w * 0.18, front - 0.015, h * 0.34), (w * 0.18, 0.05, h * 0.68), wood, parent)
    ball((x - w * 0.12, front - 0.05, h * 0.34), (0.035, 0.035, 0.035), plain(rgb("D4AF37"), 0.3, 0.9), parent)
    window(x + w * 0.2, front, h * 0.52, w * 0.3, h * 0.36, rng, lit, parent)
    ball((x - w * 0.04, front - 0.06, h * 0.8), (0.08, 0.08, 0.08), plain(rgb("FFD08A"), 0.4, 0, 4), parent)
    cube((x - w * 0.18, front - 0.14, 0.03), (w * 0.26, 0.26, 0.06), textured("plaster", rgb("8E9096")), parent)


def tree(x, y, rng, height=2.2, parent=None):
    bark = textured("wood", rgb("5A3E28"))
    rod((x, y, 0), (x, y, height * 0.62), 0.13, bark, parent)
    greens = [plain(rgb(c), 0.9, 0, 0.04) for c in ("2F6B3C", "3B7D45", "275A38")]
    top = V((x, y, height * 0.78))
    for _ in range(9):
        p = top + V((rng.uniform(-.42, .42), rng.uniform(-.35, .35), rng.uniform(-.25, .35)))
        s = rng.uniform(0.45, 0.72)
        ball(p, (s, s, s * 0.85), rng.choice(greens), parent, "leaf")
        rod((x, y, height * 0.5), p, 0.04, bark, parent)


def wires(x0, x1, y, z, sag=0.12, parent=None):
    black = plain((0.004, 0.004, 0.005), 0.6)
    for k, dz in enumerate((0.0, -0.14, -0.24)):
        prev = V((x0, y + 0.05 * k, z + dz))
        for i in range(1, 11):
            u = i / 10
            p = V((x0 + (x1 - x0) * u, y + 0.05 * k, z + dz - sag * (1 + k * 0.5) * 4 * u * (1 - u)))
            rod(prev, p, 0.012, black, parent)
            prev = p


def pole(x, y, parent=None, h=3.4):
    conc = textured("plaster", rgb("7C7F86"))
    rod((x, y, 0), (x, y, h), 0.13, conc, parent)
    for dz in (0.1, 0.3):
        cube((x, y, h - dz), (0.55, 0.05, 0.05), conc, parent)


def motorbike(x, y, color, rz=0.0, parent=None):
    r = _new("bike", None, parent, (x, y, 0), (0, 0, rz))
    tyre, steel = plain((0.006, 0.006, 0.007), 0.9), plain(rgb("9AA0A8"), 0.3, 0.9)
    paint = plain(rgb(color), 0.25, 0.3)
    for wx in (-0.42, 0.42):
        cyl((wx, 0, 0.19), 0.38, 0.09, tyre, r, (math.pi / 2, 0, 0))
        cyl((wx, 0, 0.19), 0.2, 0.1, steel, r, (math.pi / 2, 0, 0))
    ball((-0.12, 0, 0.42), (0.62, 0.22, 0.26), paint, r)
    ball((0.22, 0, 0.38), (0.34, 0.18, 0.3), plain(rgb("22252C"), 0.4, 0.5), r)
    cube((-0.2, 0, 0.55), (0.46, 0.17, 0.06), plain((0.01, 0.01, 0.012), 0.7), r)
    rod((0.42, 0, 0.19), (0.3, 0, 0.72), 0.05, steel, r)
    ball((0.34, 0, 0.66), (0.2, 0.2, 0.22), paint, r)
    rod((0.34, 0, 0.70), (0.29, 0, 0.84), 0.035, steel, r)  # stem: the bar sits clear of the headlight
    rod((0.29, -0.24, 0.84), (0.29, 0.24, 0.84), 0.028, steel, r)
    for side in (-1, 1):  # grips and foot pegs a rider can be posed on
        cyl((0.29, side * 0.24, 0.84), 0.05, 0.11, tyre, r, (math.pi / 2, 0, 0))
        rod((0.06, side * 0.08, 0.3), (0.06, side * 0.24, 0.3), 0.03, steel, r)
    ball((0.44, 0, 0.66), (0.06, 0.11, 0.11), plain(rgb("FFF2C8"), 0.3, 0, 1.6), r)
    ball((-0.5, 0, 0.46), (0.05, 0.1, 0.07), plain(rgb("FF3030"), 0.3, 0, 1.2), r)
    return r


def person(x, y, rng, parent=None):
    """A small standing figure for crowds; returns the root."""
    r = _new("person", None, parent, (x, y, 0))
    shirt = plain(rgb(rng.choice(("2F6BD8", "B23A48", "3A8F62", "C07A2C", "7A4FB0", "D9D9D9", "3B4252"))), 0.8, 0, 0.12)
    pants = plain(rgb(rng.choice(("222A3A", "4A4035", "1C1C22"))), 0.9, 0, 0.05)
    skin = plain(rgb(rng.choice(("C98F6B", "B07552", "DBA783"))), 0.7, 0, 0.1)
    hair = plain(rgb("1A1210"), 0.8)
    for s in (-1, 1):
        cyl((s * 0.055, 0, 0.21), 0.085, 0.42, pants, r)
        cube((s * 0.055, -0.025, 0.025), (0.08, 0.13, 0.05), hair, r)
        rod((s * 0.13, 0, 0.72), (s * 0.19, 0, 0.42), 0.065, shirt, r)
        ball((s * 0.195, 0, 0.39), (0.06, 0.06, 0.07), skin, r)
    ball((0, 0, 0.58), (0.27, 0.19, 0.42), shirt, r)
    cyl((0, 0, 0.8), 0.07, 0.07, skin, r)
    ball((0, 0, 0.92), (0.19, 0.19, 0.21), skin, r)
    ball((0, 0.015, 0.965), (0.21, 0.21, 0.16), hair, r)
    return r
