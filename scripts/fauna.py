"""A furry small mammal, feathered birds and a detailed scooter. All procedural, no downloads.

In shots.py:  sys.path.insert(0, os.environ["SKILL_SCRIPTS"]); import fauna
    r, head = fauna.mammal(color=None)                 # about 1 unit long, faces -Y
    r, head, jaw, wings = fauna.bird("bird")           # or "rooster", "raptor"; about 1 unit long, faces -Y, feet at z=0
    fauna.wing_pose(wings, frame, angle, spread)       # call on every frame, or the open wings show too
    mount = fauna.bike(x, y, "B23A48", rz)             # scooter sized for a 1.75 m person, faces +X
    who = fauna.rider(model_path, mount)               # a characters.Character seated on it
Move or turn r (or mount) to animate; turn head and jaw for looks and calls. They share the semi-realistic
look of realism.py, so give the shot raytracing and filmic colour (shot.interior = True).
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector as V

import realism as R
from realism import TAU, srgb

_cache = {}


def _cached(key, make):
    if key not in _cache:
        _cache[key] = make()
    return _cache[key]


def _obj(name, data, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return R._link(name, data, parent, loc, rot, scale)


def _empty(name, parent=None, loc=(0, 0, 0)):
    return _obj(name, None, parent, loc)


def flat(color, rough=0.5, metal=0.0, glow=0.0, coat=0.0):
    def make():
        m, g, b = R.surface("f", rough)
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Coat Weight"].default_value = coat
        if glow:
            b.inputs["Emission Color"].default_value = (*color, 1)
            b.inputs["Emission Strength"].default_value = glow
        return m
    return _cached(("flat", tuple(color), rough, metal, glow, coat), make)


def tone(hexa, k):
    return tuple(min(1.0, v * k) for v in srgb(hexa))


# ---------------------------------------------------------------- shapes
def _spline(rows, per=6):
    """Catmull-Rom through tuples of numbers."""
    out = []
    for i in range(len(rows) - 1):
        p = [rows[max(i - 1, 0)], rows[i], rows[i + 1], rows[min(i + 2, len(rows) - 1)]]
        for k in range(per):
            t = k / per
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(*p)))
    out.append(tuple(rows[-1]))
    return out


def loft(sections, material, parent=None, sides=28, name="loft", loc=(0, 0, 0)):
    """sections: (x, y, z, rx, rz) rings along a spine, rx across and rz up (relative to the spine)."""
    pts = _spline(sections)
    verts, faces = [], []
    for i, (x, y, z, rx, rz) in enumerate(pts):
        a, b = V(pts[max(i - 1, 0)][:3]), V(pts[min(i + 1, len(pts) - 1)][:3])
        d = (b - a).normalized()
        side = d.cross(V((0, 0, 1)))
        side = side.normalized() if side.length > 0.05 else V((1, 0, 0))
        up = side.cross(d).normalized()
        c = V((x, y, z))
        verts += [c + side * math.cos(TAU * j / sides) * max(rx, 1e-4) + up * math.sin(TAU * j / sides) * max(rz, 1e-4)
                  for j in range(sides)]
    for i in range(len(pts) - 1):
        for j in range(sides):
            u, w = i * sides, (i + 1) * sides
            faces.append((u + j, u + (j + 1) % sides, w + (j + 1) % sides, w + j))
    faces.append(tuple(range(sides))[::-1])
    faces.append(tuple(range((len(pts) - 1) * sides, len(pts) * sides)))
    return _obj(name, R._mesh(name, verts, faces, material, True), parent, loc)


def tube(points, radius, material, parent=None, end=None, sides=12):
    """A smooth tube through points; radius tapers to `end` if given."""
    n = len(points) - 1
    rows = [(*p, radius + ((end if end is not None else radius) - radius) * i / n,
             radius + ((end if end is not None else radius) - radius) * i / n) for i, p in enumerate(points)]
    return loft(rows, material, parent, sides, "tube")


def ball(centre, size, material, parent=None):
    def make():
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=0.5)
        me = bpy.data.meshes.new("ball")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(material)
        for p in me.polygons:
            p.use_smooth = True
        return me
    return _obj("ball", _cached(("ball", material.name), make), parent, centre, (0, 0, 0), size)


def cylinder(centre, radius, depth, material, parent=None, rot=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=radius, radius2=radius, depth=depth)
    me = bpy.data.meshes.new("cyl")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    o = _obj("cyl", me, parent, centre, rot)
    if bevel:
        m = o.modifiers.new("bevel", "BEVEL")
        m.width, m.segments = bevel, 3
    return o


def torus(centre, major, minor, material, parent=None, stretch=1.0):
    """A ring in the XZ plane."""
    verts, faces = [], []
    a_n, b_n = 56, 14
    for i in range(a_n):
        a = TAU * i / a_n
        for j in range(b_n):
            b = TAU * j / b_n
            r = major + minor * math.cos(b)
            verts.append(V((r * math.cos(a), minor * stretch * math.sin(b), r * math.sin(a))))
    for i in range(a_n):
        for j in range(b_n):
            p, q = i * b_n, ((i + 1) % a_n) * b_n
            faces.append((p + j, q + j, q + (j + 1) % b_n, p + (j + 1) % b_n))
    return _obj("torus", R._mesh("torus", verts, faces, material, True), parent, centre)


# ---------------------------------------------------------------- scooter
def scooter(x, y, color, rz=0.0, parent=None):
    """Small-scale scooter: faces +X, wheels at x = +-0.42, seat z 0.57, grips at 0.29, +-0.24, 0.75.
    color: "RRGGBB". For a full-size one with a rider use bike() and rider()."""
    r = _empty("bike", parent, (x, y, 0))
    r.rotation_euler = (0, 0, rz)
    paint = flat(srgb(color), 0.22, 0.35, coat=1.0)
    black = flat((0.012, 0.012, 0.014), 0.45)
    rubber = flat((0.008, 0.008, 0.009), 0.85)
    leather = R.mottled("seat", (0.006, 0.006, 0.007), (0.02, 0.019, 0.018), 60, rough=0.55, bump=0.5, distance=0.004)
    chrome = flat(srgb("C9CDD2"), 0.18, 1.0)
    alloy = flat(srgb("6E747C"), 0.35, 0.9)
    lamp = flat(srgb("FFF4D0"), 0.1, 0.2, 1.4)
    red = flat(srgb("D81E14"), 0.15, 0.0, 1.1, 1.0)
    amber = flat(srgb("FF8A10"), 0.15, 0.0, 0.7, 1.0)
    rx = (math.pi / 2, 0, 0)

    for wx in (-0.42, 0.42):
        c = (wx, 0, 0.19)
        torus(c, 0.152, 0.038, rubber, r, 1.15)
        for k in (-1, 1):
            torus((wx, k * 0.022, 0.19), 0.178, 0.004, black, r)  # tread grooves
        torus(c, 0.112, 0.012, alloy, r, 1.8)
        cylinder(c, 0.03, 0.11, chrome, r, rx, 0.006)
        for i in range(6):
            a = TAU * i / 6 + 0.3
            tube([c, (wx + math.cos(a) * 0.112, 0, 0.19 + math.sin(a) * 0.112)], 0.011, alloy, r, 0.007, 8)
        cylinder((wx, 0.05, 0.19), 0.066, 0.006, chrome, r, rx)  # brake disc
        for i in range(8):
            a = TAU * i / 8
            cylinder((wx + math.cos(a) * 0.046, 0.054, 0.19 + math.sin(a) * 0.046), 0.007, 0.004, black, r, rx)

    for s in (-1, 1):
        tube([(0.42, s * 0.062, 0.19), (0.365, s * 0.062, 0.42)], 0.017, chrome, r)          # fork sliders
        tube([(0.365, s * 0.062, 0.42), (0.305, s * 0.055, 0.66)], 0.024, black, r)
        tube([(-0.42, s * 0.075, 0.19), (-0.14, s * 0.07, 0.27)], 0.022, alloy, r)           # swing arm
    tube([(-0.43, 0.095, 0.21), (-0.35, 0.095, 0.34), (-0.28, 0.08, 0.46)], 0.016, chrome, r)  # rear shock
    for i in range(7):
        u = 0.2 + i * 0.09
        torus((-0.43 + 0.15 * u, 0.095, 0.21 + 0.25 * u), 0.024, 0.005, flat(srgb("E0B020"), 0.3, 0.8), r)
    loft([(0.56, 0, 0.33, 0.03, 0.008), (0.5, 0, 0.385, 0.062, 0.014), (0.41, 0, 0.42, 0.068, 0.016),
          (0.32, 0, 0.385, 0.062, 0.014), (0.28, 0, 0.33, 0.035, 0.008)], paint, r)          # front fender
    # front shield and headlight head
    loft([(0.25, 0, 0.23, 0.07, 0.035), (0.29, 0, 0.36, 0.135, 0.045), (0.315, 0, 0.52, 0.125, 0.052),
          (0.305, 0, 0.64, 0.085, 0.05), (0.29, 0, 0.71, 0.05, 0.035)], paint, r)
    loft([(0.215, 0, 0.27, 0.06, 0.012), (0.245, 0, 0.45, 0.095, 0.016), (0.255, 0, 0.6, 0.06, 0.012)], black, r)
    loft([(0.21, 0, 0.73, 0.03, 0.03), (0.27, 0, 0.745, 0.082, 0.062), (0.34, 0, 0.735, 0.09, 0.066),
          (0.405, 0, 0.72, 0.062, 0.048), (0.425, 0, 0.715, 0.03, 0.025)], paint, r)
    ball((0.402, 0, 0.72), (0.06, 0.105, 0.072), chrome, r)
    ball((0.418, 0, 0.72), (0.05, 0.082, 0.056), lamp, r)
    for s in (-1, 1):
        ball((0.34, s * 0.125, 0.62), (0.09, 0.045, 0.03), amber, r)
        tube([(0.3, s * 0.07, 0.74), (0.285, s * 0.17, 0.755), (0.29, s * 0.19, 0.752)], 0.013, chrome, r)
        tube([(0.29, s * 0.18, 0.752), (0.29, s * 0.27, 0.75)], 0.021, rubber, r)
        tube([(0.325, s * 0.19, 0.765), (0.335, s * 0.265, 0.752)], 0.006, black, r)        # brake lever
        tube([(0.285, s * 0.12, 0.76), (0.245, s * 0.19, 0.84), (0.24, s * 0.215, 0.865)], 0.007, black, r)
        ball((0.238, s * 0.228, 0.875), (0.035, 0.085, 0.052), black, r)
        ball((0.222, s * 0.228, 0.875), (0.012, 0.072, 0.042), chrome, r)
    # floor, belly, body panels, seat, tail
    loft([(0.27, 0, 0.215, 0.09, 0.022), (0.12, 0, 0.21, 0.115, 0.028), (-0.04, 0, 0.225, 0.11, 0.035)], black, r)
    loft([(0.0, 0, 0.3, 0.07, 0.07), (-0.14, 0, 0.385, 0.125, 0.125), (-0.32, 0, 0.43, 0.125, 0.11),
          (-0.48, 0, 0.475, 0.085, 0.07), (-0.6, 0, 0.515, 0.03, 0.025)], paint, r)
    loft([(0.04, 0, 0.475, 0.04, 0.02), (-0.05, 0, 0.53, 0.088, 0.036), (-0.2, 0, 0.535, 0.092, 0.035),
          (-0.34, 0, 0.555, 0.084, 0.033), (-0.47, 0, 0.57, 0.05, 0.022)], leather, r)
    for s in (-1, 1):
        tube([(-0.02, s * 0.124, 0.405), (-0.22, s * 0.128, 0.43), (-0.46, s * 0.092, 0.49)], 0.008, chrome, r, 0.004, 8)
        ball((-0.55, s * 0.055, 0.5), (0.05, 0.03, 0.025), amber, r)
    ball((-0.6, 0, 0.515), (0.035, 0.085, 0.045), red, r)
    tube([(-0.36, 0.09, 0.575), (-0.56, 0.06, 0.585), (-0.57, -0.06, 0.585), (-0.36, -0.09, 0.575)], 0.011, chrome, r)
    plate = loft([(-0.585, 0, 0.375, 0.07, 0.042), (-0.593, 0, 0.375, 0.07, 0.042)], black, r, 4, "plate")
    plate.scale = (1, 1, 1)
    tube([(-0.5, 0, 0.45), (-0.585, 0, 0.385)], 0.012, black, r)
    loft([(-0.3, 0, 0.36, 0.04, 0.012), (-0.42, 0, 0.415, 0.062, 0.014), (-0.55, 0, 0.385, 0.05, 0.012)], black, r)
    # engine, cooling fins, exhaust, stand
    ball((-0.1, 0, 0.225), (0.24, 0.13, 0.15), alloy, r)
    cylinder((-0.14, -0.075, 0.215), 0.062, 0.03, chrome, r, rx, 0.01)
    for i in range(6):
        cylinder((0.0 + i * 0.015, 0, 0.245 + i * 0.006), 0.055, 0.006, alloy, r, (0, math.radians(68), 0))
    tube([(0.04, 0.05, 0.22), (-0.05, 0.11, 0.155), (-0.24, 0.12, 0.175)], 0.017, chrome, r)
    tube([(-0.22, 0.12, 0.172), (-0.34, 0.125, 0.2), (-0.56, 0.13, 0.255)], 0.038, black, r, 0.046, 20)
    tube([(-0.32, 0.162, 0.198), (-0.5, 0.172, 0.248)], 0.012, chrome, r)
    tube([(-0.08, -0.07, 0.2), (-0.14, -0.16, 0.02), (-0.18, -0.17, 0.012)], 0.012, black, r).name = "stand"
    return r


def bike(x, y, color, rz=0.0, parent=None):
    """A scooter at 1.6x on an unscaled mount point, so a rider can share the mount. Returns the mount."""
    mount = _empty("mount", parent, (x, y, 0))
    mount.rotation_euler = (0, 0, rz)
    scooter(0, 0, color, 0.0, mount).scale = (1.6, 1.6, 1.6)
    return mount


def rider(path, mount, height=1.75, glow=0.2):
    """Seat a character model (characters.py) on a bike() mount and fold up the side stand."""
    import characters

    who = characters.Character(path, height, mount, glow=glow)
    for o in mount.children_recursive:
        if o.name.startswith("stand"):
            o.hide_render = o.hide_viewport = True
    who.root.rotation_euler = (0, 0, math.pi / 2)
    bpy.context.view_layer.update()
    k = 1.84 / height  # metres on the scooter -> the character's own units
    characters.seat(who, (-0.24 * k, 0, 1.0 * k), (0.45 * k, 0.33 * k, 1.2 * k), (0.2 * k, 0.24 * k, 0.4 * k),
                    math.radians(24))
    return who


# ---------------------------------------------------------------- strands and feathers
def _fur(name, sections, shade, count, length, width, material, seed=0):
    """Fine strands over a lofted shape. shade(point, normal) -> index into material list."""
    rng = random.Random(seed)
    pts = _spline(sections)
    area = [max(1e-6, (rx + rz) * (V(pts[min(i + 1, len(pts) - 1)][:3]) - V(pts[max(i - 1, 0)][:3])).length)
            for i, (x, y, z, rx, rz) in enumerate(pts)]
    meshes = [([], []) for _ in material]
    for i in rng.choices(range(len(pts)), area, k=count):
        j = min(i, len(pts) - 2)
        t = rng.random()
        x, y, z, rx, rz = (a + (b - a) * t for a, b in zip(pts[j], pts[j + 1]))
        along = (V(pts[j + 1][:3]) - V(pts[j][:3])).normalized()
        side = along.cross(V((0, 0, 1))).normalized()
        up = side.cross(along).normalized()
        a = rng.uniform(0, TAU)
        p = V((x, y, z)) + side * math.cos(a) * rx + up * math.sin(a) * rz
        n = (side * math.cos(a) / max(rx, 1e-3) + up * math.sin(a) / max(rz, 1e-3)).normalized()
        d = (along + n * rng.uniform(0.25, 0.75) + V((rng.uniform(-.25, .25), 0, rng.uniform(-.2, .2)))).normalized()
        l = length * rng.uniform(0.6, 1.35)
        s = d.cross(n).normalized() * width
        verts, faces = meshes[shade(p, n, rng)]
        k = len(verts)
        verts += [p - s, p + s, p + d * l]
        faces.append((k, k + 1, k + 2))
    return [R._mesh(f"{name}{i}", v, f, m) for i, ((v, f), m) in enumerate(zip(meshes, material)) if v]


def _feather(verts, faces, root, direction, normal, length, width, curl=0.15):
    """One vaned feather with a raised shaft and a rounded tip."""
    d = V(direction).normalized()
    n = V(normal) - d * V(normal).dot(d)
    n = n.normalized() if n.length > 1e-4 else d.orthogonal().normalized()
    side = d.cross(n)
    base = len(verts)
    steps = ((0.0, 0.18), (0.18, 0.7), (0.45, 1.0), (0.72, 0.88), (0.9, 0.55), (1.0, 0.06))
    for t, w in steps:
        c = V(root) + d * length * t - n * curl * length * t * t
        verts += [c - side * width * w * 0.5 - n * width * 0.08, c + n * width * 0.12, c + side * width * w * 0.5 - n * width * 0.08]
    for i in range(len(steps) - 1):
        a, b = base + i * 3, base + (i + 1) * 3
        faces += [(a, a + 1, b + 1, b), (a + 1, a + 2, b + 2, b + 1)]


def _plumes(key, material, feathers):
    """feathers: (root, direction, normal, length, width, curl) tuples, baked into one cached mesh."""
    def make():
        verts, faces = [], []
        for f in feathers():
            _feather(verts, faces, *f)
        return R._mesh("plumes", verts, faces, material, True)
    return _cached(("plumes",) + key, make)


def _plume_mat(hexa, k=1.0, rough=0.55, sheen=0.0):
    def make():
        m = R.mottled("vane", tone(hexa, 0.6 * k), tone(hexa, 1.25 * k), 38, rough=rough, bump=0.35, distance=0.006)
        if sheen:
            m.node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = sheen
        return m
    return _cached(("vane", hexa, k, rough, sheen), make)


def _cover(key, parent, sections, colors, count, length, width, seed, lo=0.0, hi=1.0, droop=0.35):
    """Contour feathers shingled over a lofted shape, tips pointing to the tail (+Y)."""
    pts = _spline(sections)
    for shade, (hexa, k) in enumerate(colors):
        def feathers(shade=shade):
            rng = random.Random(seed + shade)
            span = pts[int(lo * (len(pts) - 1)):int(hi * (len(pts) - 1)) + 1]
            weights = [rx + rz for x, y, z, rx, rz in span]
            for i in rng.choices(range(len(span)), weights, k=count // len(colors)):
                x, y, z, rx, rz = span[i]
                a_ = V(span[max(i - 1, 0)][:3])
                b_ = V(span[min(i + 1, len(span) - 1)][:3])
                along = (b_ - a_).normalized()
                if along.y < 0:
                    along = -along
                side = along.cross(V((0, 0, 1)))
                side = side.normalized() if side.length > 0.05 else V((1, 0, 0))
                up = side.cross(along).normalized()
                if up.z < 0:
                    up = -up
                a = rng.uniform(0, TAU)
                offset = side * math.cos(a) * rx + up * math.sin(a) * rz
                n = (side * math.cos(a) / max(rx, 1e-3) + up * math.sin(a) / max(rz, 1e-3)).normalized()
                d = along + n * 0.16 + V((rng.uniform(-.12, .12), 0, -droop * abs(math.cos(a)) * 0.5))
                l = length * rng.uniform(0.75, 1.25)
                yield V((x, y, z)) + offset - d.normalized() * l * 0.35, d, n, l, width * rng.uniform(0.85, 1.15), 0.12
        _obj("plumes", _plumes(key + (shade,), _plume_mat(hexa, k), feathers), parent)


# ---------------------------------------------------------------- mammal
BODY = [(0, -0.2, 0.34, 0.13, 0.13), (0, -0.05, 0.34, 0.17, 0.17), (0, 0.15, 0.33, 0.2, 0.2), (0, 0.33, 0.3, 0.185, 0.18),
        (0, 0.47, 0.25, 0.11, 0.11), (0, 0.55, 0.21, 0.045, 0.045)]
HEAD = [(0, 0.1, -0.04, 0.12, 0.12), (0, -0.04, 0.0, 0.14, 0.13), (0, -0.16, -0.005, 0.11, 0.1), (0, -0.27, -0.04, 0.062, 0.055),
        (0, -0.37, -0.055, 0.032, 0.03), (0, -0.405, -0.052, 0.02, 0.019)]


def mammal(parent=None, color=None):
    """A small early mammal, about 1 unit long, facing -Y. color: linear RGB of the back."""
    color = tuple(color or srgb("8A6440"))
    r = _empty("mammal", parent)
    head = _empty("head", r, (0, -0.28, 0.45))
    back = tuple(v * 0.45 for v in color)
    pale = tuple(min(1, v * 1.7 + 0.04) for v in color)
    mats = [flat(back, 0.75), flat(color, 0.7), flat(pale, 0.7), flat(tuple(min(1, v * 1.35 + 0.02) for v in color), 0.65)]
    skin = R.mottled("fur", tuple(v * 0.5 for v in color), color, 18, rough=0.8, bump=0.6, distance=0.02)
    flesh = R.mottled("paw", srgb("6A4038"), srgb("A8776A"), 30, rough=0.5, bump=0.5, distance=0.01)

    def shade(mid):
        def pick(p, n, rng):
            if n.z < -0.25:
                return 2
            if n.z > 0.72 and rng.random() < 0.8:
                return 0
            return 3 if rng.random() < 0.25 else 1
        return pick

    loft(BODY, skin, r)
    loft(HEAD, skin, head)
    neck = [(0, -0.33, 0.445, 0.11, 0.108), (0, -0.25, 0.41, 0.132, 0.13), (0, -0.15, 0.36, 0.15, 0.15), (0, -0.05, 0.34, 0.165, 0.165)]
    loft(neck, skin, r)
    for me in _cached(("furneck", color), lambda: _fur("fk", neck, shade(0.0), 4500, 0.055, 0.0028, mats, 4)):
        _obj("fur", me, r)
    for me in _cached(("furbody", color), lambda: _fur("fb", BODY, shade(0.33), 15000, 0.07, 0.0032, mats, 1)):
        _obj("fur", me, r)
    for me in _cached(("furhead", color), lambda: _fur("fh", HEAD[:4], shade(0.0), 6000, 0.036, 0.0022, mats, 2)):
        _obj("fur", me, head)
    for me in _cached(("fursnout", color), lambda: _fur("fs", HEAD[3:5], shade(0.0), 500, 0.014, 0.0015, mats, 3)):
        _obj("fur", me, head)
    nose = R.mottled("nose", srgb("3A211E"), srgb("7A4C46"), 40, rough=0.3, bump=0.6, distance=0.006)
    ball((0, -0.41, -0.05), (0.045, 0.035, 0.038), nose, head)
    whisker = flat(srgb("C9BEA8"), 0.4)
    for s in (-1, 1):
        ball((s * 0.098, -0.15, 0.035), (0.042, 0.042, 0.042), flat((0.004, 0.002, 0.001), 0.03, coat=1.0), head)
        ball((s * 0.108, -0.164, 0.048), (0.009, 0.009, 0.009), flat((1, 1, 1), 0.3, glow=1.2), head)
        ear = ball((s * 0.115, -0.015, 0.125), (0.1, 0.028, 0.115), flesh, head)
        ear.rotation_euler = (-0.25, s * 0.45, s * -0.35)
        inner = ball((s * 0.116, -0.03, 0.123), (0.06, 0.012, 0.07), nose, head)
        inner.rotation_euler = ear.rotation_euler
        ball((s * 0.01, -0.413, -0.052), (0.01, 0.01, 0.012), flat((0.002, 0.001, 0.001), 0.6), head)
        for i in range(7):
            a = -0.55 + i * 0.18
            tube([(s * 0.03, -0.35 + i * 0.008, -0.055), (s * 0.13, -0.36 + i * 0.015, -0.04 + a * 0.07),
                  (s * 0.22, -0.32 + i * 0.022, -0.075 + a * 0.13)], 0.0017, whisker, head, 0.0004, 5)
        # bent legs with four toes and claws
        for y0, knee, foot, fat in ((-0.12, -0.1, -0.2, 0.055), (0.32, 0.22, 0.3, 0.085)):
            tube([(s * 0.12, y0, 0.27), (s * 0.19, knee, 0.14), (s * 0.18, foot + 0.02, 0.035)], fat, skin, r, 0.028)
            ball((s * 0.182, foot - 0.005, 0.03), (0.07, 0.085, 0.045), flesh, r)
            for j in range(4):
                dx = (j - 1.5) * 0.022
                end = (s * 0.182 + dx * 1.7, foot - 0.085 + abs(dx) * 0.5, 0.012)
                tube([(s * 0.182 + dx * 0.6, foot - 0.02, 0.028), end], 0.012, flesh, r, 0.008, 8)
                tube([end, (end[0] + dx * 0.2, end[1] - 0.022, 0.004)], 0.006, flat(srgb("D8CBB0"), 0.3), r, 0.001, 6)
    tube([(0, 0.52, 0.22), (0.03, 0.7, 0.12), (0.13, 0.88, 0.055), (0.3, 1.0, 0.04), (0.47, 0.99, 0.055), (0.58, 0.9, 0.075)],
         0.036, R.mottled("tail", srgb("4A2E26"), srgb("8E675A"), 45, rough=0.55, bump=0.8, distance=0.012), r, 0.005)
    return r, head


# ---------------------------------------------------------------- birds
COLORS = {  # body, wing, chest, tail
    "raptor": ("2A5048", "1C3338", "A8905A", "163A36"),
    "bird": ("8A4326", "55301F", "C79A58", "3A231A"),
    "rooster": ("8A2A14", "4A1C10", "C8761E", "10302A"),
}


def bird(kind="bird", parent=None):
    """Returns (root, head, jaw, [(wing pivot, side, spread fan)]). About 1 unit long, faces -Y, feet at z=0."""
    body_c, wing_c, chest_c, tail_c = COLORS[kind]
    r = _empty("bird", parent)
    under = R.mottled("down", tone(body_c, 0.5), tone(body_c, 1.0), 14, rough=0.75, bump=0.5, distance=0.02)
    chest_under = R.mottled("down", tone(chest_c, 0.55), tone(chest_c, 1.05), 14, rough=0.75, bump=0.5, distance=0.02)
    rooster = kind == "rooster"

    body = [(0, -0.3, 0.6, 0.05, 0.05), (0, -0.22, 0.56, 0.175, 0.18), (0, -0.05, 0.54, 0.21, 0.215),
            (0, 0.13, 0.55, 0.185, 0.18), (0, 0.29, 0.59, 0.11, 0.1), (0, 0.4, 0.63, 0.045, 0.04)]
    neck = [(0, -0.33, 0.9, 0.095, 0.095), (0, -0.28, 0.8, 0.095, 0.1), (0, -0.21, 0.69, 0.12, 0.13), (0, -0.12, 0.6, 0.15, 0.15)]
    loft(body, under, r)
    loft(neck, chest_under if rooster else under, r)
    breast = [(0, -0.275, 0.58, 0.11, 0.12), (0, -0.19, 0.5, 0.18, 0.165), (0, -0.04, 0.46, 0.185, 0.14), (0, 0.1, 0.47, 0.13, 0.1)]
    loft(breast, chest_under, r)
    _cover((kind, "body"), r, body, [(body_c, 1.0), (body_c, 0.72), (body_c, 1.3)], 900, 0.13, 0.06, 3, 0.1, 1.0)
    _cover((kind, "breast"), r, breast, [(chest_c, 1.0), (chest_c, 0.75), (chest_c, 1.25)], 420, 0.095, 0.045, 7, droop=0.8)
    hackle = chest_c if rooster else body_c
    _cover((kind, "neck"), r, neck[::-1], [(hackle, 1.0), (hackle, 1.3)], 300,
           0.17 if rooster else 0.085, 0.032, 11, droop=1.3 if rooster else 0.6)

    head = _empty("head", r, (0, -0.34, 0.9))
    skull = [(0, 0.075, -0.02, 0.075, 0.075), (0, -0.01, 0.005, 0.11, 0.112), (0, -0.09, 0.0, 0.095, 0.09),
             (0, -0.15, -0.012, 0.052, 0.05)]
    loft(skull, chest_under if rooster else under, head)
    _cover((kind, "skull"), head, skull, [(hackle, 1.0), (hackle, 1.25)], 420, 0.055, 0.022, 13, 0.0, 0.85, 0.2)

    horn = R.mottled("beak", srgb("6E4A18"), srgb("C99A3E"), 22, rough=0.28, bump=0.25, distance=0.008)
    dark = flat(srgb("2A1A0A"), 0.35)
    loft([(0, -0.135, 0.0, 0.043, 0.038), (0, -0.19, 0.004, 0.029, 0.029), (0, -0.245, -0.008, 0.016, 0.018),
          (0, -0.285, -0.032, 0.005, 0.007), (0, -0.29, -0.048, 0.0007, 0.001)], horn, head, 16)
    jaw = _empty("jaw", head, (0, -0.14, -0.025))
    loft([(0, 0.0, -0.008, 0.035, 0.018), (0, -0.06, -0.012, 0.022, 0.012), (0, -0.115, -0.016, 0.004, 0.003)], horn, jaw, 16)
    for s in (-1, 1):
        ball((s * 0.033, -0.175, 0.018), (0.01, 0.018, 0.008), dark, head)                     # nostril
        ball((s * 0.092, -0.075, 0.025), (0.035, 0.052, 0.052), flat(srgb("D07C10"), 0.05, glow=0.15, coat=1.0), head)
        ball((s * 0.107, -0.08, 0.025), (0.016, 0.028, 0.028), flat((0.002, 0.001, 0.001), 0.03, coat=1.0), head)
        ball((s * 0.116, -0.087, 0.036), (0.006, 0.008, 0.008), flat((1, 1, 1), 0.3, glow=1.0), head)
        torus_o = torus((s * 0.096, -0.075, 0.025), 0.028, 0.006, dark, head)
        torus_o.rotation_euler = (0, 0, math.pi / 2)

    red = R.mottled("comb", srgb("7A0E08"), srgb("C22A18"), 26, rough=0.45, bump=0.8, distance=0.012)
    if rooster:
        prof = [(0.05, 0.085), (-0.085, 0.085), (-0.1, 0.15), (-0.062, 0.13), (-0.055, 0.205), (-0.022, 0.155),
                (0.0, 0.225), (0.022, 0.16), (0.055, 0.205), (0.062, 0.14), (0.1, 0.15), (0.095, 0.075)]
        verts = [V((k * 0.014, y, z)) for k in (-1, 1) for y, z in prof]
        n = len(prof)
        faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        comb = _obj("comb", _cached(("comb",), lambda: R._mesh("comb", verts, faces, red)), head)
        bev = comb.modifiers.new("bevel", "BEVEL")
        bev.width, bev.segments = 0.007, 2
        ball((0, -0.085, -0.008), (0.19, 0.06, 0.07), red, head)                               # face skin
        for s in (-1, 1):
            loft([(s * 0.025, -0.13, -0.045, 0.012, 0.014), (s * 0.032, -0.125, -0.1, 0.022, 0.028),
                  (s * 0.034, -0.12, -0.15, 0.018, 0.022), (s * 0.034, -0.118, -0.172, 0.003, 0.003)], red, head, 14)

    # tail
    def tail_fan():
        rng = random.Random(21)
        for i in range(13):
            a = (i - 6) / 6
            if kind == "raptor":
                yield (a * 0.035, 0.32 + rng.uniform(0, .05), 0.61), (a * 0.2, 1, 0.14 + rng.uniform(-.05, .05)), (0, 0, 1), \
                    0.82 - abs(a) * 0.3, 0.085, 0.05
            elif kind == "bird":
                yield (a * 0.04, 0.3, 0.6), (a * 0.32, 1, 0.22), (0, 0, 1), 0.46 - abs(a) * 0.08, 0.085, 0.08
            else:
                yield (a * 0.05, 0.27, 0.64), (a * 0.25, 0.55, 0.85 - abs(a) * 0.2), (0, -1, 0.4), 0.4, 0.085, 0.25
    _obj("tail", _plumes((kind, "tail"), _plume_mat(tail_c, 1.0, 0.35, 0.6), tail_fan), r)
    if rooster:
        def sickles(shade):
            def make():
                verts, faces = [], []
                rng = random.Random(31 + shade)
                for i in range(5):
                    x = rng.uniform(-.07, .07)
                    reach, rise = rng.uniform(0.36, 0.56), rng.uniform(0.3, 0.46)
                    pts = [V((x + x * t * 1.5, 0.28 + reach * t, 0.63 + rise * math.sin(t * math.pi * 0.82) - 0.06 * t * t))
                           for t in (k / 8 for k in range(9))]
                    for k, (p, q) in enumerate(zip(pts, pts[1:])):
                        d = q - p
                        _feather(verts, faces, p - d * 0.25, d, (0, -d.z, d.y), d.length * 2.0, 0.075 * (1 - k / 10), 0.02)
                return R._mesh("sickle", verts, faces, _plume_mat(("14514A", "1E2E52")[shade], 1.0, 0.25, 1.0), True)
            return _cached(("sickle", shade), make)
        for shade in (0, 1):
            _obj("sickle", sickles(shade), r)

    wings = []
    for s in (-1, 1):
        piv = _empty("wing", r, (s * 0.175, -0.05, 0.64))

        def folded(layer, s=s):
            def gen():
                rng = random.Random(40 + layer)
                if layer == 0:  # small coverts at the shoulder
                    for i in range(46):
                        u, v = rng.random(), rng.random()
                        yield (s * (0.038 + 0.012 * (1 - v)), -0.04 + u * 0.19, 0.04 - v * 0.14), (0, 1, -0.28), (s, 0, 0.2), \
                            0.11, 0.05, 0.05
                elif layer == 1:  # secondaries
                    for i in range(9):
                        yield (s * (0.05 - i * 0.001), 0.04 + i * 0.012, 0.035 - i * 0.022), (s * -0.06, 1, -0.14), (s, 0, 0.15), \
                            0.27, 0.058, 0.04
                else:  # primaries crossing over the rump
                    for i in range(7):
                        yield (s * (0.042 - i * 0.002), 0.14 + i * 0.012, -0.015 - i * 0.016), (s * -0.2, 1, 0.02 - i * 0.015), \
                            (s, 0, 0.2), 0.36 - i * 0.012, 0.046, 0.03
            return gen
        for layer, (hexa, k) in enumerate(((body_c, 0.85), (wing_c, 1.25), (wing_c, 0.8))):
            _obj("folded", _plumes((kind, "folded", s, layer), _plume_mat(hexa, k, 0.45), folded(layer)), piv)
        fan = _empty("fan", piv)  # the open wing, hidden while folded
        fan.rotation_euler = (-0.35, 0, 0)  # leading edge up, so the wing reads from the front

        def spread(layer, s=s):
            def gen():
                if layer == 0:  # primaries fanning out from the wrist
                    for i in range(10):
                        a = i / 9
                        yield (s * (0.34 + 0.02 * a), -0.07 + 0.05 * a, 0.0), (s * math.cos(a * 1.25), math.sin(a * 1.25) + 0.02, 0.0), \
                            (0, 0, 1), 0.54 - 0.13 * a, 0.085, 0.04
                elif layer == 1:  # secondaries along the forearm
                    for i in range(12):
                        x = 0.04 + i * 0.028
                        yield (s * x, -0.045 - i * 0.002, 0.006), (s * (0.02 + i * 0.022), 1, -0.02), (0, 0, 1), 0.31, 0.066, 0.05
                else:  # two rows of coverts
                    for row, (dy, l) in enumerate(((-0.075, 0.13), (-0.035, 0.19))):
                        for i in range(15):
                            yield (s * (0.02 + i * 0.025), dy - i * 0.002, 0.022 - row * 0.008), (s * (0.05 + i * 0.03), 1, -0.03), \
                                (0, 0, 1), l, 0.05, 0.05
            return gen
        for layer, (hexa, k) in enumerate(((wing_c, 0.85), (wing_c, 1.2), (body_c, 1.0))):
            _obj("spread", _plumes((kind, "spread", s, layer), _plume_mat(hexa, k, 0.45), spread(layer)), fan)
        tube([(0, -0.06, 0), (s * 0.19, -0.085, 0.012), (s * 0.35, -0.07, 0.004)], 0.026, under, fan, 0.012)
        wings.append((piv, s, fan))

        # leg: feathered thigh, scaled shank, three toes forward and one back, claws
        loft([(s * 0.1, 0.03, 0.46, 0.075, 0.08), (s * 0.108, 0.045, 0.37, 0.05, 0.055), (s * 0.112, 0.06, 0.3, 0.024, 0.026)],
             under, r, 16)
        shank = [(s * 0.112, 0.06, 0.31), (s * 0.118, 0.015, 0.17), (s * 0.12, 0.0, 0.048)]
        scale_m = R.mottled("shank", srgb("6A4A14"), srgb("C8982E"), 40, rough=0.4, bump=1.0, distance=0.012)
        tube(shank, 0.022, scale_m, r, 0.019)
        for i in range(9):
            t = i / 9
            torus_o = torus((s * (0.116 + 0.004 * t), 0.03 - 0.03 * t, 0.2 - 0.14 * t), 0.019, 0.0045, scale_m, r)
            torus_o.rotation_euler = (math.pi / 2, 0, 0)
        foot = V((s * 0.12, 0.0, 0.048))
        for dx, dy in ((-0.085, -0.11), (0.0, -0.15), (0.085, -0.11), (0.0, 0.085)):
            mid = foot + V((dx * 0.55, dy * 0.55, -0.02))
            tip = foot + V((dx, dy, -0.034))
            tube([tuple(foot), tuple(mid), tuple(tip)], 0.018, scale_m, r, 0.011, 10)
            tube([tuple(tip), tuple(tip + V((dx * 0.22, dy * 0.22, -0.014)))], 0.008, dark, r, 0.001, 8)
    return r, head, jaw, wings


def wing_pose(wings, frame, angle, spread):
    """Key both wings. angle raises them (radians); spread 0.001 = folded, 1 = fully open.
    Flying: wing_pose(wings, f, 0.8 * math.sin(t * math.tau * 2.8) + 0.15, 1.0)"""
    for pivot, side, fan in wings:
        pivot.rotation_euler = (0, -side * angle, 0)
        pivot.keyframe_insert("rotation_euler", frame=frame)
        fan.scale = (max(0.001, spread),) * 3
        fan.keyframe_insert("scale", frame=frame)
