"""A small inhabited island around a sea, seen from above: fields, shallows, villages, trees, jetties,
sailing boats with wakes and thin clouds. For wide shots (a neighbouring land, a lake town, a view from a
height). Metres; the shore is 420 across the radius, the meadow 380, the sea 260: scale the root for others.

    import island, characters
    land = island.build(loc=(0, 0, 0), clear=lambda x, y: x < -270 and abs(y) < 52)   # keep a plaza free
    boats = island.boats(land, count=7)
    clouds = island.clouds(land, [(-200, 300, 150), (150, -280, 150)])
    z = island.height(math.hypot(x, y))                     # ground height, to stand things on it
    for fr in shot.frames:
        island.sail(boats, fr, shot.seconds(fr))

A person is about 1.8 m, a house here 9 to 16 m: figures big enough to see from far are much taller than
true scale, so keep them near house size (about 1.5 times at most) and zoom in instead of growing them.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

import realism as R

SHORE_R, RING_R, SEA_R = 420.0, 380.0, 260.0
ROAD_R = 330.0


def height(r):
    """Height of the meadow at distance r from the centre."""
    return 14 * (1 - (r / RING_R) ** 2) + 1.2


def _link(name, data=None, parent=None, loc=(0, 0, 0), rz=0.0):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location, o.rotation_euler = parent, loc, (0, 0, rz)
    return o


def _mesh(bm, material, smooth=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("island")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = smooth
    return me


def _solid(name, verts, faces, material, parent=None, loc=(0, 0, 0), rz=0.0):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    return _link(name, _mesh(bm, material), parent, loc, rz)


def _box(centre, size, material, parent, rz=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return _link("box", _mesh(bm, material), parent, centre, rz)


def _paint(name, color, rough=0.7, emit=0.0, alpha_blend=False):
    m, g, b = R.surface(name, rough)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = emit
    if alpha_blend:
        m.surface_render_method = "BLENDED"
    return m, g, b


def _wobble(a, seed, freq=2.2):
    return noise.fractal((math.cos(a) * freq + seed, math.sin(a) * freq, seed), 1.0, 2.0, 4)


def _terrain(radius, z, rise, material, parent, ragged=0.0, coast=0.0):
    """Domed disc with a ragged outer edge; `coast` roughens the heights where land meets water."""
    bm = bmesh.new()
    seg, rings = 288, 56
    mid = bm.verts.new((0, 0, z + rise))
    prev = None
    for k in range(1, rings + 1):
        f = k / rings
        ring = []
        for i in range(seg):
            a = i * math.tau / seg
            r = radius * f * (1 + ragged * _wobble(a, 3.1) * f ** 6)
            x, y = r * math.cos(a), r * math.sin(a)
            h = z + rise * (1 - f * f)
            if coast:
                band = max(0.0, 1 - abs(f * radius - 244) / 48)
                h += coast * band * noise.fractal((x / 45, y / 45, 0.7), 1.0, 2.0, 4)
            ring.append(bm.verts.new((x, y, h)))
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((mid, ring[i], ring[j]) if prev is None else (prev[i], ring[i], ring[j], prev[j]))
        prev = ring
    return _link("terrain", _mesh(bm, material, True), parent)


def _fields():
    """Patchwork of meadows and farm plots with bent borders."""
    m, g, b = R.surface("fields", 0.95)
    co = g.add("TexCoord").outputs["Object"]
    cells = g.add("TexVoronoi")
    cells.inputs["Scale"].default_value = 0.03
    bend = g.math("MULTIPLY", g.math("SUBTRACT", g.noise(co, 0.05, 3), 0.5), 34.0)
    g.L.new(g.vmath("ADD", co, g.vmath("MULTIPLY", (1, 1, 0), bend)), cells.inputs["Vector"])
    pick = g.add("SeparateColor")
    g.L.new(cells.outputs["Color"], pick.inputs[0])
    plot = g.ramp(pick.outputs[0], [(0.1, R.srgb("2F4A1E")), (0.4, R.srgb("4C6B2A")), (0.62, R.srgb("7E8A3C")),
                                     (0.8, R.srgb("A08C4E")), (0.95, R.srgb("6B5233"))])
    shade = g.map(g.noise(co, 0.11, 9, 0.75), 0.3, 0.7, 0.5, 1.5)
    g.L.new(g.vmath("MULTIPLY", plot, g.vmath("ADD", (0, 0, 0), shade)), b.inputs["Base Color"])
    g.L.new(g.bump(g.noise(co, 0.12, 8), 0.8, 4.0), b.inputs["Normal"])
    return m


def _sea():
    """Deep blue in the middle, turquoise shallows and a line of surf at the edge."""
    m, g, b = R.surface("islandsea", 0.22)
    co = g.add("TexCoord").outputs["Object"]
    dist = g.add("VectorMath")
    dist.operation = "LENGTH"
    g.L.new(g.vmath("MULTIPLY", co, (1, 1, 0)), dist.inputs[0])
    wob = g.math("ADD", dist.outputs["Value"], g.map(g.noise(co, 0.022, 5), 0.3, 0.7, -16, 16))
    colour = g.ramp(g.map(wob, 0, SEA_R), [(0.3, R.srgb("0A2F5C")), (0.66, R.srgb("12598C")),
                                           (0.86, R.srgb("2C9AA0")), (0.925, R.srgb("79C4B4")),
                                           (0.95, R.srgb("E4EEE8"))])
    g.L.new(colour, b.inputs["Base Color"])
    g.L.new(colour, b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 0.07
    g.L.new(g.bump(g.noise(co, 0.035, 5, 0.55), 0.45, 5.0), b.inputs["Normal"])
    return m


def house(parent, pos, w, d, h, rz, wall, roof):
    """A house with a gable roof standing on pos."""
    _box(Vector(pos) + Vector((0, 0, h / 2)), (w, d, h), wall, parent, rz)
    x, y, t = w / 2 + 0.8, d / 2 + 0.8, h + d * 0.42
    return _solid("roof", [(-x, -y, h), (x, -y, h), (x, y, h), (-x, y, h), (-x, 0, t), (x, 0, t)],
                  [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], roof, parent, pos, rz)


def house_materials():
    """(walls, roofs): a few muted choices each."""
    walls = [R.mottled(f"hwall{i}", R.srgb(a), R.srgb(b), 0.5, rough=0.85, bump=0.0)
             for i, (a, b) in enumerate((("B9A88A", "D8CBAF"), ("8E7A66", "AD9A84"), ("C9C4B8", "E2DED2")))]
    roofs = [R.mottled(f"hroof{i}", R.srgb(a), R.srgb(b), 0.35, rough=0.75, bump=0.6, distance=0.8)
             for i, (a, b) in enumerate((("6E2C1C", "A24A2E"), ("5B3A2A", "85593F"), ("3E4248", "666B72"),
                                         ("7A3B22", "B4673C")))]
    return walls, roofs


def _crown(material):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        v.co *= 1 + 0.45 * noise.fractal(v.co * 2.3, 1.0, 2.0, 3)
    return _mesh(bm, material)


def _settle(root, rng, clear):
    walls, roofs = house_materials()
    homes = []
    for v in range(15):  # villages
        a0 = v * math.tau / 15 + rng.uniform(-0.12, 0.12)
        r0 = rng.uniform(292, 356)
        for _ in range(rng.randrange(7, 16)):
            a, r = a0 + rng.gauss(0, 0.075), min(368.0, max(276.0, r0 + rng.gauss(0, 17)))
            p = Vector((r * math.cos(a), r * math.sin(a), height(r) - 0.6))
            if clear(p.x, p.y) or abs(r - ROAD_R) < 9 or any((p - q).length < 14 for q in homes):
                continue
            homes.append(p)
            house(root, p, rng.uniform(9, 17), rng.uniform(7, 11), rng.uniform(5, 10),
                  a + math.pi / 2 + rng.uniform(-0.25, 0.25), rng.choice(walls), rng.choice(roofs))
    bm = bmesh.new()  # the ring road
    rows = [[bm.verts.new((r * math.cos(i * math.tau / 200), r * math.sin(i * math.tau / 200), height(r) + 0.7))
             for r in (ROAD_R - 3.5, ROAD_R + 3.5)] for i in range(200)]
    for i in range(200):
        p, q = rows[i], rows[(i + 1) % 200]
        bm.faces.new((p[0], p[1], q[1], q[0]))
    _link("road", _mesh(bm, _paint("lane", (0.32, 0.25, 0.17), 0.95)[0]), root)
    greens = [_crown(R.mottled(f"leaf{i}", R.srgb(a), R.srgb(b), 0.9, rough=0.9, bump=0.0))
              for i, (a, b) in enumerate((("10240F", "2F4C1E"), ("1C3514", "4A6A28"), ("263B12", "63762F")))]
    for _ in range(75):  # groves
        a0, r0, leaf = rng.uniform(0, math.tau), rng.uniform(262, 372), rng.choice(greens)
        for _ in range(rng.randrange(5, 22)):
            a, r = a0 + rng.gauss(0, 0.028), min(377.0, max(256.0, r0 + rng.gauss(0, 8)))
            x, y = r * math.cos(a), r * math.sin(a)
            if clear(x, y) or abs(r - ROAD_R) < 7 or any(abs(x - q.x) < 9 and abs(y - q.y) < 9 for q in homes):
                continue
            size = rng.uniform(2.6, 5.2)
            tree = _link("tree", leaf, root, (x, y, height(r) + size * 0.7))
            tree.scale = (size, size, size * rng.uniform(0.9, 1.35))
    wood = _paint("jetty", (0.24, 0.11, 0.035), 0.8)[0]
    for a in (2.35, 3.95, 4.9, 1.2, 0.2):
        if not clear(238 * math.cos(a), 238 * math.sin(a)):
            _box((238 * math.cos(a), 238 * math.sin(a), 9.0), (30, 5, 1.2), wood, root, a)


def build(parent=None, loc=(0, 0, 0), seed=4, clear=lambda x, y: False, sand=(0.42, 0.32, 0.17)):
    """The island without boats and clouds. clear(x, y) -> True keeps houses, trees and jetties away."""
    root = _link("island", parent=parent, loc=loc)
    shore = R.mottled("islandshore", tuple(v * 0.6 for v in sand), tuple(min(1, v * 1.4) for v in sand),
                      0.05, rough=0.9, bump=0.3, distance=1.0)
    _terrain(SHORE_R, 0.4, 6, shore, root, ragged=0.07)
    _terrain(RING_R, 1.2, 14, _fields(), root, ragged=0.035, coast=4.5)
    _terrain(SEA_R, 3.0, 60, _sea(), root)
    _settle(root, random.Random(seed), clear)
    return root


def boats(root, count=7, seed=5):
    """Sailing boats that circle the sea; move them with sail()."""
    rng = random.Random(seed)
    white = _paint("sail", (0.85, 0.85, 0.8), 0.7, emit=0.2)[0]
    wake, g, shader = _paint("wake", (0.8, 0.9, 0.92), 0.6, emit=0.2, alpha_blend=True)
    co = g.add("TexCoord").outputs["Object"]
    g.L.new(g.map(g.noise(co, 0.18, 6), 0.4, 0.65, 0.05, 0.55), shader.inputs["Alpha"])
    hulls = [_paint(f"hull{i}", c, 0.45)[0]
             for i, c in enumerate(((0.3, 0.05, 0.03), (0.03, 0.08, 0.2), (0.55, 0.5, 0.42)))]
    plan = [(19, 0), (9, 5.5), (-12, 5), (-15, 3.5), (-15, -3.5), (-12, -5), (9, -5.5)]
    n = len(plan)
    verts = [(x, y, 6.0) for x, y in plan] + [(x * 0.82, y * 0.55, 1.0) for x, y in plan]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    faces += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    fleet = []
    for i in range(count):
        boat = _link("boat", parent=root)
        hull = hulls[i % 3]
        _solid("hull", verts, faces, hull, boat)
        _box((-6, 0, 8), (9, 6, 3.5), white, boat)
        _box((2, 0, 21), (1.0, 1.0, 30), hull, boat)
        _solid("main", [(1, 0.2, 10), (1, 0.2, 35), (-13, 2.4, 11)], [(0, 1, 2)], white, boat)
        _solid("jib", [(3.5, -0.2, 9), (3.0, -0.2, 29), (17, -1.6, 8)], [(0, 1, 2)], white, boat)
        for side in (-1, 1):  # two thinning lines of foam behind
            _solid("wake", [(14, side * 5, 1.6), (-70, side * 17, 1.6), (-72, side * 12, 1.6)], [(0, 1, 2)], wake, boat)
        _solid("wash", [(-14, -3.5, 1.5), (-55, 0, 1.5), (-14, 3.5, 1.5)], [(0, 1, 2)], wake, boat)
        fleet.append((boat, rng.uniform(60, 195), i * math.tau / count, rng.uniform(0.09, 0.17)))
    return fleet


def sail(fleet, frame, seconds):
    for boat, r, phase, speed in fleet:
        a = phase + speed * seconds
        boat.location = (r * math.cos(a), r * math.sin(a), 3 + 60 * (1 - (r / SEA_R) ** 2))
        boat.rotation_euler = (0, 0, a + math.pi / 2)
        boat.keyframe_insert("location", frame=frame)
        boat.keyframe_insert("rotation_euler", frame=frame)


def clouds(root, places, seed=6):
    """Flat ragged clouds seen from above, one at each (x, y, z). Returns the objects, to drift if wanted."""
    rng, made = random.Random(seed), []
    for n, place in enumerate(places):
        m, g, b = _paint(f"wisp{n}", (0.86, 0.89, 0.97), 1.0, emit=0.22, alpha_blend=True)
        uv = g.add("TexCoord").outputs["Generated"]
        away = g.add("VectorMath")
        away.operation = "DISTANCE"
        g.L.new(g.vmath("MULTIPLY", uv, (1, 1, 0)), away.inputs[0])
        away.inputs[1].default_value = (0.5, 0.5, 0)
        soft = g.map(away.outputs["Value"], 0.12, 0.48, 1.0, 0.0)
        puff = g.noise(g.vmath("ADD", uv, (n * 1.7, n * 0.9, 0)), 4.5, 10, 0.68)
        g.L.new(g.math("MULTIPLY", soft, g.map(puff, 0.42, 0.68, 0.0, 0.92)), b.inputs["Alpha"])
        x = rng.uniform(95, 135)
        y = x * rng.uniform(0.6, 0.8)
        cloud = _link("cloud", parent=root, loc=place)
        _solid("sheet", [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [(0, 1, 2, 3)], m, cloud)
        made.append(cloud)
    return made
