"""Lake Toba in miniature: a long caldera lake with steep walls, Samosir in the middle, a pier and Batak houses.
The pier starts at the origin and runs along +y; the lake is about a tenth of its real length.

    drift = lake.lake(random.Random(4))          # everything; key drift.default_value = t * 0.5 to move the water
    lake.batak_house(x, y, z, rz)                # rumah bolon, about 9 m tall, door side faces -Y; fine on its own
    lake.boat(x, y, rz)                          # slim wooden boat; move the returned root
    lake.water() -> (material, drift)            # its "churn" value node, keyed 0 to 1, makes the water boil with foam
    lake.plank_wood()                            # weathered boards
Good camera places: (0.1, 8.5, 2.65) looking along +Y; (1, -45, 8.5) over the houses; (60, -500, 560) from the air.
"""
import math
import random

import bpy
from mathutils import Vector as V, noise

import flora
import parts
import realism as R

TAU = math.tau
AX, AY = 760.0, 2100.0
CENTRE = V((0, AY - 6, 0))


def _step(a, b, x):
    u = max(0.0, min(1.0, (x - a) / (b - a)))
    return u * u * (3 - 2 * u)


def shore(a):
    """Distance from the centre to the water's edge in direction a."""
    c, s = math.cos(a), math.sin(a)
    r = AX * AY / math.hypot(AY * c, AX * s)
    near = math.exp(-((a + math.pi / 2) / 0.09) ** 2)
    wob = 0.16 * noise.fractal(V((c * 2.2, s * 2.2, 3.1)), 0.9, 2.0, 5)
    return r * (1 + wob * (1 - near) * min(1, AX / r * 1.3))


def height(a, s):
    """Ground height s metres behind the water's edge."""
    c, q = math.cos(a), math.sin(a)
    near = math.exp(-((a + math.pi / 2) / 0.16) ** 2)
    shelf = 35 + 210 * near
    if s < 0:
        return s * 0.35
    low = 3.2 * _step(0, 26, s) + 0.02 * s
    u = _step(shelf, shelf + 380, s)
    at = V((c * 9, q * 9, s * 0.0022))
    gully = 1 - abs(noise.noise(at * 2.3)) * 2
    top = 330 + 130 * noise.noise(V((c * 2, q * 2, 8)))
    wall = top * u ** 1.25 * (1 - 0.42 * max(0, gully) * (1 - u) * min(1, u * 5))
    rough = 26 * noise.fractal(V((c * 30, q * 30, s * 0.011)), 0.9, 2.1, 5) * _step(shelf, shelf + 130, s)
    hills = 150 * max(0, noise.fractal(V((c * 4, q * 4, s * 0.0011)), 0.9, 2.0, 4)) * _step(600, 1800, s)
    return low + wall + rough + hills


def point(a, s):
    r = shore(a) + s
    return CENTRE + V((math.cos(a) * r, math.sin(a) * r, height(a, s)))


def slopes():
    """Forest and grass, bare rock where it is steep, darker in the gullies."""
    m, g, b = R.surface("slopes", 0.92)
    geo = g.add("NewGeometry")
    pos = geo.outputs["Position"]
    woods = g.ramp(g.noise(pos, 0.02, 9, 0.7), [(0.32, R.srgb("1C2E12")), (0.5, R.srgb("35481F")), (0.68, R.srgb("6E7238"))])
    rock = g.ramp(g.noise(g.vmath("MULTIPLY", pos, (1, 1, 3.5)), 0.03, 8, 0.7), [(0.35, R.srgb("4A4238")), (0.7, R.srgb("8C806C"))])
    sep = g.add("SeparateXYZ")
    g.L.new(geo.outputs["Normal"], sep.inputs[0])
    steep = g.map(g.math("ADD", sep.outputs[2], g.math("MULTIPLY", g.noise(pos, 0.045, 6), 0.35)), 0.72, 0.92, 1.0, 0.0)
    mix = g.add("Mix")
    mix.data_type = "RGBA"
    g.L.new(steep, mix.inputs["Factor"])
    g.L.new(woods, mix.inputs["A"])
    g.L.new(rock, mix.inputs["B"])
    g.L.new(mix.outputs["Result"], b.inputs["Base Color"])
    crowns = g.math("MULTIPLY", g.voronoi(g.vmath("ADD", pos, g.noise(pos, 0.2, 4)), 0.17), 0.45)
    g.L.new(g.bump(g.math("ADD", crowns, g.noise(pos, 0.05, 10, 0.7)), 1.0, 4.5), b.inputs["Normal"])
    return m


