"""The bottom of the trench: mud, a plastic bag, a survey robot, silt, and the trench cut open with Everest in it."""
import glob
import math
import os
import random

import bpy
import numpy as np
from mathutils import Vector as V, noise

import animals as A
import ash
import body
import dwellers as D
import parts
import realism as R
import sea

TAU, c, mix, curve = math.tau, R.srgb, A.mix, A.curve


def ground(x, y):
    """Height of the mud."""
    h = .55 * noise.fractal(V((x * .10, y * .10, 2)), .9, 2, 4)
    h += .035 * noise.fractal(V((x * .9, y * .9, 5)), .8, 2, 4)
    flat = max(0.0, 1 - math.hypot(x, y) / 5)
    return h * (1 - .8 * flat) - .0


def mud(reach=34, seed=3, stones=70, life=True):
    """Pale ooze with mounds, burrows, tracks and nodules. Finer in the middle."""
    rng = random.Random(seed)
    m, g, b = R.surface("mud", .95)
    co = g.add("NewGeometry").outputs["Position"]
    g.L.new(g.ramp(g.noise(co, 1.3, 8), [(.32, c("7E7A70")), (.5, c("A09A8A")), (.7, c("C2BBA8"))]), b.inputs["Base Color"])
    fine = g.math("ADD", g.noise(co, 42, 6), g.math("MULTIPLY", g.noise(co, 9, 5), .8))
    g.L.new(g.bump(fine, .8, .015), b.inputs["Normal"])
    dents = [(rng.uniform(-5, 5), rng.uniform(-5, 7), rng.uniform(.03, .09), rng.choice((-1, -1, 1.2))) for _ in range(90)]
    tracks = [(rng.uniform(-4, 4), rng.uniform(-4, 5), rng.uniform(0, TAU), rng.uniform(.5, 1.4)) for _ in range(7)]

    def height(x, y):
        z = ground(x, y)
        for dx, dy, r, s in dents:
            d2 = (x - dx) ** 2 + (y - dy) ** 2
            if d2 < 9 * r * r:
                z += s * r * .45 * math.exp(-d2 / (r * r)) - (.25 * s * r * math.exp(-(math.sqrt(d2) - 1.5 * r) ** 2 / (.25 * r * r)) if s < 0 else 0)
        for tx, ty, a, bend in tracks:  # furrows left by crawling animals
            u = (x - tx) * math.cos(a) + (y - ty) * math.sin(a)
            w = -(x - tx) * math.sin(a) + (y - ty) * math.cos(a) - bend * .25 * math.sin(u * 1.3)
            if abs(u) < 2.4 and abs(w) < .2:
                z -= .018 * math.exp(-(w / .045) ** 2) - .009 * math.exp(-((abs(w) - .085) / .03) ** 2)
        return z
    n = 300
    warp = lambda k: k * 5.2 + math.copysign(abs(k) ** 7, k) * (reach - 5.2)
    vs = [(warp(2 * i / n - 1), warp(2 * j / n - 1)) for i in range(n + 1) for j in range(n + 1)]
    vs = [V((x, y, height(x, y))) for x, y in vs]
    fs = [(i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1) for i in range(n) for j in range(n)]
    R._link("mud", R._mesh("mud", vs, fs, m, True))
    rock = R.mottled("nodule", c("1C1815"), c("4A4038"), 7, .8, .6, distance=.01)
    for i in range(stones):
        x, y, s = rng.uniform(-7, 7), rng.uniform(-5, 10), .02 + .11 * rng.random() ** 4
        o = sea._ball("nodule", 1, rock, 3, None, (x, y, height(x, y) + s * .15))
        for v in o.data.vertices:
            v.co *= 1 + .35 * noise.noise(v.co * 1.6 + V((i, 0, 0)))
        o.scale = (s * rng.uniform(.8, 1.5), s, s * .62)
    return height


