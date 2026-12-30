"""A complete airport: worn runway, taxiway, apron, terminal, hangars, tower, vehicles, edge lights, tree lines and a town.

    root = airport.airport(aerial=True)                                    # seen from the air
    root = airport.airport(finish=add_haze, height=ground, aircraft=make)  # with your own haze, terrain and aircraft
    airport.turf(60, 110, -40, -30.2)                                      # real grass where the camera stands near the edge

The runway runs from x = 0 to 1600 along +X, 60 m wide, surface at z = 0; the lawn lies a little lower
(0.12 m, 0.6 m with aerial=True so that it does not flicker) and reaches x -420..2020,
y -230..230. Terminal side: +Y (apron x 420..900, y 92..190). Move or turn the returned root to place it.
finish(material) gets every large surface, for distance haze. height(x, y) is the land outside the lawn, in the airport's
own coordinates; keep your terrain under the lawn. aircraft() returns a parentless model with its nose along +X and its
wheels at z = 0; three are parked at the terminal. A ground plane beyond the lawn is yours to add.
"""
import math
import random
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector as V  # noqa: E402
import car as cars  # noqa: E402
import fauna  # noqa: E402
import flora  # noqa: E402
import island  # noqa: E402
import realism as R  # noqa: E402
from car import _block  # noqa: E402

TAU, LAWN = math.tau, -0.12


def _mix(g, a, b, factor, mode="MIX"):
    n = g.add("Mix")
    n.data_type, n.blend_type = "RGBA", mode
    for name, v in (("A", a), ("B", b), ("Factor", factor)):
        sock = next(s for s in n.inputs if s.name == name and s.type == ("RGBA" if name != "Factor" else "VALUE"))
        if isinstance(v, bpy.types.NodeSocket):
            g.L.new(v, sock)
        else:
            sock.default_value = (*v, 1) if name != "Factor" else v
    return next(s for s in n.outputs if s.type == "RGBA")


def _joint(g, axis, spacing, width):
    """1 on thin lines every `spacing` metres along an axis."""
    f = g.math("FRACT", g.math("DIVIDE", axis, spacing))
    return g.math("LESS_THAN", f, width / spacing)


