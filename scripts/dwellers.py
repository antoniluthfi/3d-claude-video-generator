"""Animals of the deep: anglerfish, snailfish, lanternfish, jellyfish, a glowing colony, amphipods, sea cucumbers.

    a = Angler(0.9); a.at(frame, t, loc, yaw, pitch, gape=0..1); a.lure_at() is the glowing bait in world space
All face +X; size 1 is about 1 long.
"""
import math
import random

import bpy
from mathutils import Matrix, Vector as V, noise

import animals as A
import parts
import realism as R
import sea

TAU, c, mix, bump01, curve = math.tau, R.srgb, A.mix, A.bump01, A.curve


def glow(name, colour, strength):
    m = bpy.data.materials.get(name)
    return m or parts.flat(name, colour, 0.4, emit=strength)


def _merge(name, builds, parent):
    """builds: the same build in several poses. The first is the rest shape, the others become shape keys. Seams are welded."""
    b0, at, seen = builds[0], [], {}
    for i, p in enumerate(b0.v):
        k = tuple(round(x * 2e4) for q in builds for x in q.v[i])
        at.append(seen.setdefault(k, len(seen)))
    first = {}
    for i, k in enumerate(at):
        first.setdefault(k, i)
    order = [first[k] for k in range(len(seen))]
    faces, mats, uvs = [], [], []
    for f, mi in zip(b0.f, b0.mi):
        q = []
        for i in f:
            if at[i] not in [x[0] for x in q]:
                q.append((at[i], b0.uv[i]))
        if len(q) > 2:
            faces.append([x[0] for x in q])
            uvs += [x[1] for x in q]
            mats.append(mi)
    me = bpy.data.meshes.new(name)
    me.from_pydata([b0.v[i] for i in order], [], faces)
    for m in b0.mats:
        me.materials.append(m)
    me.color_attributes.new("Col", "FLOAT_COLOR", "POINT").data.foreach_set("color", [x for i in order for x in (*b0.col[i][:3], 1)])
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", [x for q in uvs for x in q])
    me.polygons.foreach_set("material_index", mats)
    me.shade_smooth()
    o = R._link(name, me, parent)
    o.shape_key_add(name="rest")
    keys = []
    for n, b in enumerate(builds[1:]):
        k = o.shape_key_add(name=f"k{n}")
        k.slider_min, k.slider_max = -1, 1.3
        k.data.foreach_set("co", [x for i in order for x in b.v[i]])
        keys.append(k)
    return o, keys


def hide(name, rough, coat, sss, scales):
    """Living skin from painted colour: scales = [(size, strength)] of bumps, plus pores, blotches and uneven wetness."""
    m, g, b = R.surface(name, rough)
    col = g.add("VertexColor")
    col.layer_name = "Col"
    co = g.add("TexCoord").outputs["Object"]
    blot = g.map(g.noise(co, 11, 7, .7), .3, .7, .55, 1.35)
    sc = g.N.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    g.L.new(col.outputs["Color"], sc.inputs[0])
    g.L.new(blot, sc.inputs["Scale"])
    g.L.new(sc.outputs[0], b.inputs["Base Color"])
    h = 0.0
    for size, k in scales:
        h = g.math("ADD", g.math("MULTIPLY", g.noise(co, size, 5, .65), k), h)
    pores = g.map(g.voronoi(co, scales[-1][0] * 1.6), 0, .5)
    g.L.new(g.bump(g.math("ADD", h, g.math("MULTIPLY", pores, .30)), .75, .012), b.inputs["Normal"])
    g.L.new(g.map(g.noise(co, 23, 5), .35, .65, rough - .12, rough + .18), b.inputs["Roughness"])
    b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value = coat, .18
    b.inputs["Subsurface Weight"].default_value, b.inputs["Subsurface Scale"].default_value = sss, .04
    return m


def setk(k, v, fr):
    k.value = v
    k.keyframe_insert("value", frame=fr)


