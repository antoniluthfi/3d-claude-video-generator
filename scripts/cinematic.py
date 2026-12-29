"""The finishing look shotkit puts on every shot, decided by weather, time and indoors.

project.json, for the whole video and/or per shot (the shot wins):
    "weather": "clear" (default) | "rain" | "fog"
    "time":    "day" (default) | "dusk" | "night"
    "indoor":  true    rooms, cockpits, vehicle cabins: no rain, puddles or haze
    "cinematic": false  leave the shot exactly as built (diagrams, maps, flat explainers)

always          colour grade, bloom, light wear on still surfaces
dusk or night   smoother dry ground, so lamps and windows show in it
rain            puddles, falling rain, haze, a darker sun and sky
fog             haze only
A clear day gets no wet ground, no haze and no rain. Rain is never switched on by itself.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector as V

WEATHER, TIMES = ("clear", "rain", "fog"), ("day", "dusk", "night")


def settings(cfg, spec):
    """Merged choice for one shot, or None when the look is switched off."""
    get = lambda key, default: spec.get(key, cfg.get(key, default))
    if not get("cinematic", True):
        return None
    s = {"weather": get("weather", "clear"), "time": get("time", "day"), "indoor": get("indoor", False)}
    if s["weather"] not in WEATHER or s["time"] not in TIMES:
        raise ValueError(f"weather must be one of {WEATHER}, time one of {TIMES}, not {s}")
    return s


def _link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def _noise(N, L, vec, scale, detail=8):
    n = N.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
    L.new(vec, n.inputs["Vector"])
    return n.outputs["Fac"]


def _remap(N, L, value, a, b, lo, hi):
    r = N.new("ShaderNodeMapRange")
    r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = a, b
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = lo, hi
    L.new(value, r.inputs["Value"])
    return r.outputs["Result"]


def _tint(N, L, socket, colour, factor):
    """Mix a colour into whatever feeds socket; factor is a number or a node output."""
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    if socket.is_linked:
        L.new(socket.links[0].from_socket, mix.inputs["A"])
    else:
        mix.inputs["A"].default_value = tuple(socket.default_value)
    mix.inputs["B"].default_value = (*colour, 1)
    if isinstance(factor, float):
        mix.inputs["Factor"].default_value = factor
    else:
        L.new(factor, mix.inputs["Factor"])
    L.new(mix.outputs["Result"], socket)


def _principled(m):
    if not (m and m.use_nodes):
        return None
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)


def _character_materials():
    """People and animals stay clean."""
    return {slot.material for o in bpy.context.scene.objects
            if o.type == "MESH" and any(mod.type == "ARMATURE" for mod in o.modifiers)
            for slot in o.material_slots}


def wear(m, amount):
    """Grime streaks and uneven gloss. Skips lit, see-through and picture materials."""
    b = _principled(m)
    if not b or any(n.type in ("TEX_IMAGE", "TEX_ENVIRONMENT") for n in m.node_tree.nodes):
        return
    glow, alpha = b.inputs["Emission Strength"], b.inputs["Alpha"]
    if glow.is_linked or glow.default_value > 0.2 or alpha.is_linked or alpha.default_value < 1:
        return
    if any(k in m.name.lower() for k in ("skin", "hair", "glass", "water", "eye", "face", "screen")):
        return
    N, L = m.node_tree.nodes, m.node_tree.links
    co = N.new("ShaderNodeTexCoord").outputs["Object"]
    stretch = N.new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (1, 1, 0.3)
    L.new(co, stretch.inputs["Vector"])
    _tint(N, L, b.inputs["Base Color"], (0.018, 0.012, 0.008),
          _remap(N, L, _noise(N, L, stretch.outputs[0], 2.2), 0.44, 0.66, 0.0, amount))
    r = b.inputs["Roughness"]
    if not r.is_linked:
        base = r.default_value
        L.new(_remap(N, L, _noise(N, L, co, 3.0), 0.35, 0.65, base * 0.6, min(1.0, base * 1.15)), r)


def ground_materials():
    """Materials of roads, pavements and other large flat surfaces."""
    found = set()
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render or not o.material_slots:
            continue
        rot = o.matrix_world.to_3x3()
        area = abs(o.scale.x * o.scale.y)
        for p in o.data.polygons:
            m = o.material_slots[p.material_index].material
            if not m or m in found:
                continue
            if any(k in m.name.lower() for k in ("asphalt", "road", "paving", "aspal")) or (
                    p.area * area > 40 and (rot @ p.normal).normalized().z > 0.98):
                found.add(m)
    return [m for m in found if _principled(m)
            and not any(k in m.name.lower() for k in ("water", "sea", "grass", "cloud"))]


def _reflect(m, puddles):
    b = _principled(m)
    N, L = m.node_tree.nodes, m.node_tree.links
    r = b.inputs["Roughness"]
    base = 0.8 if r.is_linked else r.default_value
    for link in list(r.links):
        L.remove(link)
    if not puddles:  # dry at night: a soft sheen, no mirrors
        r.default_value = min(base, 0.45)
        return
    pos = N.new("ShaderNodeNewGeometry").outputs["Position"]
    L.new(_remap(N, L, _noise(N, L, pos, 0.55, 4), 0.47, 0.6, 0.05, 0.32), r)
    b.inputs["IOR"].default_value = 1.6
    for n in N:
        if n.type == "BUMP":  # water fills the grain
            n.inputs["Strength"].default_value *= 0.25
    _tint(N, L, b.inputs["Base Color"], (0.0, 0.0, 0.0), 0.45)


def _mirror_plane(cam):
    scene = bpy.context.scene
    eye = cam.matrix_world.translation
    hit, loc, *_ = scene.ray_cast(bpy.context.evaluated_depsgraph_get(), eye - V((0, 0, 0.01)), V((0, 0, -1)))
    if hit:
        p = _link(bpy.data.objects.new("mirror", bpy.data.lightprobes.new("mirror", "PLANE")))
        p.location, p.scale = (eye.x, eye.y, loc.z + 0.01), (30, 30, 1)


def haze(cam, density):
    """Fog that travels with the camera, so lamps throw visible shafts."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    me = bpy.data.meshes.new("haze")
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new("haze")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.remove(N["Principled BSDF"])
    v = N.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (0.8, 0.84, 0.92, 1)
    v.inputs["Density"].default_value, v.inputs["Anisotropy"].default_value = density, 0.5
    L.new(v.outputs[0], N["Material Output"].inputs["Volume"])
    me.materials.append(m)
    o = _link(bpy.data.objects.new("haze", me))
    o.scale, o.parent = (60, 60, 12), cam
    e = bpy.context.scene.eevee
    e.volumetric_start, e.volumetric_end = 0.1, 40
    e.volumetric_tile_size, e.volumetric_samples = "4", 48


