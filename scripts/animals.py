"""Small and wild animals with painted, lofted bodies: fur, scales, fin rays, wing veins. Good close up.

    f = Fish(0.58, "rasbora"); f.at(frame, t, loc, yaw)          # kinds: FISH
    b = Bat(0.5); b.at(frame, t, loc, (roll, pitch, yaw))        # fur=False is a light version for the background
    Moth(size), Dragonfly(size): .at(...); Larva(size).wriggle(frame, t) hangs head down from the surface
    d = Caribou(); d.walk(frame, t, 1.2); d.root.location = ...
Size 1 is about 1 long (bat: wingspan about 2; caribou: real size in metres). All face +X except the caribou (-Y).
Build, painted, scaly, rayed and membrane are the tools for the next animal of this kind. Mosquitoes: mosquito.py.
"""
import math
import random
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Matrix, Vector as V, noise  # noqa: E402

import creatures  # noqa: E402
import parts  # noqa: E402
import realism as R  # noqa: E402

TAU = math.tau
c = R.srgb


def tube(name, points, radii, material, parent=None, sides=10):
    verts, faces = R._tube([V(p) for p in points], radii, sides)
    return R._link(name, R._mesh(name, verts, faces, material, True), parent)


def key(o, frame, loc=None, rot=None, scale=None):
    for value, path in ((loc, "location"), (rot, "rotation_euler"), (scale, "scale")):
        if value is not None:
            setattr(o, path, value)
            o.keyframe_insert(path, frame=frame)


def mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def bump01(x, centre, width):
    return math.exp(-((x - centre) / width) ** 2)


def curve(values, u):
    """Catmull-Rom through evenly spaced values."""
    n = len(values) - 1
    f = max(0.0, min(0.99999, u)) * n
    i, t = int(f), f - int(f)
    a, b, d, e = (values[max(0, min(n, i + k))] for k in (-1, 0, 1, 2))
    return 0.5 * (2 * b + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t + (3 * b - a - 3 * d + e) * t ** 3)


