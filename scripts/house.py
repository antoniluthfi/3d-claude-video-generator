"""A modest Indonesian village house with worn plaster, louvred windows, a terrace and a tin roof; clean or under ash.

    house.house(x, y, rz)                                 # clean; front faces -Y, 5 m wide, door 2.15 m high
    house.house(x, y, rz, ("9FB0A0", "6E7E70"), ashy=True)
    house.yard(random.Random(7))                          # ash-covered yard with fence, trees, palms; build the house first
    house.sheet(side)                                     # one half of the roof, for a roof that folds and falls (fixed_roof=False)
Use either clean or ashy houses in one shot, not both: they share materials. ashen(), dusted(material) and plaster() also work elsewhere.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector as V, noise

import ash
import flora
import parts
import realism as R

W, D, H = 5.0, 4.4, 2.75
PITCH = math.radians(18)


def mat(name):
    return bpy.data.materials.get(name)


def dusted(m, amount=0.9, lo=0.25, hi=0.75):
    """Ash settles on every part of a material that faces up."""
    if m.get("dusted"):
        return m
    m["dusted"] = True
    g = R.Nodes(m.node_tree)
    b = m.node_tree.nodes["Principled BSDF"]
    geo = g.add("NewGeometry")
    sep = g.add("SeparateXYZ")
    g.L.new(geo.outputs["True Normal"], sep.inputs[0])
    mix = g.add("Mix")
    mix.data_type = "RGBA"
    lay = g.math("ADD", sep.outputs[2], g.math("MULTIPLY", g.math("SUBTRACT", g.noise(geo.outputs["Position"], 9, 6, 0.7), 0.5), 0.5))
    g.L.new(g.map(lay, lo, hi, 0.0, amount), mix.inputs["Factor"])
    old = b.inputs["Base Color"]
    if old.is_linked:
        g.L.new(old.links[0].from_socket, mix.inputs["A"])
    else:
        mix.inputs["A"].default_value = old.default_value
    mix.inputs["B"].default_value = (*R.srgb("8F8982"), 1)
    g.L.new(mix.outputs["Result"], b.inputs["Base Color"])
    return m


def plaster(name, pale, deep):
    """Old limewash: rain streaks from the eaves, mud near the ground, cracks, and bricks where it has come off."""
    if mat(name):
        return mat(name)
    m, g, b = R.surface(name, 0.93)
    co = g.add("NewGeometry").outputs["Position"]
    sep = g.add("SeparateXYZ")
    g.L.new(co, sep.inputs[0])
    flat = g.add("CombineXYZ")  # bricks run along the wall, whichever way it faces
    g.L.new(g.math("ADD", sep.outputs[0], sep.outputs[1]), flat.inputs[0])
    g.L.new(sep.outputs[2], flat.inputs[1])
    col = g.ramp(g.noise(co, 1.1, 9, 0.68), [(0.32, R.srgb(deep)), (0.66, R.srgb(pale))])

    def over(under, colour, factor):
        mix = g.add("Mix")
        mix.data_type = "RGBA"
        g.L.new(factor, mix.inputs["Factor"])
        g.L.new(under, mix.inputs["A"])
        if isinstance(colour, tuple):
            mix.inputs["B"].default_value = (*colour, 1)
        else:
            g.L.new(colour, mix.inputs["B"])
        return mix.outputs["Result"]

    streak = g.noise(g.vmath("MULTIPLY", co, (9, 9, 0.7)), 1.0, 7, 0.65)
    col = over(col, R.srgb("3E382E"), g.math("MULTIPLY", g.map(streak, 0.50, 0.74), g.map(sep.outputs[2], 0.9, 2.7, 0.15, 0.75)))
    mud = g.math("ADD", sep.outputs[2], g.math("MULTIPLY", g.noise(co, 3.0, 7, 0.7), -0.9))
    col = over(col, R.srgb("57483A"), g.map(mud, -0.05, 0.42, 0.85, 0.0))
    crack = g.N.new("ShaderNodeTexVoronoi")
    crack.feature = "DISTANCE_TO_EDGE"
    crack.inputs["Scale"].default_value = 1.1
    bent = g.add("TexNoise", Scale=3.0, Detail=6.0)
    g.L.new(co, bent.inputs["Vector"])
    g.L.new(g.vmath("ADD", co, g.vmath("MULTIPLY", bent.outputs["Color"], (.5, .5, .5))), crack.inputs["Vector"])
    line = g.math("MULTIPLY", g.map(crack.outputs["Distance"], 0.0, 0.010, 1.0, 0.0), g.map(g.noise(co, 0.8, 3), 0.48, 0.58))
    col = over(col, R.srgb("2A241E"), g.math("MULTIPLY", line, 0.85))
    brick = g.add("TexBrick")
    brick.inputs["Color1"].default_value = (*R.srgb("5E3A2C"), 1)
    brick.inputs["Color2"].default_value = (*R.srgb("7A5240"), 1)
    brick.inputs["Mortar"].default_value = (*R.srgb("7E776C"), 1)
    brick.inputs["Scale"].default_value = 4.6
    g.L.new(flat.outputs[0], brick.inputs["Vector"])
    gone = g.math("ADD", g.noise(co, 0.9, 9, 0.62), g.map(sep.outputs[2], 0.1, 2.0, 0.07, -0.02))
    bare = g.map(gone, 0.655, 0.668)
    col = over(col, brick.outputs["Color"], bare)
    g.L.new(col, b.inputs["Base Color"])
    height = g.math("SUBTRACT", g.math("SUBTRACT", g.math("MULTIPLY", g.noise(co, 30, 7, 0.7), 0.25), g.math("MULTIPLY", bare, 1.2)), line)
    g.L.new(g.bump(g.math("SUBTRACT", height, g.math("MULTIPLY", g.math("MULTIPLY", brick.outputs["Fac"], bare), 0.7)), 0.7, 0.018), b.inputs["Normal"])
    return m


def wood(name, dark, light):
    if mat(name):
        return mat(name)
    m, g, b = R.surface(name, 0.8)
    co = g.add("TexCoord").outputs["Object"]
    grain = g.noise(g.vmath("MULTIPLY", co, (22, 22, 1.6)), 1.0, 9, 0.68)
    g.L.new(g.ramp(grain, [(0.32, R.srgb(dark)), (0.68, R.srgb(light))]), b.inputs["Base Color"])
    g.L.new(g.bump(grain, 0.8, 0.006), b.inputs["Normal"])
    return m


def tin():
    if mat("tin"):
        return mat("tin")
    m, g, b = R.surface("tin", 0.5)
    co = g.add("TexCoord").outputs["Object"]
    rust = g.math("ADD", g.math("MULTIPLY", g.noise(co, 1.3, 10, 0.72), 0.7), g.math("MULTIPLY", g.noise(g.vmath("MULTIPLY", co, (0.5, 7, 1)), 1.5, 6), 0.3))
    g.L.new(g.ramp(rust, [(0.38, R.srgb("7E8488")), (0.50, R.srgb("6C5E52")), (0.60, R.srgb("5A2E1A")), (0.7, R.srgb("3A1E14"))]), b.inputs["Base Color"])
    g.L.new(g.map(rust, 0.4, 0.55, 0.8, 0.0), b.inputs["Metallic"])
    g.L.new(g.bump(rust, 0.4, 0.01), b.inputs["Normal"])
    return m


def ashen(name="ashcover", scale=1.0):
    """Ash as it lies: fine grey powder, darker where damp, with small clods."""
    if mat(name):
        return mat(name)
    m, g, b = R.surface(name, 1.0)
    b.inputs["Specular IOR Level"].default_value = 0.1
    co = g.add("NewGeometry").outputs["Position"]
    big, fine = g.noise(co, 0.7 * scale, 9, 0.66), g.noise(co, 24 * scale, 8, 0.75)
    g.L.new(g.ramp(g.math("ADD", g.math("MULTIPLY", big, 0.62), g.math("MULTIPLY", fine, 0.38)), [(0.34, R.srgb("5F5A55")), (0.52, R.srgb("85807A")), (0.70, R.srgb("A6A19A"))]), b.inputs["Base Color"])
    g.L.new(g.bump(g.math("ADD", fine, g.math("MULTIPLY", big, 1.5)), 0.9, 0.03), b.inputs["Normal"])
    return m


def sheet(side, nx=72, ny=46, L=5.3, hw=W / 2 + 0.5):
    """One corrugated half of the roof, hinged at the eave. Returns (tin verts, ash verts, ash depth, faces, hw)."""
    tv, av, aw = [], [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = -side * hw * i / nx, L * j / ny
            tv.append((x, y, 0.016 * math.sin(y * 52) + 0.012 * noise.noise(V((x * 1.5, y * 1.5, side)))))
            lump = 0.55 + 0.9 * (0.5 + noise.fractal(V((x * 1.9, y * 1.9, side * 4)), 0.9, 2, 6))
            e = min(1, (i + .3) / 2.5, (j + .2) / 2, (ny - j + .2) / 2)
            av.append((x, y, 0.016 + 0.010 * math.sin(y * 52)))
            aw.append(0.100 * lump * e)
    q = nx + 1
    f = [(j * q + i, j * q + i + 1, (j + 1) * q + i + 1, (j + 1) * q + i) for j in range(ny) for i in range(nx)]
    return tv, av, aw, ([p[::-1] for p in f] if side > 0 else f), hw


def house(x, y, rz, colours=("B9AC8C", "8C7C5E"), fixed_roof=True, name="myhouse", ashy=False):
    """Front faces -y. Without fixed_roof only walls and fittings, for a roof you animate yourself."""
    coat = dusted if ashy else (lambda m: m)
    root = R._link(name, None, None, (x, y, 0), (0, 0, rz))
    lime = coat(plaster("lime" + colours[0], *colours))
    frame = coat(wood("frame", "2C2018", "6E5440"))
    green = coat(wood("shutter", "24382E", "4E6A58"))
    dark = parts.flat("indoors", "0B0A09", 0.9)
    glass = parts.flat("louvre", "3A4644", 0.15, 0.2)
    concrete = coat(R.mottled("concrete", R.srgb("5A564E"), R.srgb("8C877C"), 2.5, 0.95, 0.7))
    steel = R.mottled("trellis", R.srgb("2A2622"), R.srgb("5A4638"), 9, 0.7, 0.4)

    def box(at, size, m, rot=(0, 0, 0)):
        return parts.box(at, size, m, root, rot)

    T = 0.15
    for s in (-1, 1):
        box((s * W / 2, D / 2, H / 2), (T, D, H), lime)
    box((0, D, H / 2), (W, T, H), lime)
    for yy in (0, D):
        rise = (W / 2) * math.tan(PITCH) - 0.06
        tri = [(-W / 2, yy - T / 2, H), (W / 2, yy - T / 2, H), (0, yy - T / 2, H + rise), (-W / 2, yy + T / 2, H), (W / 2, yy + T / 2, H), (0, yy + T / 2, H + rise)]
        R._link("gable", R._mesh("gable", tri, [(0, 1, 2), (5, 4, 3), (0, 2, 5, 3), (1, 4, 5, 2)], lime), root)
    # the front wall, built round its openings: (left, right, sill, top)
    holes = ((-2.0, -0.75, 0.95, 2.15), (-0.15, 0.80, 0.0, 2.15), (1.30, 2.05, 0.95, 2.15))
    edges = [-W / 2] + [v for a, b2, *_ in holes for v in (a, b2)] + [W / 2]
    for a, b2 in zip(edges[::2], edges[1::2]):
        box(((a + b2) / 2, 0, H / 2), (b2 - a, T, H), lime)
    for a, b2, sill, top in holes:
        c, w = (a + b2) / 2, b2 - a
        box((c, 0, (top + H) / 2), (w, T, H - top), lime)
        if sill:
            box((c, 0, sill / 2), (w, T, sill), lime)
            box((c, -0.12, sill - 0.02), (w + 0.16, 0.16, 0.05), concrete)
        box((c, 0.10, (sill + top) / 2), (w, 0.02, top - sill), dark)
        for q in (a, b2):
            box((q, -0.05, (sill + top) / 2), (0.08, 0.12, top - sill + 0.08), frame)
        box((c, -0.05, top), (w + 0.08, 0.12, 0.08), frame)
        n = max(2, int(w / 0.22))  # air bricks over every opening
        for i in range(n):
            box((a + w * (i + .5) / n, -T / 2 - 0.004, top + 0.24), (0.12, 0.02, 0.15), dark)
            box((a + w * (i + .5) / n, -T / 2 - 0.012, top + 0.24), (0.02, 0.02, 0.17), concrete)
            box((a + w * (i + .5) / n, -T / 2 - 0.012, top + 0.24), (0.14, 0.02, 0.02), concrete)
        if sill:
            m = 2 if w > 1 else 1
            for p in range(m):
                l0, l1 = a + w * p / m + 0.04, a + w * (p + 1) / m - 0.04
                box((l1 + 0.04, -0.05, (sill + top) / 2), (0.05, 0.09, top - sill), frame)
                for i in range(9):  # glass louvres, one missing
                    if (i, p) == (5, 0) and w > 1:
                        continue
                    box(((l0 + l1) / 2, 0.0, sill + 0.10 + (top - sill - 0.12) * i / 8.4), (l1 - l0, 0.005, 0.13), glass, (math.radians(-28), 0, 0))
            for i in range(int(w / 0.13)):  # burglar bars
                parts.cylinder((a + 0.08 + 0.13 * i, -0.09, (sill + top) / 2), 0.006, top - sill, steel, (0, 0, 0), root, 8)
            for h in (sill + 0.3, top - 0.3):
                box((c, -0.09, h), (w, 0.014, 0.014), steel)
    a, b2 = holes[1][:2]  # a panelled door, slightly open
    leaf = R._link("leaf", None, root, (a + 0.05, 0.03, 0), (0, 0, math.radians(14)))
    parts.box((0.43, 0, 1.06), (0.86, 0.045, 2.08), green, leaf)
    for px in (0.23, 0.63):
        for pz, ph in ((0.5, 0.7), (1.35, 0.75), (1.89, 0.2)):
            parts.box((px, -0.028, pz), (0.30, 0.02, ph), green, leaf)
            parts.box((px, -0.034, pz), (0.22, 0.02, ph - 0.08), frame, leaf)
    parts.cylinder((0.79, -0.05, 1.05), 0.018, 0.05, steel, (math.pi / 2, 0, 0), leaf, 12)
    # raised terrace, bench, water barrel, pots, a pair of sandals
    box((0, -0.72, 0.09), (W + 0.3, 1.35, 0.24), concrete)
    box((0.32, -1.55, 0.02), (1.3, 0.34, 0.16), concrete)
    for px in (-1.95, -0.85):
        for py in (-0.36, -0.62):
            box((px, py, 0.42), (0.06, 0.06, 0.46), frame)
    for i in range(4):
        box((-1.4, -0.35 - 0.095 * i, 0.66), (1.35, 0.08, 0.03), frame)
    blue = coat(R.mottled("barrel", R.srgb("1E3E5E"), R.srgb("3A6488"), 3, 0.5, 0.2))
    parts.lathe("barrel", [(0.001, 0.0), (0.26, 0.0), (0.29, 0.1), (0.285, 0.3), (0.30, 0.32), (0.285, 0.34), (0.285, 0.6), (0.30, 0.62), (0.28, 0.66), (0.27, 0.88), (0.25, 0.9), (0.24, 0.86), (0.001, 0.85)], blue, 40, (2.15, -0.42, 0.21), root)
    clay = coat(R.mottled("clay", R.srgb("5E3020"), R.srgb("9A5A3E"), 7, 0.9, 0.5))
    for px, py, s in ((-2.35, -1.15, 1.0), (1.2, -1.18, 0.8), (1.62, -1.08, 1.05)):
        parts.lathe("pot", [(0.001, 0), (0.10, 0), (0.15, 0.24), (0.17, 0.25), (0.17, 0.29), (0.14, 0.29), (0.13, 0.24), (0.001, 0.24)], clay, 28, (px, py, 0.21), root).scale = (s,) * 3
        t = flora.tree(px, py, 0.95 * s, random.Random(int(px * 9)))
        t.parent, t.location.z = root, 0.42
    for k in (0, 1):
        box((0.10 + 0.13 * k, -1.18, 0.225), (0.09, 0.25, 0.025), blue, (0, 0, 0.15 - 0.3 * k))
    for s in (-1, 1):  # downpipe stains and a meter
        parts.cylinder((s * (W / 2 - 0.05), -T / 2 - 0.05, H / 2), 0.035, H, steel, (0, 0, 0), root, 12)
    box((1.03, -T / 2 - 0.05, 1.75), (0.18, 0.09, 0.26), concrete)
    if fixed_roof:
        for side in (-1, 1):
            tv, av, aw, f, hw = sheet(side, 40, 46)
            h = R._link("hinge", None, root, (side * hw, -0.55, H - 0.10), (0, side * PITCH, 0))
            R._link("tin", R._mesh("tin", tv, f, tin(), True), h)
            if ashy:
                R._link("cover", R._mesh("cover", [V(p) + V((0, 0, d)) for p, d in zip(av, aw)], f, ashen(), True), h)
            parts.box((-side * hw / 2, 0.0, -0.06), (hw, 0.03, 0.16), frame, h)
            box((side * 0.17, 2.1, 3.60 + (0.03 if ashy else 0)), (0.38, 5.3, 0.015), coat(tin()), (0, side * PITCH, 0))  # ridge cap over the gap
    return root


def ground(x, y):
    z = 0.07 * noise.fractal(V((x * .5, y * .5, 1)), 0.9, 2, 6) + 0.10 * noise.noise(V((x * .16, y * .16, 4)))
    for a, b, r, d in _steps:
        q = ((x - a) ** 2 * 2.2 + (y - b) ** 2) / r ** 2
        if q < 4:
            z += d * (0.35 * math.exp(-(q - 1.6) ** 2 * 3) - math.exp(-q * q))
    return z


_steps = [(0.45 + 0.13 * (-1) ** i + 0.05 * i, -2.2 - 0.42 * i, 0.15, 0.06) for i in range(10)]


def yard(rng):
    nx, ny = 260, 300
    xs = [-22 * abs(u) ** 1.9 * (-1 if u < 0 else 1) for u in (1 - 2 * i / nx for i in range(nx + 1))]
    ys = [-9 + 42 * (j / ny) ** 1.9 for j in range(ny + 1)]
    q = nx + 1
    R._link("yard", R._mesh("yard", [(x, y, ground(x, y)) for y in ys for x in xs], [(j * q + i, j * q + i + 1, (j + 1) * q + i + 1, (j + 1) * q + i) for j in range(ny) for i in range(nx)], ashen("ashfloor"), True))
    grit = R.mottled("grit", R.srgb("3E3A36"), R.srgb("8A857E"), 2, 0.95, 0.8)
    for i in range(420):
        x, y = rng.uniform(-6, 6), rng.uniform(-7.5, -1.9) if i % 3 else rng.uniform(-1, 9)
        if -2.8 < x < 2.8 and y > -2:
            continue
        s = rng.uniform(0.012, 0.05) if i % 12 else rng.uniform(0.07, 0.13)
        R._link("grit", ash.billow(grit, i % 4, 3), None, (x, y, ground(x, y) + s * 0.2), (rng.uniform(0, 6), rng.uniform(0, 6), 0), (s * 1.2, s, s * 0.6))
    for i in range(330):  # weeds that still stick out
        x, y = rng.uniform(-9, 9), rng.uniform(-7.5, 10)
        if abs(x) < 2.9 and y > -2.1 or abs(x - 0.6) < 0.9 and y < 0:
            continue
        if noise.noise(V((x * 0.5, y * 0.5, 7))) > -0.05:
            flora.grass(x, y, rng, rng.uniform(0.1, 0.35), ground(x, y) - 0.05)
    for x, y, h in ((-5.6, 3.2, 5.5), (5.9, 4.0, 6.2), (-8.5, 7, 8), (9.0, 8.5, 8), (-3.6, 8.5, 7), (3.9, 9.5, 7.5), (-12, 13, 9), (13, 14, 9), (0.5, 15, 9)):
        flora.tree(x, y, h, rng)
    for x, y, h in ((-4.6, 6.5, 7.5), (7.2, 11, 8.5), (-9.8, 12, 9)):
        R.palm(x, y, h, rng)
    bamboo = dusted(wood("bamboo", "4A4028", "9A8A5E"))
    for s in (-1, 1):  # bamboo fence
        for i in range(34):
            y = -5.5 + i * 0.27
            parts.cylinder((s * 4.1 + rng.uniform(-.02, .02), y, 0.5), 0.022, 1.05 + rng.uniform(-.12, .12), bamboo, (rng.uniform(-.04, .04), rng.uniform(-.04, .04), 0), None, 10)
        for h in (0.35, 0.8):
            parts.cylinder((s * 4.1, -1.0, h), 0.02, 9.2, bamboo, (math.pi / 2, 0, 0), None, 10)
    for name in ("treeleaf", "treebark", "grassblade", "dryblade"):
        if mat(name):
            dusted(mat(name), 0.88, -0.35, 0.45)
    for m in bpy.data.materials:
        if "palm" in m.name.lower() or "frond" in m.name.lower():
            if m.node_tree and "Principled BSDF" in m.node_tree.nodes:
                dusted(m, 0.88, -0.35, 0.45)
