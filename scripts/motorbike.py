"""A life-size scooter with a helmeted rider, or with the viewer's own arms, legs, dial and mirrors.

    bike = motorbike.Motorbike(rider=True)                       # seen from outside
    bike = motorbike.Motorbike()                                 # the viewer rides
    at = bike.ride(frame, t, x, speed=42)                        # every frame; drives towards +X
    viewer's camera: at + (-0.25, 0, 1.66) looking at at + (6, 0.15, 0.95), lens 16.5
    close on the dial: at + (-0.03, 0.01, 1.5) looking at at + (0.4, 0, 1.085), lens 27
The dial always shows gear 2. ash_behind=True puts a growing ash cloud in the mirrors. Show the rider, not only the
handlebar, in at least one shot: a video with the handlebar alone was sent back.
"""
import math
import os

import bmesh
import bpy
from mathutils import Vector as V

import ash
import fauna
import hands
import parts
import realism as R
import shotkit as kit
import viewer_arms as arms

K = 1.45  # fauna's scooter at life size


def rounded(loc, size, m, parent=None, rot=(0, 0, 0), r=0.01):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.bevel(bm, geom=bm.edges, offset=min(r, min(size) * 0.45), segments=3, affect="EDGES")
    me = bpy.data.meshes.new("rounded")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(40))
    return R._link("rounded", me, parent, loc, rot)


