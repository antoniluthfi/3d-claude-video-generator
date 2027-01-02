"""Cloth and mud simulations behind body.py and floor.py. The results are in assets/sea; run again only to change them.

    blender -b -P scripts/sea_bake.py -- shirt|jeans|bag|silt
"""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector as V, noise
bpy.ops.wm.read_factory_settings(use_empty=True)
import viewer_arms as arms, realism as R, parts
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sea")
what = sys.argv[sys.argv.index("--") + 1]
flip = lambda chains: chains + [[((-p[0], p[1], p[2]), r) for p, r in c] for c in chains]
scene = bpy.context.scene
scene.render.fps = 30
mat = bpy.data.materials.new("m")


def real(o):
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear(); o.data = me
    return o


def tidy(bm, n=14):
    """Even out the cut edges."""
    rim = {v: [e.other_vert(v) for e in v.link_edges if e.is_boundary] for v in bm.verts if v.is_boundary}
    for _ in range(n):
        new = {v: v.co * .5 + sum((q.co for q in near), V()) / len(near) * .5 for v, near in rim.items() if near}
        for v, p in new.items(): v.co = p
    bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary and any(e.other_vert(v).is_boundary for e in v.link_edges)], factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)


def relax(o, poses, n):
    """Take out the finest wrinkles."""
    e = np.array([ed.vertices[:] for ed in o.data.edges]); cnt = np.bincount(e.ravel(), minlength=poses.shape[1])[:, None]
    for _ in range(n):
        for p in poses:
            s_ = np.zeros_like(p); np.add.at(s_, e[:, 0], p[e[:, 1]]); np.add.at(s_, e[:, 1], p[e[:, 0]])
            p += .5 * (s_ / cnt - p)
    return poses


def cut(o, gone):
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if gone(v.co)], context="VERTS")
    tidy(bm)
    bm.to_mesh(o.data); bm.free()


def field(kind, strength, size=.3, flow=0, loc=(0, 0, 0), rot=(0, 0, 0)):
    bpy.ops.object.effector_add(type=kind, location=loc, rotation=rot)
    f = bpy.context.object.field
    f.strength, f.flow = strength, flow
    if kind == "TURBULENCE": f.size = size
    return bpy.context.object


def cloth(o, mass, tension, bend, grow, pin=None, pressure=0, end=130, thick=.004, selfc=True, drag=3.0):
    m = o.modifiers.new("cloth", "CLOTH"); s = m.settings
    s.quality, s.mass, s.air_damping = 8, mass, drag
    s.tension_stiffness = s.compression_stiffness = tension
    s.shear_stiffness, s.bending_stiffness = tension * .5, bend
    s.shrink_min = -grow
    if pin: s.vertex_group_mass = pin
    if pressure: s.use_pressure, s.uniform_pressure_force = True, pressure
    c = m.collision_settings
    c.collision_quality, c.distance_min = 4, thick
    c.use_self_collision, c.self_distance_min = selfc, thick * .8
    m.point_cache.frame_start, m.point_cache.frame_end = 1, end
    return m


def run(o, end, keep):
    got = []
    for f in range(1, end + 1):
        scene.frame_set(f)
        if f in keep:
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
            a = np.empty(len(e.data.vertices) * 3, np.float32); e.data.vertices.foreach_get("co", a)
            got.append(a.reshape(-1, 3))
    return np.stack(got)


def save(name, o, poses):
    bm = bmesh.new(); bm.from_mesh(o.data)
    edge = [v.co.copy() for v in bm.verts if v.is_boundary]
    from mathutils.kdtree import KDTree
    k = KDTree(max(1, len(edge)))
    for i, p in enumerate(edge): k.insert(p, i)
    k.balance()
    d = [k.find(v.co)[2] if edge else 9 for v in bm.verts]
    bm.free()
    fs = [tuple(p.vertices) + ((-1,) if len(p.vertices) == 3 else ()) for p in o.data.polygons]
    np.savez_compressed(f"{OUT}/{name}.npz", poses=poses, faces=np.array(fs, np.int32), edge=np.array(d, np.float32), rest=np.array([v.co[:] for v in o.data.vertices], np.float32))
    print("SAVED", name, poses.shape, "moves", float(np.abs(poses[0] - poses[-1]).mean()), "max", float(np.abs(poses).max()))


def solid(name, chains, voxel=.012):
    o = real(arms.capsules(name, chains, mat, voxel, 5))
    o.modifiers.new("c", "COLLISION")
    o.collision.thickness_outer, o.collision.cloth_friction = .003, 8
    return o