class Silt:
    """Fine mud thrown up in soft clouds that hang and spread."""

    def __init__(self, n=34, seed=1, tint="74889A", opacity=.5, bright=.5):
        self.kind = ash.dust_cloud("silt", tint, opacity, bright)
        rng = random.Random(seed)
        self.items = [(ash.puff(self.kind, i), rng.uniform(0, TAU), rng.random(), rng.uniform(.6, 1.3), rng.random()) for i in range(n)]

    def at(self, fr, t, place, start=0.0, size=.5, out=.9, light=1.0, calm=5.0):
        p0 = V(place)
        for o, a, r, s, ph in self.items:
            age = t - start - .12 * ph
            if age <= 0:
                ash.key(o, fr, (0, 0, -900), look=(1, 0, 0))
                continue
            go = 1 - math.exp(-age * 1.7)
            d = out * (.25 + .75 * r) * go
            z = .05 + size * (.25 + .5 * ph) * go + .05 * age * ph
            k = size * s * (.35 + .9 * go)
            ash.key(o, fr, p0 + V((math.cos(a) * d, math.sin(a) * d * .8, z)), (0, 0, a + age * .15), (k, k, k),
                    (light * (1 - .35 * ph), max(0, min(1, age * 5)) * math.exp(-age / calm) * .8, 0))


class Plume:
    """Mud kicked up by two shoes: a fluid simulation (sea_bake.py silt) rendered as a real volume, plus heavier crumbs."""

    def __init__(self, start_frame, density=75.0, glow=.045, tint="C9CDC4", loc=(0, 0, 0), seed=2, crumbs=170, size=1.45, high=1.3, name="silt_volume", reach=7.0):
        files = sorted(glob.glob(os.path.join(body.ASSETS, "silt", "*.vdb")))
        v = bpy.data.volumes.new("plume")
        v.filepath = files[0]
        v.is_sequence, v.frame_duration, v.frame_start, v.frame_offset, v.sequence_mode = True, len(files), start_frame, 0, "CLIP"  # nothing before or after the simulated time
        self.at0 = V(loc)
        self.o = R._link("plume", v, loc=self.at0 - V((1.591 * size, 1.445 * size, .035 * high)), scale=(size, size, high))
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        g = R.Nodes(m.node_tree)
        g.N.clear()
        p = g.N.new("ShaderNodeVolumePrincipled")
        at = g.N.new("ShaderNodeAttribute")
        at.attribute_name = "density"
        co = g.add("TexCoord").outputs["Object"]
        fine = g.map(g.noise(co, 16, 6, .7), .34, .66, .15, 1.5)  # wisps smaller than the simulation grid
        self.fade = g.N.new("ShaderNodeValue").outputs[0]
        self.fade.default_value = 1.0
        d = g.math("MULTIPLY", self.fade, g.math("MULTIPLY", g.math("POWER", at.outputs["Fac"], 1.15), fine))
        g.L.new(g.math("MULTIPLY", d, density), p.inputs["Density"])
        p.inputs["Density Attribute"].default_value = ""
        p.inputs["Color"].default_value = (*c(tint), 1)
        p.inputs["Absorption Color"].default_value = (*c("8FA0A4"), 1)
        p.inputs["Emission Color"].default_value = (*c("5E7E8C"), 1)
        g.L.new(g.math("MULTIPLY", d, density * glow), p.inputs["Emission Strength"])
        p.inputs["Anisotropy"].default_value = .25
        g.L.new(p.outputs[0], g.N.new("ShaderNodeOutputMaterial").inputs["Volume"])
        v.materials.append(m)
        self.start = start_frame
        e = bpy.context.scene.eevee
        e.volumetric_tile_size, e.volumetric_samples = "2", 128
        e.volumetric_start, e.volumetric_end = reach * .06, reach
        e.use_volumetric_shadows = True
        rng = random.Random(seed)
        crumb = R.mottled("crumb", c("6E6A60"), c("B0A998"), 40, .95)
        proto = sea._ball("crumb", 1, crumb, 1)
        self.bits = []
        for i in range(crumbs):
            q = proto.copy()
            bpy.context.scene.collection.objects.link(q)
            s = rng.uniform(.0012, .0060) * (1 if rng.random() < .8 else 1.6)
            a = rng.uniform(0, TAU)
            f = ((-.10, -.05), (.12, .05))[i % 2]
            self.bits.append((q, s, V((f[0] + .07 * math.cos(a), f[1] + .11 * math.sin(a), .01)), V((math.cos(a), math.sin(a), 0)) * rng.uniform(.25, 1.5), rng.uniform(.4, 1.7), rng.uniform(0, 9)))
        bpy.data.objects.remove(proto)

    def at(self, fr, t, touch, ground):
        age = t - touch
        for q, s, p0, out, up, ph in self.bits:
            if age <= 0:
                A.key(q, fr, (0, 0, -50), None, (s,) * 3)
                continue
            k = (1 - math.exp(-age * 3.2)) / 3.2  # water brakes them
            p = p0 + out * k + V((0, 0, up * k - .055 * age * age * (1 + s * 90)))
            p.z = max(p.z, ground(p.x, p.y) + s * .5)
            A.key(q, fr, p + self.at0, (ph + age * 2, ph, age), (s, s * .8, s * .7))