class Motorbike:
    """rider=True: seen from outside. rider=False: what the rider sees of themselves (arms and legs)."""

    def __init__(self, rider=False, colour="8E1812", ash_behind=False):
        self.ash_behind = ash_behind
        self.root = r = R._link("bike", None)
        body = fauna.scooter(0, 0, colour, parent=r)
        body.scale = (K,) * 3
        black = R.mottled("bk_black", R.srgb("0E0E10"), R.srgb("26262A"), 30, 0.55, 0.3, "Object", 0.002)
        chrome = R.mottled("bk_chrome", R.srgb("8A8E94"), R.srgb("C8CCD0"), 9, 0.2, 0.05)
        chrome.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1.0
        for s in (-1, 1):
            shell = parts.lathe("mirror", [(0.001, -0.022), (0.04, -0.018), (0.058, -0.004), (0.06, 0.004), (0.055, 0.006)], black, 32, (0.305, s * 0.345, 1.30), r)
            shell.rotation_euler = V((-1, -s * 0.12, 0.16)).to_track_quat("Z", "Y").to_euler()
            shell.scale = (1.3, 1.0, 1.0)
            glass = parts.lathe("glass", [(0.001, 0.0045), (0.056, 0.0045)], self.mirror(), 32, shell.location, r)
            glass.rotation_euler, glass.scale = shell.rotation_euler, shell.scale
        jeans = R.mottled("jeans", R.srgb("1A2230"), R.srgb("3A475C"), 16, 0.95, 0.6, "Object", 0.01)
        shoe = R.mottled("shoe", R.srgb("141414"), R.srgb("3A3836"), 20, 0.7, 0.4, "Object", 0.004)
        jacket = R.mottled("jacket", R.srgb("1E2A34"), R.srgb("34485A"), 22, 0.9, 0.35, "Object", 0.003)
        for s in (-1, 1):
            leg = arms.capsules("leg", [[((-0.30, s * 0.10, 0.93), 0.098), ((0.0, s * 0.165, 0.97), 0.088), ((0.20, s * 0.20, 0.95), 0.068), ((0.19, s * 0.19, 0.80), 0.062), ((0.10, s * 0.17, 0.42), 0.048)]], jeans, 0.014)
            foot = arms.capsules("shoe", [[((0.08, s * 0.17, 0.375), 0.048), ((0.20, s * 0.18, 0.36), 0.042), ((0.27, s * 0.18, 0.352), 0.032)]], shoe, 0.010)
            leg.parent = foot.parent = r
        self.arms = []
        if rider:
            coat = [[((-0.30, 0, 0.95), 0.15), ((-0.27, 0, 1.12), 0.145), ((-0.17, 0, 1.33), 0.165), ((-0.12, 0, 1.45), 0.08)]]
            for s in (-1, 1):
                coat.append([((-0.14, s * 0.10, 1.40), 0.10), ((-0.11, s * 0.19, 1.385), 0.078), ((0.06, s * 0.335, 1.17), 0.056), ((0.33, s * 0.345, 1.115), 0.040)])
            arms.capsules("coat", coat, jacket, 0.014).parent = r
            skin = hands._skin()
            for s in (-1, 1):
                arms.capsules("fist", [[((0.34, s * 0.345, 1.115), 0.034), ((0.40, s * 0.345, 1.115), 0.043), ((0.44, s * 0.33, 1.10), 0.036)]], skin, 0.009).parent = r
            arms.capsules("neck", [[((-0.11, 0, 1.45), 0.06), ((-0.08, 0, 1.56), 0.058)]], skin, 0.012).parent = r
            shellm = R.mottled("helmet", R.srgb("C8C4BA"), R.srgb("E4E0D6"), 4, 0.25, 0.05)
            arms.capsules("helmet", [[((-0.085, 0, 1.66), 0.142), ((-0.035, 0, 1.655), 0.135)], [((0.02, 0, 1.565), 0.07), ((-0.06, 0, 1.56), 0.10)]], shellm, 0.012).parent = r
            fauna.ball((0.035, 0, 1.67), (0.17, 0.225, 0.125), parts.flat("visor", "08090B", 0.06), r)
            bag = R.mottled("bag", R.srgb("2A2A22"), R.srgb("55523F"), 20, 0.95, 0.5, "Object", 0.006)
            arms.capsules("bag", [[((-0.40, -0.07, 1.10), 0.10), ((-0.34, -0.07, 1.34), 0.09)], [((-0.40, 0.07, 1.10), 0.10), ((-0.34, 0.07, 1.34), 0.09)]], bag, 0.016).parent = r
            beam = parts.flat("headlamp", "FFF0C8", 0.2, emit=14)
            fauna.ball((0.612, 0, 1.044), (0.06, 0.12, 0.08), beam, r)
            lamp = parts.lamp((0.9, 0, 1.0), 60, (1, .88, .66), 0.1)
            lamp.parent = r
        for o in list(body.children):  # the stock indicators are too big from the rider's seat
            if o.name.startswith("ball") and abs(o.location.x - 0.34) < 0.01 and abs(abs(o.location.y) - 0.125) < 0.01:
                o.scale = (0.06, 0.02, 0.018)
        paint = R.mottled("bk_red", tuple(0.6 * c for c in R.srgb(colour)), R.srgb(colour), 4, 0.25, 0.03)
        paint.node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = 0.6
        # handlebar cowl across the bar, inner shield with a glove box, footboard tunnel
        fauna.loft([(0.445, -0.235, 1.095, 0.026, 0.022), (0.452, -0.17, 1.115, 0.045, 0.036), (0.462, -0.08, 1.135, 0.075, 0.056), (0.468, 0, 1.142, 0.088, 0.064),
                    (0.462, 0.08, 1.135, 0.075, 0.056), (0.452, 0.17, 1.115, 0.045, 0.036), (0.445, 0.235, 1.095, 0.026, 0.022)], paint, r, name="cowl")
        fauna.loft([(0.40, 0, 1.06, 0.10, 0.03), (0.385, 0, 0.98, 0.20, 0.035), (0.345, 0, 0.84, 0.235, 0.085), (0.30, 0, 0.62, 0.20, 0.085), (0.27, 0, 0.40, 0.16, 0.03)], black, r, name="shield")
        rounded((0.272, 0.0, 0.86), (0.03, 0.26, 0.16), black, r, (0, 0.18, 0), 0.02)
        parts.cylinder((0.325, -0.13, 0.975), 0.016, 0.02, chrome, (0, math.radians(80), 0), r, 20)
        # dial in a pod on the handlebar cowl
        face = R._link("face", None, r, (0.385, 0, 1.205), V((-0.66, 0, 0.75)).to_track_quat("Z", "X").to_euler())
        parts.lathe("pod", [(0.02, -0.075), (0.062, -0.06), (0.073, -0.02), (0.074, 0.004), (0.069, 0.010), (0.060, 0.009), (0.055, 0.003)], black, 64, (0, 0, 0), face)
        for s, c in ((1, "FFB020"), (-1, "2A4A30")):
            parts.cylinder((-0.050, s * 0.060, -0.004), 0.006, 0.012, parts.flat("lamp" + c, c, 0.3, emit=1.2 if s > 0 else 0), (0, 0, 0), face, 20)
        disc = parts.flat("dial", "0B0D10", 0.35)
        parts.cylinder((0, 0, 0), 0.056, 0.006, chrome, (0, 0, 0), face, 40)
        parts.cylinder((0, 0, 0.002), 0.052, 0.006, disc, (0, 0, 0), face, 40)
        white, amber = parts.flat("dial_ink", "F2EEE2", 0.5, emit=1.1), parts.flat("dial_red", "FF3A18", 0.5, emit=1.8)
        green = parts.flat("dial_green", "4CFF7A", 0.5, emit=2.2)
        # x of the face is up, y is left
        for i in range(29):
            a = math.radians(225 - 270 * i / 28)
            d = V((math.sin(a), -math.cos(a), 0))
            big = i % 4 == 0
            parts.box(d * (0.0445 if big else 0.0465) + V((0, 0, 0.0055)), (0.009 if big else 0.005, 0.0014 if big else 0.0008, 0.0004), white, face, (0, 0, math.atan2(d.y, d.x)))
            if big:
                self.ink(str(i // 4 * 20), d * 0.0335, 0.0088, white, face)
        self.ink("km/h", (-0.012, 0, 0), 0.0075, white, face)
        self.ink("2", (-0.030, 0, 0), 0.016, green, face)
        self.needle = R._link("needle", None, face, (0, 0, 0.0068))
        parts.box((0.017, 0, 0), (0.046, 0.0018, 0.0008), amber, self.needle)
        parts.cylinder((0, 0, 0), 0.005, 0.003, disc, (0, 0, 0), self.needle)
        if not rider:
            self.arms = [(s, arms.make_arm(s, ("grip",), jacket)) for s in (-1, 1)]
            skin = hands._skin()
            for s, arm in self.arms:
                for o in arm["hands"]["grip"].children_recursive:
                    if o.type == "MESH" and o.name.startswith("handskin"):
                        o.data.materials[0] = skin

    def ink(self, body, at, size, m, parent):
        cu = bpy.data.curves.new("ink", "FONT")
        cu.body, cu.size, cu.align_x, cu.align_y = body, size, "CENTER", "CENTER"
        cu.materials.append(m)
        o = R._link("ink", cu, parent, V(at) + V((0, 0, 0.0056)), (0, 0, -math.pi / 2))
        return o

    def mirror(self):
        """What a mirror shows: sky over the road, or with ash_behind the cloud coming after you, growing."""
        if "bk_mirror" in bpy.data.materials:
            return bpy.data.materials["bk_mirror"]
        m, g, b = R.surface("bk_mirror", 0.15)
        co = g.add("TexCoord").outputs["Object"]
        sep = g.add("SeparateXYZ")
        g.L.new(co, sep.inputs[0])
        b.inputs["Emission Strength"].default_value = 0.55
        b.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1)
        tones = ("2A2624", "332D2A", "6A5548", "3A3230") if self.ash_behind else ("3A3A3C", "55554F", "C9D8E2", "6F9CC8")
        sky = g.ramp(g.map(sep.outputs[1], -0.05, 0.06), [(at, R.srgb(c)) for at, c in zip((0.0, 0.28, 0.30, 1.0), tones)])
        if not self.ash_behind:
            g.L.new(sky, b.inputs["Emission Color"])
            return m
        grow = g.N.new("ShaderNodeValue")
        grow.name = "roll"
        at = g.N.new("ShaderNodeVectorMath")
        at.operation = "SCALE"
        g.L.new(co, at.inputs[0])
        g.L.new(grow.outputs[0], at.inputs["Scale"])
        tex = g.N.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(ash.PICTURES, "heap1.png"), check_existing=True)
        tex.extension = "CLIP"
        g.L.new(g.vmath("ADD", at.outputs[0], (0.5, 0.56, 0)), tex.inputs["Vector"])
        mix = g.add("Mix")
        mix.data_type = "RGBA"
        g.L.new(g.math("MULTIPLY", tex.outputs["Alpha"], g.map(sep.outputs[1], -0.022, -0.014)), mix.inputs["Factor"])
        g.L.new(sky, mix.inputs["A"])
        g.L.new(tex.outputs["Color"], mix.inputs["B"])
        g.L.new(mix.outputs["Result"], b.inputs["Emission Color"])
        return m

    def ride(self, frame, t, x, speed=42, shake=0.005, lean=0.0, y=-1.5):
        """Key the bike for one frame, driving towards +X; speed is what the dial shows. Returns its place, for the camera."""
        at = V((x, y, 0)) + kit.jitter(t * 1.8, shake)
        ash.key(self.root, frame, at, (lean, 0, 0))
        ash.key(self.needle, frame, rot=(0, 0, math.radians(135 - 270 * speed / 140)))
        if self.ash_behind:
            roll = bpy.data.materials["bk_mirror"].node_tree.nodes["roll"].outputs[0]
            roll.default_value = 8.6 - 0.75 * t
            roll.keyframe_insert("default_value", frame=frame)
        for s, arm in self.arms:
            q = kit.quat((0.95, s * 0.10, -0.30))
            grip = V((0.415, s * 0.335, 1.092)) + at
            arms.pose_arm(arm, frame, arms.palm_at(grip, q, s), q, V((-0.07, s * 0.21, 1.33)) + at, "grip")
        return at
