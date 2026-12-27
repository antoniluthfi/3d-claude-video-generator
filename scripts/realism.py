"""Semi-realistic scenery: rock, plants, terrain, sky, meteor, planet air, smoke. All procedural, no downloads.

In shots.py:  sys.path.insert(0, os.environ["SKILL_SCRIPTS"]); import realism as R
    R.sky(); R.soil(); R.mountain(x, y, h, w, rng); R.pine / R.palm(x, y, h, rng)
    R.undergrowth(rng, x0, x1, y0, y1); R.boulder(loc, size, seed); R.smoke(loc, size, colour, density)
    root, body, trail = R.meteor(size, direction, rng); R.atmosphere(globe_radius); R.bloom()
    R.mottled(name, dark, light, scale) is the material for plaster, cloth, rock and the like;
    R.coat(...) lays fur or feathers on a body part, R.leaves(...) makes a leaf clump.
Sizes are in metres and colours are linear (R.srgb("RRGGBB") converts). Meant to be lit with raytracing and
filmic colour: set shot.interior = True in the builder, outdoors too.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector as V, noise

TAU = math.tau


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v < 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def _link(name, data, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location, o.rotation_euler, o.scale = parent, loc, rot, scale
    return o


class Nodes:
    """Tiny helper for shader graphs."""

    def __init__(self, tree):
        self.N, self.L = tree.nodes, tree.links

    def add(self, kind, **inputs):
        n = self.N.new("ShaderNode" + kind)
        for k, v in inputs.items():
            self.set(n, k.replace("_", " "), v)
        return n

    def set(self, node, name, v):
        sock = node.inputs[int(name[1:])] if name.startswith("i ") else node.inputs[name]
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0):
        n = self.N.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            self.set(n, f"i {i}", v)
        return n.outputs[0]

    def vmath(self, op, a, b):
        n = self.N.new("ShaderNodeVectorMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            self.set(n, f"i {i}", v)
        return n.outputs[0]

    def ramp(self, value, stops):
        n = self.N.new("ShaderNodeValToRGB")
        e = n.color_ramp.elements
        while len(e) < len(stops):
            e.new(0.5)
        for el, (pos, col) in zip(e, stops):
            el.position, el.color = pos, (*col, 1) if len(col) == 3 else col
        self.L.new(value, n.inputs[0])
        return n.outputs[0]

    def map(self, value, a, b, c=0.0, d=1.0):
        n = self.add("MapRange")
        self.set(n, "Value", value)
        for name, v in (("From Min", a), ("From Max", b), ("To Min", c), ("To Max", d)):
            n.inputs[name].default_value = v
        return n.outputs[0]

    def noise(self, vec, scale, detail=6.0, rough=0.6):
        n = self.add("TexNoise", Scale=scale, Detail=detail, Roughness=rough)
        self.set(n, "Vector", vec)
        return n.outputs["Fac"]

    def voronoi(self, vec, scale, feature="F1"):
        n = self.add("TexVoronoi")
        n.feature = feature
        n.inputs["Scale"].default_value = scale
        self.L.new(vec, n.inputs["Vector"])
        return n.outputs["Distance"]

    def bump(self, height, strength=0.5, distance=0.1, normal=None):
        n = self.add("Bump", Strength=strength, Distance=distance, Height=height)
        if normal is not None:
            self.L.new(normal, n.inputs["Normal"])
        return n.outputs["Normal"]


def surface(name, rough=0.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    g = Nodes(m.node_tree)
    b = g.N["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    return m, g, b


_mottled = {}


def mottled(name, dark, light, scale, rough=0.85, bump=0.4, coords="Object", distance=0.08):
    args = (name, tuple(dark), tuple(light), scale, rough, bump, coords, distance)
    if args not in _mottled:
        _mottled[args] = _make_mottled(*args)
    return _mottled[args]


def _make_mottled(name, dark, light, scale, rough, bump, coords, distance):
    m, g, b = surface(name, rough)
    co = g.add("TexCoord").outputs[coords]
    n = g.noise(co, scale, 8, 0.65)
    g.L.new(g.ramp(n, [(0.35, dark), (0.68, light)]), b.inputs["Base Color"])
    g.L.new(g.bump(g.noise(co, scale * 4, 6), bump, distance), b.inputs["Normal"])
    return m


# ---------------------------------------------------------------- plants and terrain
_proto = {}


def _mesh(name, verts, faces, material, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(material)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return me


def _tube(points, radii, sides=9):
    verts, faces = [], []
    for i, (p, r) in enumerate(zip(points, radii)):
        d = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a)
        verts += [p + (a * math.cos(TAU * j / sides) + b * math.sin(TAU * j / sides)) * r for j in range(sides)]
    for i in range(len(points) - 1):
        for j in range(sides):
            u, w = i * sides, (i + 1) * sides
            faces.append((u + j, u + (j + 1) % sides, w + (j + 1) % sides, w + j))
    return verts, faces


def _blade(verts, faces, root, direction, length, width, droop=0.0):
    side = direction.cross(V((0, 0, 1)))
    side = side.normalized() if side.length > 1e-4 else V((1, 0, 0))
    mid = root + direction * length * 0.55 + V((0, 0, -droop * length * 0.3))
    tip = root + direction * length + V((0, 0, -droop * length))
    n = len(verts)
    verts += [root, mid + side * width, tip, mid - side * width]
    faces.append((n, n + 1, n + 2, n + 3))


def _pine_proto(seed):
    rng = random.Random(seed)
    bark = mottled("bark", srgb("23170F"), srgb("5B4332"), 14, coords="Generated", bump=0.8)
    leaf = mottled("needle", srgb("10240F"), srgb("47662C"), 1.7, rough=0.75, bump=0.0)
    tv, tf = _tube([V((0, 0, z)) for z in (0, 0.3, 0.65, 1.0)], (0.032, 0.022, 0.012, 0.002))
    lv, lf = [], []
    for i in range(150):
        u = i / 150
        z = 0.2 + 0.79 * u
        a = i * 2.39996 + rng.uniform(-0.2, 0.2)
        reach = 0.26 * (1 - u) ** 0.8 + 0.035
        d = V((math.cos(a), math.sin(a), rng.uniform(-0.28, -0.05))).normalized()
        base = V((0, 0, z))
        for k in range(14):
            t = (k + 0.6) / 14
            p = base + d * reach * t
            for s in (-1, 1):
                side = d.cross(V((0, 0, 1))).normalized() * s
                _blade(lv, lf, p, (d * 0.5 + side + V((0, 0, rng.uniform(-.4, .2)))).normalized(),
                       reach * 0.28 * (1.1 - t * 0.6), 0.008)
    return _mesh("pine_t", tv, tf, bark, True), _mesh("pine_l", lv, lf, leaf)


def pine(x, y, h, rng):
    key = ("pine", rng.randrange(3))
    if key not in _proto:
        _proto[key] = _pine_proto(key[1])
    rz = rng.uniform(0, TAU)
    for me in _proto[key]:
        _link("pine", me, None, (x, y, 0), (0, 0, rz), (h, h, h))


def _palm_proto(seed):
    rng = random.Random(seed + 10)
    bark = mottled("palmbark", srgb("3A2A1C"), srgb("80684A"), 22, coords="Generated", bump=1.0)
    leaf = mottled("frond", srgb("1E3A12"), srgb("6E8B32"), 2.2, rough=0.6, bump=0.0)
    lean = V((rng.uniform(-.14, .14), rng.uniform(-.1, .1), 0))
    pts = [V((0, 0, z / 30)) + lean * (z / 30) ** 2 for z in range(31)]
    radii = [(0.03 - 0.012 * i / 30) * (1.16 if i % 2 else 1.0) for i in range(31)]
    tv, tf = _tube(pts, radii)
    top = pts[-1]
    lv, lf = [], []
    for i in range(13):
        a = TAU * i / 13 + rng.uniform(-0.2, 0.2)
        out = V((math.cos(a), math.sin(a), 0))
        rise = rng.uniform(0.05, 0.6)
        prev = top
        for k in range(1, 25):
            t = k / 24
            p = top + out * 0.46 * t + V((0, 0, 0.46 * (rise * t - 0.9 * t * t)))
            d = (p - prev).normalized()
            for s in (-1, 1):
                side = d.cross(V((0, 0, 1))).normalized() * s
                _blade(lv, lf, p, (side + d * 0.7 + V((0, 0, -0.25))).normalized(),
                       0.13 * math.sin(math.pi * (0.1 + 0.86 * t)), 0.009, 0.25)
            prev = p
    return _mesh("palm_t", tv, tf, bark, True), _mesh("palm_l", lv, lf, leaf)


def palm(x, y, h, rng):
    key = ("palm", rng.randrange(3))
    if key not in _proto:
        _proto[key] = _palm_proto(key[1])
    rz = rng.uniform(0, TAU)
    for me in _proto[key]:
        _link("palm", me, None, (x, y, 0), (0, 0, rz), (h, h, h))


def undergrowth(rng, x0, x1, y0, y1, grass=2600, ferns=130, keep=0.0):
    """keep: half width of the corridor along +Y left free of ferns."""
    leaf = mottled("fernleaf", srgb("1F3D14"), srgb("6F9436"), 2.5, rough=0.65, bump=0.0)
    blade = mottled("grass", srgb("2C4A16"), srgb("8CA345"), 1.3, rough=0.7, bump=0.0)
    fv, ff = [], []
    for i in range(11):
        a = TAU * i / 11 + rng.random()
        out = V((math.cos(a), math.sin(a), 0))
        rise = rng.uniform(0.5, 1.2)
        prev = V((0, 0, 0))
        for k in range(1, 14):
            t = k / 13
            p = out * t * 0.8 + V((0, 0, rise * t - 0.7 * t * t))
            d = (p - prev).normalized()
            for s in (-1, 1):
                _blade(fv, ff, p, (d.cross(V((0, 0, 1))).normalized() * s + d * 0.8).normalized(), 0.24 * (1 - t * 0.7), 0.028, 0.2)
            prev = p
    gv, gf = [], []
    for i in range(34):
        root = V((rng.uniform(-.35, .35), rng.uniform(-.35, .35), 0))
        _blade(gv, gf, root, V((rng.uniform(-.4, .4), rng.uniform(-.4, .4), 1)).normalized(), rng.uniform(0.14, 0.34), 0.012, 0.15)
    fern, tuft = _mesh("fern", fv, ff, leaf), _mesh("tuft", gv, gf, blade)
    for me, n, lo, hi in ((tuft, grass, 0.6, 1.3), (fern, ferns, 0.4, 1.3)):
        for i in range(n):
            s = rng.uniform(lo, hi)
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if me is fern and abs(x) < keep:
                continue
            _link(me.name, me, None, (x, y, -0.02), (0, 0, rng.uniform(0, TAU)), (s, s, s))


def soil(size=600, dark="2F3A18", light="7A7340"):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=size / 2)
    me = bpy.data.meshes.new("soil")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mottled("soil", srgb(dark), srgb(light), 0.45, bump=0.6, distance=0.2))
    return _link("soil", me, None, (0, 0, -0.03))


def mountain(x, y, h, w, rng, haze=0.3):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=90, y_segments=90, size=0.5)
    offset = V((rng.random() * 30, rng.random() * 30, 0))
    for v in bm.verts:
        r = min(1.0, v.co.xy.length * 2)
        ridge = noise.fractal(v.co * 6 + offset, 0.8, 2.1, 6)
        v.co.z = max(0.0, (1 - r) ** 1.3 * (1 + 0.45 * ridge))
    me = bpy.data.meshes.new("mountain")
    bm.to_mesh(me)
    bm.free()
    m, g, b = surface("mountain", 0.95)
    co = g.add("TexCoord").outputs["Object"]
    col = g.ramp(g.noise(co, 7, 8, 0.65), [(0.4, srgb("273A24")), (0.55, srgb("4F6038")), (0.72, srgb("8A8470"))])
    g.L.new(col, b.inputs["Base Color"])
    b.inputs["Emission Color"].default_value = (*srgb("9FC4DE"), 1)
    b.inputs["Emission Strength"].default_value = haze
    me.materials.append(m)
    return _link("mountain", me, None, (x, y, -0.5), (0, 0, 0), (w, w, h))


def sky(zenith="2F6FB5", horizon="C9DDE8", cloud=0.75):
    """Returns the tint mix node: animate its Factor and B to darken the sky."""
    w = bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    w.use_nodes = True
    g = Nodes(w.node_tree)
    co = g.add("TexCoord").outputs["Generated"]
    sep = g.add("SeparateXYZ", Vector=co)
    base = g.ramp(g.map(sep.outputs["Z"], 0.0, 0.55), [(0.0, srgb(horizon)), (1.0, srgb(zenith))])
    puff = g.noise(g.vmath("MULTIPLY", co, (1.0, 1.0, 3.2)), 3.2, 9, 0.62)
    mix = g.add("Mix")
    mix.data_type = "RGBA"
    g.L.new(g.math("MULTIPLY", g.map(puff, 0.5, 0.72), cloud), mix.inputs["Factor"])
    g.L.new(base, mix.inputs["A"])
    mix.inputs["B"].default_value = (0.9, 0.91, 0.93, 1)
    tint = g.add("Mix")
    tint.data_type = "RGBA"
    tint.inputs["Factor"].default_value = 0.0
    g.L.new(mix.outputs["Result"], tint.inputs["A"])
    g.L.new(tint.outputs["Result"], g.N["Background"].inputs["Color"])
    return tint


# ---------------------------------------------------------------- meteor
def meteor(size, direction, rng):
    """Returns (root, body, trail). The trail streams along +X of its own frame; aim it backwards."""
    root = _link("meteor", None)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=size * 0.5)
    craters = [(V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized(), rng.uniform(0.18, 0.5))
               for _ in range(18)]
    for v in bm.verts:
        n = v.co.normalized()
        k = 1 + 0.32 * noise.fractal(n * 1.7, 0.9, 2.0, 5) + 0.07 * noise.fractal(n * 7, 0.7, 2.0, 4)
        for c, r in craters:
            d = (n - c).length / r
            if d < 1.25:
                k += -0.11 * r * max(0.0, 1 - d * d) + 0.04 * r * math.exp(-((d - 1) / 0.13) ** 2)
        v.co *= k
    me = bpy.data.meshes.new("rock")
    bm.to_mesh(me)
    bm.free()
    m, g, b = surface("meteor_rock", 0.92)
    co = g.add("TexCoord").outputs["Object"]
    g.L.new(g.ramp(g.noise(co, 3.5 / size, 10, 0.7), [(0.36, srgb("17100D")), (0.55, srgb("4B3A31")), (0.74, srgb("8B7361"))]),
            b.inputs["Base Color"])
    g.L.new(g.bump(g.noise(co, 14 / size, 8, 0.7), 0.9, size * 0.06), b.inputs["Normal"])
    # glowing cracks, strongest on the leading face
    cracks = g.voronoi(g.vmath("ADD", co, g.add("TexNoise", Vector=co, Scale=4 / size).outputs["Color"]), 4.2 / size,
                       "DISTANCE_TO_EDGE")
    hot = g.map(cracks, 0.0, 0.035, 1.0, 0.0)
    geo = g.add("NewGeometry")
    lead = g.add("VectorMath")
    lead.operation = "DOT_PRODUCT"
    g.L.new(geo.outputs["Normal"], lead.inputs[0])
    lead.inputs[1].default_value = V(direction).normalized()
    front = g.map(lead.outputs["Value"], -0.25, 0.9)
    heat = g.math("ADD", g.math("MULTIPLY", hot, front), g.math("MULTIPLY", g.math("POWER", front, 3.0), 0.35))
    g.L.new(g.ramp(heat, [(0.0, srgb("7A1500")), (0.45, srgb("FF5A0A")), (1.0, srgb("FFE2A0"))]), b.inputs["Emission Color"])
    g.L.new(g.math("MULTIPLY", heat, 7.0), b.inputs["Emission Strength"])
    me.materials.append(m)
    body = _link("rock", me, root)

    trail = _link("trail", None, root)
    length = size * 6.5
    fire = _flame(size, length)
    _link("flame", fire, trail)
    spark, sg, sb = surface("spark", 0.5)
    sb.inputs["Emission Color"].default_value = (*srgb("FFB040"), 1)
    sb.inputs["Emission Strength"].default_value = 6.0
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
    sm = bpy.data.meshes.new("spark")
    bm.to_mesh(sm)
    bm.free()
    sm.materials.append(spark)
    for i in range(240):
        u = rng.random() ** 1.3
        r = size * (0.45 + 0.6 * u)
        p = (u * length * 0.85, rng.gauss(0, r * 0.35), rng.gauss(0, r * 0.35))
        s = size * 0.012 * (1 - u * 0.7)
        _link("spark", sm, trail, p, (0, 0, 0), (s * 3.5, s, s))
    li = bpy.data.lights.new("glow", "POINT")
    li.energy, li.color, li.shadow_soft_size = 120 * size * size, (1.0, 0.45, 0.15), size * 0.3
    _link("glow", li, root, V(direction).normalized() * size * 0.8)
    return root, body, trail


def _flame(size, length):
    """A volume: white-hot around the rock, orange tongues, thinning to dark smoke."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    x0 = -size * 0.85
    bmesh.ops.scale(bm, vec=(length - x0, size * 2.6, size * 2.6), verts=bm.verts)
    bmesh.ops.translate(bm, vec=((length + x0) / 2, 0, 0), verts=bm.verts)
    me = bpy.data.meshes.new("flame")
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new("flame")
    m.use_nodes = True
    g = Nodes(m.node_tree)
    g.N.remove(g.N["Principled BSDF"])
    co = g.add("TexCoord").outputs["Object"]
    sep = g.add("SeparateXYZ", Vector=co)
    u = g.map(sep.outputs["X"], x0, length)  # 0 at the nose, 1 at the tail
    radial = g.math("SQRT", g.math("ADD", g.math("POWER", sep.outputs["Y"], 2.0), g.math("POWER", sep.outputs["Z"], 2.0)))
    width = g.ramp(u, [(0.0, (0.25,) * 3), (0.14, (0.62,) * 3), (0.45, (0.8,) * 3), (1.0, (1.0,) * 3)])
    width = g.math("MULTIPLY", g.add("SeparateColor", Color=width).outputs[0], size * 1.15)
    edge = g.math("DIVIDE", radial, width)
    turb = g.noise(g.vmath("MULTIPLY", co, (0.45 / size, 1.5 / size, 1.5 / size)), 1.6, 7, 0.68)
    edge = g.math("ADD", edge, g.math("MULTIPLY", g.math("SUBTRACT", turb, 0.5), 2.4))
    shape = g.map(edge, 1.05, 0.35)  # 1 inside the tongues
    fade = g.map(u, 0.25, 1.0, 1.0, 0.0)
    dens = g.math("MULTIPLY", shape, fade)
    heat = g.math("MULTIPLY", dens, g.map(u, 0.05, 0.7, 1.0, 0.25))
    colour = g.ramp(heat, [(0.02, srgb("5A1002")), (0.25, srgb("E0360A")), (0.6, srgb("FF9A1A")), (0.95, srgb("FFF0C0"))])
    emit = g.add("Emission")
    g.set(emit, "Color", colour)
    g.set(emit, "Strength", g.math("MULTIPLY", g.math("POWER", heat, 1.6), 11.0 / size))
    smoke = g.add("VolumePrincipled", Color=(0.08, 0.06, 0.05, 1))
    g.set(smoke, "Density", g.math("MULTIPLY", g.math("MULTIPLY", shape, g.map(u, 0.3, 0.75)), g.map(u, 0.75, 1.0, 1.4 / size, 0.0)))
    both = g.add("AddShader")
    g.L.new(emit.outputs[0], both.inputs[0])
    g.L.new(smoke.outputs[0], both.inputs[1])
    g.L.new(both.outputs[0], g.N["Material Output"].inputs["Volume"])
    me.materials.append(m)
    return me