class Bag:
    """A thin white carrier bag: crumpled film, two loops, it breathes in the water. About .5 m tall at size 1."""

    def __init__(self, size=1.0, stripe="B23A34"):
        self.root = R._link("bag", None, scale=(size,) * 3)
        m, g, b = R.surface("bagfilm", .22)
        m.surface_render_method = "DITHERED"
        col = g.add("VertexColor")
        col.layer_name = "Col"
        g.L.new(col.outputs["Color"], b.inputs["Base Color"])
        co = g.add("TexCoord").outputs["Object"]
        crease = g.math("ADD", g.map(g.voronoi(co, 24, "DISTANCE_TO_EDGE"), 0, .25), g.math("MULTIPLY", g.noise(co, 48, 6), .5))
        g.L.new(g.bump(crease, .35, .0035), b.inputs["Normal"])
        f = g.add("LayerWeight", Blend=.4).outputs["Facing"]
        g.L.new(g.map(f, 0, 1, .84, 1.0), b.inputs["Alpha"])
        b.inputs["Transmission Weight"].default_value = .0
        b.inputs["Specular IOR Level"].default_value = .7
        b.inputs["Coat Weight"].default_value = .8
        b.inputs["Coat Roughness"].default_value = .1
        b.inputs["Subsurface Weight"].default_value = .0
        self.body, self.keys = body.simulated("bag", m, None, 1.7)
        self.body.parent = self.root
        me = self.body.data
        white, red = V(c("F4F6F4")), V(c(stripe))
        zs = [v.co.z for v in me.vertices]
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        for v, z in zip(me.vertices, zs):
            band = (.095 < z < .130) or (.145 < z < .153)
            ca.data[v.index].color = (*(red if band and abs(v.co.x) < .105 else white), 1)
        for o in (self.body,):
            sub = o.modifiers.new("fine", "SUBSURF")
            sub.levels = sub.render_levels = 1

    def at(self, fr, t, loc, rot=(0, 0, 0), speed=.9, size=None):
        A.key(self.root, fr, loc, rot, None if size is None else (size,) * 3)
        body.drift(self.keys, fr, t * speed * 1.6)


