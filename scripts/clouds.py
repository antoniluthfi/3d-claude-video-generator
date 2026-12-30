"""Soft heaps for clouds, tyre smoke and dust: balls whose edges dissolve in noise, so many of them read as one mass.

    clouds.cumulus([(0, 300, 380, 40), (900, 800, 420, 90)])        # x, y, z, radius in metres; seen from beside or above
    m = clouds.puff_material(0.42)                                  # smoke: give it to icospheres that grow and drift

Clouds that touch the camera or an aircraft show their balls: keep them at least twice their radius away.
The thin flat clouds in island.py are for looking straight down; realism.smoke is a volume (slower, for one plume).
"""
import math
import random
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import realism as R  # noqa: E402

TAU = math.tau


def puff_material(alpha=0.5, white=0.62, glow=0.22):
    """Shaded, with edges that dissolve in noise: overlapping balls read as one cloud."""
    m = bpy.data.materials.new("puff")
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    m.use_transparency_overlap = False
    g = R.Nodes(m.node_tree)
    b = g.N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (white, white, white * 1.01, 1)
    b.inputs["Roughness"].default_value = 1.0
    b.inputs["Specular IOR Level"].default_value = 0.0
    b.inputs["Emission Color"].default_value = (0.70, 0.76, 0.85, 1)
    b.inputs["Emission Strength"].default_value = glow
    facing = g.math("SUBTRACT", 1.0, g.add("LayerWeight", Blend=0.5).outputs["Facing"])
    co = g.add("TexCoord").outputs["Object"]
    seed = g.add("ObjectInfo").outputs["Random"]
    n = g.noise(g.vmath("ADD", co, g.math("MULTIPLY", seed, 40.0)), 1.5, 7, 0.68)
    soft = g.map(g.math("ADD", facing, g.math("MULTIPLY", g.math("SUBTRACT", n, 0.5), 1.7)), 0.28, 1.0, 0.0, 1.0)
    g.L.new(g.math("MULTIPLY", soft, alpha), b.inputs["Alpha"])
    return m


def cumulus(places, seed=4, parent=None, white=0.66, glow=0.18):
    """Heaps of soft balls with a flat base, one heap at each (x, y, z, radius). Returns the balls.
    Lower white and glow when a bright sun burns them out."""
    rng, m = random.Random(seed), puff_material(0.42, white, glow)
    m.use_transparency_overlap = True  # without it every ball cuts a visible seam into the next
    m.use_backface_culling = True
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    me = bpy.data.meshes.new("cumulus")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    me.shade_smooth()
    out = []
    for x, y, z, size in places:
        for _ in range(26):
            a, d = rng.uniform(0, TAU), 1.25 * size * rng.uniform(0, 1) ** 0.8
            r = size * rng.uniform(0.32, 0.75) * (1.15 - 0.55 * d / size)
            o = R._link("cumulus", me, parent, (x + 1.5 * d * math.cos(a), y + d * math.sin(a), z + r * 0.55),
                        (0, 0, rng.uniform(0, TAU)), (r * 1.25, r * 1.1, r * 0.72))
            o.visible_shadow = False
            out.append(o)
    return out