def water():
    m, g, b = R.surface("lakewater", 0.07)
    pos = g.add("NewGeometry").outputs["Position"]
    streak = g.noise(g.vmath("MULTIPLY", pos, (0.0035, 0.016, 0.01)), 1.0, 7, 0.65)
    b.inputs["Specular IOR Level"].default_value = 0.6
    drift = g.N.new("ShaderNodeValue")
    drift.name = "drift"
    moved = g.add("VectorMath")
    g.L.new(pos, moved.inputs[0])
    both = g.add("CombineXYZ")
    g.L.new(drift.outputs[0], both.inputs[0])
    g.L.new(drift.outputs[0], both.inputs[2])
    g.L.new(both.outputs[0], moved.inputs[1])
    near = g.noise(g.vmath("MULTIPLY", moved.outputs[0], (1, 1.8, 1)), 1.1, 5, 0.6)
    wide = g.noise(moved.outputs[0], 0.03, 5, 0.6)
    churn = g.N.new("ShaderNodeValue")
    churn.name = "churn"
    storm = g.noise(g.vmath("MULTIPLY", moved.outputs[0], (1, 1, 4)), 0.8, 9, 0.72)
    calm = g.ramp(streak, [(0.36, R.srgb("0C3444")), (0.6, R.srgb("1F5A66")), (0.75, R.srgb("3A7C80"))])
    foam = g.add("Mix")  # foam patches where the water boils
    foam.data_type = "RGBA"
    patch = g.noise(g.vmath("MULTIPLY", moved.outputs[0], (1, 1, 2.5)), 0.55, 10, 0.78)
    g.L.new(g.math("MULTIPLY", g.map(patch, 0.50, 0.66), churn.outputs[0]), foam.inputs["Factor"])
    g.L.new(calm, foam.inputs["A"])
    foam.inputs["B"].default_value = (*R.srgb("C8DADA"), 1)
    g.L.new(foam.outputs["Result"], b.inputs["Base Color"])
    waves = g.math("ADD", g.math("ADD", g.math("MULTIPLY", near, 0.35), wide), g.math("MULTIPLY", storm, g.math("MULTIPLY", churn.outputs[0], 4.0)))
    g.L.new(g.bump(waves, 0.35, 0.35), b.inputs["Normal"])
    g.L.new(g.map(streak, 0.35, 0.7, 0.05, 0.32), b.inputs["Roughness"])
    return m, drift.outputs[0]


def ring(material):
    """The land around the lake."""
    n = 620
    steps = [-30, -8, 0, 4, 9, 16, 26] + [26 + 14 * i for i in range(1, 46)] + [680 + 60 * i for i in range(20)] + [2000 + 400 * i for i in range(16)]
    verts = [point(TAU * j / n - math.pi, s) for s in steps for j in range(n)]
    faces = [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for i in range(len(steps) - 1) for j in range(n)]
    return R._link("ring", R._mesh("ring", verts, faces, material, True))


def samosir(material, x=-60, y=2200, w=400, d=1050, h=95):
    n, rings = 220, 46
    verts, faces = [], []
    for i in range(rings + 1):
        r = 1.05 * i / rings
        for j in range(n):
            a = TAU * j / n
            c, s = math.cos(a), math.sin(a)
            wob = 1 + 0.22 * noise.fractal(V((c * 1.6, s * 1.6, 5)), 0.9, 2, 5)
            edge = _step(1.0, 0.45, r)
            z = h * edge * (0.75 + 0.45 * noise.fractal(V((c * r * 3, s * r * 3, 1)), 0.9, 2.0, 5) + 0.25 * c) + 9 * edge * noise.fractal(V((c * r * 9, s * r * 9, 2)), 0.9, 2, 4)
            verts.append((x + c * r * w * wob, y + s * r * d * wob, z - 8 * _step(0.97, 1.05, r)))
    for i in range(rings):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            faces.append((a, a + n, b + n, b))
    return R._link("samosir", R._mesh("samosir", verts, faces, material, True))