class Angler:
    """A deep-sea anglerfish: round dark body, wide gape with glassy teeth, a rod with a glowing bait."""

    def __init__(self, size=1.0, seed=2):
        self.root = R._link("angler", None, scale=(size,) * 3)
        self.size = size
        skin_m = hide("angler_hide", .48, .22, .12, [(9, 1.0), (34, .8), (95, .45)])
        gum, tooth, film = A.painted("angler_gum", 0.55, 0.15, 30, 0.6), A.painted("angler_tooth", 0.16, 0.6, 50, 0.05, 0.6), A.rayed("angler_fin", 9.0, 0.45, 0.5)
        dark, mid, pale = c("241A1A"), c("6A4A42"), c("B08A78")
        rng = random.Random(seed)
        teeth = [(s, (i + rng.uniform(.2, .8)) / n, rng.uniform(.30, 1.1) * (1.25 if s < 0 else .9), rng.uniform(-.25, .25), row) for row, n in ((0, 14), (1, 11)) for s in (1, -1) for i in range(n)]
        spines = [(rng.random(), rng.uniform(.24, .86), rng.uniform(.012, .030)) for _ in range(150)]

        def build(gape, wave):
            b = A.Build()

            def lip(v):
                """The rim of the mouth; v 0..1 runs upper jaw left to right, then lower jaw back."""
                a = TAU * v
                y, z = math.cos(a), math.sin(a)
                up = max(0, z) ** .8
                lo = max(0, -z) ** .8
                x = .36 + .10 * up - .02 * up * gape + lo * (.16 - .10 * gape)
                return V((x, .255 * y * (1 + .05 * gape), .075 + up * (.035 + .15 * gape) - lo * (.03 + .34 * gape) + .05 * (1 - abs(z))))

            def bend(p):
                if p.x < .1:
                    k = .1 - p.x
                    p = p + V((0, wave * .55 * k ** 1.6, 0))
                return p

            def skin(u, v):
                a = TAU * v
                y, z = math.cos(a), math.sin(a)
                s = u ** 1.1
                cheek = bump01(u, .30, .07) * bump01(z, -.25, .45)  # the jaw joint and its muscle
                gill = bump01(u, .47 + .05 * z, .016) * (abs(z) < .55)
                hi, lo, w = (curve(t, s) for t in ([.12, .30, .385, .39, .34, .26, .17, .105, .075, .065], [.10, .30, .40, .42, .37, .27, .165, .095, .068, .060], [.255, .34, .355, .33, .275, .205, .135, .08, .05, .035]))
                x = .40 - .98 * s
                p = V((x, w * y, (hi if z > 0 else lo) * z - .02))
                k = max(0, 1 - u / .22)
                k = k * k * (3 - 2 * k)
                p = p.lerp(lip(v), k)
                if z < 0:  # the lower jaw drops with the gape
                    p.z -= .12 * gape * max(0, 1 - u / .45) * -z * (1 - k)
                n = noise.fractal(V((x * 6, y * 3, z * 3)) + V((seed, 0, 0)), .8, 2, 5)
                lump = noise.noise(V((x * 26, y * 9, z * 9))) * .011 + .016 * n * (1 - k)
                p += V((0, y, z)) * lump
                wart = max(0, noise.noise(V((x * 15 + 7, y * 7, z * 7))) - .38) * .09 * (1 - k)
                p += V((0, y, z)) * (wart * .6 + .030 * cheek - .022 * gill - .010 * bump01(math.sin(u * 46 + 2 * z), 1, .25) * max(0, 1 - u / .30) * (1 - k))  # folds round the mouth
                col = mix(mid, dark, .5 + n * .9 + .35 * z)
                col = mix(col, pale, wart * 14 + .35 * k * (.5 + n))
                line = bump01(noise.noise(V((x * 9 + 3, a * 1.3, 0))), 0, .05) * .35
                return bend(p), mix(mix(col, dark, line), (.006, .003, .003), .8 * gill)
            b.grid(skin, 150, 120, skin_m)
            for (v, u, big) in spines:  # small thorns
                p0, col = skin(u, v)
                out = (p0 - V((p0.x + .02, 0, -.02))).normalized()
                side = out.orthogonal().normalized()
                b.grid(lambda q, w, p0=p0, out=out, side=side, big=big, col=col: (p0 + out * big * (q - .15) + V((-.5 * big * q * q, 0, 0)) + (side * math.cos(TAU * w) + out.cross(side) * math.sin(TAU * w)) * big * .22 * (1 - q) ** 1.5, mix(col, pale, q * .7)), 4, 6, skin_m)

            def throat(u, v):
                p = lip(v)
                deep = V((.02, 0, .02 - .05 * gape))
                q = p.lerp(deep + (p - V((.4, 0, .05 - .05 * gape))) * .75 * (1 - u), u ** .8)
                return q, mix(mix(c("5A2422"), c("3A1214"), u * 2), (.002, .001, .001), (u - .35) * 2.2)
            b.grid(throat, 20, 72, gum)
            for s, at, long, lean, row in teeth:  # long curved needles, uneven, in two rows
                v = (at * .5) if s > 0 else (.5 + at * .5)
                if min(at, 1 - at) < .04:
                    continue
                base = lip(v) + V((-.022 - .03 * row, 0, 0))
                mouth = V((base.x - .05, 0, .06 - .08 * gape))
                size_ = (.145 if row == 0 else .09) * long * (.55 + .45 * math.sin(math.pi * at))
                inward = (mouth - base).normalized()
                d = (V((.10, lean * .3, -s)) + inward * .22).normalized()
                side = d.cross(V((0, 1, 0))).normalized()

                def fang(u, w, base=base, d=d, side=side, size_=size_):
                    a = TAU * w
                    r = .0092 * (1 - u) ** .7 * (.55 + long * .5) + .0003
                    p = base + d * size_ * u - side * 0 + V((-.30 * size_ * u * u, 0, 0))
                    p += side * r * math.cos(a) + V((0, 1, 0)) * r * math.sin(a)
                    return p, mix(c("5A3E34"), mix(c("B9A88C"), c("E6E4D6"), u * 1.4), u * 3.0)
                b.grid(fang, 7, 7, tooth)
            for g in (1, -1):  # small cloudy eyes, set high
                def iris(d, g=g):
                    f = d.y * g * .8 + d.x * .5
                    return (.001, .002, .003) if f > .66 else mix(c("5E7A78"), c("1A2422"), (.66 - f) * 2.5) if f > .36 else (.01, .008, .008)
                b.ball((.225, g * .268, .205), (.029, .024, .029), A.painted("fish_eye", .06, 1.0, 60, 0), iris, 16)

                def lid(u, w, g=g):
                    a = TAU * w
                    r = .030 + .016 * u
                    return V((.225 + r * math.cos(a) + .006, g * (.276 - .030 * u), .205 + r * math.sin(a))), mix(mid, dark, .3 + .5 * u)
                b.grid(lid, 5, 24, skin_m)

            def fin(root_a, root_b, tip, curl=.0):
                def at(u, v):
                    r = V(root_a).lerp(V(root_b), u)
                    p = r.lerp(V(tip(u)), v) + V((0, curl * math.sin(u * 8 + v * 3) * v, 0))
                    return bend(p), mix(mid, dark, v * .6)
                b.grid(at, 36, 8, film)
            tail = lambda u: (-.57 - .25 * math.cos(math.radians(52) * (1 - 2 * u)), 0, -.01 + .26 * math.sin(math.radians(52) * (1 - 2 * u)))
            fin((-.55, 0, .05), (-.55, 0, -.07), tail, .016)
            fin((-.28, 0, .17), (-.46, 0, .085), lambda u: (-.38 - .2 * u, 0, .34 - .1 * u), .014)
            fin((-.28, 0, -.19), (-.46, 0, -.10), lambda u: (-.38 - .2 * u, 0, -.35 + .1 * u), .014)
            for g in (1, -1):
                fin((-.07, g * .29, -.02), (-.09, g * .285, -.12), lambda u, g=g: (-.22 - .03 * u, g * (.42 - .03 * u), .03 - .2 * u))
            return b
        self.body, self.keys = _merge("anglerbody", [build(0, 0), build(1, 0), build(0, .8)], self.root)
        # the rod: joints that lag behind, and the bait
        self.rod, parent, at = [], self.root, V((.27, 0, .335))
        rodskin = A.painted("angler_rod", .4, .3, 60, .3)
        for i, l in enumerate([.078] * 8):
            j = R._link("rod", None, parent, at)
            b = A.Build()
            r0, r1 = .0165 - .0013 * i, .0152 - .0013 * i
            b.grid(lambda u, v: (V((l * u, (r0 + (r1 - r0) * u) * math.cos(TAU * v), (r0 + (r1 - r0) * u) * math.sin(TAU * v))), mix(mid, pale, u * .1 + .1 * i)), 6, 10, rodskin)
            b.ball((0, 0, 0), (r0, r0, r0), rodskin, lambda d, i=i: mix(mid, pale, .1 * i), 10)
            b.finish("rod", j)
            self.rod.append(j)
            parent, at = j, V((l, 0, 0))
        tip = R._link("bait", None, parent, at)
        self.bait = tip
        b = A.Build()
        gm = bpy.data.materials.get("bait_glow")
        if not gm:  # a cloudy bulb: bright in the middle, veined and darker towards its rim
            gm, gg, gb = R.surface("bait_glow", .25)
            gb.inputs["Base Color"].default_value = (*c("2C6E80"), 1)
            face = gg.add("LayerWeight", Blend=.45).outputs["Facing"]
            cloud = gg.map(gg.noise(gg.add("TexCoord").outputs["Object"], 75, 5, .7), .36, .62, .35, 1.25)
            gg.L.new(gg.ramp(face, [(0, c("E9FFFF")), (.45, c("7FEFFF")), (1, c("1C86B4"))]), gb.inputs["Emission Color"])
            gg.L.new(gg.math("MULTIPLY", cloud, gg.map(face, 0, 1, 6.5, .8)), gb.inputs["Emission Strength"])
            gb.inputs["Coat Weight"].default_value = .8
        b.ball((.035, 0, 0), (.042, .033, .033), gm, lambda d: (1, 1, 1), 18)
        b.ball((.006, 0, 0), (.022, .026, .026), rodskin, lambda d: mix(mid, dark, .5 + .5 * d.x), 12)  # the collar of skin that holds it
        b.finish("bait", tip)
        strands = glow("bait_thread", "3FB6D8", 1.2)
        for i in range(7):
            a = i * TAU / 7
            A.tube("thread", [(.05, 0, 0), (.09 + .02 * (i % 3), .03 * math.cos(a), .03 * math.sin(a)), (.13 + .03 * (i % 2), .05 * math.cos(a + .5), .05 * math.sin(a + .5) - .02)], [.0045, .003, .001], strands, tip, 5)
        self.halo, self.halo_power = sea.halo("bait", "5FD8F4", .34, tip, (.035, 0, 0), 1.0)
        li = bpy.data.lights.new("baitlight", "POINT")
        li.color, li.shadow_soft_size, li.energy = (.45, .92, 1.0), .03 * size, 5
        self.light = R._link("baitlight", li, tip, (.035, 0, .0))

    def at(self, fr, t, loc, yaw=0.0, pitch=0.0, roll=0.0, gape=0.0, power=5.0, wag=3.2, droop=0.0):
        A.key(self.root, fr, loc, (roll, pitch, yaw))
        setk(self.keys[0], gape, fr)
        setk(self.keys[1], .8 * math.sin(t * wag), fr)
        for i, j in enumerate(self.rod):
            base = (-66 if i == 0 else 8 + 3.2 * i) + droop * 4.6
            j.rotation_euler = (.05 * math.sin(t * 1.9 - i * .35) * (1 + i * .25), math.radians(base) + .035 * math.sin(t * 2.6 - i * .4), .045 * math.sin(t * 1.4 - i * .3) * (1 + i * .25))
            j.keyframe_insert("rotation_euler", frame=fr)
        flick = 1 + .10 * math.sin(t * 7.3) + .06 * math.sin(t * 17)
        self.light.data.energy = power * flick
        self.light.data.keyframe_insert("energy", frame=fr)

    def lure_at(self):
        bpy.context.view_layer.update()
        return self.bait.matrix_world @ V((.035, 0, 0))