class Robot:
    """An uncrewed survey vehicle (generic): float block, open frame, thrusters, cameras, arm, lamps. 1.9 m long, faces +X."""

    def __init__(self):
        self.root = R._link("robot", None)
        r = self.root
        yellow, frame = R.mottled("rov_float", c("B98312"), c("E0A820"), 5, .5, .15, distance=.004), parts.flat("rov_frame", "9AA2A8", .35, .7)
        black, steel, glass = parts.flat("rov_black", "14171A", .5), parts.flat("rov_steel", "6A7278", .3, .9), parts.flat("rov_glass", "0A1418", .05)
        stripe = parts.flat("rov_white", "D8DCDC", .5)
        b = A.Build()

        def block(u, v):  # rounded float block, lofted
            a = TAU * v
            e = min(1, min(u, 1 - u) * 9 + .8)
            x, y = math.cos(a), math.sin(a)
            n = .32
            return V((-.92 + 1.84 * u, .50 * e * math.copysign(abs(x) ** n, x), .46 + .20 * e * math.copysign(abs(y) ** n, y))), (1, 1, 1)
        b.grid(block, 40, 64, yellow)
        for end in (0, 1):
            b.grid(lambda u, v, end=end: (block(end, v)[0].lerp(V((-.92 + 1.84 * end, 0, .46)), u), (1, 1, 1)), 4, 64, yellow)
        b.finish("float", r)
        for s in (1, -1):
            parts.box((0, s * .506, .46), (1.2, .006, .10), stripe, r)
            for z in (-.38, .02, .24):
                parts.line((-.86, s * .44, z), (.86, s * .44, z), .022, frame, r)
            for x in (-.86, -.3, .28, .86):
                parts.line((x, s * .44, -.42), (x, s * .44, .26), .022, frame, r)
            parts.line((-.96, s * .44, -.42), (.96, s * .44, -.42), .032, black, r)
            parts.cylinder((-.62, s * .30, .02), .15, .16, black, (0, math.pi / 2, s * .5), r)
            parts.cylinder((-.62, s * .30, .02), .125, .17, steel, (0, math.pi / 2, s * .5), r)
            parts.cylinder((.05, s * .2, -.16), .10, .9, steel if s > 0 else stripe, (0, math.pi / 2, 0), r)
        for x in (-.86, .28, .86):
            for z in (-.38, .24):
                parts.line((x, -.44, z), (x, .44, z), .022, frame, r)
        for s in (1, -1):  # arm folded in front
            pts = [V((.8, s * .26, -.26)), V((1.06, s * .32, -.16)), V((1.22, s * .24, -.36)), V((1.36, s * .2, -.38))]
            for p, q, w in zip(pts, pts[1:], (.045, .036, .028)):
                parts.line(p, q, w, steel, r)
                sea._ball("joint", w * 1.35, black, 3, r, p)
            for k in (1, -1):
                parts.line(pts[-1], pts[-1] + V((.10, k * .035, -.01)), .012, steel, r)
        parts.cylinder((.92, 0, .06), .085, .2, black, (0, math.pi / 2, 0), r)
        parts.cylinder((1.022, 0, .06), .066, .01, glass, (0, math.pi / 2, 0), r)
        lit = D.glow("rov_lamp", "F4FBFF", 14.0)
        self.lamps = []
        for y in (-.40, -.2, .2, .40):
            parts.cylinder((.93, y, .20), .062, .13, black, (0, math.pi / 2, 0), r)
            parts.cylinder((1.0, y, .20), .050, .012, lit, (0, math.pi / 2, 0), r)
            h, p = sea.halo(f"rov{y}", "CFEBFF", .20, r, (1.03, y, .20), .5)
        for y in (-.3, .3):
            li = bpy.data.lights.new("rovlight", "SPOT")
            li.energy, li.color, li.spot_size, li.spot_blend, li.shadow_soft_size = 90, (.88, .96, 1), math.radians(62), .7, .04
            o = R._link("rovlight", li, r, (1.06, y, .2))
            o.rotation_euler = V((1, 0, -.22)).to_track_quat("-Z", "Y").to_euler()
            self.lamps.append(li)
        hose, blue = parts.flat("rov_hose", "C2571E", .45), parts.flat("rov_hose2", "1E4E78", .4)
        rng = random.Random(4)
        for i in range(9):  # hoses and cables sagging between the units
            y = rng.uniform(-.40, .40)
            a, b_ = V((rng.uniform(-.8, .1), y, rng.uniform(.05, .22))), V((rng.uniform(.3, .9), y + rng.uniform(-.12, .12), rng.uniform(-.3, .1)))
            A.tube("hose", [a, a.lerp(b_, .3) - V((0, 0, .14)), a.lerp(b_, .7) - V((0, 0, .12)), b_], [rng.uniform(.008, .015)] * 4, (hose, black, blue)[i % 3], r, 8)
        for s in (1, -1):
            for i in range(7):  # bolts and panel seams on the float
                x = -.78 + .26 * i
                parts.cylinder((x, s * .503, .58), .011, .012, steel, (math.pi / 2, 0, 0), r)
                parts.cylinder((x, s * .503, .33), .011, .012, steel, (math.pi / 2, 0, 0), r)
            parts.cylinder((.62, s * .2, .668), .05, .05, black, (0, 0, 0), r)
            for i in range(4):  # warning stripes at the front
                parts.box((.925, s * (.30 + .045 * i), .47), (.006, .018, .16), black, r, (s * .5, 0, 0))
        for i in range(5):
            parts.box((-.62 + .31 * i, 0, .662), (.006, .86, .006), black, r)
        parts.box((.93, 0, .47), (.008, .34, .12), stripe, r)
        for i in range(5):  # propeller blades
            for s in (1, -1):
                q = parts.box((-.54, s * .30, .02), (.006, .030, .20), black, r, (i * math.pi / 5, 0, 0))
        sea._ball("dome", .075, glass, 4, r, (1.0, 0, -.10))
        parts.cylinder((.95, 0, -.10), .088, .07, steel, (0, math.pi / 2, 0), r)
        parts.box((.72, 0, -.34), (.42, .60, .03), frame, r)
        parts.box((.84, .0, -.27), (.22, .46, .12), parts.flat("rov_box", "70787C", .6), r)
        A.tube("tether", [(-.5, 0, .66), (-.8, .05, 1.2), (-1.5, .2, 2.4), (-2.2, .1, 4.5), (-2.6, .3, 9), (-2.8, .2, 16)], [.016] * 6, D.glow("rov_cable", "C07A22", .05), r, 8)

    def at(self, fr, loc, rot, power=90):
        A.key(self.root, fr, loc, rot)
        for li in self.lamps:
            li.energy = power
            li.keyframe_insert("energy", frame=fr)