def plank_wood():
    """Weathered boards: grain along x, a different tone per board, grey where feet and rain have worn them."""
    m, g, b = R.surface("plankwood", 0.72)
    pos = g.add("NewGeometry").outputs["Position"]
    shade = g.add("ObjectInfo").outputs["Random"]
    shift = g.add("CombineXYZ")
    g.L.new(g.math("MULTIPLY", shade, 40.0), shift.inputs[0])
    at = g.add("VectorMath")
    g.L.new(pos, at.inputs[0])
    g.L.new(shift.outputs[0], at.inputs[1])
    grain = g.noise(g.vmath("MULTIPLY", at.outputs[0], (1.6, 42, 42)), 1.0, 8, 0.65)
    worn = g.noise(pos, 1.3, 5)
    hsv = g.add("HueSaturation")
    g.L.new(g.ramp(grain, [(0.3, R.srgb("3E2E20")), (0.52, R.srgb("84664A")), (0.75, R.srgb("B09878"))]), hsv.inputs["Color"])
    g.L.new(g.map(shade, 0, 1, 0.62, 1.12), hsv.inputs["Value"])
    g.L.new(g.map(worn, 0.35, 0.65, 0.95, 0.45), hsv.inputs["Saturation"])
    g.L.new(hsv.outputs["Color"], b.inputs["Base Color"])
    g.L.new(g.bump(grain, 0.6, 0.006), b.inputs["Normal"])
    return m


def boat(x, y, rz, size=1.0):
    """A solu, the slim wooden boat of the lake. Returns the root, to bob and move."""
    root = R._link("solu", None, None, (x, y, 0), (0, 0, rz), (size,) * 3)
    out = R.mottled("hull", R.srgb("3A2012"), R.srgb("8A4A26"), 3.0, 0.6, 0.4)
    verts, n, k = [], 26, 10
    for i in range(n + 1):
        v = 2 * i / n - 1
        half = 0.52 * (1 - abs(v) ** 2.6) + 0.015
        rim = 0.36 + 0.34 * abs(v) ** 3
        for j in range(k + 1):
            a = math.pi * j / k
            verts.append((-math.cos(a) * half, v * 2.7, rim - math.sin(a) ** 0.8 * (rim + 0.16 * (1 - v * v))))
    w = k + 1
    faces = [(i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j) for i in range(n) for j in range(k)]
    hull = R._link("hull", R._mesh("hull", verts, faces, out, True), root)
    hull.modifiers.new("t", "SOLIDIFY").thickness = 0.05
    for yy in (-1.1, 0.1, 1.2):
        parts.box((0, yy, 0.27), (0.92, 0.24, 0.035), bpy.data.materials.get("plankwood") or plank_wood(), root)
    return root


def pier(length=17.0, half=1.1):
    wood = plank_wood()
    post = R.mottled("post", R.srgb("2E241A"), R.srgb("6A5640"), 6, 0.9, 0.8)
    rng = random.Random(3)
    y = -16.0  # starts on the bank, where the ground is as high as the deck
    while y < length:
        w = rng.uniform(0.17, 0.21)
        parts.box((rng.uniform(-.03, .03), y + w / 2, 0.98 + rng.uniform(-.006, .006)), (2 * half + rng.uniform(-.06, .06), w - 0.014, 0.045),
                  wood, rot=(0, rng.uniform(-.008, .008), rng.uniform(-.01, .01)), name="plank")
        y += w
    for s in (-1, 1):
        parts.box((s * (half - 0.25), length / 2 - 8, 0.88), (0.12, length + 16, 0.16), wood, name="beam")
        for i in range(9):
            yy = length - 0.35 - i * 3.1
            parts.cylinder((s * (half + 0.02), yy, 0.35), 0.085, 2.6 if i % 2 == 0 else 2.0, post)


