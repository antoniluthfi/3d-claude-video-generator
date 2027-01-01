"""Detailed ground: cracked plates with real relief, craters, loose stones, embers (runs inside Blender)."""
import math
import random

import bmesh
import bpy
from mathutils import Vector as V, noise

import realism as R
from cosmos import link

TAU = math.tau


def _step(a, b, x):
    u = max(0.0, min(1.0, (x - a) / (b - a)))
    return u * u * (3 - 2 * u)


def _edge(p, scale):
    """Distance to the nearest plate border, with the borders bent so they do not look ruled."""
    warp = V((noise.noise(p * 0.9), noise.noise(p * 0.9 + V((7.1, 3.3, 0))), 0)) * 0.55
    d, pts = noise.voronoi((p + warp) * scale)
    return d[1] - d[0], pts[0]


def crust(name, x0, x1, y0, y1, step, seed=0, plate=0.45, relief=0.22, hills=0.0, flat=5.0, craters=(), hot=1.0,
          dark="130B08", light="4A2C20", patch=None):
    """A ground of broken plates. hot: strength of the light in the cracks (0 none).
    Returns (object, heat value to keyframe, height function)."""
    off = V((seed * 5.3, seed * 2.9, 0))
    nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    verts, crack = [], []
    for j in range(ny):
        y = y0 + j * step
        for i in range(nx):
            x = x0 + i * step
            p = V((x, y, 0)) + off
            big, cell = _edge(p, plate)
            small, _ = _edge(p + V((31, 17, 0)), plate * 3.7)
            far = _step(flat, flat * 3, math.hypot(x, y))
            z = relief * (_step(0.0, 0.16, big) + 0.22 * _step(0.0, 0.12, small) - 1)
            z += relief * 0.7 * noise.noise(cell * 1.7) * _step(0.02, 0.2, big)           # plates tip and sit unevenly
            z += 0.07 * noise.fractal(p * 1.3, 0.6, 2.0, 5) + 0.02 * noise.noise(p * 11)  # grain
            z += hills * noise.fractal(p * 0.06, 0.8, 2.0, 5) * far
            for cx, cy, r in craters:
                d = math.hypot(x - cx, y - cy) / r
                if d < 1.7:
                    z += r * (0.17 * math.exp(-((d - 1) / 0.22) ** 2) - 0.2 * max(0.0, 1 - d * d))
            verts.append((x, y, z))
            # wide glow in the main cracks, hairline in some of the small ones, hotter here than there
            vary = _step(-0.15, 0.45, noise.noise(p * 0.22))
            crack.append(max(1 - _step(0.0, 0.10, big), 0.55 * (1 - _step(0.0, 0.035, small)) * vary) * (0.25 + vary))
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i)
             for j in range(ny - 1) for i in range(nx - 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.attributes.new("crack", "FLOAT", "POINT").data.foreach_set("value", crack)
    for poly in me.polygons:
        poly.use_smooth = True

    m, g, b = R.surface(name, 0.82)
    co = g.add("NewGeometry").outputs["Position"]
    base = g.ramp(g.noise(co, 1.1, 9, 0.7), [(0.34, R.srgb(dark)), (0.68, R.srgb(light))])
    attr = g.N.new("ShaderNodeAttribute")
    attr.attribute_name = "crack"
    if patch:  # large stains of a second colour
        mix = g.add("Mix")
        mix.data_type = "RGBA"
        g.L.new(base, mix.inputs["A"])
        mix.inputs["B"].default_value = (*R.srgb(patch), 1)
        g.L.new(g.map(g.noise(co, 0.16, 6, 0.62), 0.48, 0.6), mix.inputs["Factor"])
        base = mix.outputs["Result"]
    grit = g.map(g.noise(co, 22, 4, 0.7), 0.35, 0.65, 0.65, 1.35)
    shaded = g.add("Mix")
    shaded.data_type, shaded.blend_type = "RGBA", "MULTIPLY"
    shaded.inputs["Factor"].default_value = 1.0
    g.L.new(base, shaded.inputs["A"])
    g.L.new(grit, shaded.inputs["B"])
    g.L.new(shaded.outputs["Result"], b.inputs["Base Color"])
    g.L.new(g.map(g.noise(co, 6, 5), 0.35, 0.65, 0.55, 0.95), b.inputs["Roughness"])
    g.L.new(g.bump(g.noise(co, 14, 8, 0.72), 0.9, 0.09), b.inputs["Normal"])
    heat = g.N.new("ShaderNodeValue")
    glow = g.math("MULTIPLY", attr.outputs["Fac"], g.map(g.noise(co, 3.2, 6, 0.7), 0.35, 0.68, 0.15, 1.25))
    ramp = g.N.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    stops = [(0.0, (0.12, 0.004, 0.0)), (0.45, (0.9, 0.07, 0.002)), (0.75, (1.0, 0.3, 0.01)), (1.0, (1.0, 0.72, 0.18))]
    while len(els) < len(stops):
        els.new(0.5)
    for el, (pos, col) in zip(els, stops):
        el.position, el.color = pos, (*col, 1)
    g.L.new(glow, ramp.inputs["Fac"])
    g.L.new(ramp.outputs["Color"], b.inputs["Emission Color"])
    g.L.new(g.math("MULTIPLY", g.math("MULTIPLY", g.math("POWER", glow, 1.6), heat.outputs[0]), 4.5 * hot),
            b.inputs["Emission Strength"])
    me.materials.append(m)
    ob = link(bpy.data.objects.new(name, me))

    def height(x, y):
        i = min(nx - 1, max(0, round((x - x0) / step)))
        j = min(ny - 1, max(0, round((y - y0) / step)))
        return verts[j * nx + i][2]

    return ob, heat.outputs[0], height


def stones(n, x0, x1, y0, y1, height, material, seed=1, small=0.03, big=0.35, keep=0.0):
    """Loose angular stones of many sizes, mostly small, sharing a few meshes."""
    rng = random.Random(seed)
    protos = []
    for k in range(6):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1)
        off = V((k * 3.1, k * 1.7, 0))
        for v in bm.verts:
            v.co *= 1 + 0.55 * noise.fractal(v.co * 1.6 + off, 0.7, 2.2, 4)
        me = bpy.data.meshes.new(f"stone{k}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(material)
        for p in me.polygons:
            p.use_smooth = True
        protos.append(me)
    for i in range(n):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if math.hypot(x, y) < keep:
            continue
        s = small + (big - small) * rng.random() ** 5
        o = link(bpy.data.objects.new("stone", protos[i % 6]))
        o.location = (x, y, height(x, y) + s * 0.25)
        o.scale = (s, s * rng.uniform(0.7, 1.2), s * rng.uniform(0.45, 0.8))
        o.rotation_euler = (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, TAU))