TORSO = [[((0, .012, .02), .112), ((0, .012, .14), .106), ((0, .012, .26), .112), ((0, .008, .38), .118)], [((-.10, .01, .38), .088), ((.10, .01, .38), .088)], [((-.055, .012, .10), .085), ((.055, .012, .10), .085)], [((-.06, .01, -.03), .100), ((.06, .01, -.03), .100)],
         [((-.09, .005, .455), .050), ((.09, .005, .455), .050)], [((0, 0, .44), .052), ((0, -.005, .56), .050)]] + flip([[((.15, .002, .440), .056), ((.20, 0, .405), .050), ((.268, 0, .322), .045), ((.335, 0, .225), .040)], [((.075, .01, .25), .078), ((.10, .01, .38), .088)]])
LEGS = [[((-.06, .012, -.02), .104), ((.06, .012, -.02), .104)]] + flip([[((.085, .008, -.06), .096), ((.096, 0, -.25), .071), ((.10, -.005, -.46), .052), ((.103, .012, -.60), .053), ((.105, .02, -.90), .038)]])

if what == "shirt":
    solid("torso", TORSO + LEGS)
    top = [[((0, .012, -.20), .158), ((0, .012, .10), .132), ((0, .012, .26), .134), ((0, .008, .38), .138)], [((-.10, .012, -.20), .118), ((.10, .012, -.20), .118)], [((-.08, .012, .10), .105), ((.08, .012, .10), .105)], [((-.10, .01, .38), .102), ((.10, .01, .38), .102)],
           [((-.09, .005, .465), .060), ((.09, .005, .465), .060)], [((-.10, .012, -.20), .118), ((-.08, .012, .10), .105)], [((.10, .012, -.20), .118), ((.08, .012, .10), .105)]] + flip([[((.15, .002, .445), .074), ((.20, 0, .405), .074), ((.262, 0, .33), .073), ((.34, 0, .218), .074)], [((.075, .01, .25), .100), ((.10, .01, .38), .102)]])
    o = real(arms.capsules("tee", top, mat, .0115, 6))
    axis = (V((.335, 0, .225)) - V((.185, 0, .445))).normalized()
    def gone(p):
        q = V((abs(p.x), p.y, p.z))
        sleeve = (q - V((.185, 0, .445))).dot(axis) > .165 and q.x > .2
        neck = p.z > .44 and math.hypot(p.x / 1.12, p.y + .004) < .078 - .25 * max(0, .50 - p.z) + .02 * (p.y < 0)
        return p.z < -.135 or sleeve or neck
    cut(o, gone)
    g = o.vertex_groups.new(name="pin")
    for v in o.data.vertices:
        h = math.hypot(v.co.x, v.co.y)
        if v.co.z > .44 and h < .10: g.add([v.index], 1, "REPLACE")
        elif v.co.z > .44: g.add([v.index], .25, "REPLACE")
    cloth(o, .22, 15, 4.0, .015, "pin", end=74)
    scene.gravity = (0, 0, -6)
    field("TURBULENCE", 2.2, .45, .8); field("WIND", 1.6, flow=1, loc=(0, -2, 0), rot=(-math.pi / 2, 0, 0))
    save(what, o, relax(o, run(o, 74, set(range(39, 75, 5))), 3))
elif what == "jeans":
    solid("legs", LEGS, .010)
    leg = [[((-.07, .012, .02), .116), ((.07, .012, .02), .116)], [((-.07, .012, -.03), .116), ((.07, .012, -.03), .116)]] + flip([[((.085, .008, -.06), .108), ((.098, 0, -.25), .086), ((.102, -.005, -.46), .071), ((.104, .012, -.60), .070), ((.106, .02, -.98), .066)]])
    o = real(arms.capsules("jeans", leg, mat, .0095, 6))
    cut(o, lambda p: p.z < -.885 or p.z > .09)
    g = o.vertex_groups.new(name="pin")
    for v in o.data.vertices:
        if v.co.z > -.02: g.add([v.index], min(1, (v.co.z + .02) / .06), "REPLACE")
    cloth(o, .35, 20, 7.0, .03, "pin", end=90)
    scene.gravity = (0, 0, -8)
    field("TURBULENCE", 1.5, .3, 1)
    save(what, o, relax(o, run(o, 90, set(range(48, 91, 6))), 3))
