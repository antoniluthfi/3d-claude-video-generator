"""Indonesian landmarks and the volcanoes behind them. Sizes in metres; z up.

    import landmarks
    landmarks.monas(0, 0)                     # National Monument, Jakarta, 132 m
    landmarks.gedung_sate(0, 0)               # the Bandung landmark, at 1.5x so it reads from the air
    landmarks.volcano_ring(rng, radius=900)   # a highland basin, open towards -y (the camera side)
    landmarks.volcano(x, y, h, w, rng)        # one forested cone

The buildings are stylised: recognisable from the middle distance and the air, not survey-accurate close up.
"""
import math
import os
import sys

import bpy
from mathutils import noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flora  # noqa: E402
import realism as R  # noqa: E402

_cache = {}


def _mat(key, dark, light, scale=0.35, rough=0.85, bump=0.3):
    return R.mottled(key, R.srgb(dark), R.srgb(light), scale, rough=rough, bump=bump)


def _plain(key, colour, rough, metal=0.0):
    if key not in _cache:
        m, g, b = R.surface(key, rough)
        b.inputs["Base Color"].default_value = (*R.srgb(colour), 1)
        b.inputs["Metallic"].default_value = metal
        _cache[key] = m
    return _cache[key]


class _Mesh:
    """Collects boxes and frustums with their materials into one object."""

    def __init__(self):
        self.v, self.f, self.i, self.m = [], [], [], []

    def add(self, verts, faces, material):
        if material not in self.m:
            self.m.append(material)
        n = len(self.v)
        self.v += verts
        self.f += [[n + a for a in face] for face in faces]
        self.i += [self.m.index(material)] * len(faces)

    def frustum(self, z0, z1, w0, w1, material, d0=None, d1=None, x=0.0, y=0.0):
        d0, d1 = d0 or w0, d1 or w1
        verts = [(x + sx * w / 2, y + sy * d / 2, z) for z, w, d in ((z0, w0, d0), (z1, w1, d1))
                 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.add(verts, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], material)

    def box(self, x, y, z, w, d, h, material):
        self.frustum(z - h / 2, z + h / 2, w, w, material, d, d, x, y)

    def object(self, name, loc, rz, scale):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for material in self.m:
            me.materials.append(material)
        me.polygons.foreach_set("material_index", self.i)
        return R._link(name, me, None, loc, (0, 0, rz), (scale, scale, scale))


def monas(x=0.0, y=0.0, z=0.0, scale=1.0):
    """132 m at scale 1: cup-shaped base 45 m wide with its deck at 17 m, obelisk, viewing deck at 115 m, gilded
    flame. Returns the object; move or shrink that one, a second call builds a second monument."""
    stone = _mat("marble", "B9B4A8", "E2DED2", 0.12, 0.6)
    joint = _mat("joint", "77736A", "918D83", 0.5)
    gold = _plain("monas_gold", "E5A92E", 0.28, 0.9)
    m = _Mesh()
    m.frustum(0, 1.2, 62, 62, joint)
    m.frustum(1.2, 3.0, 52, 52, stone)
    m.frustum(3.0, 7.0, 24, 24, stone)
    for k in range(8):  # the cup opens outwards in courses
        m.frustum(7 + k, 8 + k, 24 + k * 2.6, 25.4 + k * 2.75, stone)
    m.frustum(15, 17, 45, 45, stone)
    for k in range(-10, 11):  # railing
        for sx, sy in ((k * 2.15, -22.2), (k * 2.15, 22.2), (-22.2, k * 2.15), (22.2, k * 2.15)):
            m.box(sx, sy, 17.6, 0.3, 0.3, 1.2, joint)
    m.frustum(17, 115, 11.5, 6.2, stone)
    for k in range(1, 12):  # stone courses on the shaft
        h = 17 + k * 8
        w = 11.5 - (h - 17) / 98 * 5.3
        m.box(0, 0, h, w + 0.12, w + 0.12, 0.22, joint)
    m.frustum(115, 117, 8, 11, stone)
    m.frustum(117, 118, 11, 11, joint)
    m.frustum(118, 121, 4.5, 6, gold)
    for z0, z1, w0, w1 in ((121, 124, 4.5, 6.4), (124, 127, 6.4, 4.6), (127, 130, 4.6, 2.6), (130, 132, 2.6, 0.2)):
        m.frustum(z0, z1, w0, w1, gold)
    for k in range(7):  # tongues of the flame
        a = k * math.tau / 7
        m.frustum(122, 126.5 + (k % 3), 1.8, 0.1, gold, x=math.cos(a) * 2.5, y=math.sin(a) * 2.5)
    return m.object("monas", (x, y, z), 0.0, scale)