def atmosphere(globe_radius, clouds=0.9):
    """Drifting cloud layer and a blue rim around the planet."""
    def shell(radius, material):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=6, radius=radius)
        me = bpy.data.meshes.new("shell")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(material)
        for p in me.polygons:
            p.use_smooth = True
        return _link("shell", me)

    m, g, b = surface("clouds", 0.9)
    m.surface_render_method = "BLENDED"
    co = g.add("TexCoord").outputs["Object"]
    warp = g.vmath("ADD", co, g.add("TexNoise", Vector=co, Scale=1.1).outputs["Color"])
    cover = g.noise(warp, 1.9, 10, 0.7)
    b.inputs["Base Color"].default_value = (0.85, 0.87, 0.9, 1)
    g.L.new(g.map(cover, 0.5, 0.72, 0.0, clouds), b.inputs["Alpha"])
    shell(globe_radius * 1.008, m)
    m = bpy.data.materials.new("rim")
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    g = Nodes(m.node_tree)
    g.N.remove(g.N["Principled BSDF"])
    facing = g.add("LayerWeight", Blend=0.5).outputs["Facing"]
    emit = g.add("Emission", Color=(*srgb("3E9BFF"), 1), Strength=1.1)
    clear = g.add("BsdfTransparent")
    mix = g.add("MixShader")
    # thin glow that peaks just inside the edge and fades outward
    f = g.ramp(facing, [(0.5, (0, 0, 0)), (0.82, (0.55, 0.55, 0.55)), (1.0, (0, 0, 0))])
    g.L.new(g.add("SeparateColor", Color=f).outputs[0], mix.inputs[0])
    g.L.new(clear.outputs[0], mix.inputs[1])
    g.L.new(emit.outputs[0], mix.inputs[2])
    g.L.new(mix.outputs[0], g.N["Material Output"].inputs["Surface"])
    shell(globe_radius * 1.045, m)


