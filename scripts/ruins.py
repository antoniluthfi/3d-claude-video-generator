"""Big abandoned structures: crumbling concrete blocks and a nuclear plant whose dome can melt through.

    ruin(x, y, width, height, rng); city.flush()             # front faces -Y; flush once after the last one
    p = PowerStation(rng); p.key(frame, t, heat)             # heat 0..1: cracks spread and glow; call every frame
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector as V  # noqa: E402
import car  # noqa: E402
import city  # noqa: E402
import fauna  # noqa: E402
import flora  # noqa: E402
import realism as R  # noqa: E402
from parts import box, cylinder, flat, lamp, lathe, line  # noqa: E402

TAU = math.tau


def ruin(x, y, w, h, rng, depth=5.0, ivy=30, floor=3.0, bay=2.6):
    """A concrete frame with floors, columns and some walls left; the top has crumbled. Call city.flush() later."""
    conc = [R.mottled(f"ruinconc{i}", R.srgb(a), R.srgb(b), .5, bump=.6) for i, (a, b) in enumerate((("4E4B44", "8F8A7E"), ("5A544A", "A39A88")))]
    dark = flat("ruindark", "0B0D0E", .9)
    m = rng.choice(conc)
    bays, floors = max(2, int(w / bay)), max(1, int(h / floor))
    bw = w / bays
    tops = []
    level = floors * rng.uniform(.7, 1)
    for i in range(bays):
        level = max(1, min(floors, level + rng.uniform(-1.6, 1.3)))
        tops.append(int(level))
    front = y - depth / 2
    for i, top in enumerate(tops):
        cx = x - w / 2 + (i + .5) * bw
        city.cube((cx, y + .4, top * floor / 2 - .2), (bw - .3, depth - 1.2, top * floor - .4), dark)
        for j in range(top + 1):
            city.cube((cx, y, j * floor), (bw + .02, depth + rng.uniform(-.2, .25), .28), m, None, (rng.uniform(-.03, .03) if j == top else 0, rng.uniform(-.12, .12) if j == top else 0, 0))
            if j == top:
                break
            z = j * floor + floor / 2
            for sx in (-.5, .5):
                city.cube((cx + sx * bw, front + .2, z), (.34, .4, floor), m)
            if rng.random() < .62:
                city.cube((cx, front + .22, z - floor * .33), (bw, .18, floor * .34), m)
                city.cube((cx, front + .22, z + floor * .38), (bw, .18, floor * .24), m)
                if rng.random() < .6:
                    city.cube((cx + bw * .3, front + .22, z), (bw * .35, .18, floor), m)
        for _ in range(3):  # bent bars at the broken edge
            px = cx + rng.uniform(-.5, .5) * bw
            city.rod((px, front + .3, top * floor), (px + rng.uniform(-.4, .4), front + rng.uniform(-.3, .3), top * floor + rng.uniform(.5, 1.3)), .05, dark)
    for k in range(ivy):
        i = rng.randrange(bays)
        z = rng.random() ** 1.4 * tops[i] * floor
        R.leaves((x - w / 2 + (i + rng.random()) * bw, front - .1, z), rng.uniform(.5, 1.1), 260, .2, seed=k)


class PowerStation:
    """Reactor building, vent stack, halls, two cooling towers, fence, sign, one abandoned car. Front faces -Y.

    Made for dusk: R.sky("16233C", "C9714C", 0.22) and a low warm sun. Good camera: position (4, -20, 2.6), aim (0.3, 9, 8.2), lens 31.
    """

    def __init__(self, rng=None):
        rng = rng or random.Random(7)
        ground = R.mottled("field7", R.srgb("20281A"), R.srgb("4A4C34"), 0.25, bump=0.5)
        box((0, 60, -0.5), (260, 200, 1), ground)
        road = R.mottled("road7", R.srgb("1D1F22"), R.srgb("3A3C3E"), 0.8, rough=0.5, bump=0.3)
        box((1.5, -8, 0.02), (7, 26, 0.05), road)
        box((0, 6, 0.03), (44, 26, 0.05), R.mottled("apron7", R.srgb("3E3E3A"), R.srgb("6A675E"), 0.4, bump=0.3))
        conc = R.mottled("conc7", R.srgb("5F5C55"), R.srgb("A8A294"), 0.35, bump=0.5)
        seam = R.mottled("seam7", R.srgb("4A4842"), R.srgb("7C776C"), 0.7, bump=0.3)
        steel = R.mottled("steel7", R.srgb("3C2A20"), R.srgb("7D8488"), 0.9, rough=0.5, bump=0.3)
        dark = flat("dark7", "0C0F12", 0.25, 0.3)
        # reactor building: shell, ring seams, buttresses, dome with glowing cracks
        hot = R.mottled("hotshell7", R.srgb("625F58"), R.srgb("B0AA9C"), 0.36, bump=0.5)
        g = R.Nodes(hot.node_tree)
        p = g.N["Principled BSDF"]
        self.melt = g.N.new("ShaderNodeValue")
        co = g.add("TexCoord").outputs["Object"]
        warp = g.vmath("ADD", co, g.vmath("MULTIPLY", g.add("TexNoise", Vector=co, Scale=0.9, Detail=6).outputs["Color"], (1.6, 1.6, 1.6)))
        cells = g.add("TexVoronoi", Vector=warp, Scale=0.42)
        cells.feature = "DISTANCE_TO_EDGE"
        far = g.N.new("ShaderNodeVectorMath")
        far.operation = "DISTANCE"
        g.L.new(co, far.inputs[0])
        far.inputs[1].default_value = (1.0, -4.3, 13.0)
        spread = g.math("SUBTRACT", 1.0, g.math("DIVIDE", far.outputs["Value"], self.melt.outputs[0]))
        inside = g.map(spread, 0.0, 0.7)
        crack = g.math("MULTIPLY", g.map(cells.outputs["Distance"], 0.006, 0.03, 1.0, 0.0), inside)
        haze = g.math("MULTIPLY", g.map(cells.outputs["Distance"], 0.0, 0.3, 0.16, 0.0), inside)
        p.inputs["Emission Color"].default_value = (1.0, 0.13, 0.012, 1)
        g.L.new(g.math("MULTIPLY", g.math("ADD", crack, haze), 4.2), p.inputs["Emission Strength"])
        r, h = 5.0, 10.5
        shell = [(r, 0), (r, h / 2), (r, h)] + [(r * math.cos(a), h + 4.6 * math.sin(a)) for a in (math.pi / 2 * i / 14 for i in range(1, 14))] + [(0.02, h + 4.6)]
        lathe("reactor", shell, hot, 96, (0, 9, 0))
        for z in (0.5, 3.5, 7.0):
            lathe("ring", [(r, z), (r + .07, z + .03), (r + .07, z + .13), (r, z + .16)], seam, 96, (0, 9, 0))
        lathe("collar", [(r, h - .5), (r + .35, h - .45), (r + .35, h + .1), (r - .02, h + .2)], conc, 96, (0, 9, 0))
        for i in range(6):
            a = TAU * i / 6 + 0.45
            box((r * 1.02 * math.cos(a), 9 + r * 1.02 * math.sin(a), h / 2 - .2), (0.55, 1.1, h - .4), conc, None, (0, 0, a))
        for i in range(64):  # railing round the collar
            a = TAU * i / 64
            q = V(((r + .28) * math.cos(a), 9 + (r + .28) * math.sin(a), h + .1))
            line(q, q + V((0, 0, .75)), 0.02, steel)
        for z in (.45, .82):
            lathe("rail", [(r + .26, h + z), (r + .30, h + z), (r + .30, h + z + .04), (r + .26, h + z + .04)], steel, 96, (0, 9, 0))
        # lattice vent stack beside it
        for sx in (-1, 1):
            for sy in (-1, 1):
                line((6.9 + sx * .8, 12 + sy * .8, 0), (6.9 + sx * .45, 12 + sy * .45, 19), 0.07, steel)
        for i in range(9):
            z, w, w2 = i * 2.1, .8 - .35 * i / 9, .8 - .35 * (i + 1) / 9
            for sx, sy, ex, ey in ((-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)):
                line((6.9 + sx * w, 12 + sy * w, z), (6.9 + ex * w2, 12 + ey * w2, z + 2.1), 0.035, steel)
        cylinder((6.9, 12, 10.5), 0.36, 21, conc)
        # auxiliary and turbine halls
        wall = R.mottled("hall7", R.srgb("4A5258"), R.srgb("8A9194"), 0.5, bump=0.3)
        for x, y, z, w, d, hh in ((-6.4, 4.2, 2.6, 6.4, 6, 5.2), (-3.1, 2.4, 1.5, 3.2, 3, 3.0), (6.6, 5.2, 2.0, 5.5, 5, 4.0)):
            box((x, y, z), (w, d, hh), wall)
            box((x, y, hh + .1), (w + .3, d + .3, .22), seam)
            for i in range(int(w / .42)):  # corrugated cladding
                box((x - w / 2 + .2 + i * .42, y - d / 2 - .03, z), (.1, .07, hh - .1), wall)
            for i in range(int(w / 1.3)):
                box((x - w / 2 + .75 + i * 1.3, y - d / 2 - .06, hh * .74), (.85, .1, .6), dark)
            box((x + w * .22, y, hh + .55), (1.3, 1.3, .8), steel)
            for i in range(5):
                R.leaves((x - w / 2 + rng.random() * w, y - d / 2 - .1, rng.random() * hh * .6), 0.7, 260, .14, seed=i)
        box((6.2, 2.6, 1.3), (2.0, .12, 2.6), dark)
        for z in (4.0, 4.45):  # pipes between the halls and the shell
            line((-3.4, 3.2, z), (4.2, 3.2, z), .15, steel)
        for x in (-2.4, 0, 2.4):
            line((x, 3.2, 0), (x, 3.2, 4.4), .07, steel)
        for x in (9.8, 12.2):
            cylinder((x, 1.5, 1.5), 1.05, 3.0, wall, sides=40)
            lathe("lid", [(1.08, 0), (.7, .25), (.02, .36)], wall, loc=(x, 1.5, 3.0))
        # cooling towers on their slanted legs
        for x, y, s in ((-15, 36, 1.35), (14, 46, 1.35)):
            outer = [(6.9, 1.6), (6.0, 5), (5.1, 9), (4.5, 13), (4.3, 16), (4.5, 19), (4.8, 21.2), (4.65, 21.3), (4.4, 19)]
            lathe("cooling", [(a * s, b * s) for a, b in outer], conc, 96, (x, y, 0))
            for i in range(36):
                a, c = TAU * i / 36, TAU * (i + .5) / 36
                for e in (a, a + TAU / 36):
                    line((x + 7.3 * s * math.cos(c), y + 7.3 * s * math.sin(c), 0), (x + 6.9 * s * math.cos(e), y + 6.9 * s * math.sin(e), 1.7 * s), .16, conc)
        # fence with the radiation sign, a car nobody came back for, and weeds
        post = flat("post7", "4A4D50", 0.5, 0.6)
        for side, x0, x1 in ((-1, -12, -0.7), (1, 5.4, 13)):
            n = int((x1 - x0) / 1.6)
            for i in range(n + 1):
                x = x0 + (x1 - x0) * i / n
                line((x, -6, 0), (x, -6, 2.0), .045, post)
            for z in (.15, 1.05, 1.95):
                line((x0, -6, z), (x1, -6, z), .02, post)
            for i in range(int((x1 - x0) / .28)):
                x = x0 + i * .28
                line((x, -6, .15), (x + 1.0, -6, 1.95), .008, post)
                line((x + 1.0, -6, .15), (x, -6, 1.95), .008, post)
        yellow, ink = R.mottled("sign7", R.srgb("9A6A14"), R.srgb("F2C21E"), 1.6, bump=0.1), flat("ink7", "111111", 0.6)
        box((-1.5, -6.12, 1.35), (1.25, .04, 1.25), yellow, None, (0, .05, 0))
        cylinder((-1.5, -6.16, 1.35), .09, .03, ink, (math.pi / 2, 0, 0))
        verts, faces = [], []
        for w in range(3):
            mid, first = math.pi / 2 + TAU * w / 3 + math.pi, len(verts)
            for i in range(9):
                a = mid + math.radians(-30 + 60 * i / 8)
                for q in (.15, .5):
                    verts.append((q * math.cos(a), 0, q * math.sin(a)))
            faces += [(first + 2 * i, first + 2 * i + 1, first + 2 * i + 3, first + 2 * i + 2) for i in range(8)]
        R._link("trefoil", R._mesh("trefoil", verts, faces, ink), None, (-1.5, -6.17, 1.35))
        rust = R.mottled("rust7", R.srgb("3A2014"), R.srgb("8C5A34"), 2.4, rough=0.8, bump=0.5)
        car.car((3.4, -3.2, 0.05), math.radians(62), paint=R.mottled("paint7", R.srgb("3E2A20"), R.srgb("6F8288"), 1.2, rough=0.5, bump=0.2), wreck=True, rust=rust)
        flora.meadow(rng, -11, -2.4, -14, -5.5, (0.25, 0.6))
        flora.meadow(rng, 5.4, 12, -14, -5, (0.25, 0.6))
        for _ in range(34):
            flora.grass(rng.uniform(-2.2, 5.2), rng.uniform(-13, 0), rng, rng.uniform(.15, .4), .02)
        for x, y, hh in ((-10.5, 1, 6), (-13, 9, 8), (12.5, 8, 7), (16, 14, 9), (-19, 18, 9)):
            flora.tree(x, y, hh, rng)
        beacon = flat("beacon7", "FF2A14", 0.4, 0, 9.0)
        for q in ((0, 9, 15.25), (6.9, 12, 21.1), (-6.4, 1.3, 5.5), (6.6, 2.8, 4.4)):
            fauna.ball(q, (.17,) * 3, beacon)
        self.warn = beacon.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        self.glow = lamp((1.2, 1.6, 12.5), 0, (1.0, 0.26, 0.06), 0.8)
        self.steam = [(R.smoke((0, 9, 17), 3.0, (0.30, 0.27, 0.27), 0.55), i / 10, rng.uniform(-.6, .6)) for i in range(10)]

    def key(self, frame, t, heat=0.0):
        self.melt.outputs[0].default_value = 0.01 + 7.1 * heat
        self.melt.outputs[0].keyframe_insert("default_value", frame=frame)
        self.warn.default_value = 14.0 if int(t * 4) % 2 else 0.4
        self.warn.keyframe_insert("default_value", frame=frame)
        self.glow.data.energy = 5700 * heat * (1 + 0.14 * math.sin(t * 23) + 0.1 * math.sin(t * 37))
        self.glow.data.keyframe_insert("energy", frame=frame)
        for o, phase, wobble in self.steam:
            v = (t * 0.26 + phase) % 1.0
            o.location, o.scale = V((0.6 + v * 6 + wobble, 9.5 + wobble, 16.5 + v * 13)), (2.0 + 7.0 * v,) * 3
            o.keyframe_insert("location", frame=frame)
            o.keyframe_insert("scale", frame=frame)