class Embers:
    """Sparks and hot ash rising and drifting, each on its own loop."""

    def __init__(self, n, x0, x1, y0, y1, top=7.0, size=0.018, colour=(1.0, 0.42, 0.06), seed=2):
        rng = random.Random(seed)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
        me = bpy.data.meshes.new("ember")
        bm.to_mesh(me)
        bm.free()
        m, g, b = R.surface("ember", 0.5)
        b.inputs["Emission Color"].default_value = (*colour, 1)
        b.inputs["Emission Strength"].default_value = 7.0
        me.materials.append(m)
        self.top, self.items = top, []
        for _ in range(n):
            o = link(bpy.data.objects.new("ember", me))
            self.items.append((o, rng.uniform(x0, x1), rng.uniform(y0, y1), rng.random(), rng.uniform(0.12, 0.35),
                               size * rng.uniform(0.4, 1.6)))

    def key(self, frame, t):
        for o, x, y, ph, speed, size in self.items:
            u = (t * speed + ph) % 1
            o.location = (x + math.sin(u * 9 + ph * 20) * 0.35 + u, y + math.cos(u * 7 + ph * 11) * 0.25,
                          u * self.top)
            s = size * (1 - u ** 3)
            o.scale = (s, s, s * 1.8)
            o.keyframe_insert("location", frame=frame)
            o.keyframe_insert("scale", frame=frame)


def planetoid(radius=10.5, sink=8.0, seed=21):
    """A small round world with a flat top at z = 0: grass above, bare rock round the sides and below."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=7, radius=radius)
    for v in bm.verts:
        d = v.co.normalized()
        lumpy = 1 + 0.06 * noise.fractal(d * 2.5 + V((seed, 0, 0)), 0.7, 2.0, 5)
        v.co *= lumpy
        v.co.z -= sink
        if v.co.z > 0:
            v.co.z = 0.12 * noise.fractal(v.co * 0.25, 0.8, 2.0, 4) * _step(3.0, 6.0, v.co.xy.length)
    me = bpy.data.meshes.new("planetoid")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    m, g, b = R.surface("planetoid", 0.95)
    co = g.add("NewGeometry").outputs["Position"]
    rock = g.ramp(g.noise(co, 0.7, 9, 0.7), [(0.35, R.srgb("2A221D")), (0.68, R.srgb("7A6A5A"))])
    grass = g.ramp(g.noise(co, 1.6, 8, 0.65), [(0.35, R.srgb("223A16")), (0.68, R.srgb("5A7430"))])
    sep = g.N.new("ShaderNodeSeparateXYZ")
    g.L.new(co, sep.inputs[0])
    edge = g.math("ADD", sep.outputs["Z"], g.math("MULTIPLY", g.math("SUBTRACT", g.noise(co, 1.2, 6), 0.5), 2.4))
    mix = g.add("Mix")
    mix.data_type = "RGBA"
    g.L.new(g.map(edge, -1.3, -0.4), mix.inputs["Factor"])
    g.L.new(rock, mix.inputs["A"])
    g.L.new(grass, mix.inputs["B"])
    g.L.new(mix.outputs["Result"], b.inputs["Base Color"])
    g.L.new(g.bump(g.noise(co, 5, 8, 0.7), 0.8, 0.25), b.inputs["Normal"])
    me.materials.append(m)
    return link(bpy.data.objects.new("planetoid", me))