def _carved():
    """Gorga: pale and black scrolls on dark red boards."""
    if "gorga" in bpy.data.materials:
        return bpy.data.materials["gorga"]
    m, g, b = R.surface("gorga", 0.75)
    co = g.add("TexCoord").outputs["Object"]
    wave = g.add("TexWave", Scale=1.5, Distortion=9.0, Detail=1.5)
    wave.inputs["Detail Scale"].default_value = 1.6
    g.L.new(co, wave.inputs["Vector"])
    age = g.noise(co, 1.6, 8, 0.7)
    scroll = g.ramp(wave.outputs["Fac"], [(0.0, R.srgb("17110D")), (0.16, R.srgb("17110D")), (0.20, R.srgb("B7A88A")), (0.30, R.srgb("B7A88A")), (0.34, R.srgb("5A2016")), (1.0, R.srgb("6E2A1C"))])
    mix = g.add("Mix")
    mix.data_type = "RGBA"
    g.L.new(g.map(age, 0.38, 0.72, 0.1, 0.85), mix.inputs["Factor"])
    g.L.new(scroll, mix.inputs["A"])
    mix.inputs["B"].default_value = (*R.srgb("3A261B"), 1)
    g.L.new(mix.outputs["Result"], b.inputs["Base Color"])
    g.L.new(g.bump(g.math("ADD", wave.outputs["Fac"], age), 0.6, 0.03), b.inputs["Normal"])
    return m


