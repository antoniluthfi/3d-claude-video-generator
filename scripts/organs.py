"""A window in the back of the body: ribs, spine, windpipe and lungs, modelled and lit like an anatomy plate.

    w = Window(you); w.at(frame, squeeze=0..1)       # lungs shrink, ribs stay
"""
import math

import bpy
from mathutils import Vector as V, noise

import animals as A
import realism as R

TAU, c, mix, curve = math.tau, R.srgb, A.mix, A.curve
MID, WIDE, TALL = .312, .126, .172


def open_back(m):
    """Cut a soft-edged oval out of the back of a cloth material, with a thin bright rim."""
    g = R.Nodes(m.node_tree)
    b = g.N["Principled BSDF"]
    sep = g.add("SeparateXYZ")
    g.L.new(g.add("TexCoord").outputs["Object"], sep.inputs[0])
    x, z = g.math("DIVIDE", sep.outputs[0], WIDE), g.math("DIVIDE", g.math("SUBTRACT", sep.outputs[2], MID), TALL)
    d = g.math("SQRT", g.math("ADD", g.math("POWER", g.math("ABSOLUTE", x), 2.6), g.math("POWER", g.math("ABSOLUTE", z), 2.6)))
    back = g.map(sep.outputs[1], .0, .004)
    hole = g.math("MULTIPLY", g.map(d, .985, 1.0, 1, 0), back)
    rim = g.math("MULTIPLY", g.map(g.math("ABSOLUTE", g.math("SUBTRACT", d, 1.02)), 0, .035, 1, 0), back)
    g.L.new(g.math("SUBTRACT", 1.0, hole), b.inputs["Alpha"])
    m.surface_render_method = "DITHERED"
    b.inputs["Emission Color"].default_value = (*c("BFEFFF"), 1)
    g.L.new(g.math("MULTIPLY", rim, .9), b.inputs["Emission Strength"])
    # the inside of the shirt front is the dark wall behind the organs
    old = b.inputs["Base Color"].links[0].from_socket
    n = g.add("Mix")
    n.data_type = "RGBA"
    g.L.new(g.add("NewGeometry").outputs["Backfacing"], n.inputs[0])
    g.L.new(old, n.inputs[6])
    n.inputs[7].default_value = (*c("06202E"), 1)
    g.L.new(n.outputs[2], b.inputs["Base Color"])


