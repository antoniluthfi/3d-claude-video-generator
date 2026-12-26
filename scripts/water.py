"""Water that reads as water: a moving wave with foam, floating debris and spray (runs inside Blender).

A flat blue slab that rises reads as "a blue line going up". What sells a flood is a breaking edge that
advances, ripples that move, foam on the crest, things floating, and spray where it hits something.

    import water
    flood = water.Flood()
    flood.obj.parent = flood.ripple.parent = ground     # optional
    spray = water.Spray()
    for fr in shot.frames:
        u = shot.seconds(fr) - shot.start
        front = 15 - 14 * kit.ease(0.0, 2.3, u)          # y of the wave's leading edge
        level = 0.1 + 0.95 * kit.ease(0.0, 2.4, u)       # height of the water
        flood.move(fr, front, level, u)
        spray.hit(fr, u, (house_x, wall_y), level, start=0.9)

The wave runs along X, its edge at local y = 0 and the open sea towards +y, so it advances towards -y.
Keep level well under the camera height where the front gets close to the camera.
Cost: 2600 foam blobs make a full-size shot noticeably slower (about 2x); lower `foam` for far views.
"""
import math
import random

import bmesh
import bpy


def _link(name, data=None, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location = parent, loc
    return o


def _mesh(bm, material):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("m")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = True
    return me


def _plain(name, color, rough=0.6, emit=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def _blob():
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    return _mesh(bm, _plain("foam", (0.82, 0.9, 0.92), 0.9, emit=0.12))


def height(y):
    """Surface above `level`: a breaking crest just behind the edge, then the sea piling up."""
    return -0.05 + min(y / 0.7, 1.0) * (0.42 * math.exp(-((y - 1.1) / 0.8) ** 2) + min(0.9, 0.11 * y))


def water_material(deep=(0.004, 0.07, 0.16), light=(0.03, 0.30, 0.36), crest=(0.55, 0.72, 0.74)):
    m = bpy.data.materials.new("floodwater")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.07
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 0.55, 5
    L.new(N.new("ShaderNodeTexCoord").outputs["Object"], noise.inputs["Vector"])
    tone = N.new("ShaderNodeValToRGB")
    els = tone.color_ramp.elements
    els[0].position, els[0].color = 0.38, (*deep, 1)
    els[1].position, els[1].color = 0.66, (*light, 1)
    els.new(0.76).color = (*crest, 1)
    L.new(noise.outputs["Fac"], tone.inputs[0])
    L.new(tone.outputs[0], bsdf.inputs["Base Color"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.6, 0.3
    L.new(noise.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs[0], bsdf.inputs["Normal"])
    return m


class Flood:
    def __init__(self, span=(-8, 55), foam=2600, debris=12, seed=9):
        """span: stretch of X the camera sees close up (finer mesh, foam and debris there)."""
        rng = random.Random(seed)
        lo, hi = span
        ys = [i * 0.22 for i in range(60)] + [13.2 + i * 0.9 for i in range(30)] + [60, 200, 900]
        fine = int((hi + 40 - (lo - 22)) / 0.45)
        xs = [lo - 300, lo - 80] + [lo - 22 + i * 0.45 for i in range(fine)] + [hi + 65, hi + 145, hi + 445]
        bm = bmesh.new()
        rows = [[bm.verts.new((x, y, height(y))) for y in ys] for x in xs]
        for p, q in zip(rows, rows[1:]):
            for j in range(len(ys) - 1):
                bm.faces.new((p[j], q[j], q[j + 1], p[j + 1]))
        self.obj = _link("flood", _mesh(bm, water_material()))
        self.ripple = _link("ripple")  # moving this empty moves the waves
        for size, strength in ((2.4, 0.34), (0.7, 0.10)):
            tex = bpy.data.textures.new("wave", "CLOUDS")
            tex.noise_scale = size
            mod = self.obj.modifiers.new("wave", "DISPLACE")
            mod.texture, mod.strength, mod.direction = tex, strength, "Z"
            mod.texture_coords, mod.texture_coords_object = "OBJECT", self.ripple
        blob = _blob()
        for _ in range(foam):
            y = abs(rng.gauss(0.55, 0.45))
            o = _link("foam", blob, self.obj, (rng.uniform(lo, hi), y, height(y) + rng.uniform(-0.04, 0.08)))
            r = rng.uniform(0.02, 0.075)
            o.scale = (r * 1.5, r, r * 0.35)
        self.debris = []
        wood = _plain("plank", (0.24, 0.11, 0.035), 0.8)
        for _ in range(debris):
            y = rng.uniform(1.8, 6.5)
            size = rng.choice(((1.4, 0.22, 0.09), (0.5, 0.5, 0.45), (0.9, 0.6, 0.08)))
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1)
            bmesh.ops.scale(bm, vec=size, verts=bm.verts)
            me = _mesh(bm, wood)
            for p in me.polygons:
                p.use_smooth = False
            o = _link("debris", me, self.obj, (rng.uniform(lo + 13, hi - 20), y, height(y) + 0.08))
            o.rotation_euler = (0, 0, rng.uniform(0, 3))
            self.debris.append((o, o.location.z, rng.uniform(0, 6)))

    def move(self, frame, front, level, t):
        self.obj.location = (0, front, level)
        self.obj.keyframe_insert("location", frame=frame)
        self.ripple.location = (1.3 * t, -1.9 * t, 0.25 * t)
        self.ripple.keyframe_insert("location", frame=frame)
        for o, z, phase in self.debris:
            o.location.z = z + 0.09 * math.sin(5 * t + phase)
            o.rotation_euler.x = 0.18 * math.sin(3.4 * t + phase)
            o.keyframe_insert("location", frame=frame)
            o.keyframe_insert("rotation_euler", frame=frame)


class Spray:
    """Droplets thrown up where the wave hits a wall that faces -y."""

    def __init__(self, count=220, width=4.8, parent=None, seed=5):
        rng = random.Random(seed)
        blob = _blob()
        self.drops = [(_link("drop", blob, parent), rng.uniform(0, 0.9), rng.uniform(-width / 2, width / 2),
                       rng.uniform(2.0, 4.6), rng.uniform(0.5, 1.8), rng.uniform(0.02, 0.06)) for _ in range(count)]

    def hit(self, frame, t, point, level, start):
        """point = (x, y) of the middle of the wall; spray begins at time `start`."""
        for o, delay, dx, up, out, r in self.drops:
            age = (t - start - delay) % 0.9 if t > start + delay else -1.0
            z = level + 0.5 + up * age - 4.9 * age * age
            seen = age >= 0 and z > 0.2
            o.hide_render = o.hide_viewport = not seen
            o.keyframe_insert("hide_render", frame=frame)
            o.keyframe_insert("hide_viewport", frame=frame)
            o.location = (point[0] + dx * (1 + 0.3 * age), point[1] - 0.1 - out * age, z)
            o.scale = (r, r, r * 1.6)
            o.keyframe_insert("location", frame=frame)
            o.keyframe_insert("scale", frame=frame)
