"""Space: a giant boiling star and the Sun, a star field, the orange sky seen from inside a star,
gas streaks, see-through light, a stubby rocket (runs inside Blender).

    body, time = cosmos.star("giant", 5.0)          # or kind="yellow"; key time with key_value(time, seconds, frame)
    cosmos.starfield()                              # world: near black with stars
    cosmos.gas_sky(shot)                            # world: inside a red supergiant, churning over the shot
    cosmos.Streaks(60, (12, 8, 6), 5.0).key(frame, t)
    root, flame = cosmos.rocket((0, 0, 0))          # hide or scale `flame` before launch
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector as V, noise

import parts
import realism as R

Vector = V
TAU = math.tau


RED = [(0.0, (0.055, 0.002, 0.0)), (0.40, (0.30, 0.012, 0.001)), (0.55, (0.85, 0.09, 0.004)),
       (0.70, (1.0, 0.30, 0.020)), (0.85, (1.3, 0.70, 0.12))]
YELLOW = [(0.0, (0.9, 0.42, 0.02)), (0.45, (1.0, 0.66, 0.10)), (0.62, (1.2, 0.95, 0.35)),
          (0.85, (1.6, 1.4, 0.9))]


def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def empty(name="root", loc=(0, 0, 0)):
    o = link(bpy.data.objects.new(name, None))
    o.location = loc
    return o


def key_value(socket, value, frame):
    socket.default_value = value
    socket.keyframe_insert("default_value", frame=frame)


def _sphere(name, radius, sub, bump=0.0, freq=2.0):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    for v in bm.verts:
        d = v.co.copy()
        v.co *= radius * (1 + bump * noise.fractal(d * freq, 0.7, 2.0, 5))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _surface(name, ramp, cells):
    """Boiling photosphere: big convection cells, fine grain, darker limb. Returns (material, time value)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = R.Nodes(m.node_tree)
    n.N.clear()
    time = n.N.new("ShaderNodeValue")
    coord = n.N.new("ShaderNodeTexCoord").outputs["Object"]
    heat = None
    for scale, weight, drift in ((cells, 0.55, 0.10), (cells * 3.3, 0.30, 0.22), (cells * 11, 0.15, 0.45)):
        tex = n.N.new("ShaderNodeTexNoise")
        tex.noise_dimensions = "4D"
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = 4
        tex.inputs["Distortion"].default_value = 0.6
        n.L.new(coord, tex.inputs["Vector"])
        w = n.math("MULTIPLY", time.outputs[0], drift)
        n.L.new(w, tex.inputs["W"])
        part = n.math("MULTIPLY", tex.outputs["Fac"], weight)
        heat = part if heat is None else n.math("ADD", heat, part)
    heat = n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", heat, 0.5), 2.4), 0.55)
    colours = n.N.new("ShaderNodeValToRGB")
    els = colours.color_ramp.elements
    while len(els) < len(ramp):
        els.new(0.5)
    for el, (pos, col) in zip(els, ramp):
        el.position, el.color = pos, (*col, 1)
    n.L.new(heat, colours.inputs["Fac"])
    facing = n.N.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.5
    limb = n.math("SUBTRACT", 1.0, n.math("MULTIPLY", n.math("POWER", facing.outputs["Facing"], 2.0), 0.72))
    glow = n.N.new("ShaderNodeEmission")
    n.L.new(colours.outputs["Color"], glow.inputs["Color"])
    n.L.new(limb, glow.inputs["Strength"])
    out = n.N.new("ShaderNodeOutputMaterial")
    n.L.new(glow.outputs[0], out.inputs["Surface"])
    return m, time.outputs[0]


