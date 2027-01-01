"""Depth haze and shafts of light: what makes a scene deep instead of cut out.

    mood.depth(6, 30, "D8CDB8", 0.55)        # haze starts 6 m away and is full at 36 m; 0.55 is the strongest it gets
    mood.shafts([(0, 2, 0.3)], top, bottom, lean, "BFE8D8", 0.2)     # (x, y, width): sunbeams in water or dust
Call depth after the sky (it uses the world's mist). It replaces the compositor nodes and also covers the sky, so take the colour
from the horizon. Good values of `most`: 0.45-0.55 in air, 0.9 under water.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector as V  # noqa: E402
import animals  # noqa: E402
import realism as R  # noqa: E402


def depth(start, length, colour, most):
    """Things fade into `colour` with distance; `most` is the strongest fade."""
    scene = bpy.context.scene
    bpy.context.view_layer.use_pass_mist = True
    mist = scene.world.mist_settings
    mist.start, mist.depth, mist.falloff = start, length, "LINEAR"
    scene.use_nodes = True
    N, L = scene.node_tree.nodes, scene.node_tree.links
    N.clear()
    rl, out, mx = N.new("CompositorNodeRLayers"), N.new("CompositorNodeComposite"), N.new("CompositorNodeMixRGB")
    k = N.new("CompositorNodeMath")
    k.operation = "MULTIPLY"
    k.inputs[1].default_value = most
    L.new(rl.outputs["Mist"], k.inputs[0])
    L.new(k.outputs[0], mx.inputs[0])
    L.new(rl.outputs["Image"], mx.inputs[1])
    mx.inputs[2].default_value = (*R.srgb(colour), 1)
    L.new(mx.outputs[0], out.inputs["Image"])


def shafts(places, top, bottom, lean, colour, strength):
    """Soft sheets of light: (x, y, width). Brightest at the top and in the middle of each sheet."""
    m = bpy.data.materials.new("shaft_glow")
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    g = R.Nodes(m.node_tree)
    g.N.remove(g.N["Principled BSDF"])
    sep = g.add("SeparateXYZ")
    g.L.new(g.add("TexCoord").outputs["UV"], sep.inputs[0])
    side = g.math("SINE", g.math("MULTIPLY", sep.outputs[1], math.pi))
    a = g.math("MULTIPLY", g.math("MULTIPLY", g.math("POWER", side, 2.0), g.math("POWER", g.math("SUBTRACT", 1.0, sep.outputs[0]), 1.4)), strength)
    emit, clear, mixer = g.add("Emission", Color=(*R.srgb(colour), 1)), g.add("BsdfTransparent"), g.add("MixShader")
    g.L.new(a, mixer.inputs[0])
    g.L.new(clear.outputs[0], mixer.inputs[1])
    g.L.new(emit.outputs[0], mixer.inputs[2])
    g.L.new(mixer.outputs[0], g.N["Material Output"].inputs["Surface"])
    made = []
    for x, y, w in places:
        b = animals.Build()
        b.grid(lambda u, v: (V(((v - 0.5) * w * (1 + u) + lean * u, 0, top + (bottom - top) * u)), (1, 1, 1)), 10, 12, m)
        o = b.finish("shaft", None)
        o.location, o.visible_shadow = (x, y, 0), False
        made.append(o)
    return made