def _grained(name, dark, light, stretch, scale, bump):
    """Wood or thatch: streaks along one axis."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, g, b = R.surface(name, 0.92)
    co = g.add("TexCoord").outputs["Object"]
    fine = g.noise(g.vmath("MULTIPLY", co, stretch), scale, 9, 0.7)
    age = g.noise(co, 0.9, 6, 0.65)
    g.L.new(g.ramp(g.math("ADD", g.math("MULTIPLY", fine, 0.65), g.math("MULTIPLY", age, 0.35)), [(0.34, R.srgb(dark)), (0.66, R.srgb(light))]), b.inputs["Base Color"])
    g.L.new(g.bump(fine, 1.0, bump), b.inputs["Normal"])
    return m


def batak_house(x, y, z, rz, size=1.0):
    """Rumah bolon: on stilts, carved gables that lean out, a ladder, and a thick thatched saddle roof that sweeps up at both ends."""
    rng = random.Random(int(x * 10) + 77)
    root = R._link("rumah", None, None, (x, y, z), (0, 0, rz), (size,) * 3)
    wood = _grained("housewood", "1E130D", "6A4A34", (9, 9, 1), 1.6, 0.03)
    beam = _grained("housebeam", "20140E", "5E4230", (1, 9, 9), 1.6, 0.03)
    carved = _carved()
    thatch = _grained("ijuk", "0F0D0B", "4E4337", (14, 2.0, 2.0), 1.5, 0.10)
    dark = parts.flat("housedark", "0A0706", 0.9)
    stone = R.mottled("footstone", R.srgb("4A463E"), R.srgb("8A8476"), 4, 0.95, 0.8)
    for px in (-2.1, -0.7, 0.7, 2.1):
        for py in (-4, -1.4, 1.4, 4):
            parts.cylinder((px, py, 0.9), 0.17, 1.9, wood, parent=root)
            parts.cylinder((px, py, 0.02), 0.30, 0.26, stone, parent=root, sides=9)
    for py in (-4, 0, 4):
        for h in (0.75, 1.3):
            parts.box((0, py, h), (4.8, 0.10, 0.2), beam, root)
    parts.box((0, 0, 1.9), (5.0, 9.6, 0.26), beam, root)
    parts.box((0, 0, 2.85), (4.4, 8.8, 1.7), dark, root)
    n = 22
    for s in (-1, 1):  # standing boards, each a little different
        for i in range(n):
            w = 8.9 / n
            parts.box((s * (2.28 + 0.06), -4.45 + w * (i + .5), 2.85 + rng.uniform(-.02, .02)), (0.06, w - 0.02, 1.72), wood, root, (0, s * 0.09, 0))
        for h, tall in ((2.06, 0.26), (3.62, 0.2)):
            parts.box((0, s * 4.56, h), (4.9, 0.14, tall), carved, root)
            parts.box((s * 2.42, 0, h), (0.14, 9.1, tall), carved, root)
        for i in range(11):
            if s < 0 and i == 5:
                continue
            parts.box((-2.2 + 0.44 * i, s * 4.50, 2.85), (0.42, 0.06, 1.5), carved if i in (0, 1, 9, 10) else wood, root)
    parts.box((0, -4.53, 2.72), (0.62, 0.06, 1.15), dark, root)
    for k in (-1, 1):
        parts.box((k * 0.36, -4.60, 2.75), (0.10, 0.12, 1.3), carved, root)
    for k in (-1, 1):  # ladder to the door
        parts.box((k * 0.42, -5.35, 1.0), (0.09, 0.12, 2.65), wood, root, (math.radians(-38), 0, 0))
    for i in range(7):
        u = (i + 0.5) / 7
        parts.box((0, -6.1 + 1.55 * u, 0.1 + 1.95 * u), (0.9, 0.2, 0.06), beam, root)
    # the roof, in three layers of thatch; the ridge swoops up towards the ends and hangs over them
    n, k = 44, 14
    rims = []
    for layer in range(3):
        verts = []
        grow = 1 - 0.075 * layer
        for i in range(n + 1):
            v = 2 * i / n - 1
            yy = v * (5.4 + 1.3 * abs(v) ** 2) * (1 - 0.012 * layer)
            ridge = 6.9 + 2.6 * abs(v) ** 2.2 + 0.05 * layer
            for j in range(2 * k + 1):
                u = j / k - 1
                drop = abs(u) ** 0.85 * (1 - 0.11 * layer)
                xx = u * (3.15 - 0.5 * abs(v)) * grow
                shag = 0.07 * noise.noise(V((xx * 3, yy * 3, layer * 9))) * abs(u)
                verts.append((xx, yy * (1 - 0.14 * drop * abs(v)) + shag, ridge + (3.45 + 0.5 * abs(v) - ridge) * drop + shag + 0.10 * layer))
        w = 2 * k + 1
        faces = [(i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j) for i in range(n) for j in range(2 * k)]
        roof = R._link("roof", R._mesh("roof", verts, faces, thatch, True), root)
        roof.modifiers.new("t", "SOLIDIFY").thickness = 0.16
        rims.append(verts)
    verts = rims[0]
    for end in (0, n):  # carved gable, set back under the overhang
        rim = [V(verts[end * w + j]) for j in range(w)]
        inner = [V((p.x * 0.88, p.y * 0.84, p.z - 0.32)) for p in rim]
        R._link("gable", R._mesh("gable", inner, [tuple(range(w))], carved), root)
        s = 1 if end else -1
        for h in (4.1, 4.9, 5.8):
            parts.box((0, s * 5.66, h), (3.7 - (h - 4) * 1.15, 0.10, 0.16), beam, root)
        top = V(rim[k])
        for q in (-1, 1):  # buffalo horns
            v, f = R._tube([top + V((q * a, 0, b)) for a, b in ((0, -0.05), (0.22, 0.05), (0.36, 0.25), (0.34, 0.5))], [0.07, 0.06, 0.04, 0.01], 8)
            R._link("horn", R._mesh("horn", v, f, parts.flat("horn", "B8AC94", 0.6), True), root)
    return root


def lake(rng, trees=900, houses=True):
    land = slopes()
    ring(land)
    samosir(land)
    m, drift = water()
    R._link("lake", R._mesh("lake", [(-3000, -40, 0), (3000, -40, 0), (3000, 6000, 0), (-3000, 6000, 0)], [(0, 1, 2, 3)], m))
    pier()
    if houses:
        for x, s, rz in ((-15, 14, 0.3), (-31, 20, 0.12), (-49, 18, 0.25), (15, 15, -0.3), (32, 22, -0.1), (52, 20, -0.2), (-22, 42, 0.1), (24, 46, -0.15)):
            batak_house(x, -6 - s, 2.6 + 0.02 * s, rz, 1.15)
    for _ in range(trees):
        a = -math.pi / 2 + rng.gauss(0, 0.16)
        s = rng.uniform(14, 330)
        p = point(a, s)
        if abs(p.x) < 7 or (houses and abs(p.x) < 85 and -58 < p.y < -18):
            continue
        flora.far_tree(p.x, p.y, p.z - 0.4, rng.uniform(7, 14), rng)
    return drift