def bloom(threshold=1.0):
    s = bpy.context.scene
    s.use_nodes = True
    N, L = s.node_tree.nodes, s.node_tree.links
    N.clear()
    src = N.new("CompositorNodeRLayers")
    glare = N.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    glare.inputs["Threshold"].default_value = threshold
    glare.inputs["Strength"].default_value = 0.6
    out = N.new("CompositorNodeComposite")
    L.new(src.outputs["Image"], glare.inputs["Image"])
    L.new(glare.outputs["Image"], out.inputs["Image"])


# ---------------------------------------------------------------- soft volumes
_vol = {}


def _volume(kind, color, density, glow=0.0):
    """A unit puff: density falls off from the centre and is broken up by noise."""
    args = (kind, tuple(color), density, glow)
    if args in _vol:
        return _vol[args]
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.6)
    me = bpy.data.meshes.new(kind)
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new(kind)
    m.use_nodes = True
    g = Nodes(m.node_tree)
    g.N.remove(g.N["Principled BSDF"])
    co = g.add("TexCoord").outputs["Object"]
    info = g.add("ObjectInfo")
    offset = g.vmath("ADD", co, info.outputs["Location"])
    length = g.add("VectorMath")
    length.operation = "LENGTH"
    g.L.new(co, length.inputs[0])
    turb = g.noise(offset, 3.0, 6, 0.65)
    edge = g.math("ADD", g.math("MULTIPLY", length.outputs["Value"], 2.0), g.math("MULTIPLY", g.math("SUBTRACT", turb, 0.5), 3.0))
    shape = g.map(edge, 1.05, 0.55)
    if glow:  # burning gas
        emit = g.add("Emission")
        g.set(emit, "Color", g.ramp(g.math("MULTIPLY", shape, g.map(length.outputs["Value"], 0.1, 0.55, 1.0, 0.3)),
                                    [(0.05, srgb("5A1002")), (0.35, srgb("E0360A")), (0.65, srgb("FF9A1A")), (1.0, srgb("FFF0C0"))]))
        g.set(emit, "Strength", g.math("MULTIPLY", shape, glow))
        out = emit.outputs[0]
    else:
        v = g.add("VolumePrincipled", Color=(*color, 1))
        g.set(v, "Density", g.math("MULTIPLY", shape, density))
        out = v.outputs[0]
    g.L.new(out, g.N["Material Output"].inputs["Volume"])
    me.materials.append(m)
    _vol[args] = me
    return me


