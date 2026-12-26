"""Game-style rigged characters (Quaternius, CC0) animated or posed from Blender shot scripts.

The models are not part of this skill. Ask the user before downloading, check on each model's page that
the author is Quaternius and the licence CC0 (other authors there use CC-BY), and save them with a
SOURCES.txt in <project>/assets/quaternius/.

    Creator: https://quaternius.com/packs/ultimatemodularcharacters.html (Google Drive, often over quota)
    Mirror:  https://poly.pizza/m/<id>; the page holds a https://static.poly.pizza/<uuid>.glb link
             astronaut suit 3hC2i0CTuO, man in hoodie gKLBoRsyKe, man in T-shirt kZ3DmIoGip

Built-in animations include Idle, Walk, Run, Wave, Interact, Death, Roll. There is no riding or driving
pose: use seat(). Faces cannot emote; show feelings with the body (head drops, arm falls).

    import characters
    who = characters.Character(path_to_glb, height=1.8, parent=bike, glow=0.3)
    who.root.rotation_euler = (0, 0, math.pi / 2)          # they face -Y until turned
    bpy.context.view_layer.update()
    poses = [who.sample("Wave", shot.seconds(f) - shot.start) for f in shot.frames]
    for f, pose in zip(shot.frames, poses):                 # sample everything first, then key
        who.set_pose(pose); who.turn("Head", 0.4 * sad, (1, 0, 0)); who.key(f)

All positions given to move/point/reach are in the character's own space before `height` scaling: about
1.85 tall, facing -Y, its left towards +X.
"""
import math

import bpy
from mathutils import Matrix, Vector


def _update():
    bpy.context.view_layer.update()


def matte(m, glow=0.0, lighten=0.0):
    """The files import as dark metal: make them painted toys. glow lifts them out of shadow, lighten
    whitens the grey and dark parts (not the coloured ones) so a figure reads against a night sky."""
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    for name, value in (("Metallic", 0.0), ("Roughness", 0.65)):
        for link in list(b.inputs[name].links):
            links.remove(link)
        b.inputs[name].default_value = value
    base = b.inputs["Base Color"]
    if lighten and not base.links:
        rgb = list(base.default_value)[:3]
        if max(rgb) - min(rgb) < 0.12:
            base.default_value = (*[v + (0.85 - v) * lighten for v in rgb], 1)
    if glow:
        if base.links:
            links.new(base.links[0].from_socket, b.inputs["Emission Color"])
        else:
            b.inputs["Emission Color"].default_value = base.default_value
        b.inputs["Emission Strength"].default_value = glow


