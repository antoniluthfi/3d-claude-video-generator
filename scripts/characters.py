"""Game-style rigged characters (Quaternius, CC0) animated or posed from Blender shot scripts.

The models are not part of this skill. Ask the user before downloading, check on each model's page that
the author is Quaternius and the licence CC0 (other authors there use CC-BY), and save them with a
SOURCES.txt in <project>/assets/quaternius/.

    Creator: https://quaternius.com/packs/ultimatemodularcharacters.html (Google Drive, often over quota)
    Mirror:  https://poly.pizza/m/<id>; the page holds a https://static.poly.pizza/<uuid>.glb link
             astronaut suit 3hC2i0CTuO, man in hoodie gKLBoRsyKe, man in T-shirt kZ3DmIoGip, woman jpKRgGDxhk

Built-in animations include Idle, Walk, Run, Wave, Interact, Death, Roll. There is no riding or driving
pose: use seat(). Faces cannot emote; show feelings with the body (head drops, arm falls).

    import characters
    who = characters.Character(path_to_glb, height=1.8, parent=bike, glow=0.3)
    who.root.rotation_euler = (0, 0, math.pi / 2)          # they face -Y until turned
    bpy.context.view_layer.update()
    poses = [who.sample("Wave", shot.seconds(f) - shot.start) for f in shot.frames]
    for f, pose in zip(shot.frames, poses):                 # sample everything first, then key
        who.set_pose(pose); who.turn("Head", 0.4 * sad, (1, 0, 0)); who.key(f)

For many people at once use Crowd (bottom of this file).

All positions given to move/point/reach are in the character's own space before `height` scaling: about
1.85 tall, facing -Y, its left towards +X. Packs with other file units are converted to this.

Women (the woman model above): her "Idle" holds the right arm out, call relax() after set_pose; "Standing"
is a get-up move, not a standing pose. Match skin and tell people apart with recolor():
    characters.recolor(who, {"Skin": "BA9C79", "Shirt": "D9577E"})     # BA9C79 is the men's skin

There is no child or elderly model: make them from the adults, so the style stays the same.
    kid = characters.Character(path, height=1.1)   # then, after set_pose: child(kid); ground(kid)
    gran = characters.Character(path, height=1.56) # sample Walk at 0.6 speed; then, after set_pose:
    grey(gran); bend(gran, 0.5); ground(gran); glasses(gran); cane(gran)
The cane does not move: use it on standing figures, or animate it yourself for a walk.
"""
import math
import random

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
        self.actions = {a.name.split("|")[-1].split(".")[0].replace("Female_", ""): a for a in bpy.data.actions if a not in acts}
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
        self.unit = tall / 1.84  # packs differ in file units; all positions are given as for a 1.84 rig
        self.root.scale = (height / tall,) * 3
        self.root.parent = parent
        self.reset()

    def reset(self):
        for pb in self.arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        _update()

    def _space(self):
        return Matrix.Scale(1 / self.unit, 4) @ self.root.matrix_world.inverted() @ self.arm.matrix_world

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
        upper, lower, wrist = f"UpperArm.{side}", f"LowerArm.{side}", (f"Wrist.{side}" if f"Wrist.{side}" in self.arm.pose.bones else f"Palm.{side}")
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


def recolor(c, colors):
    """colors: {material name: "RRGGBB"} for this character's parts, e.g. {"Skin": "BA9C79"}."""
    def linear(h):
        v = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return [x / 12.92 if x < 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]

    for o in c.root.children_recursive:
        for slot in o.material_slots if o.type == "MESH" else []:
            name = slot.material.name.split(".")[0]
            if name in colors:
                m = slot.material.copy()
                slot.material = m
                b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                for socket in ("Base Color", "Emission Color"):
                    for link in list(b.inputs[socket].links):
                        m.node_tree.links.remove(link)
                    b.inputs[socket].default_value = (*linear(colors[name]), 1)


def child(c, head=1.9, legs=0.78, arms=0.82, thick=1.18):
    """An adult rig read as a child: big head, short limbs. Create it with a small height, call after
    set_pose, then ground(c)."""
    c.arm.pose.bones["Head"].scale = (head, head, head)
    for bone, k in [("UpperLeg.L", legs), ("UpperLeg.R", legs), ("UpperArm.L", arms), ("UpperArm.R", arms)]:
        c.arm.pose.bones[bone].scale = (thick, k, thick)  # y runs along the bone: shorter but chubbier
    _update()
    for side in "LR":
        c.follow_foot(side)