def smoke(loc, size, color, density, parent=None, glow=0.0):
    """size: diameter, or (x, y, z). density is per metre."""
    size = (size,) * 3 if isinstance(size, (int, float)) else size
    return _link("smoke", _volume("smoke", color, density, glow), parent, loc, (0, 0, 0), size)


# ---------------------------------------------------------------- fur, feathers, leaves
_coat = {}


def coat(parent, centre, radii, color, count, length, width, sweep=(0, 1, -0.3), lift=0.5, seed=0):
    """Strands lying on an ellipsoid (fur, or feathers when wide). radii are half axes."""
    args = (tuple(radii), tuple(color), count, length, width, tuple(sweep), lift, seed)
    if args not in _coat:
        rng = random.Random(seed)
        dark = tuple(c * 0.55 for c in color)
        light = tuple(min(1.0, c * 1.35 + 0.01) for c in color)
        m = mottled("coat", dark, light, 9.0, rough=0.7, bump=0.0, coords="Object")
        verts, faces = [], []
        for i in range(count):
            z = 1 - 2 * (i + 0.5) / count
            a = i * 2.39996
            n = V((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z))
            p = V((n.x * radii[0], n.y * radii[1], n.z * radii[2]))
            normal = V((n.x / radii[0], n.y / radii[1], n.z / radii[2])).normalized()
            along = V(sweep) - normal * V(sweep).dot(normal)
            d = (along.normalized() + normal * lift * rng.uniform(0.4, 1.3)).normalized()
            l = length * rng.uniform(0.7, 1.3)
            side = d.cross(normal).normalized() * width
            k = len(verts)
            verts += [p, p + d * l * 0.55 + side, p + d * l, p + d * l * 0.55 - side]
            faces.append((k, k + 1, k + 2, k + 3))
        _coat[args] = _mesh("coat", verts, faces, m)
    return _link("coat", _coat[args], parent, centre)