def _materials(aerial, finish):
    """aerial: the lawn frays into the dry land around it, for views that show its edge."""
    made = {}

    def _surface(name, rough=0.85):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = rough
        made[name] = m
        g = R.Nodes(m.node_tree)
        return g, g.N["Principled BSDF"], g.add("TexCoord").outputs["Object"]

    g, b, p = _surface("lawn", 0.95)
    base = g.ramp(g.noise(p, 0.035, 8, 0.7), [(0.36, (0.035, 0.062, 0.016)), (0.52, (0.075, 0.105, 0.030)), (0.68, (0.155, 0.150, 0.058))])
    fine = g.ramp(g.noise(p, 1.3, 9, 0.75), [(0.32, (0.55, 0.55, 0.55)), (0.68, (1.4, 1.4, 1.35))])
    sep = g.add("SeparateXYZ")
    g.L.new(p, sep.inputs[0])
    mown = g.map(g.math("SINE", g.math("MULTIPLY", sep.outputs["Y"], TAU / 11)), -0.25, 0.25, 0.0, 0.16)
    col = _mix(g, _mix(g, base, fine, 1.0, "MULTIPLY"), (0.12, 0.16, 0.05), mown)
    if aerial:
        dry = g.ramp(g.noise(p, 0.012, 9, 0.7), [(0.35, (0.10, 0.085, 0.035)), (0.5, (0.24, 0.155, 0.075)), (0.65, (0.36, 0.26, 0.14))])
        along = g.math("SUBTRACT", g.math("ABSOLUTE", g.math("SUBTRACT", sep.outputs["X"], 800.0)), 990)
        out = g.math("MAXIMUM", g.math("ABSOLUTE", sep.outputs["Y"]), along)
        ragged = g.math("ADD", out, g.math("MULTIPLY", g.math("SUBTRACT", g.noise(p, 0.014, 9, 0.72), 0.5), 190.0))
        col = _mix(g, col, dry, g.map(ragged, 150, 205, 0.0, 1.0))
    g.L.new(col, b.inputs["Base Color"])
    g.L.new(g.bump(g.noise(p, 3.0, 8), 0.8, 0.15), b.inputs["Normal"])

    g, b, p = _surface("tarmac")
    sep = g.add("SeparateXYZ")
    g.L.new(p, sep.inputs[0])
    x, y = sep.outputs["X"], sep.outputs["Y"]
    base = g.ramp(g.noise(p, 0.12, 8, 0.7), [(0.35, (0.030, 0.031, 0.034)), (0.68, (0.066, 0.065, 0.064))])
    grain = g.ramp(g.noise(p, 9.0, 4, 0.8), [(0.3, (0.65, 0.65, 0.65)), (0.7, (1.4, 1.4, 1.4))])
    col = _mix(g, base, grain, 1.0, "MULTIPLY")
    streak = g.noise(g.vmath("MULTIPLY", p, (0.012, 1.6, 1.0)), 1.0, 5, 0.6)
    track = g.math("ABSOLUTE", g.math("SUBTRACT", g.math("ABSOLUTE", y), 3.3))
    where = g.math("MULTIPLY", g.map(track, 0.8, 3.2, 1.0, 0.0),
                   g.math("MULTIPLY", g.map(x, 60, 190, 0.0, 1.0), g.map(x, 420, 700, 1.0, 0.0)))
    col = _mix(g, col, (0.010, 0.010, 0.011), g.math("MULTIPLY", where, g.map(streak, 0.38, 0.6, 0.0, 0.85)))  # rubber
    col = _mix(g, col, (0.014, 0.014, 0.015), g.math("MULTIPLY", _joint(g, y, 7.5, 0.07), 0.8))  # paving seams
    crack = g.voronoi(g.vmath("ADD", p, (3.1, 1.7, 0)), 0.045, "DISTANCE_TO_EDGE")
    col = _mix(g, col, (0.012, 0.012, 0.013), g.math("MULTIPLY", g.math("LESS_THAN", crack, 0.0022), 0.7))  # tar repairs
    g.L.new(col, b.inputs["Base Color"])
    g.L.new(g.map(g.noise(p, 0.3, 5), 0.35, 0.65, 0.62, 0.92), b.inputs["Roughness"])
    g.L.new(g.bump(g.noise(p, 14.0, 4), 0.35, 0.02), b.inputs["Normal"])

    g, b, p = _surface("runpaint", 0.6)
    worn = g.map(g.noise(g.vmath("MULTIPLY", p, (0.35, 1.5, 1.0)), 1.6, 9, 0.75), 0.50, 0.66, 0.0, 0.75)
    g.L.new(_mix(g, (0.66, 0.66, 0.62), (0.10, 0.10, 0.10), worn), b.inputs["Base Color"])

    g, b, p = _surface("apron")
    sep = g.add("SeparateXYZ")
    g.L.new(p, sep.inputs[0])
    col = g.ramp(g.noise(p, 0.09, 8, 0.7), [(0.35, (0.155, 0.152, 0.145)), (0.65, (0.285, 0.28, 0.268))])
    lines = g.math("MAXIMUM", _joint(g, sep.outputs["X"], 7.5, 0.14), _joint(g, sep.outputs["Y"], 7.5, 0.14))
    col = _mix(g, col, (0.05, 0.05, 0.05), g.math("MULTIPLY", lines, 0.75))
    col = _mix(g, col, (0.045, 0.042, 0.04), g.map(g.noise(p, 0.35, 7, 0.7), 0.60, 0.72, 0.0, 0.6))  # oil
    g.L.new(col, b.inputs["Base Color"])
    made["yellow"] = fauna.flat((0.55, 0.36, 0.03), 0.6)
    for m in made.values():
        finish(m)
    return made


def _slab(root, x0, x1, y0, y1, z, material):
    R._link("slab", R._mesh("slab", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], material), root)