def _halo(name, colour, power, strength):
    """Additive glow on a shell: strongest where seen face on, gone at its rim."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = True
    n = R.Nodes(m.node_tree)
    n.N.clear()
    facing = n.N.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.5
    head_on = n.math("SUBTRACT", 1.0, facing.outputs["Facing"])
    amount = n.math("MULTIPLY", n.math("POWER", head_on, power), strength)
    glow = n.N.new("ShaderNodeEmission")
    glow.inputs["Color"].default_value = (*colour, 1)
    n.L.new(amount, glow.inputs["Strength"])
    through = n.N.new("ShaderNodeBsdfTransparent")
    both = n.N.new("ShaderNodeAddShader")
    n.L.new(glow.outputs[0], both.inputs[0])
    n.L.new(through.outputs[0], both.inputs[1])
    out = n.N.new("ShaderNodeOutputMaterial")
    n.L.new(both.outputs[0], out.inputs["Surface"])
    return m


def star(name, radius, kind="red"):
    """A star at the origin of its own root. Returns (root, time value); scale the root to resize it."""
    red = kind == "red"
    body = _sphere(name, radius, 7, bump=0.035 if red else 0.004, freq=2.4)
    mat, time = _surface(name, RED if red else YELLOW, (2.6 if red else 7.0) / radius)
    body.data.materials.append(mat)
    tint = (1.0, 0.13, 0.008) if red else (1.0, 0.62, 0.12)
    for i, (size, power, strength) in enumerate(((1.06, 2.0, 0.45), (1.22, 4.0, 0.30), (1.6, 6.0, 0.16))):
        shell = _sphere(f"{name}_halo{i}", radius * size, 5)
        shell.data.materials.append(_halo(f"{name}_halo{i}", tint, power, strength))
        shell.parent = body
    return body, time


def starfield(density=0.985):
    """World shader: near black with small stars."""
    w = bpy.data.worlds.new("space")
    bpy.context.scene.world = w
    w.use_nodes = True
    n = R.Nodes(w.node_tree)
    n.N.clear()
    cells = n.N.new("ShaderNodeTexVoronoi")
    cells.inputs["Scale"].default_value = 260
    n.L.new(n.N.new("ShaderNodeTexCoord").outputs["Generated"], cells.inputs["Vector"])
    dot = n.math("LESS_THAN", cells.outputs["Distance"], 0.085)
    pick = n.math("GREATER_THAN", n.math("MULTIPLY", cells.outputs["Color"], 1.0), 0.62)
    bright = n.math("MULTIPLY", n.math("MULTIPLY", dot, pick), 1.6)
    colour = n.N.new("ShaderNodeMixRGB")
    colour.inputs["Color1"].default_value = (0.0016, 0.0018, 0.0042, 1)
    colour.inputs["Color2"].default_value = (0.85, 0.88, 1.0, 1)
    n.L.new(bright, colour.inputs["Fac"])
    bg = n.N.new("ShaderNodeBackground")
    n.L.new(colour.outputs[0], bg.inputs["Color"])
    out = n.N.new("ShaderNodeOutputWorld")
    n.L.new(bg.outputs[0], out.inputs["Surface"])


def gas_sky(shot, strength=1.0, speed=0.16, dim=1.0):
    """What you see from inside the star: slow churning orange gas in every direction."""
    w = bpy.data.worlds.new("gas")
    bpy.context.scene.world = w
    w.use_nodes = True
    n = R.Nodes(w.node_tree)
    n.N.clear()
    coord = n.N.new("ShaderNodeTexCoord").outputs["Generated"]
    time = n.N.new("ShaderNodeValue")
    heat = None
    for scale, weight in ((2.2, 0.65), (6.5, 0.35)):
        tex = n.N.new("ShaderNodeTexNoise")
        tex.noise_dimensions = "4D"
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = 6
        tex.inputs["Distortion"].default_value = 1.1
        n.L.new(coord, tex.inputs["Vector"])
        n.L.new(n.math("MULTIPLY", time.outputs[0], speed), tex.inputs["W"])
        part = n.math("MULTIPLY", tex.outputs["Fac"], weight)
        heat = part if heat is None else n.math("ADD", heat, part)
    heat = n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", heat, 0.5), 2.6), 0.5)
    ramp = n.N.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    stops = [(0.1, (0.09, 0.006, 0.0)), (0.4, (0.38, 0.04, 0.002)), (0.62, (0.85, 0.16, 0.008)), (0.9, (1.0, 0.52, 0.09))]
    while len(els) < len(stops):
        els.new(0.5)
    for el, (pos, col) in zip(els, stops):
        el.position, el.color = pos, (col[0] * dim, col[1] * dim, col[2] * dim, 1)
    n.L.new(heat, ramp.inputs["Fac"])
    bg = n.N.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    n.L.new(ramp.outputs[0], bg.inputs["Color"])
    n.L.new(bg.outputs[0], n.N.new("ShaderNodeOutputWorld").inputs["Surface"])
    for fr in shot.frames:
        time.outputs[0].default_value = shot.seconds(fr)
        time.outputs[0].keyframe_insert("default_value", frame=fr)


def glow(name, colour, strength, power=2.0):
    """Additive, see-through light: streaks, flames, flashes."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    n = R.Nodes(m.node_tree)
    n.N.clear()
    facing = n.N.new("ShaderNodeLayerWeight")
    head_on = n.math("POWER", n.math("SUBTRACT", 1.0, facing.outputs["Facing"]), power)
    e = n.N.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*colour, 1)
    n.L.new(n.math("MULTIPLY", head_on, strength), e.inputs["Strength"])
    both = n.N.new("ShaderNodeAddShader")
    n.L.new(e.outputs[0], both.inputs[0])
    n.L.new(n.N.new("ShaderNodeBsdfTransparent").outputs[0], both.inputs[1])
    n.L.new(both.outputs[0], n.N.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def ball(name, radius, material, loc=(0, 0, 0), sub=3, parent=None, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=radius)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = True
    o = link(bpy.data.objects.new(name, me))
    o.location, o.scale, o.parent = loc, scale, parent
    return o


class Streaks:
    """Wisps of gas rushing past along -X, looping inside a box."""

    def __init__(self, n, box, speed, colour=(1.0, 0.45, 0.08), strength=0.5, length=1.4, thick=0.03, seed=1):
        rng = random.Random(seed)
        mat = glow(f"streak{seed}", colour, strength)
        self.box, self.items = box, []
        for i in range(n):
            o = ball("streak", 1, mat, sub=2,
                     scale=(length * rng.uniform(0.5, 1.5), thick * rng.uniform(0.6, 1.6), thick))
            base = V((rng.uniform(-box[0], box[0]), rng.uniform(-box[1], box[1]), rng.uniform(-box[2], box[2])))
            self.items.append((o, base, speed * rng.uniform(0.7, 1.3)))

    def key(self, frame, t):
        for o, base, v in self.items:
            x = (base.x - v * t + self.box[0]) % (2 * self.box[0]) - self.box[0]
            o.location = (x, base.y, base.z)
            o.keyframe_insert("location", frame=frame)


def rocket(loc=(0, 0, 0), size=1.0):
    """A small stubby rocket with fins, a window and a flame. Returns (root, flame)."""
    root = empty("rocket", loc)
    root.scale = (size,) * 3
    white = R.mottled("hull", R.srgb("B9BCC0"), R.srgb("E6E7E4"), 2.0, 0.45, 0.15)
    red = R.mottled("fin", R.srgb("7E1E14"), R.srgb("B5361F"), 3.0, 0.5, 0.2)
    dark = parts.flat("nozzle", "2A2A2E", 0.4, 0.8)
    parts.lathe("body", [(0.0, 5.2), (0.28, 4.85), (0.62, 4.1), (0.8, 3.0), (0.8, 1.2), (0.66, 0.5), (0.4, 0.45)],
                white, 40, parent=root)
    parts.lathe("band", [(0.815, 2.0), (0.815, 1.6)], red, 40, parent=root)
    parts.lathe("nose", [(0.0, 5.22), (0.29, 4.85), (0.5, 4.4)], red, 40, parent=root)
    parts.lathe("nozzle", [(0.4, 0.46), (0.55, 0.0)], dark, 32, parent=root)
    for k in range(4):
        a = k * TAU / 4 + 0.5
        fin = parts.box((math.cos(a) * 1.0, math.sin(a) * 1.0, 0.8), (0.8, 0.09, 1.2), red, root, (0, 0, a))
        fin.rotation_euler = (0, 0.0, a)
    ball("port", 0.28, parts.flat("glass", "6FB7D8", 0.1, 0.2, 0.6), (0, -0.76, 3.1), parent=root, scale=(1, 0.35, 1))
    flame = empty("flame", (0, 0, 0))
    flame.parent = root
    for radius, length, colour, strength in ((0.42, 1.7, (1.0, 0.75, 0.25), 2.2), (0.62, 2.8, (1.0, 0.28, 0.03), 1.0)):
        ball("flame", 1, glow(f"flame{radius}", colour, strength), (0, 0, -length * 0.85), parent=flame,
             scale=(radius, radius, length))
    return root, flame