def leaves(loc, radius, count=260, size=0.16, parent=None, seed=0):
    """A clump of real leaves."""
    args = ("leaves", radius, count, size, seed % 4)
    if args not in _coat:
        rng = random.Random(seed % 4)
        m = mottled("leaf", srgb("1D3A11"), srgb("6B9234"), 2.0, rough=0.6, bump=0.0)
        verts, faces = [], []
        for i in range(count):
            p = V((rng.gauss(0, 0.4), rng.gauss(0, 0.4), rng.gauss(0, 0.3))) * radius
            d = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.7, 0.3))).normalized()
            _blade(verts, faces, p, d, size * rng.uniform(0.7, 1.3), size * 0.3, 0.2)
        _coat[args] = _mesh("leafclump", verts, faces, m)
    return _link("leaves", _coat[args], parent, loc)


def boulder(loc, size, seed, parent=None):
    args = ("boulder", seed % 4)
    if args not in _coat:
        rng = random.Random(seed % 4)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=5, radius=0.5)
        off = V((rng.random() * 9, rng.random() * 9, rng.random() * 9))
        for v in bm.verts:
            v.co *= 1 + 0.35 * noise.fractal(v.co * 2.2 + off, 0.8, 2.0, 5)
        me = bpy.data.meshes.new("boulder")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mottled("stone", srgb("3D3B36"), srgb("95908A"), 3.0, bump=0.8))
        _coat[args] = me
    return _link("boulder", _coat[args], parent, loc, (0, 0, seed * 1.7), size)
