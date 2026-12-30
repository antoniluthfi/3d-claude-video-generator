"""A real-looking car: shaped body with cut wheel arches, glazed cabin, wheels, lamps and trim. Faces +X.

    r = car.car((x, y, 0), rz, "E8B21A", taxi=True)       # or paint=material, wreck=True for an abandoned one
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector as V  # noqa: E402
import fauna  # noqa: E402
import realism as R  # noqa: E402

TAU = math.tau
_shape = {}
WHEELS = ((1.36, 0.76), (1.36, -0.76), (-1.34, 0.76), (-1.34, -0.76))


def _apply(o):
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    return me


def _rings(rings, name):
    """Quad skin over rings of equal length, ends capped."""
    n = len(rings[0])
    verts = [v for ring in rings for v in ring]
    faces = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(rings) - 1) for j in range(n)]
    faces += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    return me


def _body():
    if "body" in _shape:
        return _shape["body"]
    #            x     bottom  belt  half width
    stations = [(-2.22, .46, .74, .60), (-2.17, .34, .88, .76), (-2.0, .27, .97, .84), (-1.6, .23, .99, .88), (-0.9, .21, .97, .895),
                (0.0, .21, .94, .90), (0.8, .21, .935, .895), (1.15, .22, .925, .885), (1.6, .23, .87, .87), (1.95, .26, .79, .83),
                (2.13, .31, .71, .75), (2.2, .42, .62, .58)]
    rings = []
    for x, lo, hi, w in stations:
        h = hi - lo
        half = [(0.0, lo), (w * .84, lo), (w * .97, lo + h * .12), (w, lo + h * .42), (w * .985, lo + h * .68), (w * .93, lo + h * .90),
                (w * .80, hi), (w * .45, hi + .022), (0.0, hi + .03)]
        rings.append([(x, y, z) for y, z in half] + [(x, -y, z) for y, z in half[-2:0:-1]])
    o = R._link("tmp", _rings(rings, "carbody"))
    sub = o.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 2
    cutters = []
    for x, y in WHEELS:
        c = fauna.cylinder((x, y * 1.15, 0.33), 0.39, 0.62, fauna.flat((0.01, 0.01, 0.011), 0.95), None, (math.pi / 2, 0, 0))
        c.hide_render = c.hide_viewport = False
        mod = o.modifiers.new("arch", "BOOLEAN")
        mod.operation, mod.object, mod.solver = "DIFFERENCE", c, "EXACT"
        cutters.append(c)
    bpy.context.view_layer.update()
    me = _apply(o)
    for c in cutters:
        bpy.data.objects.remove(c)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(32))
    _shape["body"] = me
    return me


def _rect(x0, x1, w, z, r=0.12, n=5):
    """Rounded rectangle ring at height z."""
    out = []
    for cx, cy, a0 in ((x1 - r, w - r, 0), (x0 + r, w - r, 1), (x0 + r, -w + r, 2), (x1 - r, -w + r, 3)):
        for i in range(n):
            a = (a0 + i / (n - 1)) * math.pi / 2
            out.append((cx + math.cos(a) * r, cy + math.sin(a) * r, z))
    return out


def _smooth(me, material, angle=40):
    me.materials.clear()
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(angle))
    return me


def wheel(parent, loc, wreck=False, rust=None):
    side = 1 if loc[1] > 0 else -1
    r = R._link("wheel", None, parent, loc)
    rubber, dark = fauna.flat((0.012, 0.012, 0.013), 0.88), fauna.flat((0.02, 0.02, 0.022), 0.7)
    rim = rust if wreck and rust else fauna.flat(R.srgb("A9AEB5"), 0.28, 0.95)
    prof = [(.215, -.10), (.30, -.115), (.325, -.09), (.332, -.05), (.332, .05), (.325, .09), (.30, .115), (.215, .10)]
    verts = [(q * math.cos(TAU * j / 40), y, q * math.sin(TAU * j / 40)) for q, y in prof for j in range(40)]
    faces = [(i * 40 + j, i * 40 + (j + 1) % 40, (i + 1) * 40 + (j + 1) % 40, (i + 1) * 40 + j) for i in range(len(prof) - 1) for j in range(40)]
    R._link("tyre", _smooth(R._mesh("tyre", verts, faces, rubber, True), rubber, 50), r)
    for y in (-.03, .03):
        fauna.torus((0, y, 0), .331, .005, dark, r)
    fauna.torus((0, side * .085, 0), .205, .018, rim, r)
    fauna.cylinder((0, side * .03, 0), .2, .03, dark, r, (math.pi / 2, 0, 0))
    fauna.cylinder((0, side * .085, 0), .05, .04, rim, r, (math.pi / 2, 0, 0), .008)
    for i in range(10):
        a = TAU * i / 10
        fauna.tube([(math.cos(a) * .04, side * .085, math.sin(a) * .04), (math.cos(a) * .2, side * .075, math.sin(a) * .2)], .017, rim, r, .012, 8)
    return r


def _strip(points, radius, material, parent):
    return fauna.tube(points, radius, material, parent, sides=8)


def _block(loc, size, material, parent, bevel=.02, rot=(0, 0, 0)):
    x, y, z = (v / 2 for v in size)
    me = bpy.data.meshes.new("block")
    v = [(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-z, z)]
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me.materials.append(material)
    o = R._link("block", me, parent, loc, rot)
    mod = o.modifiers.new("bevel", "BEVEL")
    mod.width, mod.segments = min(bevel, min(size) * .45), 3
    return o


def car(loc, rz=0.0, colour="9A2A24", paint=None, taxi=False, wreck=False, lights=False, rust=None):
    r = R._link("car", None, loc=loc, rot=(0, 0, rz))
    paint = paint or fauna.flat(R.srgb(colour), 0.28, 0.25, coat=1.0)
    trim = fauna.flat((0.012, 0.012, 0.013), 0.55)
    chrome = rust if wreck and rust else fauna.flat(R.srgb("C5C9CE"), 0.2, 1.0)
    glass = fauna.flat((0.05, 0.055, 0.045), 0.5) if wreck else fauna.flat((0.012, 0.018, 0.022), 0.04, 0.3, coat=1.0)
    hollow = fauna.flat((0.004, 0.004, 0.004), 0.9)
    me = _body().copy()
    me.materials.clear()
    me.materials.append(paint)
    me.materials.append(hollow)
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    for p in me.polygons:  # the inside of the wheel arches
        c = p.center
        for x, y in WHEELS:
            d = math.hypot(c.x - x, c.z - .33)
            if d < .3915 and abs(c.y) < .87 and abs(c.y) > .4 and (V((c.x - x, 0, c.z - .33)).dot(p.normal) < -.2 * d or abs(p.normal.y) > .98 and abs(c.y) < .6):
                p.material_index = 1
    R._link("body", me, r)
    # cabin: glass block with painted roof and pillars
    levels = [(-1.72, 1.12, .80, .93), (-1.42, .74, .745, 1.14), (-1.12, .34, .67, 1.36), (-1.02, .22, .64, 1.40)]
    R._link("cabin", _smooth(_rings([_rect(a, b, w, z) for a, b, w, z in levels], "cabin"), glass, 60), r)
    roof = [(-1.14, .36, .675, 1.365), (-1.08, .28, .655, 1.415), (-.95, .14, .56, 1.445), (-.6, -.2, .2, 1.455)]
    R._link("roof", _smooth(_rings([_rect(a, b, w, z) for a, b, w, z in roof], "roof"), paint, 60), r)
    for s in (-1, 1):
        _strip([(1.06, s * .74, .915), (.74, s * .715, 1.14), (.33, s * .635, 1.385)], .032, paint, r)          # A
        _strip([(-.42, s * .80, .93), (-.42, s * .745, 1.15), (-.42, s * .672, 1.38)], .034, trim, r)          # B
        _strip([(-1.64, s * .74, .92), (-1.42, s * .715, 1.14), (-1.10, s * .625, 1.375)], .05, paint, r)      # C
        _strip([(-1.62, s * .80, .945), (-.4, s * .815, .945), (1.02, s * .80, .94)], .014, chrome, r)          # belt line
        for x in (.92, -.40, -1.28):                                                                           # door seams
            _strip([(x, s * .846, .93), (x - .01, s * .893, .74), (x - .01, s * .902, .52), (x, s * .876, .30)], .0055, trim, r)
        _strip([(.98, s * .885, .27), (0, s * .896, .26), (-.95, s * .888, .27)], .03, trim, r)                 # sill
        for x in (.0 - .22, -1.08):
            _strip([(x - .09, s * .895, .79), (x, s * .915, .795), (x + .09, s * .895, .79)], .012, chrome, r)   # handles
        fauna.ball((.86, s * .93, .985), (.13, .2, .13), paint, r)                                           # mirrors
        _strip([(.92, s * .80, .95), (.88, s * .90, .97)], .018, trim, r)
        lampm = fauna.flat(R.srgb("FFF3D6"), 0.08, 0.2, 5.0 if lights else 0.25, 1.0)
        dead = fauna.flat(R.srgb("55564C"), 0.5)
        fauna.ball((2.03, s * .60, .665), (.22, .34, .13), dead if wreck else lampm, r)
        fauna.ball((-2.13, s * .62, .80), (.16, .30, .15), fauna.flat(R.srgb("7A0D0A"), 0.2, 0, 3.0 if lights else .05, 1.0), r)
    for z in (.50, .555, .61):
        _strip([(2.165, -.36, z), (2.205, 0, z), (2.165, .36, z)], .012, chrome, r)
    _strip([(2.02, -.80, .40), (2.19, -.55, .385), (2.235, 0, .38), (2.19, .55, .385), (2.02, .80, .40)], .055, trim, r)
    _strip([(-2.05, -.82, .43), (-2.2, -.55, .42), (-2.245, 0, .42), (-2.2, .55, .42), (-2.05, .82, .43)], .06, trim, r)
    for x in (2.262, -2.272):
        _block((x, 0, .46), (.015, .42, .12), fauna.flat(R.srgb("D9D6C8"), .5), r, .004)
    for x, y in WHEELS:
        w = wheel(r, (x, y * 1.03, .33), wreck, rust)
        if wreck:  # flat tyres
            w.location.z, w.scale.z = .27, .84
    if taxi:
        _block((-.38, 0, 1.52), (.2, .62, .15), fauna.flat(R.srgb("FFF6D8"), .4, 0, 1.2), r, .03)
        for s in (-1, 1):
            for i in range(22):
                for j in range(2):
                    if (i + j) % 2:
                        _block((-.95 + i * .08, s * .9035, .60 + j * .055), (.08, .006, .055), trim, r, .001)
    if wreck:
        r.location.z -= .05
    return r