elif what == "bag":
    w, hgt, top, st, nx = .155, .30, .47, .0062, 50
    nz = round(top / st)
    def keep(x, z):  # two straps left and right of a rounded cut
        if z < hgt: return True
        u = (z - hgt) / (top - hgt)
        return abs(x) > .088 * min(1, (u * 4) ** .5) + .012 * u
    pts, idx, fs = [], {}, []
    def at(i, j, s):
        seam = i in (0, nx) or j == 0 or j == nz
        key = (i, j, 0 if seam else s)
        if key not in idx:
            x = -w + 2 * w * i / nx; z = top * j / nz
            idx[key] = len(pts)
            bulge = .012 + .03 * math.sin(math.pi * i / nx) * min(1, z / .08)
            n = noise.noise(V((x * 30, z * 30, s * 5))) * .006 + noise.noise(V((x * 11, z * 11, s * 9))) * .016
            pts.append((x, 0 if seam else s * bulge + n, z))
        return idx[key]
    for s in (1, -1):
        for i in range(nx):
            for j in range(nz):
                if keep(-w + 2 * w * (i + .5) / nx, top * (j + .5) / nz):
                    q = [at(i, j, s), at(i + 1, j, s), at(i + 1, j + 1, s), at(i, j + 1, s)]
                    fs.append(q if s < 0 else q[::-1])
    me = bpy.data.meshes.new("bag"); me.from_pydata(pts, [], fs)
    me.materials.append(mat)
    o = R._link("bag", me)
    g = o.vertex_groups.new(name="pin")
    for v in me.vertices:
        if v.co.z < .02 and abs(v.co.x) < .03: g.add([v.index], .5, "REPLACE")
    bm = bmesh.new(); bm.from_mesh(me); tidy(bm, 10); bm.to_mesh(me); bm.free()
    cloth(o, .04, 60, .02, .01, "pin", pressure=3.0, end=110, thick=.0025, drag=3)
    scene.gravity = (0, 0, 0)
    field("TURBULENCE", 5, .16, 1.0); field("TURBULENCE", 3, .6, .5)
    save(what, o, run(o, 110, set(range(68, 111, 6))))
elif what == "silt":
    import glob, shutil, tempfile
    import openvdb
    CACHE = tempfile.mkdtemp()
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, .46)); dom = bpy.context.object
    dom.scale = (3.2, 2.9, 1.0); bpy.ops.object.transform_apply(location=False, scale=True)
    m = dom.modifiers.new("f", "FLUID"); m.fluid_type = "DOMAIN"; d = m.domain_settings
    d.domain_type, d.resolution_max = "GAS", 176
    d.use_adaptive_domain = False
    d.alpha, d.beta, d.vorticity = -.035, 0, .22
    d.use_noise = False
    d.cache_type, d.cache_directory = "ALL", CACHE
    d.cache_frame_start, d.cache_frame_end = 1, 96
    d.cache_data_format, d.openvdb_cache_compress_type, d.openvdb_data_depth = "OPENVDB", "ZIP", "16"
    d.use_collision_border_bottom = True
    d.time_scale = .55
    scene.frame_end = 96
    for (x, y), t0 in (((-.10, -.05), 1), ((.12, .05), 3)):
        for k in range(9):  # uneven: jets of mud squeezed out round each shoe
            a = k * math.tau / 9 + x * 9
            far = .07 + .05 * abs(math.sin(k * 2.3))
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=.030 + .016 * abs(math.sin(k * 1.7 + x)), location=(x + math.cos(a) * far * .8, y + math.sin(a) * far * 1.25, .015))
            e = bpy.context.object
            f = e.modifiers.new("f", "FLUID"); f.fluid_type = "FLOW"; f = f.flow_settings
            f.flow_type, f.flow_behavior, f.density = "SMOKE", "INFLOW", 1.0
            f.use_initial_velocity = True
            sp = .55 + .5 * abs(math.sin(k * 3.1 + 1))
            f.velocity_coord = (math.cos(a) * sp, math.sin(a) * sp, .30 + .30 * abs(math.cos(k * 2.1)))
            for fr, on in ((1, t0 <= 1), (t0, True), (t0 + 8 + k % 4, False)):
                f.use_inflow = on; f.keyframe_insert("use_inflow", frame=fr)
        bpy.ops.mesh.primitive_cylinder_add(radius=.045, depth=1.2, location=(x, y, .62)); leg = bpy.context.object
        e = leg.modifiers.new("f", "FLUID"); e.fluid_type = "EFFECTOR"
    bpy.context.view_layer.objects.active = dom
    bpy.ops.fluid.bake_all()
    os.makedirs(OUT + "/silt", exist_ok=True)
    fs = sorted(glob.glob(CACHE + "/data/*.vdb"))
    for i, f in enumerate(fs):  # only the density is drawn; the other grids are ten times as large
        g = openvdb.read(f, "density")
        g.saveFloatAsHalf = True
        openvdb.write(f"{OUT}/silt/silt_{i + 1:04d}.vdb", [g])
    shutil.rmtree(CACHE, ignore_errors=True)
    print("SAVED silt", len(fs))