# ------------------------------------------------------------------ the trench cut open; 1 unit = 1 km
def trench_floor(x, y=0.0):
    """Depth of the sea floor: a deep notch in a plain about 6 km down (illustration, slopes steepened)."""
    k = abs(x - .8 * math.sin(y * .25)) / 7.2
    base = -10.95 + 5.0 * min(1, k) ** 1.15 if k < 1 else -5.95
    return base + (.9 if x > 0 else .25) * max(0, min(1, (abs(x) - 5) / 5))


def _field(name):
    d = np.load(os.path.join(body.ASSETS, name + ".npz"))
    return d["z"], d["a"]


def _sheet(name, co, quads, material, **attrs):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", np.asarray(co, np.float32).ravel())
    me.loops.add(quads.size)
    me.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
    me.polygons.add(len(quads))
    me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.shade_smooth()
    for k, v in attrs.items():
        me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.asarray(v, np.float32).ravel())
    me.materials.append(material)
    return R._link(name, me)


def _quads(h, w):
    i = np.arange(h * w).reshape(h, w)
    return np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)


def _fac(g, name):
    n = g.N.new("ShaderNodeAttribute")
    n.attribute_name = name
    return n.outputs["Fac"]


def _blend(g, k, a, b):
    n = g.add("Mix")
    n.data_type = "RGBA"
    g.L.new(k, n.inputs[0])
    for i, v in ((6, a), (7, b)):
        if isinstance(v, str):
            n.inputs[i].default_value = (*c(v), 1)
        else:
            g.L.new(v, n.inputs[i])
    return n.outputs[2]


