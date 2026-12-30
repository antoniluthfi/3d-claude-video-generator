"""Small building blocks shared by the ready-made sets: boxes, lathes, lamps, text, still water, drops, materials that age.

    from parts import box, flat, aging, camera, times, sun, lathe
    for fr, t, k in times(shot): ...                                   # frame, seconds into the shot, 0..1
    camera(shot, lambda fr, t, k: ((0, -9, 2), (0, 0, 1), 40))         # position, aim, lens
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shotkit as kit  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector as V  # noqa: E402
import city  # noqa: E402
import realism as R  # noqa: E402

TAU = math.tau
_ages = []  # Value nodes of every ageing material
_boxes = {}


def clear():
    """Forget ageing materials and shared boxes; call before building a second aged set in one file."""
    _ages.clear()
    _boxes.clear()


def set_age(u, frame):
    """0 = lived in, 1 = long abandoned: keyframes every aging() material."""
    for node in _ages:
        node.outputs[0].default_value = u
        node.outputs[0].keyframe_insert("default_value", frame=frame)


def aging(name, clean, old, moss=None, rough=0.75, scale=1.4, bump=0.4):
    """A surface whose dirt and moss spread in patches as age goes from 0 to 1."""
    m, g, b = R.surface(name, rough)
    pos = g.add("NewGeometry").outputs["Position"]
    age = g.N.new("ShaderNodeValue")
    age.outputs[0].default_value = 0.0
    _ages.append(age)
    base = g.ramp(g.noise(pos, scale * 2.5, 6), [(0.35, tuple(c * 0.85 for c in R.srgb(clean))), (0.7, R.srgb(clean))])

    def mix(a, colour, fac):
        n = g.add("Mix")
        n.data_type = "RGBA"
        g.L.new(a, n.inputs["A"])
        n.inputs["B"].default_value = (*R.srgb(colour), 1)
        g.L.new(fac, n.inputs["Factor"])
        return n.outputs["Result"]

    def spread(noise_scale, lead):
        """Patches that widen with age."""
        n = g.noise(pos, noise_scale, 10, 0.7)
        level = g.math("ADD", n, g.math("MULTIPLY", g.math("SUBTRACT", age.outputs[0], lead), 0.42))
        return g.map(level, 0.56, 0.66)

    col = mix(base, old, spread(scale, 0.15))
    if moss:
        col = mix(col, moss, spread(scale * 2.2, 0.62))
    g.L.new(col, b.inputs["Base Color"])
    g.L.new(g.bump(g.noise(pos, 28, 4), bump, 0.03), b.inputs["Normal"])
    return m


def flat(name, colour, rough=0.6, metal=0.0, emit=0.0):
    m, g, b = R.surface(name, rough)
    b.inputs["Base Color"].default_value = (*R.srgb(colour), 1)
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*R.srgb(colour), 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def box(loc, size, m, parent=None, rot=(0, 0, 0), name="box"):
    """A separate object (unlike city.cube) so that it can be animated."""
    if m.name not in _boxes:
        me = bpy.data.meshes.new("unit")
        v = [(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]
        me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        me.materials.append(m)
        _boxes[m.name] = me
    return R._link(name, _boxes[m.name], parent, loc, rot, size)


def camera(shot, fn):
    """fn(frame, t seconds since the shot began, k 0..1) -> (position, aim, lens)."""
    cam, key = kit.make_camera()
    length = shot.end - shot.start
    for fr in shot.frames:
        t = shot.seconds(fr) - shot.start
        key(fr, *fn(fr, t, t / length))
    return cam


def times(shot):
    length = shot.end - shot.start
    for fr in shot.frames:
        t = shot.seconds(fr) - shot.start
        yield fr, t, t / length


def world(colour, strength=1.0):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*R.srgb(colour), 1)
    bg.inputs[1].default_value = strength
    return bg


def sun(energy, colour, rx, rz, angle=2, shadow=True):
    li = bpy.data.lights.new("sun", "SUN")
    li.energy, li.color, li.angle, li.use_shadow = energy, colour, math.radians(angle), shadow
    return R._link("sun", li, rot=(math.radians(rx), 0, math.radians(rz)))


def lamp(loc, energy, colour=(1.0, 0.85, 0.6), size=0.2, kind="POINT"):
    li = bpy.data.lights.new("lamp", kind)
    li.energy, li.color, li.shadow_soft_size = energy, colour, size
    return R._link("lamp", li, loc=loc)


def lathe(name, profile, material, sides=48, loc=(0, 0, 0), parent=None):
    """profile: (radius, z) pairs, turned around Z."""
    verts = [(r * math.cos(TAU * j / sides), r * math.sin(TAU * j / sides), z) for r, z in profile for j in range(sides)]
    faces = []
    for i in range(len(profile) - 1):
        for j in range(sides):
            a, b = i * sides, (i + 1) * sides
            faces.append((a + j, a + (j + 1) % sides, b + (j + 1) % sides, b + j))
    return R._link(name, R._mesh(name, verts, faces, material, True), parent, loc)


def cylinder(loc, radius, depth, material, rot=(0, 0, 0), parent=None, sides=24):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=radius, radius2=radius, depth=depth)
    me = bpy.data.meshes.new("cyl")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = len(p.vertices) == 4
    return R._link("cyl", me, parent, loc, rot)


def line(a, b, radius, material, parent=None):
    a, b = V(a), V(b)
    return cylinder((a + b) / 2, radius, (b - a).length, material, (b - a).to_track_quat("Z", "Y").to_euler(), parent, 10)


def label(body, loc, size, material, rot=(math.pi / 2, 0, 0), parent=None):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, "CENTER", "CENTER"
    font = next((f for f in city.FONTS if os.path.isfile(f)), None)
    if font:  # otherwise Blender's own font
        cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.materials.append(material)
    return R._link("text", cu, parent, loc, rot)


def water(name, size, loc, colour="1C3A40", parent=None, wave=0.12, alpha=0.88):
    """A still, rippled sheet (for a wave use water.py). Returns (object, mapping value node to animate the flow)."""
    m, g, b = R.surface(name, 0.06)
    b.inputs["Base Color"].default_value = (*R.srgb(colour), 1)
    b.inputs["Alpha"].default_value = alpha
    m.surface_render_method = "BLENDED"
    pos = g.add("NewGeometry").outputs["Position"]
    shift = g.N.new("ShaderNodeCombineXYZ")
    moved = g.vmath("ADD", pos, shift.outputs[0])
    g.L.new(g.bump(g.noise(moved, 2.2, 3), 0.8, wave), b.inputs["Normal"])
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    return R._link(name, me, parent, loc, (0, 0, 0), (size[0], size[1], 1)), shift


class Spray:
    """Drops thrown from a point, falling under gravity, born again in a loop."""

    def __init__(self, n, origin, speed, up, spread, radius, material, seed=0, floor=0.0):
        rng = random.Random(seed)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
        me = bpy.data.meshes.new("drop")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(material)
        self.floor, self.origin, self.drops = floor, V(origin), []
        for i in range(n):
            a = rng.uniform(0, TAU)
            v = V((math.cos(a) * rng.uniform(0, spread), math.sin(a) * rng.uniform(0, spread), rng.uniform(up * 0.5, up)))
            v += V(speed)
            s = radius * rng.uniform(0.4, 1.4)
            o = R._link("drop", me, scale=(s, s, s))
            self.drops.append((o, v, rng.random()))

    def key(self, frame, t, start=0.0, period=1.1, power=1.0):
        for o, v, phase in self.drops:
            age = (t - start + phase * period) % period
            p = self.origin + v * age * power + V((0, 0, -4.9 * age * age))
            if t < start or p.z < self.floor:
                p = self.origin + V((0, 0, -50))
            kit.key_tr(o, frame, loc=p)
