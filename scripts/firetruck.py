"""An airport fire engine with cab, roller shutters, ladder, water cannon, treaded wheels and flashing lamps, and its crew.

    truck, flash, wheels = firetruck.fire_truck((x, y, 0), rz)      # nose along +X; text="FIRE" for other languages
    for fr in shot.frames:
        flash(fr, shot.seconds(fr))
        for w in wheels:
            w.rotation_euler.y = driven / firetruck.WHEEL_R         # driven: metres so far; key it on every frame
    men = firetruck.crew([man_a, man_b], shot)                      # running on the spot; key men[i].root yourself

The crew needs the Quaternius models (see characters.py), recoloured: tan jacket, dark trousers, yellow hair that reads as a
helmet from about 40 m. Not for close shots.
Sampling poses is slow in a full scene: call crew() before building the scenery.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import fauna  # noqa: E402
import parts  # noqa: E402
import realism as R  # noqa: E402
from car import _block, _strip  # noqa: E402

TAU, WHEEL_R, AXLES = math.tau, 0.72, (-3.25, -1.55, 3.45)


def _prism(profile, width, material, parent, bevel=0.06, y=0.0, name="prism"):
    """An (x, z) outline pulled across y, with rounded edges."""
    n = len(profile)
    verts = [(x, y + s * width / 2, z) for s in (-1, 1) for x, z in profile]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    me = R._mesh(name, verts, faces, material, True)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=3, affect="EDGES", profile=0.6)
    bm.to_mesh(me)
    bm.free()
    me.set_sharp_from_angle(angle=math.radians(35))
    return R._link(name, me, parent)


def _cut_arches(o, black):
    """Hollow wheel arches in a solid body."""
    cutters = []
    for x in AXLES:
        for s in (-1, 1):
            c = fauna.cylinder((x, s * 1.35, WHEEL_R), 0.88, 0.95, black, None, (math.pi / 2, 0, 0))
            m = o.modifiers.new("arch", "BOOLEAN")
            m.object, m.operation, m.solver, m.material_mode = c, "DIFFERENCE", "EXACT", "TRANSFER"
            cutters.append(c)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.set_sharp_from_angle(angle=math.radians(35))
    o.modifiers.clear()
    o.data = me
    for c in cutters:
        bpy.data.objects.remove(c)


def _wheel(parent, x, side):
    hub = R._link("truckwheel", None, parent, (x, side * 1.22, 0.72))
    rubber, rim = fauna.flat((0.014, 0.014, 0.015), 0.85), fauna.flat(R.srgb("B9BDC2"), 0.35, 0.9)
    dark = fauna.flat((0.02, 0.02, 0.022), 0.7)
    prof = [(.40, -.2), (.62, -.24), (.70, -.20), (.72, -.1), (.72, .1), (.70, .20), (.62, .24), (.40, .2)]
    k = 44
    verts = [(q * math.cos(TAU * j / k), y, q * math.sin(TAU * j / k)) for q, y in prof for j in range(k)]
    faces = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(len(prof) - 1) for j in range(k)]
    R._link("tyre", R._mesh("tyre", verts, faces, rubber, True), hub)
    for i in range(26):  # tread
        a = TAU * i / 26
        _block((0.715 * math.cos(a), 0, 0.715 * math.sin(a)), (0.03, 0.40, 0.09), dark, hub, 0, (0, -a, 0))
    fauna.cylinder((0, side * .10, 0), .41, .06, rim, hub, (math.pi / 2, 0, 0))
    fauna.cylinder((0, side * .17, 0), .17, .16, rim, hub, (math.pi / 2, 0, 0), .02)
    for i in range(10):
        a = TAU * i / 10
        fauna.cylinder((.29 * math.cos(a), side * .14, .29 * math.sin(a)), .028, .05, dark, hub, (math.pi / 2, 0, 0))
    return hub


def fire_truck(loc=(0, 0, 0), rz=0.0, text="PEMADAM"):
    """Airport fire engine, 10.4 m long, nose along +X. Returns (root, flash(frame, t), wheels)."""
    root = R._link("firetruck", None, None, loc, (0, 0, rz))
    red = fauna.flat(R.srgb("A8130C"), 0.22, 0.1, coat=1.0)
    lime = fauna.flat(R.srgb("D9DE28"), 0.35, 0, 0.12)
    white, black = fauna.flat(R.srgb("E4E4DE"), 0.35), fauna.flat((0.014, 0.014, 0.016), 0.55)
    glass = fauna.flat((0.012, 0.018, 0.022), 0.04, 0.3, coat=1.0)
    steel, shutter = fauna.flat(R.srgb("AEB4BA"), 0.3, 0.9), fauna.flat(R.srgb("8F969C"), 0.42, 0.7)
    box = _block
    box((-0.1, 0, 0.78), (9.6, 1.5, 0.34), black, root, 0.03)                                     # chassis
    body = _prism([(-5.0, 1.0), (2.15, 1.0), (2.15, 3.10), (-4.75, 3.10), (-5.0, 2.8)], 2.9, red, root, 0.07, name="body")
    cab = _prism([(2.22, 0.72), (4.95, 0.72), (5.18, 1.0), (5.18, 1.75), (4.55, 3.12), (4.25, 3.30), (2.22, 3.30)], 2.86, red, root, 0.09, name="cab")
    for part in (body, cab):
        _cut_arches(part, black)
    _prism([(5.08, 1.86), (5.18, 1.90), (4.62, 3.08), (4.52, 3.04)], 2.52, glass, root, 0.02, name="screen")
    box((4.88, 0, 2.47), (0.05, 0.07, 1.36), black, root, 0, (0, -0.43, 0))
    for s in (-1, 1):
        _prism([(3.62, 1.88), (4.92, 1.88), (4.42, 2.98), (3.62, 2.98)], 0.04, glass, root, 0.01, s * 1.435, "window")
        _prism([(2.42, 1.88), (3.42, 1.88), (3.42, 2.98), (2.42, 2.98)], 0.04, glass, root, 0.01, s * 1.435, "window")
        for x in (2.32, 3.52, 4.98):                                                                # doors
            box((x, s * 1.434, 1.75 if x < 4.9 else 1.35), (0.022, 0.02, 1.9 if x < 4.9 else 1.1), black, root, 0)
        for x in (2.62, 3.78):
            box((x, s * 1.46, 1.66), (0.24, 0.05, 0.05), steel, root, 0.01)
        box((4.68, s * 1.36, 0.62), (0.55, 0.24, 0.08), steel, root, 0.02)                          # step
        for i, x in enumerate((-4.0, -2.15, -0.30, 1.35)):                                          # roller shutters
            w = 1.62 if i < 3 else 1.30
            low, top = 1.68 if i < 3 else 1.24, 2.56
            box((x, s * 1.452, (low + top) / 2), (w, 0.03, top - low), shutter, root, 0.01)
            for k in range(int((top - low) / 0.11)):
                box((x, s * 1.472, low + 0.06 + k * 0.11), (w - 0.06, 0.012, 0.018), black, root, 0)
            box((x, s * 1.49, low + 0.08), (0.5, 0.04, 0.045), steel, root, 0.01)
        box((-1.42, s * 1.462, 3.0), (7.1, 0.02, 0.10), white, root, 0)
        for a, b in ((-4.98, -4.18), (-0.62, 2.12), (2.26, 2.52), (4.38, 5.0)):                     # reflective band between the wheels
            box(((a + b) / 2, s * 1.458, 1.10), (b - a, 0.03, 0.20), lime, root, 0)
        for x in [-4.75 + i * 0.33 for i in range(30)]:
            if min(abs(x - w) for w in AXLES) < 1.02:
                continue
            box((x, s * 1.477, 1.10), (0.10, 0.012, 0.20), red, root, 0, (0, 0.5, 0))
        _strip([(5.0, s * 1.38, 2.75), (5.28, s * 1.62, 2.80), (5.28, s * 1.64, 2.40)], .025, black, root)
        box((5.28, s * 1.66, 2.45), (0.10, 0.24, 0.52), black, root, 0.03)                         # mirror
        fauna.ball((5.17, s * 1.02, 1.28), (.12, .34, .30), fauna.flat(R.srgb("FFF3D6"), 0.08, 0.2, 4.0, 1.0), root)
        fauna.ball((-5.02, s * 1.15, 1.35), (.08, .22, .32), fauna.flat(R.srgb("7A0D0A"), 0.2, 0, 2.0, 1.0), root)
        for x in AXLES:                                                              # arches
            arch = [(x + 0.90 * math.cos(a), s * 1.40, 0.72 + 0.90 * math.sin(a)) for a in [math.pi * i / 12 for i in range(13)]]
            _strip(arch, .055, black, root)
        parts.line((-4.6, s * 1.32, 3.40), (1.9, s * 1.32, 3.40), .025, steel, root)                # roof rails
        for i in range(6):
            parts.line((-4.6 + i * 1.3, s * 1.32, 3.08), (-4.6 + i * 1.3, s * 1.32, 3.40), .02, steel, root)
    box((5.22, 0, 0.86), (0.34, 2.92, 0.36), white, root, 0.06)                                    # bumper
    for i in range(9):
        box((5.40, -1.3 + i * 0.325, 0.86), (0.015, 0.13, 0.36), red, root, 0, (0.45, 0, 0))
    for z in (1.22, 1.32, 1.42):
        box((5.19, 0, z), (0.03, 1.4, 0.045), black, root, 0)                                      # grille
    for s in (-1, 1):                                                                               # ladder
        _strip([(-4.3, 0.75 + s * 0.2, 3.32), (0.6, 0.75 + s * 0.2, 3.32)], .03, steel, root)
    for i in range(16):
        _strip([(-4.2 + i * 0.31, 0.55, 3.32), (-4.2 + i * 0.31, 0.95, 3.32)], .018, steel, root)
    fauna.cylinder((2.95, 0, 3.42), 0.30, 0.26, steel, root)                                       # water cannon
    box((3.0, 0, 3.66), (0.5, 0.34, 0.26), red, root, 0.04)
    _strip([(3.1, 0, 3.70), (4.6, 0, 3.92)], .085, steel, root)
    _strip([(4.55, 0, 3.915), (4.78, 0, 3.95)], .115, black, root)
    for i in range(6):
        fauna.cylinder((-3.9 + i * 0.5, -0.6, 3.2), 0.16, 0.12, steel, root)
    for s, rot in ((-1, (math.pi / 2, 0, 0)), (1, (math.pi / 2, 0, math.pi))):
        parts.label(text, (-1.4, s * 1.456, 2.78), 0.34, white, rot, root).data.extrude = 0.004
    wheels = [_wheel(root, x, s) for x in AXLES for s in (-1, 1)]
    lamps = []
    box((4.0, 0, 3.36), (0.34, 2.3, 0.08), black, root, 0.02)
    spots = [(4.0, -0.75, 3.49, (1.0, 0.03, 0.01)), (4.0, 0.75, 3.49, (0.02, 0.14, 1.0)),
             (-4.8, -1.2, 3.22, (0.02, 0.14, 1.0)), (-4.8, 1.2, 3.22, (1.0, 0.03, 0.01))]
    for x, y, z, col in spots:
        m = bpy.data.materials.new("flat strobe")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = b.inputs["Emission Color"].default_value = (*col, 1)
        box((x, y, z), (0.28, 0.72 if x > 0 else 0.25, 0.20), m, root, 0.05)
        lamps.append(b.inputs["Emission Strength"])

    def flash(frame, t):
        for i, socket in enumerate(lamps):
            socket.default_value = 14 if (t * 3.2 + i * 0.5) % 1 < 0.3 else 0.5
            socket.keyframe_insert("default_value", frame=frame)

    return root, flash, wheels


JACKET, TROUSERS = "B98A2C", "24262B"
SUIT = {"Skin": "BA9C79", "Skin_Darker": "A58560", "Purple": JACKET, "Red_Dark": JACKET, "White": JACKET,
        "LightBlue": TROUSERS, "LightBrown": JACKET, "Hair": "D6CF2A"}  # material names of man_a.glb and man_b.glb


def crew(paths, shot, count=4, clip="Run"):
    """Firefighters with that clip keyed on every frame, each at another point of the stride. They face -Y."""
    import characters
    out = []
    for i in range(count):
        who = characters.Character(paths[i % len(paths)], height=1.85)
        characters.recolor(who, SUIT)
        poses = [who.sample(clip, shot.seconds(f) + i * 0.37) for f in shot.frames]
        for f, pose in zip(shot.frames, poses):
            who.set_pose(pose)
            who.key(f)
        out.append(who)
    return out