def trench():
    """The eroded sea floor, and the crust under it laid bare by the cut."""
    Z, flow = _field("trench")
    H, W = Z.shape
    x, y = np.linspace(-32, 32, W), np.linspace(0, 28, H)
    X, Y = np.meshgrid(x, y)
    m, g, b = R.surface("seabed", .92)
    geo = g.add("NewGeometry")
    nz = g.add("SeparateXYZ")
    g.L.new(geo.outputs["Normal"], nz.inputs[0])
    co = geo.outputs["Position"]
    flat = g.map(g.math("ADD", nz.outputs[2], g.math("MULTIPLY", g.math("SUBTRACT", g.noise(co, 1.6, 8, .7), .5), .5)), .62, .92)
    rock = g.ramp(g.noise(co, 1.1, 9, .7), [(.28, c("2E2A2A")), (.5, c("57504B")), (.74, c("7D7268"))])
    ooze = g.ramp(g.noise(co, .7, 8, .65), [(.3, c("8C8271")), (.7, c("B4A88F"))])
    g.L.new(_blend(g, flat, rock, ooze), b.inputs["Base Color"])
    g.L.new(g.bump(g.noise(co, 5, 9, .72), .9, .16), b.inputs["Normal"])
    _sheet("trench", np.stack([X, Y, Z], -1).reshape(-1, 3), _quads(H, W), m, flow=flow)
    # the cut: layers follow the sea floor and bend down with it
    rows = 190
    top = Z[0]
    smooth = np.convolve(np.pad(top, 30, mode="edge"), np.ones(61) / 61, "valid")
    u = np.linspace(0, 1, rows) ** 1.6
    zz = top[None] + (-36 - top[None]) * u[:, None]
    deep = np.maximum(0, smooth[None] - zz) * 1.0
    yy = np.zeros_like(zz)
    for i in range(rows):
        for j in range(W):
            p = V((x[j], 0, zz[i, j]))
            yy[i, j] = -(.16 * noise.ridged_multi_fractal(p * .55, .9, 2.1, 5, .9, 2) + .05 * noise.noise(p * 2.6)) * min(1, i / 5)
    f, g, b = R.surface("crust", .95)
    co = g.add("NewGeometry").outputs["Position"]
    d = _fac(g, "deep")
    wob = g.math("MULTIPLY", g.math("SUBTRACT", g.noise(co, .55, 7, .6), .5), 1.5)
    dd = g.math("ADD", d, wob)
    col = g.ramp(g.map(dd, 0, 16), [(0, c("A69880")), (.035, c("8A7B66")), (.05, c("4A423D")), (.20, c("5C5048")), (.34, c("41393A")), (.52, c("332C31")), (.75, c("3E2A2A")), (1, c("4A2822"))])
    beds = g.map(g.math("SINE", g.math("MULTIPLY", g.math("ADD", dd, g.math("MULTIPLY", g.noise(co, 2.2, 6), .5)), 7.5)), -1, 1, .72, 1.14)
    stretch = g.vmath("MULTIPLY", co, (1.0, 1.0, .42))
    crack = g.map(g.voronoi(g.vmath("ADD", stretch, g.vmath("MULTIPLY", co, (.15, 0, .25))), .55, "DISTANCE_TO_EDGE"), 0, .030, .72, 1)
    grit = g.map(g.noise(co, 6, 9, .75), .3, .7, .62, 1.3)
    sc = g.N.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    g.L.new(col, sc.inputs[0])
    g.L.new(g.math("MULTIPLY", g.math("MULTIPLY", beds, crack), grit), sc.inputs["Scale"])
    g.L.new(sc.outputs[0], b.inputs["Base Color"])
    g.L.new(g.bump(g.math("ADD", g.noise(co, 4.5, 9, .75), g.math("MULTIPLY", crack, .5)), 1.0, .20), b.inputs["Normal"])
    XX = np.broadcast_to(x, zz.shape)
    _sheet("crust", np.stack([XX, yy, zz], -1).reshape(-1, 3), _quads(rows, W)[:, ::-1], f, deep=deep)