class Snailfish:
    """Pale pink, soft, scaleless, like a big tadpole: round head, thin ribbon tail with one long fin."""

    def __init__(self, size=.25, seed=0):
        self.root = R._link("snailfish", None, scale=(size,) * 3)
        flesh = hide("snail_flesh", .42, .30, .5, [(7, 1.0), (30, .35), (120, .15)])
        film = A.rayed("snail_fin", 46.0, .34, .14)
        pink, white, deep = c("D9A6A0"), c("F0DAD4"), c("A8605E")

        def build(f):
            b = A.Build()

            def bend(p):
                k = max(0, .28 - p.x)
                return p + V((0, f * (.015 * k + .15 * k ** 1.7), 0)) if not isinstance(f, tuple) else p + V((0, (.01 + .16 * k ** 1.6) * f[0](k * 7.2), 0))

            def skin(u, v):
                a = TAU * v - math.pi / 2
                y, z = math.cos(a), math.sin(a)
                s = u ** 1.15
                hi = curve([.075, .105, .125, .128, .115, .09, .062, .042, .027, .016, .006], s)
                lo = curve([.07, .10, .12, .135, .125, .09, .058, .038, .025, .015, .006], s)
                w = curve([.095, .125, .14, .138, .115, .08, .05, .03, .018, .010, .004], s)
                front = min(1, u * 9) ** .5
                p = V((.5 - s, w * y * front, (hi if z > 0 else lo) * z * front))
                n = noise.fractal(p * 7 + V((seed, 0, 0)), .8, 2, 4)
                mouth = bump01(z, -.28 + .25 * abs(y), .07) * (s < .05) * (1 - s / .05)
                p.x -= .020 * mouth
                brow = bump01(s, .10, .05) * bump01(abs(y), .8, .25) * (z > 0)
                p += V((0, y, z)) * (.008 * brow + .004 * n - .006 * bump01(s, .235 + .03 * z, .010) * (abs(y) > .5))
                col = mix(pink, white, .5 + .7 * n - .2 * z)
                col = mix(col, deep, .55 * bump01(s, .2, .06) * (z < .3) + .45 * bump01(s, .31, .10) * max(0, -z + .2))  # liver and gills show through
                col = mix(col, (.10, .03, .03), .85 * mouth)
                col = mix(col, deep, .22 * max(0, math.sin(s * 130 - abs(z) * 7)) * (s > .36) * (s < .92))  # muscle bands under thin skin
                return bend(p), tuple(max(0, q * (1 + .25 * noise.noise(p * 40))) for q in col)
            b.grid(skin, 130, 56, flesh)
            for g in (1, -1):
                b.ball(bend(V((.385, g * .112, .052))), (.0135, .010, .0135), A.painted("fish_eye", .06, 1.0, 60, 0), lambda d, g=g: (.003, .003, .004) if d.y * g > .45 else c("7C5A58"), 14)

                def pec(u, v, g=g):
                    r = V((.235 - .10 * u, g * .125, -.015 - .075 * u))
                    t = V((.13 - .17 * u, g * (.27 - .07 * u), -.05 - .13 * u + .03 * math.sin(u * 9)))
                    return bend(r.lerp(t, v)), mix(white, pink, v)
                b.grid(pec, 30, 8, film)

            for sgn, h in ((1, [.0, .05, .075, .075, .065, .05, .03]), (-1, [.0, .045, .07, .07, .06, .045, .03])):
                def ribbon(u, v, sgn=sgn, h=h):
                    s = .34 + .66 * u
                    x = .5 - s
                    edge = curve([.128, .115, .09, .062, .042, .027, .016, .006], (s - .30) / .70) * .96 if sgn > 0 else curve([.135, .125, .09, .058, .038, .025, .015, .006], (s - .30) / .70) * .96
                    return bend(V((x - .05 * v, 0, sgn * (edge + curve(h, u) * v)))), mix(white, pink, v)
                b.grid(ribbon, 60, 6, film)
            return b
        self.body, self.keys = _merge("snailbody", [build(0), build((math.sin,)), build((math.cos,))], self.root)

    def at(self, fr, t, loc, yaw=0.0, pitch=0.0, roll=0.0, beat=7.0):
        A.key(self.root, fr, loc, (roll, pitch, yaw))
        setk(self.keys[0], math.cos(t * beat), fr)
        setk(self.keys[1], -math.sin(t * beat), fr)


