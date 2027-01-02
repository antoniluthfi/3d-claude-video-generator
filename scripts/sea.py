"""Under water: a sea whose colour and haze change with depth, its surface from below, bubbles, drifting specks.

    sea = Sea()                     # world colours, light from above
    sea.at(frame, 0.3)              # 0 = just under the surface, 1 = 200 m, 2 = no daylight left
    top = Surface(z); Bubbles(...); Snow(...)   # Surface seen from below
    submerge()                      # REQUIRED last: fades every material into the water by distance
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector as V

import animals
import parts
import realism as R

TAU = math.tau
#        up       side      down     haze per metre  sun
STATES = [("9FE3F0", "1E86AE", "06324F", 0.050, 3.6),
          ("2F86AE", "0C3F62", "020F1C", 0.055, 0.9),
          ("12466A", "0B3150", "061B30", 0.060, 0.0)]  # never black: the viewer must be able to see
DRY = ("snow", "shaft", "bubble", "silt", "beam", "sea_top", "nofog", "smoke_")


def _mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def put(socket, value, fr):
    socket.default_value = value
    socket.keyframe_insert("default_value", frame=fr)


def _colour_group():
    t = bpy.data.node_groups.new("SeaColour", "ShaderNodeTree")
    t.interface.new_socket("Dir", in_out="INPUT", socket_type="NodeSocketVector")
    t.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    g = R.Nodes(t)
    i, o = t.nodes.new("NodeGroupInput"), t.nodes.new("NodeGroupOutput")
    sep = g.add("SeparateXYZ")
    g.L.new(g.vmath("NORMALIZE", i.outputs[0], (0, 0, 0)), sep.inputs[0])
    z = sep.outputs[2]
    tone = {}
    for name in ("up", "side", "down"):
        tone[name] = t.nodes.new("ShaderNodeRGB")
        tone[name].name = name

    def mix(a, b, f):
        n = g.add("Mix")
        n.data_type = "RGBA"
        g.L.new(f, n.inputs[0])
        g.L.new(a, n.inputs[6])
        g.L.new(b, n.inputs[7])
        return n.outputs[2]
    low = mix(tone["down"].outputs[0], tone["side"].outputs[0], g.map(z, -0.85, 0.12))
    g.L.new(mix(low, tone["up"].outputs[0], g.math("POWER", g.map(z, 0.0, 1.0), 1.8)), o.inputs[0])
    return t


class Sea:
    def __init__(self, ambient=1.0, sun=True):
        self.group = _colour_group()
        w = bpy.data.worlds.new("sea")
        bpy.context.scene.world = w
        w.use_nodes = True
        g = R.Nodes(w.node_tree)
        n = g.N.new("ShaderNodeGroup")
        n.node_tree = self.group
        g.L.new(g.add("TexCoord").outputs["Generated"], n.inputs[0])
        bg = g.N["Background"]
        g.L.new(n.outputs[0], bg.inputs[0])
        bg.inputs[1].default_value = ambient
        fog = bpy.data.node_groups.new("SeaFog", "ShaderNodeTree")
        fog.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader")
        fog.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
        f = R.Nodes(fog)
        i, o = fog.nodes.new("NodeGroupInput"), fog.nodes.new("NodeGroupOutput")
        self.density = fog.nodes.new("ShaderNodeValue")
        far = f.math("MULTIPLY", f.add("CameraData").outputs["View Distance"], self.density.outputs[0])
        k = f.math("SUBTRACT", 1.0, f.math("EXPONENT", f.math("MULTIPLY", far, -1.0)))
        c = fog.nodes.new("ShaderNodeGroup")
        c.node_tree = self.group
        f.L.new(f.vmath("MULTIPLY", f.add("NewGeometry").outputs["Incoming"], (-1, -1, -1)), c.inputs[0])
        e, m = f.add("Emission"), f.add("MixShader")
        f.L.new(c.outputs[0], e.inputs[0])
        f.L.new(k, m.inputs[0])
        f.L.new(i.outputs[0], m.inputs[1])
        f.L.new(e.outputs[0], m.inputs[2])
        f.L.new(m.outputs[0], o.inputs[0])
        self.sun = parts.sun(1.0, (0.72, 0.93, 1.0), 14, 30, 6) if sun else None
        self.at(1, 0)

    def at(self, fr, depth, haze=1.0, light=1.0):
        i = min(1, int(depth))
        a, b, k = STATES[i], STATES[i + 1], min(1.0, depth - i)
        for n, name in enumerate(("up", "side", "down")):
            put(self.group.nodes[name].outputs[0], (*_mix(R.srgb(a[n]), R.srgb(b[n]), k), 1), fr)
        put(self.density.outputs[0], (a[3] + (b[3] - a[3]) * k) * haze, fr)
        if self.sun:
            self.sun.data.energy = (a[4] + (b[4] - a[4]) * k) * light
            self.sun.data.keyframe_insert("energy", frame=fr)


def submerge():
    fog = bpy.data.node_groups["SeaFog"]
    for m in bpy.data.materials:
        if not m.use_nodes or any(m.name.startswith(d) for d in DRY):
            continue
        out = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not out or not out.inputs[0].is_linked:
            continue
        n = m.node_tree.nodes.new("ShaderNodeGroup")
        n.node_tree = fog
        m.node_tree.links.new(out.inputs[0].links[0].from_socket, n.inputs[0])
        m.node_tree.links.new(n.outputs[0], out.inputs[0])


def _emissive(name, blended=True):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.surface_render_method = "BLENDED" if blended else "DITHERED"
    g = R.Nodes(m.node_tree)
    g.N.remove(g.N["Principled BSDF"])
    e, c, x = g.add("Emission"), g.add("BsdfTransparent"), g.add("MixShader")
    g.L.new(c.outputs[0], x.inputs[1])
    g.L.new(e.outputs[0], x.inputs[2])
    g.L.new(x.outputs[0], g.N["Material Output"].inputs["Surface"])
    return m, g, e, x


def _ball(name, radius, material, sub=2, parent=None, loc=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=radius)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = True
    return R._link(name, me, parent, loc)


class Surface:
    """The rippled sea surface seen from below: a bright window overhead, a dark mirror further out."""

    def __init__(self, z=0.0, size=240):
        m, g, e, x = _emissive("sea_top", False)
        geo = g.add("NewGeometry")
        self.shift = g.N.new("ShaderNodeCombineXYZ")
        p = g.vmath("ADD", geo.outputs["Position"], self.shift.outputs[0])
        h = g.math("ADD", g.noise(p, 0.42, 3), g.math("MULTIPLY", g.noise(p, 1.9, 4), 0.28))
        n = g.bump(h, 1.0, 1.5)
        up = g.math("ABSOLUTE", self._dot(g, n, geo.outputs["Incoming"]))
        window = g.map(up, 0.60, 0.80)
        glint = g.math("POWER", g.map(up, 0.80, 1.0), 3.0)
        col = g.ramp(window, [(0.0, R.srgb("0E5878")), (0.45, R.srgb("3FA6C4")), (1.0, R.srgb("BFEFF6"))])
        self.level = g.N.new("ShaderNodeValue")
        self.level.outputs[0].default_value = 1.0
        g.L.new(col, e.inputs[0])
        sunny = g.map(g.math("POWER", g.math("ABSOLUTE", self._dot(g, geo.outputs["True Normal"], geo.outputs["Incoming"])), 16.0), 0, 1, .42, 1.35)  # the sun stands overhead
        g.L.new(g.math("MULTIPLY", g.math("MULTIPLY", g.math("ADD", 0.75, g.math("MULTIPLY", glint, 1.6)), sunny), self.level.outputs[0]), e.inputs[1])
        fade = g.math("EXPONENT", g.math("MULTIPLY", g.add("CameraData").outputs["View Distance"], -0.035))
        g.L.new(fade, x.inputs[0])
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=size / 2)
        me = bpy.data.meshes.new("sea_top")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        self.o = R._link("sea_top", me, loc=(0, 0, z))
        self.o.visible_shadow = False

    @staticmethod
    def _dot(g, a, b):
        n = g.N.new("ShaderNodeVectorMath")
        n.operation = "DOT_PRODUCT"
        g.L.new(a, n.inputs[0])
        g.L.new(b, n.inputs[1])
        return n.outputs["Value"]

    def at(self, fr, t, level=1.0):
        put(self.shift.inputs[0], t * 0.5, fr)
        put(self.shift.inputs[2], t * 0.35, fr)
        put(self.level.outputs[0], level, fr)


def _bubble_skin():
    m = bpy.data.materials.get("bubble")
    if m:
        return m
    m, g, e, x = _emissive("bubble", False)
    f = g.add("LayerWeight", Blend=0.35).outputs["Facing"]
    top = g.add("SeparateXYZ")
    g.L.new(g.add("NewGeometry").outputs["Normal"], top.inputs[0])
    light = g.map(top.outputs[2], -1.0, 1.0, 0.35, 1.0)
    e.inputs[0].default_value = (*R.srgb("CDF3FA"), 1)
    lv = g.N.new("ShaderNodeValue")
    lv.name = "level"
    lv.outputs[0].default_value = 1.0
    g.L.new(g.math("MULTIPLY", light, lv.outputs[0]), e.inputs[1])
    g.L.new(g.math("ADD", g.math("MULTIPLY", g.math("POWER", f, 2.2), 0.85), 0.05), x.inputs[0])
    return m


class Bubbles:
    """n bubbles leaving a moving source and rising, wobbling and growing a little."""

    def __init__(self, n, seed=1, small=0.006, big=0.03):
        rng, skin = random.Random(seed), _bubble_skin()
        proto = _ball("bubble", 1, skin, 3)
        me = proto.data
        bpy.data.objects.remove(proto)
        self.items = []
        for i in range(n):
            o = R._link("bubble", me)
            o.visible_shadow = False
            self.items.append((o, small * (big / small) ** (rng.random() ** 2), rng.random(), V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))), rng))

    def level(self, fr, v):
        put(bpy.data.materials["bubble"].node_tree.nodes["level"].outputs[0], v, fr)

    def at(self, fr, t, source, start=0.0, every=2.2, rise=0.9, spread=0.12, burst=False, scale=1.0, lid=None):
        """source: fn(time of birth) -> place. burst: all born at `start` and never again."""
        for o, r, ph, d, _ in self.items:
            born = start + ph * (0.35 if burst else every)
            if not burst and t > born:
                born += math.floor((t - born) / every) * every
            age = t - born
            if age < 0:
                parts.kit.key_tr(o, fr, (0, 0, -900))
                continue
            p = V(source(born)) + d * spread * (1 - math.exp(-age * 2.5)) * (1 + 1.5 * burst)
            p.z += rise * age * (0.55 + 0.6 * (r / 0.03) ** 0.5)
            p += V((math.sin(age * 7 + ph * 30), math.cos(age * 6 + ph * 40), 0)) * r * 0.9
            if lid is not None and p.z > lid:
                p.z = -900
            s = r * scale * min(1, age * 8)
            o.scale = (s * (1 + 0.12 * math.sin(age * 9 + ph * 20)), s, s * (0.86 + 0.1 * math.sin(age * 11 + ph * 9)))
            o.keyframe_insert("scale", frame=fr)
            parts.kit.key_tr(o, fr, p)


class Snow:
    """Specks in the water in a looping box round a centre. Move them by `offset`: falling makes them stream upward."""

    def __init__(self, n=900, box=(7, 7, 9), size=0.006, colour="BFD6DC", glow=0.10, seed=3, solid=True):
        rng = random.Random(seed)
        m, g, b = R.surface("snow", 0.9)
        b.inputs["Base Color"].default_value = (*R.srgb(colour), 1)
        b.inputs["Emission Color"].default_value = (*R.srgb(colour), 1)
        self.glow = b.inputs["Emission Strength"]
        self.glow.default_value = glow
        m.surface_render_method = "DITHERED"  # nothing right in front of the lens
        g.L.new(g.map(g.add("CameraData").outputs["View Distance"], .55, 1.3), b.inputs["Alpha"])
        self.box = V(box)
        unit = bmesh.new()
        bmesh.ops.create_icosphere(unit, subdivisions=1, radius=1)
        uv = [v.co.copy() for v in unit.verts]
        uf = [tuple(v.index for v in f.verts) for f in unit.faces]
        unit.free()
        vs, fs = [], []
        for _ in range(n):
            c = V((rng.uniform(-.5, .5) * box[0], rng.uniform(-.5, .5) * box[1], rng.uniform(0, 1) * box[2]))
            r = size * rng.uniform(0.35, 1.0) ** 2 * 1.15
            st = V((rng.uniform(.6, 1.6), rng.uniform(.6, 1.2), rng.uniform(.6, 1.4)))
            k = len(vs)
            vs += [c + V((p.x * st.x, p.y * st.y, p.z * st.z)) * r for p in uv]
            fs += [tuple(i + k for i in f) for f in uf]
        me = R._mesh("snow", vs, fs, m, True)
        self.o = [R._link("snow", me) for _ in range(3)]
        for o in self.o:
            o.visible_shadow = False

    def at(self, fr, centre, offset=0.0, glow=None):
        """centre: where the camera is; offset: how far everything has drifted up."""
        c, h = V(centre), self.box.z
        z = (offset - c.z) % h
        for i, o in enumerate(self.o):
            o.location = (c.x, c.y, c.z + z + (i - 2) * h + h * 0.0)
            o.keyframe_insert("location", frame=fr)
        if glow is not None:
            put(self.glow, glow, fr)


def shafts(places, top, bottom, lean, colour="BFEFF6", strength=.09):
    """Sunbeams in the water: (x, y, width). Soft on both sides and at both ends."""
    m, g, e, x = _emissive("shaft", True)
    sep = g.add("SeparateXYZ")
    g.L.new(g.add("TexCoord").outputs["UV"], sep.inputs[0])
    side = g.math("POWER", g.math("SINE", g.math("MULTIPLY", sep.outputs[1], math.pi)), 3.0)
    ends = g.math("MULTIPLY", g.map(sep.outputs[0], 0, .30), g.math("POWER", g.math("SUBTRACT", 1.0, sep.outputs[0]), 1.5))
    e.inputs[0].default_value = (*R.srgb(colour), 1)
    g.L.new(g.math("MULTIPLY", g.math("MULTIPLY", side, ends), strength * 2.2), x.inputs[0])
    made = []
    for px, py, w in places:
        b = animals.Build()
        b.grid(lambda u, v: (V(((v - .5) * w * (1 + u) + lean * u, 0, top + (bottom - top) * u)), (1, 1, 1)), 12, 14, m)
        o = b.finish("shaft")
        o.location, o.visible_shadow = (px, py, 0), False
        made.append(o)
    return made


def halo(name, colour, radius, parent=None, loc=(0, 0, 0), strength=1.0):
    """Soft glow around a light source: a ball that is brightest in its middle. Returns (object, strength socket)."""
    m, g, e, x = _emissive("nofog_" + name, True)
    f = g.add("LayerWeight", Blend=0.5).outputs["Facing"]
    e.inputs[0].default_value = (*R.srgb(colour), 1)
    lv = g.N.new("ShaderNodeValue")
    lv.outputs[0].default_value = strength
    g.L.new(lv.outputs[0], e.inputs[1])
    g.L.new(g.math("MULTIPLY", g.math("POWER", g.math("SUBTRACT", 1.0, f), 15.0), 0.30), x.inputs[0])
    o = _ball("halo", radius, m, 4, parent, loc)
    o.visible_shadow = False
    return o, lv.outputs[0]