class Character:
    def __init__(self, path, height=1.75, parent=None, glow=0.0, lighten=0.0):
        before, acts = set(bpy.data.objects), set(bpy.data.actions)
        bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
        for o in [o for o in new if o.name.startswith("Icosphere")]:  # bone display shape, not the model
            new.remove(o)
            bpy.data.objects.remove(o)
        self.arm = next(o for o in new if o.type == "ARMATURE")
        self.actions = {a.name.split("|")[-1].split(".")[0]: a for a in bpy.data.actions if a not in acts}
        if self.arm.animation_data:
            self.arm.animation_data_clear()
        self.root = bpy.data.objects.new("character", None)
        bpy.context.scene.collection.objects.link(self.root)
        for o in new:
            if o.parent is None:
                o.parent = self.root
        for m in {slot.material for o in new if o.type == "MESH" for slot in o.material_slots}:
            matte(m, glow, lighten)
        _update()
        tall = (self.arm.matrix_world @ self.arm.data.bones["Head"].head_local).z / 0.86
        self.root.scale = (height / tall,) * 3
        self.root.parent = parent
        self.reset()

    def reset(self):
        for pb in self.arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        _update()

    def _space(self):
        return self.root.matrix_world.inverted() @ self.arm.matrix_world

    def pos(self, bone):
        return self._space() @ self.arm.pose.bones[bone].head

    def _apply(self, bone, m):
        pb, s = self.arm.pose.bones[bone], self._space()
        pb.matrix = s.inverted() @ m @ s @ pb.matrix
        _update()

    def _around(self, bone, rotation):
        p = self.pos(bone)
        self._apply(bone, Matrix.Translation(p) @ rotation @ Matrix.Translation(-p))

    def move(self, bone, to):
        self._apply(bone, Matrix.Translation(Vector(to) - self.pos(bone)))

    def turn(self, bone, angle, axis):
        self._around(bone, Matrix.Rotation(angle, 4, Vector(axis)))

    def point(self, bone, child, direction):
        """Turn `bone` so that `child`'s head lies in `direction` from it."""
        here = self.pos(child) - self.pos(bone)
        self._around(bone, here.rotation_difference(Vector(direction)).to_matrix().to_4x4())

    def _joint(self, a, target, l1, l2, pole):
        """Where the middle joint goes so a chain l1 + l2 from a reaches target, bending towards pole."""
        d = target - a
        n = max(abs(l1 - l2) + 1e-3, min(d.length, l1 + l2 - 1e-3))
        d.normalize()
        along = (l1 * l1 - l2 * l2 + n * n) / (2 * n)
        side = pole - a
        side = (side - d * side.dot(d)).normalized()
        return a + d * along + side * math.sqrt(max(0.0, l1 * l1 - along * along))

    def reach_hand(self, side, target, pole):
        """side "L" or "R": put the wrist at target, elbow towards pole."""
        upper, lower, wrist = f"UpperArm.{side}", f"LowerArm.{side}", f"Wrist.{side}"
        a, t = self.pos(upper), Vector(target)
        joint = self._joint(a, t, (self.pos(lower) - a).length, (self.pos(wrist) - self.pos(lower)).length, Vector(pole))
        self.point(upper, lower, joint - a)
        self.point(lower, wrist, t - self.pos(lower))

    def follow_foot(self, side):
        """The foot bones hang from Root in this rig, not from the leg: carry the shoe along with the shin,
        or the built-in animations leave it behind."""
        shin, foot = self.arm.pose.bones[f"LowerLeg.{side}"], self.arm.pose.bones[f"Foot.{side}"]
        foot.matrix = shin.matrix @ shin.bone.matrix_local.inverted() @ foot.bone.matrix_local
        _update()

    def reach_foot(self, side, target, pole):
        """Put the ankle at target, knee towards pole."""
        upper, lower = f"UpperLeg.{side}", f"LowerLeg.{side}"
        hip, t = self.pos(upper), Vector(target)
        thigh = (self.pos(lower) - hip).length
        self.follow_foot(side)
        shin = (self.pos(f"Foot.{side}") - self.pos(lower)).length
        knee = self._joint(hip, t, thigh, shin, Vector(pole))
        self.point(upper, lower, knee - hip)
        self.follow_foot(side)
        here = self.pos(lower)
        self._around(lower, (self.pos(f"Foot.{side}") - here).rotation_difference(t - here).to_matrix().to_4x4())
        self.follow_foot(side)

    def sample(self, action, seconds, fps=24.0):
        """Local pose of every bone at a time in a looping built-in action."""
        a = self.actions[action]
        self.arm.animation_data_create().action = a
        if a.slots:
            self.arm.animation_data.action_slot = a.slots[0]
        first, last = a.frame_range
        f = first + (seconds * fps) % (last - first)
        bpy.context.scene.frame_set(int(f), subframe=f - int(f))
        pose = {pb.name: pb.matrix_basis.copy() for pb in self.arm.pose.bones}
        self.arm.animation_data_clear()
        return pose

    def set_pose(self, pose, other=None, mix=0.0):
        for pb in self.arm.pose.bones:
            m = pose[pb.name]
            if other and mix > 0:
                (l1, r1, s1), (l2, r2, s2) = m.decompose(), other[pb.name].decompose()
                m = Matrix.LocRotScale(l1.lerp(l2, mix), r1.slerp(r2, mix), s1.lerp(s2, mix))
            pb.matrix_basis = m
        _update()
        for side in "LR":
            self.follow_foot(side)

    def key(self, frame):
        for pb in self.arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert("location", frame=frame)
            pb.keyframe_insert("rotation_quaternion", frame=frame)


def seat(c, hips, grip, footrest, lean=math.radians(38)):
    """Sit astride something (motorbike, horse, chair). Points are (forward, side, up) of the vehicle, in
    character units, with the vehicle's origin where the character's root is; side is mirrored."""
    def at(p, s=1.0):
        return Vector((s * p[1], -p[0], p[2]))

    c.move("Body", at(hips))
    for bone, share in (("Abdomen", 0.6), ("Torso", 0.4), ("Neck", -0.4), ("Head", -0.4)):
        c.turn(bone, lean * share, (1, 0, 0))
    for side, s in (("L", 1.0), ("R", -1.0)):
        c.reach_hand(side, at(grip, s), at((-0.1, 0.7, 0.8), s))
        c.reach_foot(side, at(footrest, s), at((footrest[0] + 0.36, footrest[1] + 0.03, footrest[2] + 0.8), s))