A.FISH["scad"] = dict(back="1F3E50", side="9FB4BC", belly="DDE8EA", fin="6F8288", tall=.78, fork=1.0, stripe=0.0, bands=0)
A.FISH["lantern"] = dict(back="0A1016", side="2A3A46", belly="3C4A54", fin="26323A", tall=.95, fork=.9, stripe=0.0, bands=0)


def lanternfish(size, seed=0):
    f = A.Fish(size, "lantern", seed)
    m = glow("photophore", "6FD0FF", 7.0)
    for g in (1, -1):
        for i in range(11):
            u = .12 + .07 * i
            s = u
            w = curve(A.WIDE, s) * .62
            h = -curve(A.LOW, s) * .95 * .80
            sea._ball("dot", .0105 - .0004 * i, m, 1, f.root, (.5 - .86 * s, g * w, h))
    return f


class Jelly:
    """A glowing jellyfish; pulses."""

    def __init__(self, size=.4, colour="58B8FF", seed=0):
        self.root = R._link("jelly", None, scale=(size,) * 3)
        rng = random.Random(seed)
        self.colour = colour
        name = "jelly_" + colour
        m = bpy.data.materials.get(name)
        if not m:
            m, g, e, x = sea._emissive(name, True)
            f = g.add("LayerWeight", Blend=.4).outputs["Facing"]
            sep = g.add("SeparateXYZ")
            g.L.new(g.add("TexCoord").outputs["UV"], sep.inputs[0])
            n = g.noise(g.add("TexCoord").outputs["Object"], 9, 5)
            ribs = g.math("MULTIPLY", g.map(g.math("SINE", g.math("ADD", g.math("MULTIPLY", sep.outputs[1], TAU * 16), g.math("MULTIPLY", n, 1.6))), .86, 1.0), g.map(n, .35, .65, .35, 1.0))
            e.inputs[0].default_value = (*c(colour), 1)
            g.L.new(g.math("ADD", .42, g.math("ADD", g.math("MULTIPLY", ribs, .8), g.math("MULTIPLY", g.map(n, .4, .7), .5))), e.inputs[1])
            g.L.new(g.math("ADD", g.math("ADD", .07, g.math("MULTIPLY", g.math("POWER", f, 2.4), .75)), g.math("ADD", g.math("MULTIPLY", ribs, .22), g.math("MULTIPLY", g.map(n, .45, .7), .12))), x.inputs[0])

        def bell(k):
            b = A.Build()

            def at(u, v):
                a = TAU * v
                r = curve([0, .20, .36, .46, .50, .49, .45], u) * (1 - .24 * k * u)
                z = curve([.36, .34, .27, .15, .02, -.08, -.12], u) + .07 * k * (1 - u)
                r *= 1 + .05 * math.cos(a * 16) * max(0, u - .7) / .3
                return V((r * math.cos(a), r * math.sin(a), z)), (1, 1, 1)
            b.grid(at, 26, 96, m)
            b.grid(lambda u, v: ((lambda p: V((p.x * .62, p.y * .62, p.z * .55 + .05)))(at(u * .8, v)[0]), (1, 1, 1)), 14, 48, m)  # the under-bell
            for i in range(4):  # organs: four curled pouches
                a = i * TAU / 4 + .4
                b.grid(lambda u, v, a=a: (V((.15 * math.cos(a), .15 * math.sin(a), .16 + .04 * k)) + V((math.cos(a + 4.4 * (u - .5)), math.sin(a + 4.4 * (u - .5)), 0)) * .075 + V((math.cos(TAU * v) * math.cos(a), math.cos(TAU * v) * math.sin(a), math.sin(TAU * v))) * .020 * math.sin(math.pi * min(1, u + .02)), (1, 1, 1)), 20, 8, m)
            return b
        o, self.keys = _merge("bell", [bell(0), bell(1)], self.root)
        o.visible_shadow = False
        for i in range(4):  # frilled arms under the mouth
            a = i * TAU / 4 + rng.uniform(-.2, .2)
            b = A.Build()

            def frill(u, v, a=a, i=i):
                w = (.085 * (1 - u) ** .7 + .012) * (v - .5) * 2
                fold = .030 * math.sin(u * 34 + i * 2 + v * 5) * abs(v - .5) * 2 * (1 - .5 * u)
                mid = V((.07 * math.cos(a) * (1 + u) + .06 * math.sin(u * 5 + i), .07 * math.sin(a) * (1 + u) + .06 * math.cos(u * 4 + i), .08 - 1.0 * u))
                return mid + V((-math.sin(a), math.cos(a), 0)) * w + V((math.cos(a), math.sin(a), 0)) * fold, (1, 1, 1)
            b.grid(frill, 60, 8, m)
            b.finish("frill", self.root).visible_shadow = False
        self.arms = []
        for i in range(18):
            a = i * TAU / 18 + rng.uniform(-.1, .1)
            long = rng.uniform(.7, 1.5) if i % 3 else rng.uniform(.5, .7)
            r = .44 if i % 3 else .12
            pts = [(r * math.cos(a) + .05 * math.sin(k * 1.1 + i), r * math.sin(a) + .05 * math.cos(k * .9 + i), -.1 - long * k / 7) for k in range(8)]
            A.tube("arm", pts, [(.006 if i % 3 else .03) * (1 - k / 8.5) for k in range(8)], m, self.root, 6).visible_shadow = False

    def at(self, fr, t, loc, tilt=(0, 0, 0), beat=2.6):
        A.key(self.root, fr, loc, tilt)
        setk(self.keys[0], max(0, math.sin(t * beat)) ** 1.5, fr)


