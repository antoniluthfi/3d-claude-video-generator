"""The viewer's own right hand with real skin, for close-ups. Real size; origin at the index fingertip, +X forward, +Z up.

    sleeve = hands.cloth("pyjama", "1A2A44", "2C4264")
    h = hands.hand("point", sleeve)          # or "grip"; the pose is fixed, key the returned root to move it
A hand on a steering wheel, or fingers that bend: viewer_arms.py. A hand holding a phone: phone.holding_hand.
cloth() is also a good woven fabric for clothes and curtains.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector as V  # noqa: E402
import animals  # noqa: E402
import realism as R  # noqa: E402
import viewer_arms as arms  # noqa: E402


def _skin():
    if "real_skin" in bpy.data.materials:
        return bpy.data.materials["real_skin"]
    m, g, b = R.surface("real_skin", 0.5)
    co = g.add("TexCoord").outputs["Object"]

    def near(point, r):
        d = g.add("VectorMath")
        d.operation = "DISTANCE"
        g.L.new(co, d.inputs[0])
        d.inputs[1].default_value = point
        return g.map(d.outputs["Value"], 0.0, r, 1.0, 0.0)
    tone = g.ramp(g.add("TexNoise", Scale=38.0, Detail=6.0).outputs["Fac"], [(0.3, R.srgb("9A6144")), (0.7, R.srgb("BE8763"))])
    g.L.new(co, next(n for n in g.N if n.type == "TEX_NOISE").inputs["Vector"])
    red = 0.0
    for p, r in (((-0.088, 0.0, 0.012), .016), ((-0.046, 0, 0.01), .012), ((-0.023, 0, 0.009), .009), ((-0.004, 0, 0), .012), ((-0.09, -0.022, 0.011), .015),
                 ((-0.096, -0.042, 0.008), .014), ((-0.055, -0.024, -0.008), .013), ((-0.066, -0.044, -0.014), .012), ((-0.079, -0.061, -0.02), .011)):
        red = g.math("MAXIMUM", near(p, r), red)
    flush = g.add("Mix")
    flush.data_type = "RGBA"
    g.L.new(g.math("MULTIPLY", red, 0.5), flush.inputs[0])
    g.L.new(tone, flush.inputs[6])
    flush.inputs[7].default_value = (*R.srgb("A4543C"), 1)
    g.L.new(flush.outputs[2], b.inputs["Base Color"])
    sep = g.add("SeparateXYZ")
    g.L.new(co, sep.inputs[0])
    wobble = g.math("MULTIPLY", g.math("SUBTRACT", g.noise(co, 160, 3), 0.5), 0.004)
    x = g.math("ADD", sep.outputs[0], wobble)
    crease = 0.0  # folds of skin over the two joints of the pointing finger
    for at, w in ((-0.046, 0.0065), (-0.0235, 0.004)):
        fold = g.math("MULTIPLY", g.map(g.math("SINE", g.math("MULTIPLY", x, 2900.0)), 0.3, 1.0),
                      g.map(g.math("ABSOLUTE", g.math("SUBTRACT", x, at)), 0.0, w, 1.0, 0.0))
        crease = g.math("ADD", fold, crease)
    crease = g.math("MULTIPLY", crease, g.map(sep.outputs[2], 0.0, 0.005))
    pores = g.voronoi(co, 750.0)
    lines = g.noise(co, 240, 5)
    h = g.math("ADD", g.math("MULTIPLY", crease, -1.0), g.math("ADD", g.math("MULTIPLY", pores, 0.16), g.math("MULTIPLY", lines, 0.35)))
    g.L.new(g.bump(h, 0.45, 0.0011), b.inputs["Normal"])
    g.L.new(g.map(lines, 0.35, 0.65, 0.40, 0.58), b.inputs["Roughness"])
    b.inputs["Subsurface Weight"].default_value = 0.2
    b.inputs["Subsurface Scale"].default_value = 0.005
    b.inputs["Specular IOR Level"].default_value = 0.4
    return m


def hand(pose, sleeve, arm_to=(-0.8, -0.18, -0.17)):
    """Your right hand with knuckles, tendons, creases and a nail. Same axes as viewer_arms.right_hand.
    arm_to: where the forearm leaves the picture; None builds the hand and cuff only."""
    root = arms.obj("hand", None)
    if pose == "point":
        index = [((-.086, 0, 0), .0130), ((-.066, 0, .0015), .0102), ((-.046, 0, .0022), .0106), ((-.035, 0, .0015), .0092),
                 ((-.0235, 0, .001), .0094), ((-.012, 0, -.0006), .0087), ((-.005, 0, -.0006), .0066)]
    else:
        index = [((-.085, 0, 0), .0130), ((-.066, 0, -.002), .0103), ((-.050, 0, -.011), .0108), ((-.050, 0, -.024), .0094),
                 ((-.055, 0, -.036), .0095), ((-.072, 0, -.040), .0082)]
    middle = [((-.089, -.022, -.001), .0133), ((-.070, -.023, -.004), .0104), ((-.055, -.024, -.012), .0110), ((-.053, -.024, -.026), .0094),
              ((-.060, -.023, -.038), .0096), ((-.078, -.022, -.042), .0082)]
    ring = [((-.095, -.042, -.005), .0126), ((-.079, -.043, -.010), .0099), ((-.065, -.044, -.018), .0104), ((-.063, -.043, -.031), .0089),
            ((-.070, -.042, -.042), .0091), ((-.088, -.040, -.044), .0079)]
    little = [((-.103, -.059, -.011), .0111), ((-.090, -.060, -.017), .0088), ((-.078, -.061, -.024), .0092), ((-.077, -.060, -.035), .0077),
              ((-.083, -.058, -.044), .0078), ((-.098, -.055, -.045), .0069)]
    thumb = [((-.140, .004, -.022), .0190), ((-.118, .012, -.028), .0150), ((-.102, .014, -.032), .0140), ((-.088, .010, -.036), .0115),
             ((-.074, .003, -.040), .0114), ((-.057, -.008, -.040), .0084)]
    wrist = (-.172, -.026, -.022)
    palm = [[(wrist, .0255), ((c[0][0][0], c[0][0][1], c[0][0][2] - .004), .0150)] for c in (index, middle, ring, little)]
    tendons = [[((c[0][0][0] - .004, c[0][0][1], c[0][0][2] + .0095), .0032), ((-.15, -.018 + c[0][0][1] * .35, .0005), .0030)]
               for c in (index, middle, ring)]
    arm = [(wrist, .0255), ((-.225, -.040, -.036), .030)]
    h = arms.capsules("handskin", [index, middle, ring, little, thumb, arm] + palm + tendons, _skin(), .0017, 6)
    h.parent = root
    if pose == "point":
        b = animals.Build()

        def nail(u, v):
            a = math.radians(50) * (2 * v - 1)
            x = -.0205 + .0185 * u - .0028 * (2 * v - 1) ** 2 * (u > .5) + .0022 * (2 * v - 1) ** 2 * (u < .5)
            r = .0091 - .0012 * u ** 3
            col = animals.mix(R.srgb("C98A78"), R.srgb("DDB9A8"), max(0, 1 - u * 4))
            col = animals.mix(col, R.srgb("E8DCCB"), (u - .86) * 12)
            return V((x, r * math.sin(a), r * math.cos(a) + .0006)), col
        b.grid(nail, 24, 16, animals.painted("nail", .22, .5, 90, .05))
        b.finish("nail", root)
    cuff = arms.capsules("cuff", [[((-.222, -.040, -.036), .0385), ((-.262, -.050, -.045), .040)]], sleeve, .004, 3)
    cuff.parent = root
    if arm_to:
        fore = arms.capsules("forearm", [[((-0.25, -0.048, -0.044), 0.040), ((-0.44, -0.08, -0.07), 0.046), (tuple(arm_to), 0.06)]], sleeve, 0.006, 4)
        fore.parent = root
    return root


def cloth(name, a, b, folds_scale=22.0):
    """Woven cotton with soft folds."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, g, s = R.surface(name, 0.92)
    co = g.add("TexCoord").outputs["Object"]
    sep = g.add("SeparateXYZ")
    g.L.new(co, sep.inputs[0])
    weave = g.math("MULTIPLY", g.math("SINE", g.math("MULTIPLY", sep.outputs[0], 2600.0)), g.math("SINE", g.math("MULTIPLY", sep.outputs[1], 2600.0)))
    folds = g.noise(co, folds_scale, 4)
    g.L.new(g.ramp(folds, [(0.3, R.srgb(a)), (0.7, R.srgb(b))]), s.inputs["Base Color"])
    g.L.new(g.bump(g.math("ADD", g.math("MULTIPLY", weave, 0.05), folds), 0.7, 0.012), s.inputs["Normal"])
    s.inputs["Sheen Weight"].default_value = 0.3
    return m