def _ground(root, m, aerial):
    tar, paint = m["tarmac"], m["runpaint"]
    lawn = -0.6 if aerial else LAWN
    line = 0.3 if aerial else 0.05  # higher from far away, or the lines flicker
    _slab(root, -420, 2020, -230, 230, lawn, m["lawn"])
    for x0, x1, y0, y1, top in ((-60, 1660, -30, 30, tar), (200, 1100, 72, 92, tar), (200, 222, 30, 72, tar), (650, 672, 30, 72, tar),
                                (1078, 1100, 30, 72, tar), (420, 900, 92, 190, m["apron"])):
        _slab(root, x0, x1, y0, y1, 0.0, top)
        for a, b, c, d in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):  # edge of the paving
            R._link("kerb", R._mesh("kerb", [(a, b, lawn), (c, d, lawn), (c, d, 0), (a, b, 0)], [(0, 1, 2, 3)], top), root)
    marks = [(0, 1600, y - .5, y + .5) for y in (-27.5, 27.5)]
    marks += [(x, x + 40, -22.4 + i * 6, -19.6 + i * 6) for i in range(8) for x in (10, 1550)]
    marks += [(x, x + 32, -.6, .6) for x in range(130, 1500, 60)]
    marks += [(x, x + 45, y - 3.5, y + 3.5) for x in (300, 420) for y in (-12, 12)]
    for x0, x1, y0, y1 in marks:
        _slab(root, x0, x1, y0, y1, line, paint)
    _slab(root, 200, 1100, 81.6, 82.4, line, m["yellow"])
    for x in range(-240, 0, 45):  # approach lights
        for y in (-6, 0, 6):
            _block((x, y, 0.3), (1.1, 0.8, 0.8), paint, root)


def _buildings(root, finish, aircraft, parked):
    wall = R.mottled("cladding", R.srgb("9FA6AC"), R.srgb("C6CBCE"), 0.35, bump=0.1)
    trim, dark = fauna.flat(R.srgb("3C444B"), 0.5, 0.3), fauna.flat(R.srgb("22282D"), 0.6)
    teal = fauna.flat(R.srgb("12626C"), 0.4)
    glass = fauna.flat((0.012, 0.03, 0.04), 0.08, 0.3, coat=1.0)
    for m in (wall, trim, dark, teal, glass):
        finish(m)

    def box(loc, size, material, bevel):
        return _block(loc, size, material, root, bevel)

    box((660, 205, 9), (300, 26, 16), wall, 0.1)  # terminal, hangars, tower
    box((660, 191.5, 9), (290, 1, 15), glass, 0)
    for x in (430, 960, 1010):
        box((x, 160, 7), (36, 34, 12), wall, 0.1)
    box((870, 150, 17), (8, 8, 34), wall, 0.3)
    box((870, 150, 36), (15, 15, 7), glass, 0.2)
    box((870, 150, 40.5), (17, 17, 1.6), wall, 0.2)

    box((660, 201, 17.8), (312, 42, 1.0), wall, 0.2)  # terminal roof reaches over the glass
    box((660, 180.2, 17.8), (312, 0.5, 1.5), teal, 0.1)
    for i in range(59):  # mullions
        box((515 + i * 5, 190.7, 8.5), (0.28, 0.5, 15), trim, 0)
    for z in (4.2, 8.6, 12.8):
        box((660, 190.8, z), (290, 0.4, 0.3), trim, 0)
    for i in range(20):
        box((520 + i * 14.7, 181.5, 8.8), (0.7, 0.7, 17), wall, 0.05)
    rng = random.Random(8)
    for i in range(16):  # plant on the roof
        box((rng.uniform(530, 790), rng.uniform(196, 214), 19.4), (rng.uniform(3, 9), rng.uniform(3, 6), 2.4), trim, 0.1)
    for x in (430, 960, 1010):  # hangars: ribbed doors and a shallow roof
        box((x, 160, 13.5), (38, 36, 1.0), trim, 0.1)
        box((x, 142.8, 6.0), (30, 0.5, 10.2), dark, 0)
        for i in range(16):
            box((x - 14.2 + i * 1.9, 142.4, 6.0), (0.25, 0.4, 10), trim, 0)
    for i in range(12):  # tower cab frames and mast
        a = TAU * i / 12
        box((870 + 7.6 * math.cos(a), 150 + 7.6 * math.sin(a), 36), (0.3, 0.3, 7), trim, 0)
    box((870, 150, 45), (0.3, 0.3, 9), trim, 0)
    for x in (560, 640, 720):  # boarding bridges
        box((x + 9, 178, 5.6), (3.2, 26, 3.0), wall, 0.15)
        box((x + 9, 168, 2.6), (0.9, 0.9, 4), trim, 0)
    if aircraft:
        for x in (560, 640, 720)[:parked]:
            aircraft().parent = R._link("stand", None, root, (x, 147, 0), (0, 0, math.pi / 2))
    for i in range(7):  # service vehicles
        cars.car((585 + i * 9 + rng.uniform(-1, 1), 116 + rng.uniform(-2, 8), 0), rng.uniform(-0.5, 0.5) + math.pi * (i % 2),
                 rng.choice(("D8D8D2", "D8D8D2", "E0B21C", "27415E"))).parent = root