def colony(points, n=70, size=.03, colour="6FE8FF", seed=1):
    """A siphonophore: a long glowing chain through `points`."""
    rng = random.Random(seed)
    root = R._link("colony", None)
    m, thread = glow("colony_" + colour, colour, 3.2), glow("colony_thread", "2A6C88", .8)
    pts = [V(curve([p[i] for p in points], k / n) for i in range(3)) for k in range(n + 1)]
    A.tube("thread", pts, [size * .16] * (n + 1), thread, root, 6)
    for i, p in enumerate(pts):
        s = size * (.35 + .65 * abs(math.sin(i * .9))) * rng.uniform(.7, 1.1)
        sea._ball("bead", s, m, 2, root, p).scale = (.7, .7, 1.2)
        for _ in range(2):
            q = V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(-.5, .8))) * size * 2.2
            A.tube("hair", [p, p + q * .6, p + q + V((0, 0, -size * 2))], [size * .07, size * .05, size * .02], thread, root, 4)
    return root


class Amphipod:
    """A pale shrimp-like scavenger, curved and plated."""

    def __init__(self, size=.05, seed=0):
        self.root = R._link("amphipod", None, scale=(size,) * 3)
        shell = hide("amphi_shell", .30, .5, .5, [(12, .22), (50, .06)])
        rng = random.Random(seed)
        a0, b0 = c("EAD9C4"), c("C79A7C")
        spine = lambda s: V((.48 - .9 * s, 0, .16 * math.sin(math.pi * min(1, s * 1.05)) ** .8 - .25 * max(0, s - .7) ** 1.2))

        def build(f):
            b = A.Build()

            def at(u, v):
                a = TAU * v
                seg = (u * 11) % 1
                r = curve([.045, .085, .105, .11, .10, .08, .055, .02], u) * (1 + .09 * seg)
                p = spine(u) + V((0, .72 * r * math.cos(a), r * 1.15 * math.sin(a)))
                return p, mix(mix(a0, b0, .25 + .5 * (seg > .85) + .3 * noise.noise(p * 9)), (.5, .18, .1), .5 * bump01(u, .3, .1) * (math.sin(a) < 0))
            b.grid(at, 88, 20, shell)
            for g in (1, -1):
                b.ball(tuple(spine(.03) + V((0, g * .04, .02))), (.014, .01, .018), A.painted("fish_eye", .06, 1, 60, 0), lambda d: (.25, .03, .02), 8)
                for i in range(11):
                    s = .12 + .07 * i
                    p = spine(s) + V((0, g * .05, -.06))
                    sw = .07 * math.sin(f * TAU + i * .8)
                    q = p + V((.05 * (i < 6) - .05 * (i >= 6) + sw, g * .07, -.11))
                    e = q + V((.05 * (1 if i < 6 else -1) + sw, g * .02, -.09 * (1 if i < 7 else .4)))
                    tip = e + V((.030 * (1 if i < 6 else -1), -g * .012, -.018))

                    def leg(u, v, q0=p, q1=q, q2=e, q3=tip, i=i):  # one tapering leg with knobbly joints
                        m = V([curve([w[k] for w in (q0, q1, q2, q3)], u) for k in range(3)])
                        d = (q2 - q0).normalized()
                        side = d.cross(V((0, 1, 0))).normalized()
                        r = .0125 * (1 - u) ** .8 * (1 + .35 * bump01(u, .33, .05) + .3 * bump01(u, .66, .05)) + .001
                        return m + side * r * math.cos(TAU * v) + d.cross(side) * r * math.sin(TAU * v), mix(a0, b0, .25 + .5 * u)
                    b.grid(leg, 14, 7, shell)
                    if i < 7:  # side plates
                        b.grid(lambda u, v, p=p, g=g, i=i: (p + V((.040 * (v - .5) * (1 - .35 * u * u), g * (.018 + .012 * math.sin(math.pi * v)), .035 - .105 * u * (1 - 1.2 * (v - .5) ** 2))), mix(a0, b0, .2 + .5 * u)), 5, 6, shell)
                h = spine(.02)
                for lift, l in ((.10, .36), (-.02, .24)):
                    b.grid(lambda u, v, l=l, lift=lift, g=g, h=h: (h + V((l * u, g * (.02 + .12 * u), lift * math.sin(u * 2.4))) + V((0, math.cos(TAU * v), math.sin(TAU * v))) * .007 * (1 - u * .8), b0), 8, 5, shell)
            return b
        self.body, self.keys = _merge("amphibody", [build(0), build(.25)], self.root)
        self.ph = rng.uniform(0, 6)

    def at(self, fr, t, loc, yaw, pitch=0.0):
        A.key(self.root, fr, loc, (0, pitch, yaw))
        setk(self.keys[0], math.sin(t * 24 + self.ph), fr)