def gedung_sate(x=0.0, y=0.0, rz=0.0, scale=1.5):
    """The white office with tiered red roofs and the spike with six balls; front faces -y. About 100 x 25 m at
    scale 1. Give it a lawn and a ring of trees, or it sinks into the houses around it."""
    white = _mat("sate_white", "D8D2C2", "F0EBDD", 0.2)
    red = _mat("sate_roof", "7A2E1E", "A8452C", 0.6, bump=0.5)
    dark = _plain("sate_glass", "2A3136", 0.3)
    m = _Mesh()

    def roof(base, w, d, rise, cx=0.0):
        ridge = max(0.0, w - d)
        m.add([(cx - w / 2, -d / 2, base), (cx + w / 2, -d / 2, base), (cx + w / 2, d / 2, base),
               (cx - w / 2, d / 2, base), (cx - ridge / 2, 0, base + rise), (cx + ridge / 2, 0, base + rise)],
              [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (3, 2, 1, 0)], red)

    for cx, w in ((0, 26), (-30, 34), (30, 34)):
        m.box(cx, 0, 6, w, 18 if cx else 22, 12, white)
        for k in range(int(w // 3.4)):
            for h in (3.4, 8.4):
                m.box(cx - w / 2 + 2.2 + k * 3.4, 0, h, 1.6, 18.3 if cx else 22.3, 3.0, dark)
        if cx:
            roof(12, w + 3, 21, 7, cx)
    h = 12
    for w, rise in ((24, 6), (16, 5), (10, 5)):
        roof(h, w, w, rise)
        m.box(0, 0, h + rise * 0.75, w * 0.42, w * 0.42, rise * 0.7, white)
        h += rise + 0.6
    m.box(0, 0, h + 4, 0.5, 0.5, 9, dark)
    for k in range(6):
        m.box(0, 0, h + 1.6 + k * 1.15, 1.5 - k * 0.12, 1.5 - k * 0.12, 0.8, white)
    return m.object("gedung_sate", (x, y, 0), rz, scale)


def _forest(haze):
    key = "volcano%d" % int(haze * 100)
    if key not in _cache:
        m, g, b = R.surface(key, 0.95)
        co = g.add("TexCoord").outputs["Object"]
        col = g.ramp(g.noise(co, 0.035, 9, 0.7),
                     [(0.38, R.srgb("17301C")), (0.52, R.srgb("2F4A26")), (0.66, R.srgb("5B6B38"))])
        g.L.new(col, b.inputs["Base Color"])
        b.inputs["Emission Color"].default_value = (*R.srgb("9FC4DE"), 1)
        b.inputs["Emission Strength"].default_value = haze
        _cache[key] = m
    return _cache[key]


def volcano(x, y, h, w, rng, haze=0.07, trees=0):
    """A forested volcano, h high and w across: gullies running down from a broken crater rim. haze 0.07 for a near
    one, 0.3 for a far one. trees adds that many crowns on the slopes facing -y, so a near flank has grain."""
    n, rings = 96, 44
    off = rng.random() * 30

    def height(a, r):
        cone = max(0.0, 1 - r) ** 1.45
        gully = abs(noise.noise((math.cos(a) * 5 + off, math.sin(a) * 5, r * 2.0)))
        rough = noise.fractal((math.cos(a) * r * 6 + off, math.sin(a) * r * 6, 0), 0.9, 2.1, 5)
        crater = max(0.0, 0.14 - r) * 1.3
        return h * max(0.0, cone * (1 - 0.55 * gully * min(1.0, r * 3)) + 0.07 * rough * (1 - r) - crater)

    verts, faces = [], []
    for i in range(rings + 1):
        r = i / rings
        for j in range(n):
            a = math.tau * j / n
            verts.append((math.cos(a) * r * w / 2, math.sin(a) * r * w / 2, height(a, r)))
    for i in range(rings):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            faces.append((a, a + n, b + n, b))
    me = bpy.data.meshes.new("volcano")
    me.from_pydata(verts, [], faces)
    me.materials.append(_forest(haze))
    cone = R._link("volcano", me, None, (x, y, -0.5))
    for _ in range(trees):
        a, r = rng.uniform(math.pi * 0.9, math.pi * 2.1), rng.uniform(0.5, 0.97)
        flora.far_tree(x + math.cos(a) * r * w / 2, y + math.sin(a) * r * w / 2, height(a, r) - 2, rng.uniform(9, 16), rng)
    return cone


def volcano_ring(rng, radius=900, trees=420):
    """Two ranges round the origin, open towards -y. Lay the ground at least 2 * radius out, and use a camera
    clip_start of about 1.0."""
    for i in range(12):
        a = math.tau * i / 12 + rng.uniform(-0.12, 0.12)
        if math.sin(a) < -0.6:
            continue
        r = radius * rng.uniform(0.92, 1.1)
        volcano(math.cos(a) * r, math.sin(a) * r, rng.uniform(150, 270), rng.uniform(620, 820), rng, 0.07, trees)
    for i in range(16):  # the far, hazy range that closes the basin
        a = math.tau * (i + 0.5) / 16
        if math.sin(a) < -0.3:
            continue
        r = radius * rng.uniform(1.55, 1.75)
        volcano(math.cos(a) * r, math.sin(a) * r, rng.uniform(230, 340), rng.uniform(900, 1100), rng, 0.3)
