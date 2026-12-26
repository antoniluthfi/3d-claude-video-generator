"""First-person arms and hands for POV shots (runs inside Blender). Axes: +X forward, +Y left, +Z up.

    import viewer_arms as arms
    right = arms.make_arm(-1, ("relaxed", "point"))          # -1 right hand, +1 left
    arms.pose_arm(right, frame, tip, q, arms.own_shoulder(cam_pos, -1), "point")

Poses: point, grip, relaxed, pinch. `tip` is the index fingertip when pointing; for grip/relaxed use
palm_at(object_point, q, side). q turns the hand's +X toward where it reaches. natural=True (default)
keeps the wrist nearly straight and runs the sleeve back to the body; pass natural=False for the arms
of other characters. Call make_arm after shotkit is imported (it resets the file on import).
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

from shotkit import show

def paint(name, color, rough=0.5, grain=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    if grain:
        tc, no, bump = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeTexNoise"), N.new("ShaderNodeBump")
        no.inputs["Scale"].default_value = 420
        bump.inputs["Strength"].default_value = grain
        bump.inputs["Distance"].default_value = 0.002
        L.new(tc.outputs["Object"], no.inputs["Vector"])
        L.new(no.outputs["Fac"], bump.inputs["Height"])
        L.new(bump.outputs[0], bsdf.inputs["Normal"])
    return m


def skin():
    m = paint("skin", (0.55, 0.27, 0.17), 0.5, 0.5)
    m.node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"].default_value = 0.25
    m.node_tree.nodes["Principled BSDF"].inputs["Subsurface Scale"].default_value = 0.008
    return m


def obj(name, me, loc=(0, 0, 0), rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    return o


def mesh_from(bm, material):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("m")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(40))
    return me


def palm_at(point, q, side):
    """Hand position that puts the palm of a hand on `point`."""
    return Vector(point) - q @ Vector((-0.105, -0.022 if side < 0 else 0.022, -0.028))


def capsules(name, chains, material, voxel, smooth_iter=6):
    """Fuse tapered chains of (point, radius) into one soft organic mesh."""
    bm = bmesh.new()
    for chain in chains:
        for (p0, r0), (p1, r1) in zip(chain, chain[1:]):
            p0, p1 = Vector(p0), Vector(p1)
            steps = max(2, int((p1 - p0).length / (min(r0, r1) * 0.35)))
            for i in range(steps + 1):
                t = i / steps
                bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r0 + (r1 - r0) * t,
                                           matrix=Matrix.Translation(p0.lerp(p1, t)))
    o = obj(name, mesh_from(bm, material))
    rm = o.modifiers.new("fuse", "REMESH")
    rm.mode, rm.voxel_size, rm.use_smooth_shade = "VOXEL", voxel, True
    sm = o.modifiers.new("relax", "SMOOTH")
    sm.iterations, sm.factor = smooth_iter, 0.7
    return o


def right_hand(pose="point", cloth=None):
    """Right hand. Its origin is the index fingertip, pointing along +X."""
    root = obj("hand", None)
    index = [((-0.085, 0.000, 0.000), 0.0125), ((-0.048, 0.000, 0.002), 0.0108),
             ((-0.024, 0.000, 0.001), 0.0100), ((-0.008, 0.000, 0.000), 0.0082)]
    middle = [((-0.088, -0.022, -0.002), 0.0128), ((-0.056, -0.024, -0.012), 0.0108),
              ((-0.060, -0.023, -0.038), 0.0098), ((-0.078, -0.022, -0.042), 0.0085)]
    ring = [((-0.094, -0.042, -0.006), 0.0122), ((-0.066, -0.044, -0.018), 0.0102),
            ((-0.070, -0.042, -0.042), 0.0093), ((-0.088, -0.040, -0.044), 0.0082)]
    little = [((-0.102, -0.059, -0.012), 0.0108), ((-0.079, -0.061, -0.024), 0.0090),
              ((-0.083, -0.058, -0.044), 0.0080), ((-0.098, -0.055, -0.045), 0.0072)]
    if pose == "grip":
        index = [((-0.085, 0.000, 0.000), 0.0125), ((-0.052, 0.000, -0.010), 0.0108),
                 ((-0.055, 0.000, -0.036), 0.0100), ((-0.073, 0.000, -0.040), 0.0084)]
    elif pose == "relaxed":
        index = [((-0.085, 0.000, 0.000), 0.0125), ((-0.050, 0.000, -0.006), 0.0108),
                 ((-0.031, 0.000, -0.021), 0.0099), ((-0.022, 0.000, -0.034), 0.0082)]
        middle = [((-0.088, -0.022, -0.002), 0.0128), ((-0.052, -0.024, -0.010), 0.0108),
                  ((-0.034, -0.024, -0.027), 0.0098), ((-0.028, -0.023, -0.042), 0.0083)]
    thumb = [((-0.140, 0.004, -0.022), 0.0190), ((-0.104, 0.014, -0.032), 0.0140),
             ((-0.076, 0.004, -0.040), 0.0112), ((-0.058, -0.008, -0.040), 0.0088)]
    if pose == "pinch":  # thumb and index meet, for turning knobs
        index = [((-0.085, 0.000, 0.000), 0.0125), ((-0.046, 0.000, 0.005), 0.0108),
                 ((-0.020, 0.000, 0.002), 0.0098), ((-0.002, 0.000, -0.006), 0.0080)]
        thumb = [((-0.140, 0.004, -0.022), 0.0190), ((-0.094, 0.018, -0.040), 0.0140),
                 ((-0.054, 0.018, -0.042), 0.0110), ((-0.022, 0.008, -0.036), 0.0086)]
    wrist = (-0.172, -0.026, -0.022)
    palm = [[(wrist, 0.026), ((b[0][0][0], b[0][0][1], b[0][0][2] - 0.004), 0.0155)]
            for b in (index, middle, ring, little)]
    arm = [(wrist, 0.026), ((-0.225, -0.040, -0.036), 0.030)]
    h = capsules("handskin", [index, middle, ring, little, thumb, arm] + palm, skin(), 0.0022, 8)
    h.parent = root
    if pose == "point":
        nail_bm = bmesh.new()
        bmesh.ops.create_cube(nail_bm, size=1)
        bmesh.ops.scale(nail_bm, vec=(0.017, 0.0115, 0.0024), verts=nail_bm.verts)
        nail = obj("nail", mesh_from(nail_bm, paint("nail", (0.55, 0.24, 0.19), 0.25)), (-0.0155, 0, 0.0088), (0, 0.06, 0))
        nail.parent = root
    cloth = cloth or paint("sleeve", (0.19, 0.055, 0.03), 0.95, 1.0)
    cuff = capsules("cuff", [[((-0.222, -0.040, -0.036), 0.0385), ((-0.262, -0.050, -0.045), 0.040)]],
                    cloth, 0.004, 3)
    cuff.parent = root
    return root


# ---------------------------------------------------------------- arms
UPPER, FORE = 0.33, 0.30
WRIST = Vector((-0.240, -0.044, -0.040))  # in hand space, inside the cuff


def limb(name, length, r0, r1, cloth):
    """Sleeve segment running from its origin along +X."""
    o = capsules(name, [[((0, 0, 0), r0), ((length * 0.5, 0, 0), (r0 + r1) / 2 * 1.06),
                         ((length, 0, 0), r1)]], cloth, 0.006, 3)
    o.rotation_mode = "QUATERNION"
    return o


ROOT_LEN = 0.45


def make_arm(side, poses=("point",), cloth=None):
    """side: -1 right, +1 left. The left hand is the right one mirrored."""
    cloth = cloth or paint("sleeve", (0.19, 0.055, 0.03), 0.95, 1.0)
    hands = {}
    for pose in poses:
        hand = right_hand(pose, cloth)
        hand.scale = (1, 1 if side < 0 else -1, 1)
        hand.rotation_mode = "QUATERNION"
        hands[pose] = hand
    root = limb("armroot", ROOT_LEN, 0.064, 0.062, cloth)  # sleeve running back to the body
    root.hide_render = root.hide_viewport = True
    return {"side": side, "hands": hands, "root": root, "upper": limb("upperarm", UPPER, 0.062, 0.048, cloth),
            "fore": limb("forearm", FORE, 0.050, 0.037, cloth)}


def own_shoulder(cam_pos, side):
    return cam_pos + Vector((0.015, side * 0.15, -0.285))


WRIST_BEND = math.radians(18)  # most the viewer's hand may angle away from the forearm


def solve_elbow(shoulder, wrist, pole):
    """Two-bone solution; leans the shoulder forward rather than stretch the arm."""
    reach = wrist - shoulder
    limit = (UPPER + FORE) * 0.97
    if reach.length > limit:
        shoulder = wrist - reach.normalized() * limit
        reach = wrist - shoulder
    d = max(reach.length, abs(UPPER - FORE) + 0.01)
    axis = reach.normalized()
    bend = (pole - axis * pole.dot(axis)).normalized()
    along = (UPPER ** 2 - FORE ** 2 + d ** 2) / (2 * d)
    return shoulder, shoulder + axis * along + bend * math.sqrt(max(0.0, UPPER ** 2 - along ** 2))


def pose_arm(arm, frame, tip, q, shoulder, pose=None, natural=True):
    """Put the hand at `tip` (index fingertip when pointing) and join it to `shoulder`."""
    side = arm["side"]
    anchor_shoulder = shoulder
    pose = pose or next(iter(arm["hands"]))
    mirror = 1 if side < 0 else -1
    offset = Vector((WRIST.x, WRIST.y * mirror, WRIST.z))
    # elbows hang low; the viewer's flare outward so forearms enter from the sides
    pole = Vector((0.0, side * 0.75, -0.65)) if natural else Vector((0.1, side * 0.15, -1.0))
    if natural:  # turn the hand toward the forearm while the touching part stays put
        # one pivot per arm, so switching hand shapes mid-motion cannot make it jump
        task = next((name for name in arm["hands"] if name != "relaxed"), "relaxed")
        contact = {"point": Vector((0, 0, 0)), "pinch": Vector((-0.012, -0.005 * mirror, -0.019))}.get(
            task, Vector((-0.105, -0.022 * mirror, -0.028)))
        anchor = tip + q @ contact
        hand_axis = Vector((0.93, 0.25 * mirror, 0.25)).normalized()
        for _ in range(6):
            wrist = tip + q @ offset
            _s, elbow = solve_elbow(shoulder, wrist, pole)
            have, want = q @ hand_axis, (wrist - elbow).normalized()
            angle = have.angle(want)
            if angle <= WRIST_BEND:
                break
            turn = Quaternion().slerp(have.rotation_difference(want), (angle - WRIST_BEND) / angle)
            q = turn @ q
            tip = anchor - q @ contact
    for name, hand in arm["hands"].items():
        show(hand, name == pose, frame)
        hand.location, hand.rotation_quaternion = tip, q
    wrist = tip + q @ offset
    shoulder, elbow = solve_elbow(shoulder, wrist, pole)
    if natural:  # so a leaning shoulder never shows as a floating stump
        back = anchor_shoulder + Vector((-0.12, side * 0.06, -0.30)) - shoulder
        root = arm["root"]
        show(root, True, frame)
        root.location, root.rotation_quaternion = shoulder, back.to_track_quat("X", "Z")
        root.scale = (back.length / ROOT_LEN, 1, 1)
        for path in ("location", "rotation_quaternion", "scale"):
            root.keyframe_insert(path, frame=frame)
    for o, p0, p1 in ((arm["upper"], shoulder, elbow), (arm["fore"], elbow, wrist)):
        o.location = p0
        o.rotation_quaternion = (p1 - p0).to_track_quat("X", "Z")
    for o in list(arm["hands"].values()) + [arm["upper"], arm["fore"]]:
        o.keyframe_insert("location", frame=frame)
        o.keyframe_insert("rotation_quaternion", frame=frame)
    return shoulder