class Build:
    """Collects painted pieces into one mesh."""

    def __init__(self):
        self.v, self.f, self.mi, self.col, self.uv, self.mats = [], [], [], [], [], []

    def grid(self, fn, nu, nv, material, wrap=False):
        """fn(u, v) -> (position, colour); u and v run 0..1."""
        if material not in self.mats:
            self.mats.append(material)
        base, across = len(self.v), nv + 1
        for i in range(nu + 1):
            for j in range(across):
                p, col = fn(i / nu, j / nv)
                self.v.append(V(p))
                self.col.append(col)
                self.uv.append((i / nu, j / nv))
        for i in range(nu):
            for j in range(nv):
                a = base + i * across + j
                self.f.append((a, a + 1, a + across + 1, a + across))
                self.mi.append(self.mats.index(material))

    def ball(self, centre, radii, material, fn, n=16):
        """fn(unit direction) -> colour."""
        def at(u, v):
            a, b = math.pi * u, TAU * v
            d = V((math.cos(a), math.sin(a) * math.cos(b), math.sin(a) * math.sin(b)))
            return V(centre) + V((d.x * radii[0], d.y * radii[1], d.z * radii[2])), fn(d)
        self.grid(at, n, n * 2, material)

    def finish(self, name, parent=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        for i, col in enumerate(self.col):
            ca.data[i].color = (*col[:3], 1)
        uv = me.uv_layers.new(name="UVMap")
        for loop in me.loops:
            uv.data[loop.index].uv = self.uv[loop.vertex_index]
        for p, mi in zip(me.polygons, self.mi):
            p.material_index, p.use_smooth = mi, True
        return R._link(name, me, parent)


_m = {}


def painted(name, rough=0.5, coat=0.0, grain=30.0, bump=0.2, sss=0.0, spec=0.5, depth=0.01):
    if name not in _m:
        m, g, b = R.surface(name, rough)
        col = g.add("VertexColor")
        col.layer_name = "Col"
        g.L.new(col.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.12
        b.inputs["Specular IOR Level"].default_value = spec
        if sss:
            b.inputs["Subsurface Weight"].default_value = sss
            b.inputs["Subsurface Scale"].default_value = 0.03
        co = g.add("TexCoord").outputs["Object"]
        g.L.new(g.bump(g.noise(co, grain, 5), bump, depth), b.inputs["Normal"])
        _m[name] = m
    return _m[name]


def scaly():
    """Overlapping scales from a diamond grid, smooth on the head; a wet coat on top."""
    if "scaly" in _m:
        return _m["scaly"]
    m, g, b = R.surface("scaly", 0.34)
    uv = g.add("TexCoord").outputs["UV"]
    sep = g.add("SeparateXYZ")
    g.L.new(uv, sep.inputs[0])
    u, v = sep.outputs[0], sep.outputs[1]
    a, d = g.math("MULTIPLY", u, 46.0), g.math("MULTIPLY", v, 40.0)
    com = g.add("CombineXYZ")
    g.L.new(g.math("ADD", a, d), com.inputs[0])
    g.L.new(g.math("SUBTRACT", a, d), com.inputs[1])
    vor = g.add("TexVoronoi")
    vor.inputs["Scale"].default_value = 0.5
    vor.inputs["Randomness"].default_value = 0.06
    g.L.new(com.outputs[0], vor.inputs["Vector"])
    dist = vor.outputs["Distance"]
    body = g.map(u, 0.235, 0.27)
    edge = g.math("MULTIPLY", g.map(dist, 0.34, 0.62), body)
    col = g.add("VertexColor")
    col.layer_name = "Col"
    tint = g.add("Mix")
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    g.L.new(g.math("MULTIPLY", edge, 0.75), tint.inputs[0])
    g.L.new(col.outputs["Color"], tint.inputs[6])
    tint.inputs[7].default_value = (0.25, 0.24, 0.2, 1)
    g.L.new(tint.outputs[2], b.inputs["Base Color"])
    fine = g.noise(g.add("TexCoord").outputs["Object"], 45, 4)
    height = g.math("ADD", g.math("MULTIPLY", edge, -1.0), g.math("MULTIPLY", fine, 0.35))
    g.L.new(g.bump(height, 0.5, 0.006), b.inputs["Normal"])
    b.inputs["Metallic"].default_value = 0.3
    b.inputs["Coat Weight"].default_value = 0.6
    b.inputs["Coat Roughness"].default_value = 0.15
    _m["scaly"] = m
    return m


def rayed(name, rays=17.0, base=0.5, extra=0.5):
    """Fin skin: clear between the bony rays."""
    if name in _m:
        return _m[name]
    m, g, b = R.surface(name, 0.35)
    m.surface_render_method = "DITHERED"
    sep = g.add("SeparateXYZ")
    g.L.new(g.add("TexCoord").outputs["UV"], sep.inputs[0])
    wave = g.math("SINE", g.math("MULTIPLY", sep.outputs[0], rays * TAU))
    ray = g.map(wave, 0.35, 1.0)
    thin = g.map(sep.outputs[1], 0.0, 1.0, 1.0, 0.55)
    col = g.add("VertexColor")
    col.layer_name = "Col"
    g.L.new(col.outputs["Color"], b.inputs["Base Color"])
    g.L.new(g.math("MULTIPLY", g.math("ADD", base, g.math("MULTIPLY", ray, extra)), thin), b.inputs["Alpha"])
    g.L.new(g.bump(ray, 0.4, 0.004), b.inputs["Normal"])
    _m[name] = m
    return m


# ------------------------------------------------------------------ fish
TOP = [.026, .060, .079, .092, .110, .118, .114, .100, .080, .062, .055]
LOW = [.034, .068, .091, .112, .140, .150, .136, .102, .072, .056, .052]
WIDE = [.028, .058, .068, .074, .080, .078, .068, .050, .033, .020, .011]
FISH = {  # mosquitofish: plain olive, round tail; rasbora: dark stripe, forked rusty tail; barb: deep, banded
    "mosquitofish": dict(back="4B4A2C", side="B9B596", belly="E4E0CC", fin="A79F72", tall=1.0, fork=0.0, stripe=0.0, bands=0),
    "rasbora": dict(back="4A4A2A", side="C3BC98", belly="EDE6D2", fin="B4512A", tall=0.82, fork=1.0, stripe=1.0, bands=0),
    "barb": dict(back="4F4622", side="C9A95C", belly="EFE2BC", fin="C2602C", tall=1.22, fork=0.8, stripe=0.0, bands=4),
}


class Fish:
    """About 1 long at size 1. It swims with a wave that travels down the whole body."""

    def __init__(self, size, kind="mosquitofish", seed=0):
        k, off = FISH[kind], V((seed * 3.1, seed * 1.7, 0))
        back, side, belly, fin = (c(k[n]) for n in ("back", "side", "belly", "fin"))
        b, tall = Build(), k["tall"]

        def skin(u, v):
            a = TAU * v
            s = u ** 1.25
            y, z = math.cos(a), math.sin(a)
            hi = curve(TOP if z > 0 else LOW, s) * tall
            w = curve(WIDE, s) * (1 + 0.05 * bump01(s, 0.2, 0.05))
            p = V((0.5 - 0.86 * s, w * math.copysign(abs(y) ** 0.85, y), hi * z + 0.018 * (1 - s) ** 3))
            n = noise.fractal(p * 9 + off, 0.8, 2.0, 4)
            fleck = noise.noise(p * 60 + off)
            col = mix(belly, side, (z + 0.75) * 1.9 + n * 0.3)
            col = mix(col, back, (z - 0.12 + n * 0.25) * 1.9)
            col = mix(col, mix(side, (0.75, 0.85, 0.9), 0.6), bump01(z, 0.1, 0.22) * 0.5)  # silver flank
            if k["stripe"]:
                col = mix(col, (0.016, 0.016, 0.02), bump01(z, 0.13, 0.13) * min(1, max(0, (s - 0.24) * 9)) * 0.95)
            if k["bands"]:
                col = mix(col, (0.02, 0.02, 0.014), max(0.0, math.cos((s - 0.36) * TAU * 5.2) - 0.55) * 2.2 *
                          (s > 0.3) * min(1.0, 0.6 + z))
            bend = 0.225 + 0.035 * math.sqrt(max(0.0, 1 - (z * 0.9) ** 2))  # edge of the gill cover
            col = mix(col, (0.05, 0.03, 0.02), bump01(s, bend, 0.006) * 0.85)
            if s < bend:
                col = mix(col, (0.62, 0.55, 0.36), 0.25 * max(0.0, 0.6 - abs(z)))
            col = mix(col, (0.03, 0.02, 0.015), bump01(z, 0.05, 0.16) * (s < 0.045) * 0.9)  # mouth
            return p, tuple(max(0.0, x * (1 + 0.35 * fleck)) for x in col)
        b.grid(skin, 110, 56, scaly())

        eye = painted("fish_eye", 0.06, 1.0, 60, 0.0)
        for sgn in (-1, 1):
            def iris(d, sgn=sgn):
                f = d.y * sgn
                col = (0.002, 0.002, 0.003) if f > 0.83 else mix((0.62, 0.50, 0.22), (0.2, 0.17, 0.1), (0.8 - f) * 1.6)
                return mix(col, (0.02, 0.015, 0.01), 0.9) if f < 0.42 or 0.79 < f < 0.83 else col
            b.ball((0.398, sgn * 0.041, 0.026 * tall + 0.006), (0.036, 0.0235, 0.036), eye, iris, 20)

        film = rayed("fin_" + kind, 15.0)

        def spread(root_a, root_b, tip_of, dark=0.0, curl=0.0):
            def at(u, v):
                r = V(root_a).lerp(V(root_b), u)
                t = V(tip_of(u))
                p = r.lerp(t, v) + V((0, curl * math.sin(u * 9) * v * v, 0))
                spots = bump01(v, 0.42, 0.06) + bump01(v, 0.68, 0.06)
                return p, mix(mix(fin, back, 0.35 * (1 - v)), (0.03, 0.03, 0.02), dark * spots * (0.6 + 0.4 * math.sin(u * 60)))
            b.grid(at, 48, 10, film)

        def tail(u):
            a = math.radians(44) * (1 - 2 * u)
            r = 0.215 * (1 - 0.06 * (2 * u - 1) ** 2) if not k["fork"] else 0.12 + 0.17 * k["fork"] * abs(2 * u - 1) ** 1.3
            return -0.35 - r * math.cos(a), 0, r * math.sin(a) * 1.05
        spotted = 0.8 if kind == "mosquitofish" else 0.0
        spread((-0.345, 0, 0.05 * tall), (-0.345, 0, -0.048 * tall), tail, spotted, 0.012)
        h = tall * 0.1
        if kind == "mosquitofish":  # the back fin sits far behind the middle
            spread((-0.06, 0, h * 0.95), (-0.16, 0, h * 0.72), lambda u: (-0.13 - 0.12 * u, 0, h + 0.13 - 0.07 * u), spotted, 0.01)
        else:
            spread((0.07, 0, h * 1.12), (-0.07, 0, h * 0.95), lambda u: (0.0 - 0.14 * u, 0, h + 0.16 - 0.1 * u), 0, 0.01)
        spread((-0.06, 0, -0.105 * tall), (-0.19, 0, -0.066 * tall), lambda u: (-0.14 - 0.1 * u, 0, -0.21 * tall + 0.07 * u), 0, 0.01)
        for sgn in (-1, 1):
            spread((0.235, sgn * 0.066, -0.035), (0.225, sgn * 0.066, -0.075), lambda u, g=sgn: (0.11 - 0.03 * u, g * (0.15 - 0.02 * u), -0.03 - 0.11 * u))
            spread((0.06, sgn * 0.03, -0.138 * tall), (0.02, sgn * 0.03, -0.138 * tall), lambda u, g=sgn: (-0.03 - 0.02 * u, g * 0.06, -0.2 * tall + 0.03 * u))
        self.root = R._link("fish", None, scale=(size,) * 3)
        self.body = b.finish("fishbody", self.root)
        self.body.shape_key_add(name="rest")
        self.waves = []
        for fn in (math.sin, math.cos):
            sk = self.body.shape_key_add(name=fn.__name__)
            sk.slider_min, sk.slider_max = -1, 1
            for i, p in enumerate(b.v):
                back_by = 0.5 - p.x
                sk.data[i].co = p + V((0, (0.012 + 0.11 * back_by ** 2) * fn(back_by * TAU / 1.05), 0))
            self.waves.append(sk)

    def at(self, frame, t, loc, yaw, pitch=0.0, beat=9.0):
        key(self.root, frame, loc, (0.05 * math.sin(t * 2.3), pitch, yaw))
        for sk, value in zip(self.waves, (math.cos(t * beat), -math.sin(t * beat))):
            sk.value = value
            sk.keyframe_insert("value", frame=frame)


# ------------------------------------------------------------------ mosquito larva
class Larva:
    """A wriggler hanging head down from the surface by its breathing tube; about 1 long."""

    def __init__(self, size, seed=0):
        flesh = painted("larva_flesh", 0.28, 0.5, 30, 0.25, 0.4)
        horn = painted("larva_horn", 0.25, 0.6, 40, 0.2)
        hair = parts.flat("larva_hair", "3A2E1C", 0.6)
        rng = random.Random(seed)
        pale, dark = c("8C7A50"), c("3A2C16")
        self.root = R._link("larva", None, scale=(size,) * 3)
        tube("siphon", [(0, 0, 0), (0.03, 0, -0.08), (0.05, 0, -0.17)], [0.018, 0.034, 0.03], parts.flat("larva_dark", "241A0F", 0.3), self.root, 12)

        def segment(parent, r, length, name):
            b = Build()

            def at(u, v):
                a = TAU * v
                rr = r * (0.87 + 0.13 * math.sin(math.pi * u) ** 0.6)
                gut = bump01(abs(math.cos(a)), 0, 0.35)  # the dark gut shows through
                col = mix(mix(pale, dark, 0.15 + 0.5 * bump01(u, 0, 0.12) + 0.5 * bump01(u, 1, 0.12)), (0.03, 0.022, 0.01), gut * 0.75)
                return V((rr * math.cos(a), rr * math.sin(a) * 0.92, -length * u)), col
            b.grid(at, 10, 20, flesh)
            b.finish(name, parent)
            verts, faces = [], []
            for s in (-1, 1):
                for _ in range(5):
                    p = V((s * r * 0.9, 0, -length * rng.uniform(0.3, 0.7)))
                    q = p + V((s * rng.uniform(0.06, 0.13), rng.uniform(-0.06, 0.06), rng.uniform(-0.05, 0.05)))
                    w, n = V((0, 0, 0.0022)), len(verts)
                    verts += [p + w, p - w, q]
                    faces.append((n, n + 1, n + 2))
            R._link("bristles", R._mesh("bristles", verts, faces, hair), parent)
        self.joints, parent, at = [], self.root, V((0.05, 0, -0.16))
        for i in range(7):
            j = R._link("seg", None, parent, at)
            segment(j, 0.042 + 0.005 * i, 0.105, "segment")
            self.joints.append(j)
            parent, at = j, V((0, 0, -0.095))
        b = Build()
        b.ball((0, 0, -0.17), (0.088, 0.075, 0.088), flesh, lambda d: mix(pale, (0.05, 0.035, 0.015), 0.5 * abs(d.y)), 14)

        def skull(d):
            return (0.004, 0.004, 0.004) if (V((math.copysign(0.9, d.x), 0.2, 0.3)).normalized() - d).length < 0.42 else c("5E4322")
        b.ball((0, 0, -0.29), (0.075, 0.07, 0.06), horn, skull, 14)
        b.finish("chest", parent)
        for s in (-1, 1):
            tube("feeler", [(s * 0.05, 0, -0.32), (s * 0.11, 0, -0.38)], [0.008, 0.002], hair, parent, 5)
            for k in range(6):  # mouth brushes
                tube("brush", [(s * 0.02, 0, -0.34), (s * (0.02 + 0.012 * k), 0.01 * (k - 3), -0.4)], [0.003, 0.001], hair, parent, 4)
        self.phase = seed * 1.7

    def wriggle(self, frame, t):
        for i, j in enumerate(self.joints):
            key(j, frame, rot=(0.1 * math.sin(t * 7 + self.phase + i * 0.9), 0.27 * math.sin(t * 9 + self.phase + i), 0))


# ------------------------------------------------------------------ bat
def membrane():
    """Thin wing skin: wrinkled, veined, and light from behind shines through."""
    if "membrane" in _m:
        return _m["membrane"]
    m, g, b = R.surface("membrane", 0.5)
    co = g.add("TexCoord").outputs["Object"]
    vein = g.add("TexVoronoi")
    vein.feature = "DISTANCE_TO_EDGE"
    vein.inputs["Scale"].default_value = 9.0
    warp = g.vmath("ADD", co, g.vmath("MULTIPLY", g.add("TexNoise", Scale=5.0).outputs["Color"], (0.14, 0.14, 0.0)))
    g.L.new(warp, vein.inputs["Vector"])
    line = g.map(vein.outputs["Distance"], 0.0, 0.035, 1.0, 0.0)
    wrinkle = g.noise(co, 22, 7, 0.7)
    col = g.ramp(wrinkle, [(0.3, c("2A1A14")), (0.7, c("5A3B2C"))])
    g.L.new(col, b.inputs["Base Color"])
    g.L.new(g.bump(g.math("ADD", wrinkle, g.math("MULTIPLY", line, 0.5)), 0.5, 0.02), b.inputs["Normal"])
    lit = g.add("BsdfTranslucent")
    warm = g.add("Mix")
    warm.data_type = "RGBA"
    g.L.new(line, warm.inputs[0])
    warm.inputs[6].default_value = (0.26, 0.15, 0.10, 1)
    warm.inputs[7].default_value = (0.10, 0.02, 0.01, 1)
    g.L.new(warm.outputs[2], lit.inputs["Color"])
    both = g.add("MixShader")
    both.inputs[0].default_value = 0.5
    g.L.new(b.outputs[0], both.inputs[1])
    g.L.new(lit.outputs[0], both.inputs[2])
    g.L.new(both.outputs[0], g.N["Material Output"].inputs["Surface"])
    _m["membrane"] = m
    return m


def poly(points, u):
    f = max(0.0, min(0.99999, u)) * (len(points) - 1)
    i = int(f)
    return V(points[i]).lerp(V(points[i + 1]), f - i)


class Bat:
    """Wingspan about 2.6 at size 1; flies towards +X. fur=False is a light version for the far ones."""

    def __init__(self, size, fur=True):
        skin = membrane()
        bare = painted("bat_bare", 0.45, 0.15, 40, 0.5, 0.2)
        bone = painted("bat_arm", 0.6, 0.0, 30, 0.4)
        brown, pale, flesh = c("5A3820"), c("9A7350"), c("6B463A")
        self.root = R._link("bat", None, scale=(size,) * 3)
        b = Build()
        b.ball((-0.02, 0, 0), (0.25, 0.12, 0.125), bone, lambda d: mix(brown, pale, -d.z), 16)
        b.ball((0.24, 0, 0.05), (0.095, 0.085, 0.085), bone, lambda d: brown, 14)
        b.ball((0.325, 0, 0.02), (0.055, 0.045, 0.036), bare, lambda d: mix(flesh, (0.02, 0.012, 0.01), d.x * 0.7), 14)
        b.ball((0.377, 0, 0.032), (0.014, 0.022, 0.013), bare, lambda d: (0.03, 0.016, 0.014), 10)
        b.ball((0.325, 0, -0.022), (0.042, 0.03, 0.012), bare, lambda d: (0.16, 0.03, 0.03) if d.z > 0 else flesh, 10)  # open jaw
        for s in (-1, 1):
            b.ball((0.3, s * 0.058, 0.07), (0.017, 0.014, 0.017), painted("bat_eye", 0.04, 1.0, 40, 0.0), lambda d: (0.004, 0.003, 0.003), 10)

            def ear(u, v, s=s):  # a cupped leaf
                a = (v - 0.5) * 2
                w = 0.075 * math.sin(math.pi * (0.16 + 0.84 * u)) ** 0.8
                p = V((0.235 + 0.05 * a * a - 0.05 * u, s * (0.055 + 0.07 * u) + a * w, 0.1 + 0.25 * u))
                ribs = 0.5 + 0.5 * math.sin(u * 42)
                return p, mix(mix(c("8A5A48"), c("3A221A"), abs(a) ** 2), (0.05, 0.03, 0.02), ribs * 0.35)
            b.grid(ear, 24, 16, skin if False else bare)
            tube("leg", [(-0.2, s * 0.05, -0.02), (-0.3, s * 0.1, -0.03), (-0.42, s * 0.12, -0.01)], [0.03, 0.016, 0.009], bone, self.root, 8)
            for k in range(4):
                tube("toe", [(-0.42, s * 0.12, -0.01), (-0.47, s * (0.1 + 0.014 * k), -0.03)], [0.005, 0.002], bone, self.root, 4)

        def tail(u, v):  # skin between the legs
            a = (v - 0.5) * 2
            return V((-0.2 - (0.24 - 0.05 * math.cos(a * math.pi / 2)) * u, a * (0.05 + 0.07 * u), -0.01 - 0.03 * u * (1 - a * a))), flesh
        b.grid(tail, 8, 12, skin)
        b.finish("batbody", self.root)
        if fur:
            R.coat(self.root, (-0.02, 0, 0), (0.25, 0.12, 0.125), brown, 7000, 0.055, 0.0026, (-1, 0, -0.15), 0.45, 1)
            R.coat(self.root, (0.06, 0, -0.03), (0.16, 0.105, 0.1), pale, 2200, 0.05, 0.0024, (-1, 0, -0.3), 0.5, 2)
            R.coat(self.root, (0.225, 0, 0.055), (0.098, 0.088, 0.09), brown, 3200, 0.034, 0.002, (-1, 0, 0.2), 0.55, 3)

        elbow, wrist, tip3, tip4, tip5, ankle = (V(p) for p in ((-0.05, 0.27, -0.02), (0.14, 0.56, 0.02), (-0.02, 1.27, 0), (-0.34, 1.02, 0),
                                                                (-0.44, 0.63, 0), (-0.42, 0.06, -0.02)))
        self.wings = []
        for s in (-1, 1):
            m = lambda p, s=s: V((p.x, s * p.y, p.z))
            inner = R._link("inner", None, self.root, (0.02, s * 0.07, 0.04))
            arm = [V((0.07, 0, 0)), elbow, wrist]
            w = Build()

            def main(u, v):
                lead = poly(arm, u)
                trail = ankle.lerp(tip5, u) + V((0.13 * math.sin(math.pi * u) ** 0.8, 0, 0))
                return m(lead.lerp(trail, v) + V((0, 0, 0.07 * math.sin(math.pi * v) * math.sin(math.pi * min(1, u + 0.1))))), brown

            def front(u, v):
                edge = V((0.07, 0, 0)).lerp(wrist, u) - V((0.03 * math.sin(math.pi * u), 0, 0))
                return m(poly(arm, u).lerp(edge, v)), brown
            w.grid(main, 28, 20, skin)
            w.grid(front, 16, 6, skin)
            w.finish("wing_in", inner)
            tube("humerus", [m(arm[0]), m(elbow)], [0.03, 0.019], bone, inner, 10)
            tube("forearm", [m(elbow), m(elbow.lerp(wrist, 0.5) + V((0.008, 0, 0.005))), m(wrist)], [0.021, 0.016, 0.015], bone, inner, 10)
            tube("thumb", [m(wrist), m(wrist + V((0.055, 0.0, 0.015))), m(wrist + V((0.075, -0.012, -0.012)))], [0.011, 0.007, 0.002], bone, inner, 6)
            # the hand folds about the fifth finger, so the seam stays closed
            x = (m(tip5) - m(wrist)).normalized()
            z = (V((0, 0, 1)) - x * x.z).normalized()
            frame = Matrix((x, z.cross(x), z)).transposed().to_4x4()
            frame.translation = m(wrist)
            hinge = R._link("hinge", None, inner)
            hinge.matrix_basis = frame
            outer = R._link("outer", None, hinge)
            into = frame.inverted()

            def spar(tip, bow):
                mid = wrist.lerp(tip, 0.5) + bow
                return lambda u: (wrist.lerp(mid, u) * (1 - u) + mid.lerp(tip, u) * u)
            spars = [spar(tip5, V((0, 0, 0))), spar(tip4, V((0.05, 0.03, 0.02))), spar(tip3, V((0.07, 0, 0.03)))]
            w = Build()
            for a, d in zip(spars, spars[1:]):
                def web(u, v, a=a, d=d):
                    uu = u * (1 - 0.2 * math.sin(math.pi * v) * u)
                    return into @ m(a(uu).lerp(d(uu), v) + V((0, 0, 0.06 * math.sin(math.pi * v) * u))), brown
                w.grid(web, 24, 14, skin)
            w.finish("wing_out", outer)
            for sp, r in zip(spars, (0.0105, 0.01, 0.0125)):
                tube("finger", [into @ m(sp(i / 8)) for i in range(9)], [r * (1.25 if i == 4 else 1) * (1 - 0.085 * i) for i in range(9)], bone, outer, 7)
            self.wings.append((s, inner, outer))

    def at(self, frame, t, loc, rot, beat=17.0):
        key(self.root, frame, loc, rot)
        for s, inner, outer in self.wings:
            key(inner, frame, rot=(s * (0.12 + 0.62 * math.sin(t * beat)), 0, 0))
            key(outer, frame, rot=(s * (0.28 + 0.42 * math.cos(t * beat)), 0, 0))


# ------------------------------------------------------------------ moth
class Moth:
    """A brown night moth, wingspan about 1.5 at size 1."""

    def __init__(self, size):
        dust = painted("moth_dust", 0.9, 0.0, 120, 0.5, 0.0, 0.2)
        fur = c("A98E62")
        self.root = R._link("moth", None, scale=(size,) * 3)
        b = Build()
        b.ball((-0.13, 0, -0.01), (0.27, 0.08, 0.08), dust, lambda d: mix(fur, (0.1, 0.06, 0.03), 0.5 + 0.5 * math.sin(d.x * 16)), 20)
        b.ball((0.12, 0, 0.01), (0.14, 0.1, 0.1), dust, lambda d: fur, 14)
        b.ball((0.255, 0, 0.0), (0.05, 0.058, 0.05), dust, lambda d: fur, 12)
        for s in (-1, 1):
            b.ball((0.268, s * 0.042, 0.005), (0.026, 0.022, 0.026), painted("moth_eye", 0.05, 1.0, 40, 0.0), lambda d: (0.006, 0.004, 0.003), 10)
        b.finish("mothbody", self.root)
        R.coat(self.root, (0.12, 0, 0.01), (0.14, 0.1, 0.1), fur, 1800, 0.06, 0.004, (-1, 0, 0), 0.6, 5)
        R.coat(self.root, (0.25, 0, 0.012), (0.045, 0.05, 0.048), fur, 500, 0.035, 0.003, (-1, 0, 0.5), 0.8, 7)
        R.coat(self.root, (-0.13, 0, -0.01), (0.27, 0.08, 0.08), fur, 1200, 0.035, 0.0035, (-1, 0, 0), 0.4, 6)
        base, dark, pale, rust = c("6E5C48"), c("241A12"), c("BDB09A"), c("7E4A30")
        self.wings = []
        for s in (-1, 1):
            hinge = R._link("w", None, self.root, (0.1, s * 0.07, 0.04))
            for a0, a1, reach, z in ((62, 128, [.80, .90, .88, .80, .74, .66, .5], 0.0), (112, 182, [.52, .62, .66, .64, .6, .54, .42], -0.012)):
                w = Build()

                def at(u, v, a0=a0, a1=a1, reach=reach, z=z):
                    a = math.radians(a0 + (a1 - a0) * v)
                    r = u * curve(reach, v) * (1 + 0.012 * math.sin(v * 40) * u)
                    p = V((r * math.cos(a), s * r * math.sin(a), z + 0.035 * math.sin(v * math.pi) * u))
                    n = noise.noise(p * 14)
                    col = mix(base, pale, 0.5 * u + 0.5 * n)
                    zig = 0.018 * math.sin(v * 34)
                    for at_u, wd, cc, k in ((0.3, .02, dark, .8), (0.55, .018, dark, .9), (0.6, .03, pale, .9), (0.84, .045, rust, .7), (0.93, .012, dark, .8)):
                        col = mix(col, cc, bump01(u, at_u + zig, wd) * k)
                    d = math.hypot((u - 0.72) * 1.0, (v - 0.45) * 0.9)
                    col = mix(mix(mix(col, dark, d < 0.085), rust, d < 0.065), (0.01, 0.01, 0.015), d < 0.04)
                    col = mix(col, dark, max(0, math.cos(v * math.pi * 14) - 0.93) * 6)  # veins
                    return p, tuple(x * (1 + 0.3 * n) for x in col)
                w.grid(at, 44, 44, dust)
                w.finish("mothwing", hinge)
            hair = parts.flat("moth_hair", "6B5232", 0.8)
            stem = [V((0.3, s * 0.03, 0.04)), V((0.42, s * 0.14, 0.1)), V((0.5, s * 0.28, 0.12))]
            tube("feeler", stem, [0.008, 0.006, 0.003], hair, self.root, 5)
            for k in range(1, 16):  # feathered antennae
                p = poly(stem, k / 16)
                for d in (-1, 1):
                    tube("barb", [p, p + V((0.05, s * -0.025, 0.0)) * d * math.sin(math.pi * k / 17)], [0.0026, 0.001], hair, self.root, 3)
            self.wings.append((s, hinge))

    def at(self, frame, t, loc, rot=(0, 0, 0), beat=23.0):
        key(self.root, frame, loc, rot)
        for s, hinge in self.wings:
            key(hinge, frame, rot=(s * (0.3 + 0.7 * math.sin(t * beat)), 0, 0))


# ------------------------------------------------------------------ dragonfly
def veined():
    if "veined" in _m:
        return _m["veined"]
    m, g, b = R.surface("veined", 0.12)
    m.surface_render_method = "DITHERED"
    uv = g.add("TexCoord").outputs["UV"]
    sep = g.add("SeparateXYZ")
    g.L.new(uv, sep.inputs[0])
    u, v = sep.outputs[0], sep.outputs[1]
    cells = g.voronoi(g.vmath("MULTIPLY", uv, (30.0, 9.0, 0.0)), 1.0, "DISTANCE_TO_EDGE")
    net = g.map(cells, 0.02, 0.09, 1.0, 0.0)
    long = g.map(g.math("SINE", g.math("MULTIPLY", v, 30.0)), 0.9, 1.0)
    rim = g.math("MAXIMUM", g.map(v, 0.0, 0.05, 1.0, 0.0), g.map(v, 0.96, 1.0))
    spot = g.math("MULTIPLY", g.math("MULTIPLY", g.map(u, 0.84, 0.85), g.map(u, 0.92, 0.93, 1.0, 0.0)), g.map(v, 0.12, 0.16, 1.0, 0.0))
    ink = g.math("MAXIMUM", g.math("MAXIMUM", net, long), g.math("MAXIMUM", rim, spot))
    g.L.new(g.ramp(ink, [(0.0, (0.75, 0.82, 0.85)), (0.6, (0.03, 0.02, 0.012))]), b.inputs["Base Color"])
    g.L.new(g.map(ink, 0.0, 1.0, 0.3, 1.0), b.inputs["Alpha"])
    _m["veined"] = m
    return m


class Dragonfly:
    """About 1.2 long at size 1, wingspan 1.6."""

    def __init__(self, size, colour="A8381A"):
        shell = painted("dfly_shell", 0.48, 0.12, 60, 0.4)
        tint, dark = c(colour), (0.018, 0.014, 0.01)
        self.root = R._link("dragonfly", None, scale=(size,) * 3)
        b = Build()

        def tail(u, v):
            a = TAU * v
            r = 0.01 + curve([.05, .058, .04, .033, .032, .034, .036, .035, .03, .018], u)
            joint = bump01((u * 9) % 1.0, 0.0, 0.07) + bump01((u * 9) % 1.0, 1.0, 0.07)
            col = mix(tint, dark, min(1, joint) * 0.9)
            col = mix(col, dark, bump01(math.sin(a), 1, 0.25) * 0.7)
            return V((-0.1 - 0.85 * u, r * math.cos(a), r * math.sin(a) * (1 - 0.12 * min(1, joint)) + 0.02 * math.sin(u * 3))), col
        b.grid(tail, 90, 20, shell)
        b.ball((0.02, 0, 0.005), (0.16, 0.085, 0.105), shell, lambda d: mix(tint, dark, max(0, math.sin(d.x * 11 + d.z * 3)) * 0.9), 24)
        b.ball((0.21, 0, 0.0), (0.045, 0.07, 0.055), shell, lambda d: mix(tint, (0.6, 0.55, 0.3), 0.5), 12)
        for s in (-1, 1):
            b.ball((0.215, s * 0.048, 0.022), (0.06, 0.056, 0.062), painted("dfly_eye", 0.1, 1.0, 300, 0.15),
                   lambda d: mix((0.10, 0.10, 0.035), mix(tint, (0.02, 0.008, 0.004), 0.75), d.z + 0.5), 18)
        b.finish("dflybody", self.root)
        leg = parts.flat("dfly_leg", "15100B", 0.5)
        for s in (-1, 1):
            for x in (0.12, 0.07, 0.02):
                tube("leg", [(x, s * 0.05, -0.08), (x + 0.07, s * 0.12, -0.13), (x + 0.0, s * 0.07, -0.21)], [0.009, 0.006, 0.003], leg, self.root, 5)
        self.wings = []
        for s in (-1, 1):
            for x, chord in ((0.08, [.05, .07, .10, .13, .145, .15, .13, .08]), (-0.03, [.09, .17, .20, .20, .185, .165, .13, .07])):
                hinge = R._link("w", None, self.root, (x, s * 0.05, 0.085))
                w = Build()

                def wing(u, v, chord=chord):
                    lead = 0.02 + 0.03 * math.sin(u * math.pi) - 0.05 * u ** 6
                    return V((lead - v * curve(chord, u), s * 0.8 * u, 0.006 * math.sin(v * 22))), (1, 1, 1)
                w.grid(wing, 40, 14, veined())
                w.finish("dflywing", hinge)
                self.wings.append((s, x, hinge))

    def at(self, frame, t, loc, yaw, pitch=0.0):
        key(self.root, frame, loc, (0, pitch, yaw))
        for s, x, hinge in self.wings:
            key(hinge, frame, rot=(s * (0.12 + 0.3 * math.sin(t * 41 + (0 if x > 0 else 1.9))), 0, 0))


# ------------------------------------------------------------------ caribou
def _palm(points, name, material, parent):
    """A flat antler blade through four corners, thick enough to catch light."""
    o = R._link(name, R._mesh(name, [V(p) for p in points], [tuple(range(len(points)))], material, True), parent)
    o.modifiers.new("t", "SOLIDIFY").thickness = 0.022
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments = 0.009, 2
    return o


class Caribou:
    """creatures.Animal("caribou") with branching antlers that ride on the head. Faces -Y."""

    def __init__(self, size=1.0, seed=1):
        rng = random.Random(seed * 7)
        self.animal = creatures.Animal("caribou", size, seed)
        self.root = self.animal.root
        horn = R.mottled("antler", c("4E3826"), c("B79C78"), 7.0, 0.55, 0.6)
        grow = rng.uniform(0.85, 1.2)
        pieces = []
        for s in (-1, 1):
            base = V((s * 0.055, -0.98, 1.55))
            q = lambda x, y, z: base + V((s * x, y, z)) * grow
            beam = [q(0, 0, 0), q(.09, .12, .1), q(.2, .24, .26), q(.31, .28, .46), q(.37, .2, .68), q(.36, .04, .86), q(.3, -.1, .96)]
            pieces.append(tube("beam", beam, [.034, .031, .028, .027, .026, .022, .01], horn, self.root, 12))
            for i, d in ((3, (.03, .2, .1)), (4, (.02, .15, .16)), (5, (.06, .03, .2)), (5, (-.02, .16, .18)), (6, (-.03, -.12, .12)), (6, (.02, .0, .16))):
                d = V((s * d[0], d[1], d[2])) * grow * rng.uniform(0.75, 1.2)
                pieces.append(tube("tine", [beam[i], beam[i] + d * 0.55 + V((0, 0.015, 0)), beam[i] + d], [.02, .015, .004], horn, self.root, 8))
            pieces.append(_palm([q(.37, .2, .68), q(.34, .12, .88), q(.3, -.1, .96), q(.35, .02, .8)], "palm", horn, self.root))
            bez = [q(.06, .06, .06), q(.09, -.12, .14), q(.1, -.28, .26)]
            pieces.append(tube("bez", bez, [.024, .02, .014], horn, self.root, 8))
            for d in ((.03, -.1, .1), (-.02, -.13, .03), (.04, -.02, .13)):
                pieces.append(tube("tine", [bez[2], bez[2] + V((s * d[0], d[1], d[2])) * grow], [.014, .004], horn, self.root, 7))
            if s == 1:  # one brow shovel over the nose
                pieces.append(_palm([q(-.01, -.06, .05), q(-.02, -.3, .1), q(-.03, -.36, .24), q(-.02, -.22, .22)], "shovel", horn, self.root))
        arm = self.animal.arm
        bpy.context.view_layer.update()
        for o in pieces:  # the antlers ride on the head
            at = o.matrix_world.copy()
            o.parent, o.parent_type, o.parent_bone = arm, "BONE", "head"
            bpy.context.view_layer.update()
            o.matrix_world = at

    def walk(self, frame, t, speed):
        self.animal.walk(frame, t, "walk", speed=speed)

    def look(self, frame, yaw, pitch=0.0):
        """Call after walk()."""
        self.animal.look(frame, yaw, pitch)