def ground(c):
    """Stand the posed figure on the floor (z = 0 of its parent)."""
    dg, low = bpy.context.evaluated_depsgraph_get(), []
    for o in c.root.children_recursive:
        if o.type == "MESH":
            e = o.evaluated_get(dg)
            me = e.to_mesh()
            low.append(min((e.matrix_world @ v.co).z for v in me.vertices))
            e.to_mesh_clear()
    c.root.location.z -= min(low)
    _update()


def _world(c, bone):
    return c.arm.matrix_world @ c.arm.pose.bones[bone].head


def _solid(mesh_op, parent, color, **kw):
    mesh_op(**kw)
    o = bpy.context.object
    m = bpy.data.materials.new("prop")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = 0.1
    o.data.materials.append(m)
    _update()
    world = o.matrix_world.copy()
    o.parent = parent
    o.matrix_world = world
    return o


def glasses(c, forward=None, up=None, gap=0.042):
    """Round glasses that follow the head. Offsets are in units of the figure's height / 1.84."""
    if forward is None:  # the women's face sits further in front of the head bone
        forward = 0.152 if "Palm.L" in c.arm.pose.bones else 0.115
    if up is None:
        up = 0.05 if "Palm.L" in c.arm.pose.bones else 0.09
    k = c.root.matrix_world.to_scale()[0] * c.unit
    ahead = (c.root.matrix_world.to_quaternion() @ Vector((0, -1, 0))).normalized()
    side = ahead.cross(Vector((0, 0, 1)))
    head = _world(c, "Head") + ahead * forward * k + Vector((0, 0, up * k))
    holder = bpy.data.objects.new("glasses", None)
    bpy.context.scene.collection.objects.link(holder)
    black = (0.01, 0.01, 0.012)
    for s in (-1, 1):
        _solid(bpy.ops.mesh.primitive_torus_add, holder, black, major_radius=0.032 * k, minor_radius=0.006 * k,
               location=head + side * s * gap * k, rotation=ahead.to_track_quat("Z", "Y").to_euler())
    _solid(bpy.ops.mesh.primitive_cylinder_add, holder, black, radius=0.005 * k, depth=0.022 * k, location=head,
           rotation=side.to_track_quat("Z", "Y").to_euler())
    world = holder.matrix_world.copy()
    holder.parent, holder.parent_type, holder.parent_bone = c.arm, "BONE", "Head"
    _update()
    holder.matrix_world = world


def cane(c, side="R", floor=None):
    """A walking stick from the hand to the floor. Call after ground(c); pose once, it does not animate.
    floor: world height of the ground, when the figure does not stand at its parent's origin."""
    hand = _world(c, f"Wrist.{side}" if f"Wrist.{side}" in c.arm.pose.bones else f"Palm.{side}")
    k = c.root.matrix_world.to_scale()[0] * c.unit
    ahead = (c.root.matrix_world.to_quaternion() @ Vector((0, -1, 0))).normalized()
    top = hand + ahead * 0.05 * k + Vector((0, 0, -0.05 * k))
    if floor is None:
        floor = c.root.parent.matrix_world.translation.z if c.root.parent else 0.0
    foot = Vector((top.x, top.y, floor)) + ahead * 0.14 * k
    stick = top - foot
    _solid(bpy.ops.mesh.primitive_cylinder_add, c.root, (0.12, 0.05, 0.015), radius=0.016 * k, depth=stick.length,
           location=(top + foot) / 2, rotation=stick.to_track_quat("Z", "Y").to_euler())
    _solid(bpy.ops.mesh.primitive_uv_sphere_add, c.root, (0.12, 0.05, 0.015), radius=0.032 * k, location=top)


def grey(c):
    recolor(c, {"Hair": "D8D6D2", "Eyebrows": "BFBDB8", "HairBase": "CFCDC9"})


def bend(c, stoop=0.32):
    """An old back: call after set_pose, lifts the head again. Walk at 0.6 speed too."""
    for bone, share in (("Abdomen", 0.55), ("Torso", 0.45), ("Neck", -0.35), ("Head", -0.35)):
        c.turn(bone, stoop * share, (1, 0, 0))


def wave_arm(c, t, lowered=0.0):
    """Raise the right arm and wave it, for models with no "Wave" (the women). lowered 0..1 lets it drop.
    Call after set_pose and relax."""
    wrist = "Wrist.R" if "Wrist.R" in c.arm.pose.bones else "Palm.R"
    elbow = Vector((-0.85, -0.15, 0.35)).lerp(Vector((-0.2, 0.0, -1.0)), lowered)
    hand = Vector((0.45 * math.sin(9 * t) - 0.2, -0.15, 1.0)).lerp(Vector((-0.1, 0.0, -1.0)), lowered)
    c.point("UpperArm.R", "LowerArm.R", elbow)
    c.point("LowerArm.R", wrist, hand)