def _edge_lights(root):
    post, glow = fauna.flat(R.srgb("C9A21E"), 0.5), fauna.flat(R.srgb("FFF1CF"), 0.3, 0, 6.0)
    for x in range(10, 1600, 30):
        for y in (-29.2, 29.2):
            fauna.cylinder((x, y, 0.16), 0.07, 0.32, post, root)
            fauna.ball((x, y, 0.40), (0.2, 0.2, 0.22), glow, root)


def countryside(root, height=lambda x, y: 0.0, seed=11, sides=(1, -1)):
    """Tree lines round the field and a town with streets of houses behind them; height(x, y) is the ground there."""
    rng = random.Random(seed)
    for side in sides:
        for i in range(420):
            x, y = rng.uniform(-1700, 2000), side * (236 + abs(rng.gauss(0, 26)))
            flora.far_tree(x, y, height(x, y) - 0.3, rng.uniform(7, 14), rng, root)
        for _ in range(60):  # groves
            cx, cy = rng.uniform(-2000, 2000), side * rng.uniform(320, 900)
            for _ in range(rng.randrange(4, 14)):
                x, y = cx + rng.gauss(0, 22), cy + rng.gauss(0, 18)
                z = height(x, y)
                if z > -4:
                    flora.far_tree(x, y, z - 0.3, rng.uniform(6, 13), rng, root)
        walls, roofs = island.house_materials()
        for block in range(34):
            cx, cy, turn = rng.uniform(-1800, 1700), side * rng.uniform(300, 800), rng.uniform(-0.4, 0.4)
            for r in range(rng.randrange(2, 5)):
                for c in range(rng.randrange(4, 9)):
                    if rng.random() < 0.15:
                        continue
                    u, w = c * 19 + rng.uniform(-2, 2), r * 27 + rng.uniform(-2, 2)
                    x, y = cx + u * math.cos(turn) - w * math.sin(turn), cy + side * (u * math.sin(turn) + w * math.cos(turn))
                    z = height(x, y)
                    if z > -3:
                        island.house(root, V((x, y, z - 1)), rng.uniform(9, 14), rng.uniform(7, 10), rng.uniform(4.5, 8),
                                     turn * side + rng.uniform(-.08, .08), rng.choice(walls), rng.choice(roofs))


def turf(x0, x1, y0, y1, tall=(0.15, 0.35), skip=0.0, seed=3, z=LAWN):
    """Grass blades on the lawn close to the camera, about one patch per square metre. In scene coordinates."""
    for patch in flora.meadow(random.Random(seed), x0, x1, y0, y1, tall, skip):
        patch.location.z = z


def airport(aerial=False, finish=lambda material: None, height=lambda x, y: LAWN, aircraft=None, parked=3, town=(1, -1)):
    """town: sides of the runway with trees and houses, (1,) or () to save time when they are not in view."""
    root = R._link("airport", None)
    _ground(root, _materials(aerial, finish), aerial)
    _buildings(root, finish, aircraft, parked)
    _edge_lights(root)
    countryside(root, height, sides=town)
    return root