def rain(cam, frames, fps):
    """Three looping sheets of streaks in front of the camera."""
    rng = random.Random(5)
    m = bpy.data.materials.new("rain")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (0.35, 0.47, 0.7, 1)
    b.inputs["Emission Strength"].default_value = 0.35
    layers = []
    for _ in range(3):
        bm = bmesh.new()
        for _ in range(300):
            x, y, z = rng.uniform(-4, 4), rng.uniform(-4, 4), -rng.uniform(1.5, 12)
            for dy in (0, 8):  # doubled so the loop has no gap
                bm.faces.new([bm.verts.new((x + a, y + dy + c, z)) for a, c in
                              ((-.0011, 0), (.0011, 0), (.0011, .14), (-.0011, .14))])
        me = bpy.data.meshes.new("rain")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        o = _link(bpy.data.objects.new("rain", me))
        o.parent, o.visible_shadow = cam, False
        layers.append(o)
    for fr in frames:
        for k, o in enumerate(layers):
            o.location.y = -(((fr / fps) * (7 + k) + k * 2.7) % 8.0)
            o.keyframe_insert("location", frame=fr)


def compose(s):
    """Bloom, grade and a soft vignette after whatever compositing the shot already does."""
    scene = bpy.context.scene
    had = scene.use_nodes and scene.node_tree
    scene.use_nodes = True
    N, L = scene.node_tree.nodes, scene.node_tree.links
    out = next((n for n in N if n.type == "COMPOSITE"), None) if had else None
    if out and out.inputs["Image"].is_linked:
        image = out.inputs["Image"].links[0].from_socket
    else:
        N.clear()
        image = N.new("CompositorNodeRLayers").outputs["Image"]
        out = N.new("CompositorNodeComposite")
    wet_or_dark = s["weather"] == "rain" or s["time"] != "day"
    if not any(n.type == "GLARE" for n in N):
        glare = N.new("CompositorNodeGlare")
        glare.glare_type = "BLOOM"
        glare.inputs["Threshold"].default_value = 0.95 if wet_or_dark else 1.1
        glare.inputs["Strength"].default_value = 0.75 if wet_or_dark else 0.35
        L.new(image, glare.inputs["Image"])
        image = glare.outputs["Image"]
    grade = N.new("CompositorNodeColorBalance")
    grade.correction_method = "LIFT_GAMMA_GAIN"
    if wet_or_dark:  # cool shadows, warm highlights
        grade.lift, grade.gamma, grade.gain = (0.96, 1.0, 1.04), (1.0, 0.99, 0.97), (1.1, 1.02, 0.92)
    else:  # a touch of warmth; daylight must stay as bright as it was
        grade.lift, grade.gamma, grade.gain = (0.99, 1.0, 1.01), (1.0, 1.0, 1.0), (1.04, 1.01, 0.97)
    L.new(image, grade.inputs["Image"])
    mask = N.new("CompositorNodeEllipseMask")
    mask.mask_width, mask.mask_height = 1.05, 1.35
    blur = N.new("CompositorNodeBlur")
    size = int(260 * scene.render.resolution_x * scene.render.resolution_percentage / 72000)
    blur.filter_type, blur.size_x, blur.size_y = "FAST_GAUSS", size, size
    L.new(mask.outputs[0], blur.inputs["Image"])
    soft = N.new("CompositorNodeMapRange")
    soft.inputs["To Min"].default_value = 0.55 if wet_or_dark else 0.82
    L.new(blur.outputs[0], soft.inputs["Value"])
    mul = N.new("CompositorNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    L.new(grade.outputs[0], mul.inputs[1])
    L.new(soft.outputs[0], mul.inputs[2])
    L.new(mul.outputs[0], out.inputs["Image"])


def apply(s, frames, fps, draft=False):
    """Call after the scene is built and the render settings are set."""
    scene = bpy.context.scene
    cam = scene.camera
    raining = s["weather"] == "rain" and not s["indoor"]
    dark = s["time"] != "day"
    scene.frame_set(frames[0])

    grounds = ground_materials() if (raining or dark) and not s["indoor"] else []
    skip = _character_materials()
    amount = 0.55 if raining or dark else 0.12
    for m in list(bpy.data.materials):
        if m not in skip:
            wear(m, amount)
    for m in grounds:
        _reflect(m, raining)
    if grounds and not draft:
        scene.eevee.use_raytracing = True
        _mirror_plane(cam)

    if raining:
        for o in scene.objects:
            if o.type == "LIGHT" and o.data.type == "SUN":
                o.data.energy *= 0.45
        if scene.world and scene.world.use_nodes:
            for n in scene.world.node_tree.nodes:
                if n.type == "BACKGROUND" and not n.inputs["Strength"].is_linked:
                    n.inputs["Strength"].default_value *= 0.65
    if (raining or s["weather"] == "fog") and not s["indoor"]:
        haze(cam, 0.045 if s["weather"] == "fog" or dark else 0.02)
    if raining:
        rain(cam, frames, fps)

    if (raining or dark) and scene.view_settings.view_transform == "Standard":
        scene.view_settings.view_transform = "AgX"  # keeps lamps from clipping to flat white
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.view_settings.exposure = 0.4
    compose(s)
