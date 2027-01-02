"""Bakes the smoke pictures of ash.py with Cycles volumes (slow: minutes each on a laptop; 384 px and 12 samples are enough).

    blender -b -P scripts/smoke_bake.py -- assets/smoke 384 12 heap:6 wisp:4     # then raise HEAPS and WISPS in ash.py
"""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import realism as R  # noqa: E402

out, px, samples, *jobs = sys.argv[sys.argv.index("--") + 1:]
for job in jobs:
    kind, k = job.split(":")
    k = int(k)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.render.threads_mode, sc.render.threads = "FIXED", 4
    sc.cycles.samples = int(samples)
    sc.cycles.use_denoising = True
    sc.cycles.volume_bounces = 5
    sc.cycles.volume_step_rate = 1.0
    sc.cycles.volume_max_steps = 512
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = int(px)
    sc.view_settings.view_transform = "Standard"
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.75, .85, 1, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.28
    m = bpy.data.materials.new("v")
    m.use_nodes = True
    g = R.Nodes(m.node_tree)
    g.N.clear()
    p0 = g.add("TexCoord").outputs["Object"]
    p = g.vmath("ADD", p0, (k * 5.3, k * 2.1, k * 7.7))
    warp = g.add("TexNoise", Scale=2.2, Detail=5.0)
    g.L.new(p, warp.inputs["Vector"])
    q = g.vmath("ADD", p, g.vmath("MULTIPLY", g.vmath("SUBTRACT", warp.outputs["Color"], (.5, .5, .5)), (.34,) * 3))
    ln = g.add("VectorMath")
    ln.operation = "LENGTH"
    g.L.new(g.vmath("MULTIPLY", p0, (1.0, 1.0, 1.12)), ln.inputs[0])
    r = ln.outputs["Value"]
    if kind == "heap":
        disp = 0.0
        for sc_, amp in ((2.1, .36), (4.6, .20), (10.5, .10), (23.0, .05)):
            v = g.voronoi(q, sc_)
            disp = g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", 0.62, v), amp * 1.5), disp)
        disp = g.math("ADD", disp, g.math("MULTIPLY", g.math("SUBTRACT", g.noise(q, 16, 8, .7), .5), .16))
        d = g.map(g.math("SUBTRACT", g.math("ADD", 0.66, disp), r), 0.0, 0.10, 0.0, 60.0)
        col = (.60, .57, .54, 1)
    else:
        n = g.noise(q, 2.6, 12, .66)
        fall = g.map(r, 0.25, 0.95, 1.0, 0.0)
        d = g.math("MULTIPLY", g.map(g.math("SUBTRACT", g.math("ADD", n, g.math("MULTIPLY", fall, .34)), 0.66), 0.0, 0.2, 0.0, 9.0), g.map(r, 0.72, 0.97, 1.0, 0.0))
        col = (.72, .70, .68, 1)
    vol = g.add("VolumePrincipled")
    vol.inputs["Color"].default_value = col
    vol.inputs["Anisotropy"].default_value = 0.25
    g.L.new(d, vol.inputs["Density"])
    g.L.new(vol.outputs[0], g.add("OutputMaterial").inputs["Volume"])
    m.cycles.homogeneous_volume = False
    bpy.ops.mesh.primitive_cube_add(size=2.1)
    bpy.context.object.data.materials.append(m)
    m.cycles.volume_step_rate = 0.25
    L = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    L.data.energy, L.data.angle, L.data.color = 7.5, 0.05, (1, .95, .88)
    L.rotation_euler = (math.radians(42), math.radians(-34), 0)
    sc.collection.objects.link(L)
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    c.location, c.rotation_euler = (0, -6, 0), (math.pi / 2, 0, 0)
    c.data.type, c.data.ortho_scale = "ORTHO", 2.1
    sc.collection.objects.link(c)
    sc.camera = c
    sc.render.filepath = os.path.join(out, f"{kind}{k}.png")
    bpy.ops.render.render(write_still=True)
    print("baked", job)
