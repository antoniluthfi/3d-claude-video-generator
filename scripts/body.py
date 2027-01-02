"""You, seen from outside: one continuous body with a jointed skeleton, and your open hand close up.

    me = Body(); me.pose(frame, arm_l=(x, y, z), ...); me.root.location = ...      # rotations in degrees, body axes
Faces -Y, up is +Z, origin at the hips, 1.72 m tall. Made for views from behind, above, below or from some metres away.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector as V

import animals
import hands
import realism as R
import viewer_arms as arms

JOINTS = {  # name: (parent, where it turns, where it ends)
    "hips": (None, (0, 0, 0), (0, 0, .10)), "chest": ("hips", (0, 0, .12), (0, 0, .46)), "head": ("chest", (0, 0, .53), (0, -.01, .72)),
    "arm_l": ("chest", (.185, 0, .445), (.335, 0, .225)), "fore_l": ("arm_l", (.335, 0, .225), (.455, -.03, .015)), "hand_l": ("fore_l", (.455, -.03, .015), (.52, -.05, -.11)),
    "leg_l": ("hips", (.09, 0, -.05), (.10, -.005, -.46)), "shin_l": ("leg_l", (.10, -.005, -.46), (.105, .02, -.87)), "foot_l": ("shin_l", (.105, .02, -.87), (.115, -.14, -.925))}
for _k, (_p, _a, _b) in list(JOINTS.items()):
    if _k.endswith("_l"):
        JOINTS[_k[:-1] + "r"] = (_p[:-1] + "r" if _p.endswith("_l") else _p, (-_a[0], *_a[1:]), (-_b[0], *_b[1:]))


ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sea")


def simulated(name, material, tweak=None, gain=1.0):
    """A mesh from sea_bake.py with its poses as shape keys. Returns (object, keys); animate with drift()."""
    d = np.load(os.path.join(ASSETS, name + ".npz"))
    poses = d["poses"].copy()
    me = bpy.data.meshes.new(name)
    me.from_pydata(poses[0].tolist(), [], [[int(i) for i in f if i >= 0] for f in d["faces"]])
    me.shade_smooth()
    if tweak:
        n = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("normal", n)
        poses = tweak(poses, n.reshape(-1, 3))
    me.attributes.new("edge", "FLOAT", "POINT").data.foreach_set("value", d["edge"])
    me.materials.append(material)
    o = R._link(name, me)
    o.shape_key_add(name="rest").data.foreach_set("co", poses[0].ravel())
    me.vertices.foreach_set("co", poses[0].ravel())
    keys = []
    for p in poses[1:]:
        k = o.shape_key_add(name="k")
        k.data.foreach_set("co", (poses[0] + gain * (p - poses[0])).ravel())
        keys.append(k)
    return o, keys


def drift(keys, fr, phase):
    """Walk through the poses and back, so that the cloth never jumps."""
    n = len(keys)
    p = phase % (2 * n)
    p = p if p <= n else 2 * n - p
    i = min(n - 1, int(p))
    f = p - i
    f = f * f * (3 - 2 * f)
    for j, k in enumerate(keys):
        k.value = f if j == i else 1 - f if j == i - 1 else 0
        k.keyframe_insert("value", frame=fr)


def knit(name, dark, light, weave=1500.0, hem=.016):
    """Wet cotton: folds come from the mesh; the shader adds only the weave, a stitched hem and uneven colour."""
    m, g, b = R.surface(name, .78)
    co = g.add("TexCoord").outputs["Object"]
    sep = g.add("SeparateXYZ")
    g.L.new(co, sep.inputs[0])
    at = g.N.new("ShaderNodeAttribute")
    at.attribute_name = "edge"
    e = at.outputs["Fac"]
    seam = g.math("MULTIPLY", g.map(g.math("ABSOLUTE", g.math("SUBTRACT", e, hem)), 0, .0028, 1, 0), 1.0)
    n = g.add("Mix")
    n.data_type = "RGBA"
    g.L.new(g.math("MULTIPLY", seam, .45), n.inputs[0])
    g.L.new(g.ramp(g.noise(co, 7, 5), [(.3, R.srgb(dark)), (.7, R.srgb(light))]), n.inputs[6])
    n.inputs[7].default_value = (*(.45 * x for x in R.srgb(dark)), 1)
    g.L.new(n.outputs[2], b.inputs["Base Color"])
    w = g.math("MULTIPLY", g.math("SINE", g.math("MULTIPLY", sep.outputs[0], weave)), g.math("SINE", g.math("MULTIPLY", sep.outputs[2], weave)))
    h = g.math("ADD", g.math("MULTIPLY", w, .10), g.math("SUBTRACT", g.math("MULTIPLY", g.noise(co, 60, 4), .35), seam))
    g.L.new(g.bump(h, .45, .0022), b.inputs["Normal"])
    b.inputs["Specular IOR Level"].default_value = .25
    b.inputs["Sheen Weight"].default_value = .12
    return m


def _flip(chains):
    return chains + [[((-p[0], p[1], p[2]), r) for p, r in c] for c in chains]


class Body:
    def __init__(self, shirt=("8E2A1C", "C24A30"), trousers=("161C28", "2A3446")):
        skin = hands._skin()
        arm = bpy.data.armatures.new("body")
        self.root = R._link("body", arm)
        bpy.context.view_layer.objects.active = self.root
        bpy.ops.object.mode_set(mode="EDIT")
        for name, (parent, a, _) in JOINTS.items():
            b = arm.edit_bones.new(name)
            b.head, b.tail = a, V(a) + V((0, .05, 0))  # bones along +Y keep the body's own axes
            b.parent = arm.edit_bones[parent] if parent else None
        bpy.ops.object.mode_set(mode="OBJECT")
        for p in self.root.pose.bones:
            p.rotation_mode = "XYZ"
        self.root.hide_render = False
        C = arms.capsules
        head = [[((0, .004, .40), .058), ((0, -.002, .50), .052), ((0, -.005, .58), .053)], [((0, .018, .71), .098), ((0, -.012, .72), .096), ((0, -.022, .665), .078), ((0, -.045, .612), .047)],
                [((0, -.092, .69), .011), ((0, -.113, .655), .016)]]
        ears = _flip([[((.094, .008, .70), .014), ((.096, .012, .665), .012)]])
        fore = _flip([[((.19, 0, .41), .048), ((.262, 0, .33), .047), ((.29, 0, .29), .044), ((.335, 0, .225), .041), ((.38, -.01, .145), .042), ((.455, -.03, .015), .026)],
                      [((.455, -.03, .015), .026), ((.482, -.045, -.045), .030)]])
        fingers = _flip([[((.478 + .009 * k, -.072 + .019 * k, -.055), .0115), ((.497 + .011 * k, -.084 + .021 * k, -.10 - .006 * (k in (1, 2))), .0095), ((.500 + .011 * k, -.092 + .022 * k, -.138 - .010 * (k in (1, 2))), .0078)]
                         for k in range(4)] + [[((.463, -.058, -.012), .013), ((.468, -.095, -.045), .011), ((.470, -.108, -.078), .009)]])
        shoe = _flip([[((.105, .035, -.90), .042), ((.108, -.05, -.912), .040), ((.115, -.135, -.922), .036)], [((.105, .02, -.86), .040), ((.105, .03, -.90), .042)]])
        sole = _flip([[((.105, .045, -.938), .030), ((.110, -.05, -.938), .033), ((.116, -.145, -.938), .030)]])
        hair = [[((0, .030, .728), .100), ((0, .018, .748), .097)], [((0, .052, .69), .088), ((0, .055, .655), .066)], [((-.062, .02, .735), .05), ((.062, .02, .735), .05)]]
        rng, locks = __import__("random").Random(4), []
        for k in range(980):  # soft locks that lift off the head under water
            a, lift = k * 2.399, -.60 + 1.6 * (k + .5) / 980
            d = V((math.cos(a) * math.sqrt(1 - lift ** 2), math.sin(a) * math.sqrt(1 - lift ** 2) + .25, lift * 1.05)).normalized()
            if (d.y < -.35 and lift < .66) or (lift < .12 and d.y < .35):
                continue
            p, w, chain = V((0, .028, .722)) + d * .088, d.copy(), []
            for i in range(5):
                chain.append((tuple(p), .0078 * (1 - i / 5.2)))
                w = (w + V((rng.gauss(0, .30), rng.gauss(0, .30), .16))).normalized()
                p = p + w * .0128
            locks.append(chain)
        for k in range(520):  # the nape
            a, lift = k * 2.399, -.75 + 1.3 * (k + .5) / 520
            d = V((math.cos(a) * math.sqrt(1 - lift ** 2), math.sin(a) * math.sqrt(1 - lift ** 2), lift)).normalized()
            if d.y < .12:
                continue
            p, w, chain = V((0, .050, .672)) + V((d.x * .074, d.y * .062, d.z * .070)), d.copy(), []
            for i in range(5):
                chain.append((tuple(p), .0075 * (1 - i / 5.2)))
                w = (w * .8 + V((rng.gauss(0, .28), rng.gauss(0, .25), .30))).normalized()
                p = p + w * .0125
            locks.append(chain)
        down = lambda cs, lo: [[((p[0], p[1], p[2] - (.035 if p[2] > lo else 0)), r) for p, r in ch] for ch in cs]
        head, ears, hair = down(head, .59), down(ears, .59), down(hair, .5)
        locks = down(locks, .5)
        m_shirt, m_legs = knit("tee", *shirt), knit("jeans", *trousers, 1100.0, .020)
        m_hair = R.mottled("hair_dark", R.srgb("0C0806"), R.srgb("241812"), 90, 0.5, 0.7, distance=0.004)
        m_shoe, m_sole = R.mottled("shoe", R.srgb("B9B4AA"), R.srgb("E2DED4"), 30, 0.6, 0.2, distance=0.002), R.mottled("sole", R.srgb("D8D4CA"), R.srgb("F0ECE2"), 30, 0.7)
        self.meshes = []
        for name, chains, mat, voxel, it in (("skinbody", head + ears + fore + fingers, skin, .0055, 3), 
                                             ("shoe", shoe, m_shoe, .008, 4), ("sole", sole, m_sole, .008, 3), ("hair", hair, m_hair, .0042, 2)):
            o = C(name, chains, mat, voxel, it)
            if name == "hair":  # the locks are plain tapered tubes, joined on afterwards
                b = animals.Build()
                for ch in locks:
                    ps, rs = [V(p) for p, _ in ch], [r for _, r in ch]

                    def at(u, v, ps=ps, rs=rs):
                        p = V([animals.curve([q[i] for q in ps], u) for i in range(3)])
                        d = (ps[-1] - ps[0]).normalized()
                        a = d.orthogonal().normalized()
                        k = math.tau * v
                        return p + (a * math.cos(k) + d.cross(a) * math.sin(k)) * animals.curve(rs, u), (0, 0, 0)
                    b.grid(at, 7, 5, mat)
                self._bind(b.finish("hairlocks"))
            self._bind(o)

        def inside(poses, n):  # the waistband stays under the shirt
            z = poses[0][:, 2]
            k = np.clip((z + .20) / .08, 0, 1)[:, None]
            return poses - n * .034 * k

        def loose(poses, n):  # away from the trousers at the hips, and open towards the hem
            z = poses[0][:, 2]
            k = np.clip((.06 - z) / .18, 0, 1)[:, None]
            a = np.arctan2(poses[0][:, 1], poses[0][:, 0])[:, None]
            out = poses[0] * (1, 1, 0) / (np.linalg.norm(poses[0][:, :2], axis=1)[:, None] + 1e-6)
            return poses + out * k ** 1.4 * (.011 + .007 * np.sin(a * 5 + 1) + .004 * np.sin(a * 11))
        self.shirt, self.shirt_keys = simulated("shirt", m_shirt, loose, 2.6)
        self.jeans, self.jeans_keys = simulated("jeans", m_legs, inside, 1.8)
        lift = self.shirt.shape_key_add(name="lift")  # the hem rides up a little when you sink
        for v, q in zip(lift.data, self.shirt.data.vertices):
            k = max(0, min(1, (.10 - q.co.z) / .24)) ** 1.6
            a = math.atan2(q.co.y, q.co.x)
            v.co = q.co + V((q.co.x, q.co.y, 0)).normalized() * k * (.016 + .012 * math.sin(a * 3 + .5)) + V((0, 0, .035 * k))
        self.lift = lift
        self._rig(self.shirt)
        self._rig(self.jeans)

    def _bind(self, o):
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        o.modifiers.clear()
        o.data = me
        for p in me.polygons:
            p.use_smooth = True
        self._rig(o)

    def _rig(self, o):
        me = o.data
        names = list(JOINTS)
        groups = {n: o.vertex_groups.new(name=n) for n in names}
        seg = [(V(JOINTS[n][1]), V(JOINTS[n][2])) for n in names]
        for v in me.vertices:
            d = []
            for (a, b), n in zip(seg, names):
                k = max(0, min(1, (v.co - a).dot(b - a) / (b - a).length_squared))
                side = (n.endswith("_l") and v.co.x < -.005) or (n.endswith("_r") and v.co.x > .005)
                d.append(9 if side else (v.co - a.lerp(b, k)).length - (.07 if n in ("chest", "hips") else 0))
            low = min(d)
            w = [math.exp(-(x - low) / .022) for x in d]
            s = sum(w)
            for n, x in zip(names, w):
                if x / s > .01:
                    groups[n].add([v.index], x / s, "REPLACE")
        o.parent = self.root
        mod = o.modifiers.new("rig", "ARMATURE")
        mod.object = self.root
        self.meshes.append(o)

    def pose(self, fr, loc=None, rot=None, **turn):
        """turn: joint=(x, y, z) in degrees. x swings forward and back, y sideways."""
        if loc is not None:
            self.root.location = loc
            self.root.keyframe_insert("location", frame=fr)
        if rot is not None:
            self.root.rotation_euler = [math.radians(a) for a in rot]
            self.root.keyframe_insert("rotation_euler", frame=fr)
        for name, r in turn.items():
            b = self.root.pose.bones[name]
            b.rotation_euler = [math.radians(a) for a in r]
            b.keyframe_insert("rotation_euler", frame=fr)

    def cloth(self, fr, t, lift=.5, speed=2.2):
        drift(self.shirt_keys, fr, t * speed)
        drift(self.jeans_keys, fr, t * speed * .7 + 2)
        self.lift.value = lift * (.75 + .25 * math.sin(t * 2.3))
        self.lift.keyframe_insert("value", frame=fr)

    def sink(self, fr, t, loc, rot, panic=0.0, prone=False):
        """Limp fall on the back: arms and legs trail upward and sway."""
        s = lambda f, p: math.sin(t * f + p)
        self.cloth(fr, t, .55 + .35 * panic)
        k = 1 + 2.2 * panic
        if prone:  # face down: limbs trail up behind the back
            self.pose(fr, loc, rot, chest=(-10 + 3 * s(1.1, 0), 0, 0), head=(4 + 5 * s(.9, 2), 5 * s(.7, 0), 0), arm_l=(38 + 9 * s(1.3, .3), -44, 0), fore_l=(-18 + 9 * s(1.6, 1), 0, 0),
                      arm_r=(44 + 9 * s(1.2, 2.3), 48, 0), fore_r=(-24 + 9 * s(1.5, 3), 0, 0), leg_l=(14 + 8 * s(1.1, 4), -8, 0), shin_l=(30 + 9 * s(1.2, 1), 0, 0), foot_l=(30, 0, 0),
                      leg_r=(4 + 8 * s(1.0, 5.2), 9, 0), shin_r=(18 + 9 * s(1.3, 2.5), 0, 0), foot_r=(34, 0, 0))
            return
        self.pose(fr, loc, rot, chest=(10 + 3 * s(1.1, 0), 3 * s(.8, 1), 0), head=(16 + 5 * s(.9, 2), 5 * s(.7, 0), 0),
                  arm_l=(-62 + 9 * k * s(1.3 * k, .3), -26 + 6 * s(1.0, 1), 0), fore_l=(-22 + 9 * k * s(1.6 * k, 1), 0, 0), hand_l=(-12 + 8 * s(1.5, 2), 0, 0),
                  arm_r=(-52 + 9 * k * s(1.2 * k, 2.3), 30 + 6 * s(1.1, 3), 0), fore_r=(-30 + 9 * k * s(1.5 * k, 3), 0, 0), hand_r=(-14 + 8 * s(1.4, 4), 0, 0),
                  leg_l=(-36 + 7 * k * s(1.1 * k, 4), -6, 0), shin_l=(34 + 7 * s(1.2, 1), 0, 0), foot_l=(28, 0, 0),
                  leg_r=(-20 + 7 * k * s(1.0 * k, 5.2), 7, 0), shin_r=(20 + 7 * s(1.3, 2.5), 0, 0), foot_r=(32, 0, 0))


def _nail(b, tip, along, up, width, length):
    side = along.cross(up).normalized()

    def at(u, v):
        a = math.radians(52) * (2 * v - 1)
        x = -length + length * u - .0022 * (2 * v - 1) ** 2 * (u > .5)
        r = width * (1 - .12 * u ** 3)
        col = animals.mix(R.srgb("C08270"), R.srgb("D6AE9C"), max(0, 1 - u * 4))
        return tip + along * (x + .002) + side * r * math.sin(a) + up * (r * math.cos(a) + .0004), animals.mix(col, R.srgb("E2D4C2"), (u - .86) * 12)
    b.grid(at, 14, 12, animals.painted("nail", .22, .5, 90, .05))


def open_hand(side=-1, curl=0.25, spread=1.0, arm_to=(-.62, -.14, -.12)):
    """Your hand with loosely open fingers, bare forearm. side -1 right, +1 left. Origin near the fingertips, +X away from you, back of the hand up."""
    root = arms.obj("hand", None)
    rot = lambda p, q, a: q + Matrix.Rotation(a, 3, "Y") @ (p - q)
    fingers, tips = [], []
    for base, lens, r, yaw in (((-.086, .000, 0), (.040, .025, .021), .0112, .10), ((-.084, -.022, .002), (.045, .029, .022), .0114, .01), ((-.090, -.043, 0), (.041, .027, .022), .0108, -.09), ((-.101, -.061, -.005), (.032, .020, .019), .0094, -.22)):
        p, a, chain = V(base), curl * .35, [(tuple(base), r + .0022)]
        for n, l in enumerate(lens):
            d = V((math.cos(yaw * spread) * math.cos(a), math.sin(yaw * spread) * math.cos(a), -math.sin(a)))
            mid = p + d * l * .5
            p = p + d * l
            chain += [(tuple(mid), r * (.93 - .07 * n)), (tuple(p), r * (.97 - .09 * n) * (.84 if n == 2 else 1))]
            a += curl * (.9 if n == 0 else .7)
        fingers.append(chain)
        tips.append((p, d, r * .78))
    thumb = [((-.142, .006, -.016), .0190), ((-.118, .026, -.024), .0158), ((-.096, .040, -.030), .0132), ((-.074, .049, -.034), .0125), ((-.052, .054, -.040), .0092)]
    wrist = (-.172, -.026, -.012)
    palm = [[(wrist, .0235), ((c[0][0][0], c[0][0][1], c[0][0][2] - .004), .0148)] for c in fingers] + [[(wrist, .022), (thumb[0][0], .018)], [((-.14, -.045, -.012), .019), ((-.11, -.058, -.012), .016)]]
    tendons = [[((c[0][0][0] - .004, c[0][0][1], c[0][0][2] + .0088), .0032), ((-.15, -.018 + c[0][0][1] * .35, .006), .0028)] for c in fingers[:3]]
    fore = [(wrist, .0245), ((-.21, -.032, -.018), .0265), ((-.30, -.055, -.035), .036), (tuple(arm_to), .047)]
    flip = lambda ch: [((p[0], p[1] * -side, p[2]), r) for p, r in ch]
    h = arms.capsules("handskin", [flip(c) for c in fingers + [thumb, fore] + palm + tendons], hands._skin(), .0019, 5)
    h.parent = root
    b = animals.Build()
    for p, d, r in tips:
        up = V((math.sin(math.asin(max(-1, min(1, -d.z)))), 0, math.sqrt(max(0, 1 - d.z ** 2)))).normalized()
        f = lambda q: V((q.x, q.y * -side, q.z))
        _nail(b, f(p), f(d), up, r, .0135)
    b.finish("nail", root)
    return root
