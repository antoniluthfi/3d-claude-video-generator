"""Volcanic ash, dust and steam: pictures of real volume renders on cards that face the camera.

    smoke = ash.material("ash", "8C847E", heat=0.5)      # dense ash; heat glows in the folds
    mist = ash.dust_cloud("steam", "EEF2F4", 0.55)       # thin dust, steam, mist
    column = ash.Column((0, 1500, 0), 1250, 110, smoke)  # eruption with an umbrella, .at(frame, t, start)
    wall = ash.Wall(smoke, 130, 46, 80)                  # cloud rolling along the ground to +x, .at(frame, t, front, ground)
    flakes = ash.Fall(260, (-6, -6, 0), (6, 6, 8))       # falling flakes in a box, .at(frame, t)
    puffs = ash.crater_smoke(60, 1, mist, spots, size)   # dust bursting up, ash.burst(puffs, frame, t, start)
    ash.level(frame, 0.3)                                # dim all smoke at night: the cards ignore the lamps
    ash.face_camera()                                    # REQUIRED once, last, after the camera exists

Single cards: ash.puff(smoke, i), then ash.key(card, frame, loc, rot, scale, look=(brightness, opacity, glow)).
The pictures are in assets/smoke; smoke_bake.py makes more. Cards are flat: do not fly the camera through them.
"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector as V

import realism as R

TAU = math.tau
_shape = {}


def key(o, frame, loc=None, rot=None, scale=None, look=None):
    """Cards always face the camera: their rotation only turns them a little in the picture.
    look = (brightness, opacity, glow) of a card."""
    if o.get("card") and rot is not None:
        rot = (0, 0, 0.42 * math.sin(0.6 * (rot[0] + rot[1] + rot[2])))
    if o.get("card") and scale is not None:
        scale = (scale[0], 0.5 * (scale[0] + scale[2]), 1)
    for value, path in ((loc, "location"), (rot, "rotation_euler"), (scale, "scale"), (look and (*look, 1), "color")):
        if value is not None:
            setattr(o, path, value)
            o.keyframe_insert(path, frame=frame)


def step(a, b, x):
    u = max(0.0, min(1.0, (x - a) / (b - a)))
    return u * u * (3 - 2 * u)


HEAPS, WISPS = 6, 4
PICTURES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "smoke")


class Smoke:
    """A kind of ash: real volume renders shown on cards that face the camera."""

    def __init__(self, name, kind, tint, heat=0.0, opacity=1.0, bright=1.0):
        self.name, self.kind, self.tint, self.heat, self.opacity, self.bright = name, kind, tint, heat, opacity, bright


_level = []


def _sprite(kind, k):
    """Material of one picture for one kind of smoke. The picture churns slowly."""
    name = f"smoke_{kind.name}_{k}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.surface_render_method = "DITHERED"
    g = R.Nodes(m.node_tree)
    g.N.clear()
    uv = g.add("TexCoord").outputs["UV"]
    info = g.add("ObjectInfo")
    turb = g.N.new("ShaderNodeTexNoise")
    turb.noise_dimensions = "4D"
    turb.inputs["Scale"].default_value, turb.inputs["Detail"].default_value = 3.2, 4.0
    g.L.new(uv, turb.inputs["Vector"])
    clock = g.N.new("ShaderNodeValue")
    clock.outputs[0].driver_add("default_value").driver.expression = "frame * 0.022"
    g.L.new(g.math("ADD", clock.outputs[0], g.math("MULTIPLY", info.outputs["Random"], 50.0)), turb.inputs["W"])
    at = g.vmath("ADD", uv, g.vmath("MULTIPLY", g.vmath("SUBTRACT", turb.outputs["Color"], (.5, .5, .5)), (.11, .11, 0)))
    tex = g.N.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(PICTURES, f"{kind.kind}{k}.png"), check_existing=True)
    tex.extension = "CLIP"
    g.L.new(at, tex.inputs["Vector"])
    look = g.add("SeparateColor")
    g.L.new(info.outputs["Color"], look.inputs[0])
    level = g.N.new("ShaderNodeValue")
    level.outputs[0].default_value = 1.0
    _level.append(level.outputs[0])
    gain = g.math("MULTIPLY", g.math("MULTIPLY", level.outputs[0], look.outputs[0]), kind.bright)
    col = g.vmath("MULTIPLY", tex.outputs["Color"], tuple(2.1 * c for c in R.srgb(kind.tint)))
    lit = g.N.new("ShaderNodeVectorMath")
    lit.operation = "SCALE"
    g.L.new(col, lit.inputs[0])
    g.L.new(gain, lit.inputs["Scale"])
    total = lit.outputs[0]
    if kind.heat:  # glow in the folds, where the picture is dark
        tone = g.add("RGBToBW")
        g.L.new(tex.outputs["Color"], tone.inputs[0])
        fire = g.N.new("ShaderNodeVectorMath")
        fire.operation = "SCALE"
        fire.inputs[0].default_value = (1.0, 0.13, 0.012)
        g.L.new(g.math("MULTIPLY", g.map(tone.outputs[0], 0.075, 0.008), g.math("MULTIPLY", look.outputs[2], kind.heat)), fire.inputs["Scale"])
        total = g.vmath("ADD", total, fire.outputs[0])
    em = g.add("Emission")
    g.L.new(total, em.inputs["Color"])
    alpha = g.math("MULTIPLY", g.math("MULTIPLY", tex.outputs["Alpha"], look.outputs[1]), kind.opacity)
    mix = g.N.new("ShaderNodeMixShader")
    g.L.new(alpha, mix.inputs[0])
    g.L.new(g.N.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    g.L.new(em.outputs[0], mix.inputs[2])
    g.L.new(mix.outputs[0], g.N.new("ShaderNodeOutputMaterial").inputs[0])
    return m


def card(kind, k=0):
    k %= HEAPS if kind.kind == "heap" else WISPS
    name = (kind.name, k, "card")
    if name not in _shape:
        me = R._mesh("card", [(-1.15, -1.15, 0), (1.15, -1.15, 0), (1.15, 1.15, 0), (-1.15, 1.15, 0)], [(0, 1, 2, 3)], _sprite(kind, k))
        uv = me.uv_layers.new(name="UVMap")
        for loop, at in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
            loop.uv = at
        _shape[name] = me
    return _shape[name]


def puff(kind, k=0, name="lump"):
    """One card, ready for key()."""
    o = R._link(name, card(kind, k))
    o["card"] = True
    o.visible_shadow = False
    o.color = (1, 1, 0, 1)
    return o


def level(frame, value):
    """Daylight on all smoke: 1 = full sun."""
    for s in _level:
        s.default_value = value
        s.keyframe_insert("default_value", frame=frame)


def face_camera():
    cam = bpy.context.scene.camera
    for o in bpy.data.objects:
        if o.get("card"):
            c = o.constraints.new("COPY_ROTATION")
            c.target, c.mix_mode = cam, "BEFORE"


def material(name, tint="9A928C", heat=0.0, bright=1.0):
    """Dense billowing ash."""
    return Smoke(name, "heap", tint, heat, 1.0, bright)


def billow(mat, k=0, detail=5):
    """A solid lump (rubble), radius about 1, as a shared mesh."""
    name = (mat.name, k, detail)
    if name not in _shape:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1.0)
        # heaped round heads at four sizes, with creases where neighbours meet
        rnd = np.random.default_rng(k + 11)
        dirs = np.array([v.co.normalized()[:] for v in bm.verts])
        radius, folds = np.full(len(dirs), 0.60), np.zeros(len(dirs))
        for count, high, share in ((13, 0.40, 0.45), (70, 0.17, 0.30), (380, 0.09, 0.17), (1500, 0.045, 0.08)):
            c = rnd.normal(size=(count, 3))
            c /= np.linalg.norm(c, axis=1)[:, None]
            near = np.concatenate([(part @ c.T).max(1) for part in np.array_split(dirs, 40)])
            d2 = 2 - 2 * near
            h = np.sqrt(np.clip(1 - d2 / (9.5 / count), 0, 1))
            radius += high * h
            folds += share * h
        for v, n, r in zip(bm.verts, dirs, radius):
            v.co = V(n) * float(r)
        me = bpy.data.meshes.new("billow")
        bm.to_mesh(me)
        bm.free()
        at = me.attributes.new("fold", "FLOAT", "POINT")
        at.data.foreach_set("value", folds)
        me.materials.append(mat)
        me.shade_smooth()
        _shape[name] = me
    return _shape[name]


class Column:
    """An eruption column at `base`: lumps climb, swell, and spread into an umbrella with a dark underside."""

    def __init__(self, base, height, width, mat, n=150, seed=1):
        rng = random.Random(seed)
        self.base, self.h, self.w = V(base), height, width
        self.items = [(puff(mat, i), (i + rng.random()) / n, rng.uniform(0, TAU), rng.uniform(0.15, 1), rng.uniform(0.75, 1.3), rng.uniform(-1, 1), rng.random()) for i in range(n)]

    def at(self, frame, t, start=0.0, speed=0.16, power=1.0):
        """Before start nothing shows; the top then climbs to full height in about 1/speed seconds."""
        age = (t - start) * speed
        for o, ph, a, out, size, spin, lift in self.items:
            u = (ph + max(0.0, age)) % 1.0
            born = age >= u if age < 1 else True  # the first lap fills the column from below
            if t < start or not born:
                key(o, frame, self.base + V((0, 0, -9e3)), scale=(0.001,) * 3)
                continue
            rise = 1 - (1 - u) ** 1.7
            umbrella = step(0.58, 1.0, u)
            r = self.w * (0.22 + 0.55 * u + 4.6 * umbrella ** 1.4) * out
            z = self.h * (rise * (1 - 0.10 * umbrella)) + self.w * 1.5 * umbrella * (lift - 0.45)
            s = self.w * (0.55 + 0.85 * u + 1.0 * umbrella) * size * power
            b = a + 0.9 * u * spin
            head = 1 - step(0.0, 0.22, age - u) if age < 1 else 0  # the rising front swells like a mushroom
            r *= (1 + 1.5 * head) * (1 + 0.35 * math.sin(u * 17 + 2 * a))
            s *= 1 + 0.55 * head + 0.25 * math.sin(u * 23 + a)
            dark = 1 - 0.55 * umbrella * (1 - lift) - 0.25 * (1 - u)
            key(o, frame, self.base + V((math.cos(b) * r, math.sin(b) * r, z)), (t * 0.5 * spin + ph * 9, 0, ph * 20), (s * 1.1, s * 1.1, s * (1.0 - 0.25 * umbrella)),
                (dark, step(0, 0.04, u) * (1 - step(0.93, 1, u)), (1 - u) ** 5))


class Wall:
    """A ground-hugging cloud whose front is at front(t) along +x; lumps tumble forward and pile up behind it."""

    def __init__(self, mat, width=90, height=34, deep=90, n=170, seed=3, centre=0.0, size=(0.18, 0.34)):
        rng = random.Random(seed)
        self.items, self.c, self.h = [], centre, height
        for i in range(n):
            back, top, lane = rng.random() ** 1.3, rng.random() ** 1.1, rng.uniform(-1, 1)
            self.items.append((puff(mat, i), back * deep + 14 * lane * lane, lane * width / 2, top * height * (0.30 + 0.85 * min(1, back * 2.2)),
                               rng.uniform(*size) * height, rng.uniform(0, 9), rng.uniform(0.6, 1.5), rng.random()))

    def at(self, frame, t, front, ground=lambda x, y: 0.0):
        for o, back, y, z, s, ph, spin, tone in self.items:
            u = (t * 0.22 * spin + ph) % 1.0  # each lump boils up and is overrun by the next
            x = front - back + 3.5 * math.sin(t * 1.7 * spin + ph)
            swell = s * (0.78 + 0.5 * u)
            yy = self.c + y + 1.5 * math.sin(t * spin + ph)
            key(o, frame, (x, yy, ground(x, y) + z + 0.62 * s + 0.35 * s * u), (ph + t * 1.5 * spin, 0, ph), (swell,) * 3,
                (0.55 + 0.5 * min(1, z / self.h) + 0.14 * tone, step(0, 0.12, u) * (1 - step(0.86, 1, u)), max(0.0, 1 - z / (0.22 * self.h)) * tone))


class Fall:
    """Flakes of ash falling inside a box, looping."""

    def __init__(self, n, lo, hi, size=0.012, colour="8E8882", seed=5):
        rng = random.Random(seed)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
        me = bpy.data.meshes.new("flake")
        bm.to_mesh(me)
        bm.free()
        m, g, b = R.surface("flake", 1.0)
        b.inputs["Base Color"].default_value = (*R.srgb(colour), 1)
        me.materials.append(m)
        self.lo, self.hi = V(lo), V(hi)
        self.items = [(R._link("flake", me, scale=(size * rng.uniform(.5, 1.5),) * 3), rng.random(), rng.random(), rng.random(), rng.uniform(0.7, 1.4)) for _ in range(n)]

    def at(self, frame, t, speed=0.9, wind=(0.3, 0, 0), origin=(0, 0, 0)):
        d = self.hi - self.lo
        for o, a, b, c, k in self.items:
            z = (c - t * speed * k / d.z) % 1.0
            x = (a + wind[0] * t * k / d.x + 0.03 * math.sin(t * 2 * k + a * 30)) % 1.0
            y = (b + wind[1] * t * k / d.y + 0.03 * math.cos(t * 1.7 * k + b * 30)) % 1.0
            key(o, frame, V(origin) + self.lo + V((x * d.x, y * d.y, z * d.z)))


def dust_cloud(name, tint, opacity=0.8, bright=1.0):
    """Thin drifting dust or steam."""
    return Smoke(name, "wisp", tint, 0.0, opacity, bright)


def crater_smoke(n, seed, mat, spots, size):
    """Dust that bursts up at given spots. Returns items for burst()."""
    rng = random.Random(seed)
    return [(puff(mat, i, "dust"), V(spots[i % len(spots)]), rng.uniform(0.6, 1.4) * size, rng.random(), rng.uniform(0, TAU)) for i in range(n)]


def burst(items, frame, t, start, spread=0.7, life=3.2, rise=1.0):
    for o, p, s, ph, a in items:
        age = (t - start - ph * spread) / life
        if age <= 0 or age >= 1:
            key(o, frame, p, scale=(0.001,) * 3)
            continue
        g = s * (0.35 + 1.25 * (1 - (1 - age) ** 2.5))
        key(o, frame, p + V((math.cos(a) * s * 0.8 * age, math.sin(a) * s * 0.8 * age, s * 1.6 * rise * (1 - (1 - age) ** 2))), (age * 1.5 + a, 0, a), (g, g, g),
            (0.8 + 0.3 * ph, step(0, 0.08, age) * (1 - step(0.35, 1.0, age)), 0))
