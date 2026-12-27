"""Animated dinosaurs with added eyes, toy-like as delivered or scaly with skin().

Models: "Animated Low Poly Dinosaurs" by Quaternius, CC0, https://quaternius.itch.io/animated-lowpoly-dinosaurs
(ask the user before downloading). Put the .blend files in <project>/assets/dino/: Trex, Apatosaurus,
Triceratops, Stegosaurus, Parasaurolophus, Velociraptor. Record source and licence next to them.

In shots.py:  sys.path.insert(0, os.environ["SKILL_SCRIPTS"]); import dino
    d = dino.Dino("Trex", height=5.0, loc=(x, y, 0), heading=angle)   # heading 0 faces -Y
    dino.skin(d); dino.brows(d)     # optional semi-realistic hide; brows are for the T-Rex only
    d.play("Walk", start=0.0, speed=1.0)                              # loops over the whole shot
Pick heights by what the shot must show: the eyes and hide are built for metres (5 for a T-Rex).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from realism import _link, srgb, surface


def _folder():
    """<project>/assets/dino, from the --project argument render.py passes to Blender."""
    args = sys.argv
    project = args[args.index("--project") + 1] if "--project" in args else os.getcwd()
    return os.path.join(project, "assets", "dino")


def _srgb_mat(old, color):
    m = bpy.data.materials.new(old.name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = 0.7
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = 0.06
    return m


# species: (how far behind the snout tip, how far below the skull top, eye radius), in model units
EYES = {"Trex": (3.3, 0.8, 0.42), "Apatosaurus": (1.9, 0.45, 0.3), "Triceratops": (3.6, 1.6, 0.34),
        "Parasaurolophus": (1.5, 0.6, 0.18), "Velociraptor": (1.6, 0.45, 0.17)}


def _eyes(arm, meshes, back, down, r):
    dg = bpy.context.evaluated_depsgraph_get()
    verts, faces = [], []
    for o in meshes:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        base = len(verts)
        verts += [e.matrix_world @ v.co for v in me.vertices]
        faces += [[base + i for i in p.vertices] for p in me.polygons]
        e.to_mesh_clear()
    tree = BVHTree.FromPolygons(verts, faces)
    y = min(v.y for v in verts) + back  # models face -Y, so the smallest y is the snout
    top = max((v.z for v in verts if abs(v.y - y) < 0.7), default=0)
    hit = tree.ray_cast(Vector((0.05, y, top + 5)), Vector((0, 0, -1)))[0]
    z = (hit.z if hit else top) - down
    white, black = _flat("eyewhite", (0.95, 0.93, 0.8), 0.5), _flat("pupil", (0.005, 0.005, 0.006), 0.0)
    for s in (-1, 1):
        side = tree.ray_cast(Vector((s * 20, y, z)), Vector((-s, 0, 0)))[0]
        if side is None:
            continue
        for offset, size, m in ((-0.35, 1.0, white), (0.2, 0.55, black)):
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r * size)
            me = bpy.data.meshes.new("eye")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(m)
            eye = bpy.data.objects.new("eye", me)
            bpy.context.scene.collection.objects.link(eye)
            eye.parent, eye.parent_type, eye.parent_bone = arm, "BONE", "Head"
            bpy.context.view_layer.update()
            eye.matrix_world = Matrix.Translation(side + Vector((s * r * offset, -r * 0.25 * (size < 1), 0)))


def _flat(name, color, glow):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = 0.25
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


class Dino:
    def __init__(self, species, height, loc=(0, 0, 0), heading=0.0, parent=None, colors=None, folder=None):
        scene = bpy.context.scene
        self.species = species
        with bpy.data.libraries.load(os.path.join(folder or _folder(), species + ".blend")) as (src, dst):
            dst.objects = src.objects
            dst.actions = src.actions
        keep = [o for o in dst.objects if o.type in ("ARMATURE", "MESH")]
        for o in keep:
            scene.collection.objects.link(o)
        self.arm = next(o for o in keep if o.type == "ARMATURE")
        self.arm.animation_data_clear()
        self.actions = {a.name.split("_")[-1].split(".")[0]: a for a in dst.actions
                        if a.name.lower().startswith(species.lower())}
        meshes = [o for o in keep if o.type == "MESH"]
        for o in meshes:
            for slot in o.material_slots:
                old = slot.material
                base = old.diffuse_color[:3]
                if old.use_nodes:
                    b = next((n for n in old.node_tree.nodes if "BSDF" in n.type and "Color" in n.inputs), None)
                    p = next((n for n in old.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if p:
                        base = p.inputs["Base Color"].default_value[:3]
                    elif b:
                        base = b.inputs["Color"].default_value[:3]
                name = old.name.split(".")[0]
                slot.material = _srgb_mat(old, colors.get(name, base) if colors else base)
        bpy.context.view_layer.update()
        if species in EYES:  # the pack has no eyes; add them while the model is still in its own units
            _eyes(self.arm, meshes, *EYES[species])
        dg = bpy.context.evaluated_depsgraph_get()
        zs = []
        for o in meshes:
            e = o.evaluated_get(dg)
            me = e.to_mesh()
            zs += [(e.matrix_world @ v.co).z for v in me.vertices]
            e.to_mesh_clear()
        k = height / (max(zs) - min(zs))
        self.root = bpy.data.objects.new("dino", None)
        scene.collection.objects.link(self.root)
        for o in keep:
            if o.parent not in keep:
                o.parent = self.root
        self.root.scale = (k, k, k)
        self.root.location = loc
        self.root.rotation_euler = (0, 0, heading)
        self.root.parent = parent

    def play(self, action, start=0.0, speed=1.0, offset=0.0, repeat=True):
        """Loop `action` from scene time `start` (seconds); offset shifts the phase."""
        act = self.actions[action]
        fps = bpy.context.scene.render.fps
        data = self.arm.animation_data_create()
        track = data.nla_tracks.new()
        strip = track.strips.new(action, int(round((start - offset) * fps)) + 1, act)
        if act.slots and not strip.action_slot:
            strip.action_slot = act.slots[0]
        strip.scale = fps / 24.0 / speed
        if repeat:
            strip.repeat = 400  # short cycles (a run is under 1 s) must last the whole video
        return self


# ---------------------------------------------------------------- dinosaur skin
HIDE = {  # species -> {material in the model: (dark, light, roughness, kind)}
    "Trex": {"Green": ("2C3519", "69703A", 0.6, "back"), "LightGreen": ("77704A", "B9AC7C", 0.65, "scale"),
             "LightYellow": ("B8A878", "E8DDB8", 0.35, "sharp"), "Red": ("4A1512", "8A342C", 0.35, "flat"),
             "Black": ("0E0C0A", "2B241C", 0.3, "sharp")},
    "Apatosaurus": {"Brown": ("39423A", "77806A", 0.65, "back"), "LightBrown": ("8C8468", "BDB393", 0.7, "scale"),
                    "Material": ("2A2F28", "4F574A", 0.65, "scale"), "Black": ("0E0C0A", "2B241C", 0.3, "sharp")},
    "Triceratops": {"Purple": ("4A3524", "97744C", 0.65, "back"), "LightBrown": ("A8977A", "DACBA8", 0.4, "sharp"),
                    "Brown": ("332115", "6E4A2E", 0.65, "scale")},
    "Stegosaurus": {"DarkBrown": ("5E2413", "A84E25", 0.6, "flat"), "LightBrown": ("8A7440", "BFA563", 0.65, "scale"),
                    "Brown": ("41351C", "7E6A38", 0.65, "back")},
    "Parasaurolophus": {"Green": ("263946", "54788C", 0.6, "back"), "LightGreen": ("6E8388", "AFC0BC", 0.65, "scale"),
                        "LightYellow": ("B3A883", "DCD2AE", 0.6, "scale"), "Red": ("5C1F14", "B0472A", 0.55, "flat")},
    "Velociraptor": {"Brown": ("3D2113", "8F5A30", 0.65, "back"), "LightBrown": ("9C8A66", "D3C095", 0.7, "scale"),
                     "Black": ("0E0C0A", "2B241C", 0.3, "sharp")},
}


def skin(d, levels=3, colors=None):
    """Round a low-poly dinosaur and give it scaly, mottled, striped skin. d is a Dino."""
    table = colors or HIDE[d.species]
    for o in [o for o in d.arm.children if o.type == "MESH" and o.parent_type != "BONE"]:
        me = o.data
        crease = me.attributes.get("crease_edge") or me.attributes.new("crease_edge", "FLOAT", "EDGE")
        names = [s.material.name.split(".")[0] for s in o.material_slots]
        edge_of = {e.key: e.index for e in me.edges}
        for p in me.polygons:
            if table.get(names[p.material_index], ("",) * 4)[3] == "sharp":
                for k in p.edge_keys:
                    crease.data[edge_of[k]].value = 1.0
            p.use_smooth = True
        sub = o.modifiers.new("round", "SUBSURF")
        sub.levels = sub.render_levels = levels
        for slot in o.material_slots:
            name = slot.material.name.split(".")[0]
            if name not in table:
                continue
            dark, light, rough, kind = table[name]
            m, g, b = surface("hide_" + name, rough)
            co = g.add("TexCoord").outputs["Generated"]  # rest position: the pattern does not swim
            stretched = g.vmath("MULTIPLY", co, (2.0, 7.0, 3.0))
            if kind in ("back", "scale"):
                blotch = g.noise(stretched, 2.2, 6, 0.62)
                color = g.ramp(blotch, [(0.38, srgb(dark)), (0.66, srgb(light))])
                if kind == "back":  # darker bands over the back
                    sep = g.add("SeparateXYZ", Vector=co)
                    wobble = g.noise(co, 9, 3)
                    band = g.math("SINE", g.math("ADD", g.math("MULTIPLY", sep.outputs["Y"], 95.0),
                                                 g.math("MULTIPLY", wobble, 9.0)))
                    top = g.map(sep.outputs["Z"], 0.55, 0.85)
                    amount = g.math("MULTIPLY", g.map(band, 0.35, 0.8), top)
                    mix = g.add("Mix")
                    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
                    g.L.new(amount, mix.inputs["Factor"])
                    g.L.new(color, mix.inputs["A"])
                    mix.inputs["B"].default_value = (0.3, 0.26, 0.2, 1)
                    color = mix.outputs["Result"]
                fine = g.vmath("MULTIPLY", co, (8.0, 27.0, 11.0))  # roughly round scales on a long body
                scales = g.voronoi(fine, 9.0, "DISTANCE_TO_EDGE")
                crack = g.map(scales, 0.0, 0.09, 0.62, 1.0)
                color = g.vmath("MULTIPLY", color, g.add("CombineXYZ", X=crack, Y=crack, Z=crack).outputs[0])
                g.L.new(color, b.inputs["Base Color"])
                normal = g.bump(g.map(scales, 0.0, 0.25), 0.55, 0.035)
                big = g.voronoi(g.vmath("MULTIPLY", co, (3.0, 10.0, 4.0)), 7.0)
                g.L.new(g.bump(big, 0.4, 0.06, normal), b.inputs["Normal"])
            else:
                g.L.new(g.ramp(g.noise(stretched, 5, 5), [(0.3, srgb(dark)), (0.7, srgb(light))]), b.inputs["Base Color"])
            slot.material = m
    for o in d.arm.children:  # eyes: amber with a slit pupil
        if o.type != "MESH" or o.parent_type != "BONE":
            continue
        pupil = o.data.materials[0].name.startswith("pupil")
        m, g, b = surface("iris", 0.08)
        col = (0.004, 0.003, 0.002) if pupil else srgb("C07A10")
        b.inputs["Base Color"].default_value = (*col, 1)
        if not pupil:
            b.inputs["Emission Color"].default_value = (*col, 1)
            b.inputs["Emission Strength"].default_value = 0.15
        o.data.materials[0] = m
        o.scale = (o.scale.x * 0.8, o.scale.y * (0.35 if pupil else 0.8), o.scale.z * 0.8)


def brows(d):
    """A heavy lid over each eye, so the face is not a toy's. T-Rex only, after skin()."""
    if d.species != "Trex":
        return
    hide = next(s.material for o in d.arm.children if o.type == "MESH" and o.parent_type != "BONE"
                for s in o.material_slots if s.material.name.startswith("hide_Green"))  # T-Rex only
    bpy.context.view_layer.update()
    for eye in [o for o in d.arm.children if o.parent_type == "BONE" and o.data.materials[0].name.startswith("iris")]:
        if eye.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value == 0:
            continue
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
        me = bpy.data.meshes.new("brow")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(hide)
        for p in me.polygons:
            p.use_smooth = True
        lid = _link("brow", me)
        lid.parent, lid.parent_type, lid.parent_bone = d.arm, "BONE", "Head"
        bpy.context.view_layer.update()
        w = eye.matrix_world.translation
        k = d.root.scale.x
        lid.matrix_world = Matrix.LocRotScale(w + d.root.matrix_world.to_quaternion() @ Vector((0, 0, 0.38 * k)),
                                              d.root.matrix_world.to_quaternion(), Vector((0.55, 0.85, 0.24)) * k)