def relax(c):
    """The women's Idle holds the right arm out: copy the left arm's place. Call after set_pose."""
    x, y, z = c.pos("Palm.L")
    c.reach_hand("R", (-x, y, z), (-0.8, 0.4, 1.0))

SHIRTS = ["D9577E", "E8A33D", "3E8E7E", "C8453A", "5B7FD1", "EDE6D6", "7A55A8", "6FA04A"]


def _ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


class Crowd:
    """Many figures that wave, then give up one after another, each at its own pace.

        crowd = characters.Crowd({"man": path, "man2": path, "woman": path},
                                 [("man", -4, 0), ("woman", -2, 1), ("kid", 0, -1), ("elder", 2, 1)],
                                 parent=ground_object, height=1.75, facing=-math.pi / 2, floor=lambda x, y: 0.0)
        crowd.give_up(2.0, 2.8)                 # arms drop between these times; omit to wave all along
        crowd.hopeful(crowd.people[2])          # one who never stops
        for fr in shot.frames:
            crowd.key(fr, shot.seconds(fr) - shot.start)

    Kinds: man, man2, woman, kid (from man2), elder (from woman); a missing "man2" falls back to "man",
    a missing "woman" to "man". height is an adult's. parent must be unrotated and unscaled.
    Make the crowd before keying anything else: sampling the animations moves the scene's current frame.
    """

    SIZES = {"man": 1.0, "man2": 0.96, "woman": 0.94, "kid": 0.67, "elder": 0.86}

    def __init__(self, models, places, height=1.75, parent=None, facing=0.0, floor=lambda x, y: 0.0,
                 glow=0.4, skin="BA9C79", shirts=SHIRTS, seed=1):
        rng = random.Random(seed)
        self.people, self.cycles = [], {}
        for i, (kind, x, y) in enumerate(places):
            model = {"man": "man", "man2": "man2", "woman": "woman", "kid": "man2", "elder": "woman"}[kind]
            if model not in models:
                model = "man"
            who = Character(models[model], height * self.SIZES[kind], glow=glow)
            waves = "Wave" in who.actions
            if model not in self.cycles:  # sample everything before anything is keyed
                cycle = {}
                for action in ("Idle", "Wave") if waves else ("Idle",):
                    first, last = who.actions[action].frame_range
                    cycle[action] = [who.sample(action, n / 24) for n in range(int(last - first))]
                self.cycles[model] = cycle
            names = {slot.material.name.split(".")[0] for o in who.root.children_recursive if o.type == "MESH"
                     for slot in o.material_slots}
            colours = {}
            if skin:
                colours.update(Skin=skin, Skin_Darker=skin)
            for part in ("Shirt", "Purple", "LightBlue"):  # the top garment of the three packs
                if part in names:
                    colours[part] = shirts[(i * 3 + rng.randrange(2)) % len(shirts)]
                    break
            recolor(who, colours)
            if kind == "elder":
                grey(who)
            person = {"who": who, "kind": kind, "model": model, "waves": waves, "phase": rng.randrange(200),
                      "speed": rng.uniform(0.85, 1.2), "down": None}
            self._pose(person, 0.0)
            ground(who)  # feet on z = 0 while still unparented
            who.root.parent = parent
            who.root.location = (x, y, who.root.location.z + floor(x, y))
            who.root.rotation_euler = (0, 0, facing + rng.uniform(-0.18, 0.18))
            _update()
            if kind == "elder":
                cane(who, "L", floor=(parent.matrix_world.translation.z if parent else 0.0) + floor(x, y))
            self.people.append(person)

    def give_up(self, first, last, seed=2):
        """Each figure lowers its arm and hangs its head at a time between first and last (seconds)."""
        rng = random.Random(seed)
        for person in self.people:
            person["down"] = rng.uniform(first, last)

    def hopeful(self, person):
        person["down"] = None

    def _pose(self, person, t):
        who, kind = person["who"], person["kind"]
        cycle = self.cycles[person["model"]]
        frame = int(t * 24 * person["speed"]) + person["phase"]
        idle = cycle["Idle"][frame % len(cycle["Idle"])]
        sad = 0.0 if person["down"] is None else _ease((t - person["down"]) / 0.35)
        if person["waves"]:
            who.set_pose(cycle["Wave"][frame % len(cycle["Wave"])], idle, sad)
        else:
            who.set_pose(idle)
            relax(who)
            if sad < 1:
                wave_arm(who, t * person["speed"] + person["phase"], sad)
        if kind == "kid":
            child(who)
        if kind == "elder":
            bend(who, 0.45)
        for bone in ("Neck", "Head"):
            who.turn(bone, 0.6 * sad, (1, 0, 0))

    def key(self, frame, t):
        for person in self.people:
            self._pose(person, t)
            person["who"].key(frame)