def _lung_skin():
    m = A.painted("nofog_lung", .34, .5, 60, .25, .35, .5, .004)
    g = R.Nodes(m.node_tree)
    b = g.N["Principled BSDF"]
    co = g.add("TexCoord").outputs["Object"]
    cells = g.map(g.voronoi(co, 62, "DISTANCE_TO_EDGE"), 0, .07)  # the surface is divided into small lobules
    n = g.add("Mix")
    n.data_type = "RGBA"
    g.L.new(cells, n.inputs[0])
    col = b.inputs["Base Color"].links[0].from_socket
    g.L.new(g.vmath("MULTIPLY", col, (.62, .46, .48)), n.inputs[6])
    g.L.new(col, n.inputs[7])
    g.L.new(n.outputs[2], b.inputs["Base Color"])
    g.L.new(n.outputs[2], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = .32
    return m


class Window:
    def __init__(self, you):
        open_back(you.shirt.data.materials[0])
        self.root = R._link("chest", None, you.root)
        self.root.parent_type = "OBJECT"
        flesh = _lung_skin()
        bone = A.painted("nofog_bone", .5, .15, 120, .25, .2, .4, .002)
        gb = bone.node_tree.nodes["Principled BSDF"]
        gb.inputs["Emission Color"].default_value = (*c("E8DCC4"), 1)
        gb.inputs["Emission Strength"].default_value = .08
        pink, deep, pale = c("E0706E"), c("9A3A44"), c("F2A49A")
        self.lungs = R._link("lungs", None, self.root, (0, .030, .325))
        for g in (1, -1):
            b = A.Build()
            cuts = (.52,) if g > 0 else (.40, .66)  # two lobes on one side, three on the other

            def lobe(u, v, g=g, cuts=cuts):
                a = TAU * v
                x, y = math.cos(a), math.sin(a)
                r = curve([.004, .030, .043, .050, .054, .056, .057, .052, .030], u)
                inner = .50 if x < 0 else 1.0
                z = .125 - .262 * u + (.050 * (.5 - .5 * x) * u ** 4)  # the base is hollowed by the diaphragm
                slant = u + .10 * y * -1 - .03 * x
                groove = sum(math.exp(-((slant - q) / .011) ** 2) for q in cuts)
                k = r * (1 - .10 * groove)
                n = noise.noise(V((x * 2 + g, y * 2, u * 7)))
                p = V((g * (.056 + k * x * inner * 1.10 + .004 * u), .92 * k * y, z * 1.08)) + V((g * x, y, 0)) * .002 * n
                col = mix(mix(pink, pale, .5 + .6 * n), deep, .85 * groove + .35 * (u > .9) + .25 * max(0, -x))
                return p, col
            b.grid(lobe, 80, 56, flesh)
            b.finish("lung", self.lungs)
        pipe = A.Build()
        cart, tissue = c("F0D8C8"), c("B8605C")

        def tubework(pts, r0, r1, rings):
            pts = [V(p) for p in pts]

            def at(u, v):
                p = V([curve([q[i] for q in pts], u) for i in range(3)])
                d = (V([curve([q[i] for q in pts], min(1, u + .02)) for i in range(3)]) - V([curve([q[i] for q in pts], max(0, u - .02)) for i in range(3)])).normalized()
                s = d.cross(V((0, 1, 0))).normalized()
                t = s.cross(d)
                ring = .5 + .5 * math.sin(u * rings * TAU)
                r = (r0 + (r1 - r0) * u) * (1 + .12 * ring)
                return p + (s * math.cos(TAU * v) + t * math.sin(TAU * v)) * r, mix(tissue, cart, ring)
            pipe.grid(at, rings * 6, 16, flesh)
        tubework([(0, .040, .47), (0, .041, .445), (0, .042, .415), (0, .042, .385)], .0115, .0105, 12)
        for g in (1, -1):
            tubework([(0, .042, .392), (g * .012, .044, .372), (g * .030, .046, .352), (g * .046, .046, .335)], .0092, .0055, 7)
        pipe.finish("windpipe", self.root)
        ribs = A.Build()
        ivory, shade = c("DCD2BC"), c("A8967A")
        for i in range(9):
            a0, z0 = curve([.052, .078, .094, .104, .110, .113, .113, .110, .104, .094], i / 9), .465 - .0345 * i
            for g in (1, -1):
                def rib(u, v, g=g, a0=a0, z0=z0, i=i):
                    def at(q):
                        th = .10 + 2.25 * q
                        return V((g * a0 * math.sin(th), .022 + .078 * math.cos(th), z0 + .012 * math.sin(th * 1.1) - .060 * (1 - math.cos(th)) * .5))
                    p, d = at(u), (at(u + .01) - at(u - .01)).normalized()
                    s = d.cross(V((0, 0, 1))).normalized()
                    t = s.cross(d)
                    r = .0034 * (1 - .25 * u)
                    return p + s * math.cos(TAU * v) * r * .65 + t * math.sin(TAU * v) * r * 1.15, mix(ivory, shade, .5 + .5 * noise.noise(p * 60))
                ribs.grid(rib, 40, 10, bone)
        for i in range(12):  # the spine
            z = .452 - .0272 * i
            ribs.ball((0, .098, z), (.0125, .010, .0108), bone, lambda d: mix(shade, ivory, .5 + .5 * d.z), 12)
            ribs.ball((0, .109, z - .006), (.0042, .008, .0105), bone, lambda d: ivory, 8)
            for g in (1, -1):
                ribs.ball((g * .015, .103, z), (.010, .0045, .0045), bone, lambda d: ivory, 8)
        ribs.finish("ribs", self.root)

    def at(self, fr, squeeze, t=0.0):
        s = (1 - .60 * squeeze) * (1 + .012 * math.sin(t * 9) * (1 - squeeze))
        self.lungs.scale = (s, s, s)
        self.lungs.keyframe_insert("scale", frame=fr)