def everest():
    """An eroded 8.8 km peak, foot at 0: three faces and ridges, tilted beds with a pale yellow band, snow where it can hold; torn rock underneath."""
    Z, flow = _field("everest")
    Z = Z * 8.85 / Z.max()
    N = Z.shape[0]
    q = np.linspace(-7.5, 7.5, N)
    X, Y = np.meshgrid(q, q)
    Rr = np.hypot(X, Y)
    m, g, b = R.surface("everest", .8)
    co = g.add("TexCoord").outputs["Object"]
    sep = g.add("SeparateXYZ")
    g.L.new(co, sep.inputs[0])
    nz = g.add("SeparateXYZ")
    g.L.new(g.add("NewGeometry").outputs["Normal"], nz.inputs[0])
    bed = g.math("ADD", sep.outputs[2], g.math("ADD", g.math("MULTIPLY", sep.outputs[0], .16), g.math("MULTIPLY", g.noise(co, .8, 6), .5)))
    stripes = g.map(g.math("SINE", g.math("ADD", g.math("MULTIPLY", bed, 9.0), g.math("MULTIPLY", g.noise(co, 2.6, 8, .7), 9.0))), -1, 1, .80, 1.12)
    rock = g.ramp(g.map(bed, 0, 9.4), [(0, c("4B4743")), (.35, c("5A534D")), (.62, c("3C3836")), (.805, c("45403C")), (.83, c("A08356")), (.865, c("A98C5E")), (.885, c("55504B")), (1, c("6B665F"))])
    grit = g.map(g.noise(co, 9, 9, .75), .3, .7, .6, 1.3)
    sc = g.N.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    g.L.new(rock, sc.inputs[0])
    g.L.new(g.math("MULTIPLY", stripes, grit), sc.inputs["Scale"])
    snow = g.map(g.math("ADD", _fac(g, "snow"), g.math("MULTIPLY", g.math("SUBTRACT", g.noise(co, 7, 9, .75), .5), 1.3)), .42, .58)
    g.L.new(_blend(g, snow, sc.outputs[0], "F1F5FA"), b.inputs["Base Color"])
    g.L.new(g.map(snow, 0, 1, .9, .55), b.inputs["Roughness"])
    g.L.new(g.bump(g.math("ADD", g.noise(co, 9, 9, .75), g.math("MULTIPLY", stripes, .25)), .9, .16), b.inputs["Normal"])
    keep = (Rr < 7.18) & (Y > -4.16)
    Qs = _quads(N, N)
    flatkeep = keep.ravel()
    Qs = Qs[flatkeep[Qs].all(1)]
    under = np.empty_like(Z)
    rim = np.clip((7.2 - Rr) / 7.2, 0, 1)
    for i in range(N):
        for j in range(N):
            if keep[i, j]:
                p = V((X[i, j], Y[i, j], 3))
                under[i, j] = -.10 - 2.3 * rim[i, j] ** .55 * (.62 + .30 * noise.ridged_multi_fractal(p * .55, .9, 2.1, 5, .9, 2)) - .12 * noise.noise(p * 3)
            else:
                under[i, j] = -.1
    n = N * N
    co1 = np.concatenate([np.stack([X, Y, Z], -1).reshape(-1, 3), np.stack([X, Y, under], -1).reshape(-1, 3)])
    e = np.concatenate([Qs[:, [0, 1]], Qs[:, [1, 2]], Qs[:, [2, 3]], Qs[:, [3, 0]]])
    key = np.sort(e, 1)[:, 0].astype(np.int64) * n + np.sort(e, 1)[:, 1]
    _, first, count = np.unique(key, return_index=True, return_counts=True)
    edge = e[first[count == 1]]
    side = np.stack([edge[:, 1], edge[:, 0], edge[:, 0] + n, edge[:, 1] + n], -1)
    allq = np.concatenate([Qs, Qs[:, ::-1] + n, side])
    used, inv = np.unique(allq, return_inverse=True)
    o = _sheet("everest", co1[used], inv.reshape(-1, 4), m, snow=np.concatenate([np.load(os.path.join(body.ASSETS, "everest.npz"))["snow"].ravel(), np.zeros(n)])[used])
    return o


def outside():
    """Sky and sea behind the cut, and the sheet of the sea surface. For the cut view only."""
    m, g, e, x = sea._emissive("nofog_back", False)
    sep = g.add("SeparateXYZ")
    g.L.new(g.add("NewGeometry").outputs["Position"], sep.inputs[0])
    z = g.map(sep.outputs[2], -24, 16)
    g.L.new(g.ramp(z, [(0, c("03202F")), (.45, c("0B5577")), (.598, c("2C9ABB")), (.602, c("CFE4EE")), (1, c("5E9CCB"))]), e.inputs[0])
    pos = g.vmath("MULTIPLY", g.add("NewGeometry").outputs["Position"], (.045, .045, .15))
    puff = g.math("MULTIPLY", g.map(g.noise(pos, 1.6, 9, .62), .50, .72), g.map(sep.outputs[2], .8, 6))
    g.L.new(_blend(g, puff, e.inputs[0].links[0].from_socket, "F4F7FA"), e.inputs[0])
    x.inputs[0].default_value = 1
    e.inputs[1].default_value = .8
    b = A.Build()
    b.grid(lambda u, v: (V((-60 + 120 * v, 42, -30 + 60 * u)), (1, 1, 1)), 2, 2, m)
    b.finish("backdrop").visible_shadow = False
    sheet, shift = parts.water("nofog_sheet", (90, 42), (0, 21, 0), "4FB4D0", wave=.5, alpha=.55)
    sheet.visible_shadow = False
    return shift