def cucumber(loc, size, yaw, seed=0):
    """A pale see-through sea cucumber grazing the mud, with stubby feet."""
    flesh = hide("cuke_flesh", .28, .6, .6, [(9, .7), (40, .4)])
    b = A.Build()
    a0, b0 = c("BFA9A6"), c("77606A")

    def at(u, v):
        a = TAU * v
        r = curve([.02, .10, .125, .135, .13, .125, .10, .02], u)
        p = V((.5 - u, r * 1.15 * math.cos(a), .10 + r * math.sin(a) * (1 if math.sin(a) > 0 else .65)))
        n = noise.noise(p * 12 + V((seed, 0, 0)))
        return p + V((0, math.cos(a), math.sin(a))) * .012 * n, mix(a0, b0, .35 + .5 * n + .35 * bump01(math.cos(a), 0, .25))
    b.grid(at, 50, 28, flesh)
    for g in (1, -1):
        for i in range(9):
            x = .36 - .09 * i
            b.ball((x, g * .115, .02), (.018, .018, .04), flesh, lambda d: a0, 8)
        for i in range(4):
            x = .25 - .16 * i
            b.grid(lambda u, v, x=x, g=g: (V((x - .05 * u + .012 * (1 - u) * math.cos(TAU * v), g * (.06 + .05 * u) + .012 * (1 - u) * math.sin(TAU * v), .2 + .11 * u)), mix(a0, b0, u)), 8, 8, flesh)
    o = b.finish("cucumber")
    o.location, o.rotation_euler, o.scale = loc, (0, 0, yaw), (size,) * 3
    return o
