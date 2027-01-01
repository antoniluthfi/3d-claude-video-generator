"""Wolf, brown bear, lynx and caribou (antlers: animals.Caribou): one continuous skinned body with a full coat of fur, on a small armature.

    a = Animal("wolf", 1.0); a.walk(frame, t, "run", speed=5.5); a.look(frame, yaw, pitch); a.root.location = ...
Call look() after walk(). They face -Y, feet at z = 0, sizes in metres. speed (m/s) sets the step rate so the feet do not skate.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shotkit as kit  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector as V, noise  # noqa: E402
import fauna  # noqa: E402
import realism as R  # noqa: E402

TAU = math.tau

# Every loft is a list of rings (x, y, z, half width, half height). Legs are given for the +x side.
KINDS = {
    "wolf": dict(
        voxel=0.013, fur=15000, length=0.05, width=0.0042, shoulder=0.62,
        trunk=[(0, .50, .66, .055, .07), (0, .40, .68, .105, .125), (0, .22, .67, .105, .125), (0, .0, .65, .115, .15),
               (0, -.2, .64, .135, .185), (0, -.36, .66, .125, .175), (0, -.46, .71, .09, .12)],
        neck=[(0, -.34, .70, .115, .15), (0, -.47, .80, .095, .125), (0, -.58, .89, .08, .095)],
        head=[(0, -.53, .90, .07, .075), (0, -.62, .915, .082, .082), (0, -.70, .90, .068, .066), (0, -.765, .88, .051, .050),
              (0, -.84, .868, .044, .043), (0, -.885, .864, .033, .034)],
        front=[(.10, -.33, .66, .06, .10), (.112, -.30, .50, .048, .068), (.108, -.30, .40, .034, .042), (.105, -.325, .19, .024, .027),
               (.105, -.33, .10, .023, .026), (.105, -.35, .035, .034, .034), (.105, -.40, .022, .03, .02)],
        front_joints=[(.10, -.33, .62), (.11, -.29, .43), (.105, -.325, .16), (.105, -.40, .02)],
        back=[(.09, .36, .68, .07, .12), (.105, .30, .54, .062, .105), (.11, .27, .42, .044, .062), (.108, .36, .30, .027, .036),
              (.106, .42, .22, .023, .03), (.105, .405, .10, .021, .025), (.105, .385, .035, .032, .032), (.105, .335, .022, .028, .02)],
        back_joints=[(.095, .34, .64), (.11, .25, .42), (.106, .425, .22), (.105, .335, .02)],
        tail=[(0, .48, .69, .03, .03), (0, .60, .62, .05, .052), (0, .74, .50, .06, .062), (0, .88, .40, .04, .04), (0, .95, .36, .012, .012)],
        ear=[(.045, -.575, .955, .044, .018), (.058, -.57, 1.025, .034, .013), (.068, -.565, 1.095, .006, .005)],
        eye=(.046, -.715, .925, .0145), nose=(0, -.897, .880, .019)),
    "bear": dict(
        voxel=0.021, fur=26000, length=0.075, width=0.0065, shoulder=0.86,
        trunk=[(0, .82, .74, .10, .13), (0, .68, .82, .25, .27), (0, .42, .84, .32, .33), (0, .08, .82, .33, .34),
               (0, -.24, .90, .31, .36), (0, -.42, .93, .28, .33), (0, -.60, .90, .20, .23)],
        neck=[(0, -.46, .92, .25, .28), (0, -.66, .90, .20, .22), (0, -.80, .89, .16, .17)],
        head=[(0, -.74, .90, .15, .15), (0, -.87, .91, .165, .16), (0, -.98, .875, .125, .115), (0, -1.06, .85, .100, .092),
              (0, -1.14, .83, .086, .078), (0, -1.185, .825, .062, .058)],
        front=[(.21, -.40, .88, .14, .22), (.24, -.36, .64, .125, .16), (.24, -.36, .46, .10, .115), (.235, -.40, .24, .082, .09),
               (.23, -.41, .12, .085, .09), (.23, -.46, .055, .10, .055), (.23, -.56, .045, .085, .038)],
        front_joints=[(.22, -.40, .84), (.24, -.34, .50), (.235, -.40, .17), (.23, -.56, .03)],
        back=[(.18, .56, .84, .16, .25), (.215, .50, .62, .15, .20), (.225, .45, .44, .11, .13), (.22, .53, .28, .08, .09),
              (.215, .56, .16, .075, .085), (.21, .52, .055, .095, .055), (.21, .38, .045, .085, .038)],
        back_joints=[(.19, .54, .82), (.225, .44, .46), (.215, .57, .17), (.21, .38, .03)],
        tail=[(0, .82, .80, .05, .05), (0, .90, .74, .045, .045), (0, .95, .70, .01, .01)],
        ear=[(.115, -.83, 1.035, .05, .025), (.13, -.825, 1.085, .045, .02), (.135, -.82, 1.115, .015, .01)],
        eye=(.072, -1.005, .915, .016), nose=(0, -1.20, .848, .034)),
    "lynx": dict(
        voxel=0.011, fur=13000, length=0.036, width=0.0034, shoulder=0.50,
        trunk=[(0, .37, .55, .05, .065), (0, .28, .57, .09, .11), (0, .12, .54, .085, .105), (0, -.05, .52, .09, .115),
               (0, -.2, .52, .10, .135), (0, -.30, .54, .09, .12), (0, -.37, .57, .065, .085)],
        neck=[(0, -.28, .57, .085, .105), (0, -.37, .64, .075, .085), (0, -.44, .69, .07, .075)],
        head=[(0, -.40, .70, .066, .068), (0, -.47, .715, .08, .076), (0, -.535, .70, .066, .06), (0, -.575, .682, .04, .036),
              (0, -.60, .676, .026, .024)],
        front=[(.075, -.26, .54, .048, .08), (.085, -.24, .41, .042, .056), (.083, -.24, .32, .033, .038), (.08, -.26, .15, .027, .03),
               (.08, -.265, .08, .028, .031), (.08, -.285, .032, .042, .032), (.08, -.33, .022, .038, .021)],
        front_joints=[(.078, -.26, .51), (.085, -.23, .35), (.08, -.26, .13), (.08, -.33, .02)],
        back=[(.07, .27, .57, .058, .10), (.085, .22, .45, .054, .088), (.09, .19, .34, .038, .052), (.086, .27, .24, .027, .034),
              (.084, .32, .17, .025, .03), (.082, .305, .08, .025, .029), (.082, .28, .032, .04, .031), (.082, .235, .022, .036, .02)],
        back_joints=[(.075, .26, .54), (.09, .17, .34), (.084, .325, .17), (.082, .235, .02)],
        tail=[(0, .36, .58, .028, .028), (0, .44, .56, .034, .034), (0, .50, .53, .03, .03), (0, .52, .52, .01, .01)],
        ear=[(.046, -.435, .755, .040, .016), (.060, -.43, .815, .029, .012), (.070, -.425, .875, .005, .005)],
        eye=(.040, -.552, .722, .0145), nose=(0, -.605, .686, .0135)),
    "caribou": dict(
        voxel=0.028, fur=30000, length=0.062, width=0.0048, shoulder=1.12,
        trunk=[(0, .78, 1.08, .09, .11), (0, .64, 1.12, .24, .25), (0, .36, 1.09, .26, .28), (0, .02, 1.07, .27, .31),
               (0, -.32, 1.09, .28, .35), (0, -.58, 1.12, .24, .31), (0, -.72, 1.18, .15, .2)],
        neck=[(0, -.54, 1.20, .17, .24), (0, -.78, 1.34, .13, .19), (0, -.98, 1.45, .10, .13)],
        head=[(0, -.90, 1.46, .10, .11), (0, -1.02, 1.47, .115, .12), (0, -1.14, 1.43, .09, .09), (0, -1.24, 1.39, .07, .07),
              (0, -1.36, 1.36, .065, .062), (0, -1.43, 1.35, .045, .045)],
        front=[(.17, -.52, 1.08, .10, .17), (.19, -.48, .84, .075, .11), (.19, -.48, .62, .052, .065), (.185, -.52, .30, .036, .04),
               (.185, -.53, .16, .036, .038), (.185, -.55, .06, .058, .06), (.185, -.62, .032, .055, .035)],
        front_joints=[(.17, -.52, 1.02), (.19, -.47, .70), (.185, -.52, .27), (.185, -.62, .03)],
        back=[(.15, .58, 1.10, .11, .20), (.18, .50, .88, .095, .16), (.19, .42, .68, .06, .085), (.18, .58, .46, .04, .05),
              (.178, .65, .34, .036, .042), (.175, .62, .14, .033, .038), (.175, .59, .055, .055, .055), (.175, .52, .03, .052, .032)],
        back_joints=[(.16, .54, 1.05), (.19, .40, .70), (.18, .65, .34), (.175, .52, .03)],
        tail=[(0, .78, 1.14, .05, .06), (0, .87, 1.08, .055, .06), (0, .93, 1.02, .02, .02)],
        ear=[(.08, -.96, 1.55, .05, .022), (.12, -.94, 1.63, .035, .016), (.14, -.93, 1.69, .006, .006)],
        eye=(.085, -1.13, 1.48, .017), nose=(0, -1.45, 1.355, .032)),
}
_proto = {}


def _mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def _caribou_colour(p, n):
    c = R.srgb

    def bump01(x, centre, width):
        return math.exp(-((x - centre) / width) ** 2)
    patch = noise.fractal(p * 4.0, 0.8, 2.0, 4)
    col = _mix(c("5A4030"), c("7E6650"), 0.45 + patch * 0.8 + 0.2 * n.z)
    flank = bump01(p.z, 0.93, 0.07) * (abs(p.y) < 0.62)
    col = _mix(col, c("2E2018"), flank * 0.75)  # the dark line low on the side
    belly = max(0.0, min(1.0, (0.9 - p.z) * 9)) * (p.z > 0.6) * (abs(p.y) < 0.66)
    col = _mix(col, c("CDBFA6"), belly * 0.85)
    ruff = max(0.0, 1 - abs(p.y + 0.72) / 0.26) * max(0.0, min(1.0, (1.52 - p.z + patch * 0.15) * 4)) * (p.z > 0.8)
    col = _mix(col, c("DDD2BE"), ruff * 1.3)
    if p.y > 0.66:
        col = _mix(col, c("DDD3C0"), (p.y - 0.64) * 9)
    if p.z < 0.66:
        col = _mix(col, c("33241A"), (0.68 - p.z) * 7)
    if p.z < 0.13:
        col = _mix(c("A89C86"), (0.015, 0.012, 0.01), (0.095 - p.z) * 40)  # pale socks, black hooves
    if p.y < -0.98 and p.z > 1.2:
        col = _mix(col, c("2C1F17"), (-1.05 - p.y) * 5)
        if p.y < -1.37:
            col = _mix(col, c("B5A792"), 0.7)
    if (V((abs(p.x), p.y, p.z)) - V((.088, -1.13, 1.48))).length < 0.032:
        col = (0.006, 0.005, 0.004)
    k = 1 + 0.4 * noise.noise(p * 38)
    return tuple(max(0.0, v * k) for v in col)


def _colour(kind, p, n):
    """Coat colour at a rest-pose point, linear RGB."""
    if kind == "caribou":
        return _caribou_colour(p, n)
    c = R.srgb
    patch = noise.fractal(p * 5.0, 0.8, 2.0, 4)
    fine = noise.noise(p * 38)

    def mix(a, b, k):
        k = max(0.0, min(1.0, k))
        return tuple(x + (y - x) * k for x, y in zip(a, b))

    if kind == "wolf":
        col = mix(c("6E665B"), c("201E1C"), (n.z + 0.1) * 1.3 + patch * 0.9)         # saddle over the back
        col = mix(col, c("A29682"), max(0.0, -n.z * 1.2 - 0.1) if p.z > 0.4 else 0.0)   # belly and throat
        if p.z < 0.42:
            col = mix(col, c("8E7F69"), 0.75)
        if p.y < -0.74:
            col = mix(c("CFC4B2"), c("3A342F"), (n.z + 0.15) * 1.7)                    # pale muzzle, dark bridge
        if p.y > 0.80:
            col = c("1E1C1B")
    elif kind == "bear":
        col = mix(c("3E291B"), c("6B4A30"), (n.z - 0.1) * 0.9 + patch * 0.9)
        if p.z < 0.5 and p.y > -0.7:
            col = mix(col, c("2C1A0F"), (0.5 - p.z) * 2.2)
        if p.y < -1.03:
            col = mix(col, c("A98458"), 0.65)
    else:
        col = mix(c("A98A62"), c("C29A68"), n.z + patch)
        col = mix(col, c("E9E0CF"), -n.z * 1.6 - 0.15)
        if p.y < -0.555 and p.z < 0.70:
            col = c("E6DCCB")
        if p.y > -0.38:  # rosettes on back, flanks and legs
            spot = noise.voronoi(p * 13)[0][0]
            col = mix(col, c("2B2017"), (0.33 - spot) * 6 if n.z > -0.45 else 0.0)
        if p.y > 0.47:
            col = c("14110F")
        if p.z > 0.79 and p.y < -0.38:
            col = c("2A2320")
    s = KINDS[kind]
    ex, ey, ez, er = s["eye"]
    near = (V((abs(p.x), p.y, p.z)) - V((ex, ey, ez))).length / er
    if near < 1.9:  # dark rims make the eyes read from a distance
        col = mix(col, (0.006, 0.005, 0.004), (1.9 - near) * 1.1)
    nx, ny, nz, nr = s["nose"]
    if p.y < ey - er and abs(p.z - (nz - nr * 1.75)) < nr * 0.24:
        col = (0.006, 0.005, 0.004)  # mouth
    if kind != "bear" and p.z > s["ear"][0][2] - 0.01 and p.y < s["neck"][0][1] and n.y < -0.35:
        col = mix(col, (0.03, 0.022, 0.018), 0.8)  # inside the ears
    k = 1.0 + 0.35 * fine
    return tuple(max(0.0, v * k) for v in col)


def _bones(s):
    b = {}
    trunk = s["trunk"]
    mid = V(trunk[3][:3])
    b["hips"] = (mid, V(trunk[0][:3]), None, 1.0)
    b["chest"] = (mid, V(trunk[-2][:3]), "hips", 1.0)
    n0, n1 = V(s["neck"][0][:3]), V(s["neck"][-1][:3])
    b["neck"] = (n0, n1, "chest", 0.85)
    h1 = V(s["head"][-1][:3])
    b["head"] = (n1, V((0, h1.y, n1.z)), "neck", 0.85)
    tail = [V(r[:3]) for r in s["tail"]]
    b["tail"] = (tail[0], tail[len(tail) // 2], "hips", 0.3)
    b["tail2"] = (tail[len(tail) // 2], tail[-1], "tail", 0.35)
    for side, tag in ((1, "L"), (-1, "R")):
        for leg, parent in (("front", "chest"), ("back", "hips")):
            pts = [V((x * side, y, z)) for x, y, z in s[leg + "_joints"]]
            up = parent
            for i, part in enumerate(("up", "low", "foot")):
                name = f"{leg}_{part}_{tag}"
                b[name] = (pts[i], pts[i + 1], up, (0.55, 0.34, 0.27)[i])
                up = name
    return b


def _weights(p, bones, girth):
    got = []
    for name, (a, b, _, r) in bones.items():
        if name.endswith("_L") and p.x < -0.004 or name.endswith("_R") and p.x > 0.004:
            continue
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
        d = (p - a - ab * t).length / (r * girth)
        got.append((1 / (d + 0.05) ** 5, name))
    got.sort(reverse=True)
    got = got[:4]
    total = sum(w for w, _ in got)
    return [(n, w / total) for w, n in got if w / total > 0.02]


def _coat_material(kind, rough):
    m, g, b = R.surface(kind + "hair", rough)
    a = g.N.new("ShaderNodeVertexColor")
    a.layer_name = "Col"
    g.L.new(a.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Specular IOR Level"].default_value = 0.25
    b.inputs["Sheen Weight"].default_value = 0.25
    return m


def _build(kind):
    s = KINDS[kind]
    rng = random.Random(3)
    skin = _coat_material(kind, 0.9)
    parts = [fauna.loft(s[k], skin) for k in ("trunk", "neck", "head", "tail")]
    for side in (1, -1):
        for k in ("front", "back", "ear"):
            parts.append(fauna.loft([(x * side, y, z, a, b) for x, y, z, a, b in s[k]], skin, sides=18))
    bm = bmesh.new()
    for o in parts:
        bm.from_mesh(o.data)
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new(kind)
    bm.to_mesh(me)
    bm.free()
    tmp = R._link("tmp", me)
    mod = tmp.modifiers.new("fuse", "REMESH")
    mod.mode, mod.voxel_size, mod.use_smooth_shade = "VOXEL", s["voxel"], True
    mod = tmp.modifiers.new("soft", "SMOOTH")
    mod.factor, mod.iterations = 0.5, 5
    body = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    body.materials.clear()
    body.materials.append(skin)

    bones = _bones(s)
    girth = s["shoulder"] * 0.3
    vw = [_weights(v.co, bones, girth) for v in body.vertices]
    col = body.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for v in body.vertices:
        col.data[v.index].color = (*(c * 0.6 for c in _colour(kind, v.co, v.normal)), 1)

    # fur: strands that follow the bones, short on face and feet
    polys = body.polygons
    verts, faces, normals, colours, fw = [], [], [], [], []
    for i in rng.choices(range(len(polys)), [p.area for p in polys], k=s["fur"] * 2):
        poly = polys[i]
        ids = list(poly.vertices)
        mixw = [rng.random() + 0.05 for _ in ids]
        total = sum(mixw)
        p = sum((body.vertices[j].co * w for j, w in zip(ids, mixw)), V((0, 0, 0))) / total
        n = sum((body.vertices[j].normal * w for j, w in zip(ids, mixw)), V((0, 0, 0))).normalized()
        main = vw[ids[0]][0][0]
        flow = V((0, 0, 0))  # blended over the joints, so no parting shows at shoulder and hip
        for name, w in vw[ids[0]]:
            a, b = bones[name][:2]
            one = (b - a).normalized() * (-1 if name in ("chest", "neck", "head") else 1)
            if "_" not in name:
                one += V((0, 0, -0.55 * (1 - abs(n.z))))
            else:
                one += V((0, 0.5, 0)) if "_up_" in name else V((0, 0, 0))
            flow += one * w
        size = s["length"] * rng.uniform(0.6, 1.3)
        if main == "head":
            size *= 0.32 if p.y < s["eye"][1] + 0.05 else 0.6
        elif "foot" in main:
            size *= 0.3
        elif "low" in main:
            size *= 0.5
        elif main == "neck":
            size *= 1.45
        elif main.startswith("tail"):
            size *= 1.35
        elif n.z < -0.4:
            size *= 1.2
        if kind in ("lynx", "caribou") and main in ("neck", "head") and p.z < s["head"][1][2] - 0.02 and p.y > s["eye"][1] + 0.02:
            size *= 2.4  # cheek ruff, throat mane
        if p.z > s["ear"][0][2] + 0.008 and main == "head":
            size = s["length"] * 0.22  # ears keep their shape
        d = flow - n * flow.dot(n)
        d = (d.normalized() + n * rng.uniform(0.18, 0.5) + V((rng.gauss(0, .13), rng.gauss(0, .13), rng.gauss(0, .13)))).normalized()
        side = d.cross(n).normalized() * s["width"] * rng.uniform(0.7, 1.3)
        k = len(verts)
        root = p - n * 0.004
        verts += [root - side, root + side, root + d * size * 0.6 + side * 0.6, root + d * size - n * size * 0.12, root + d * size * 0.6 - side * 0.6]
        faces.append((k, k + 1, k + 2, k + 3, k + 4))
        soft = (n + V((rng.gauss(0, .12), rng.gauss(0, .12), rng.gauss(0, .12)))).normalized()
        normals += [soft] * 5
        base = _colour(kind, p, n)
        shade = rng.uniform(0.75, 1.3)
        colours += [tuple(c * shade * q for c in base) for q in (0.6, 0.6, 0.95, 1.1, 0.95)]
        fw += [vw[ids[0]]] * 5
    fur = bpy.data.meshes.new(kind + "fur")
    fur.from_pydata(verts, [], faces)
    fur.materials.append(_coat_material(kind, 0.75))
    fur.polygons.foreach_set("use_smooth", [True] * len(faces))
    if faces and fur.polygons[0].normal.dot(normals[0]) < 0:
        fur.flip_normals()
    fur.normals_split_custom_set_from_vertices(normals)
    col = fur.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    col.data.foreach_set("color", [c for v in colours for c in (*v, 1)])

    # eyes, nose, tufts and claws: rigid pieces
    black = fauna.flat((0.006, 0.005, 0.005), 0.25, coat=1.0)
    iris = fauna.flat(R.srgb({"wolf": "C98A1C", "bear": "3A1E0C", "lynx": "C9A53A", "caribou": "1E130C"}[kind]), 0.08, coat=1.0)
    bits, bw = [], []
    ex, ey, ez, er = s["eye"]
    for side in (-1, 1):
        bits.append(fauna.ball((side * ex, ey, ez), (er * 2.5, er * 2.2, er * 2.1), black))
        bits.append(fauna.ball((side * ex * 1.1, ey - er * 0.38, ez + er * 0.05), (er * 1.7, er * 1.75, er * 1.6), iris))
        bits.append(fauna.ball((side * ex * 1.13, ey - er * 1.12, ez + er * 0.05), (er * 0.75, er * 0.5, er * 0.8), black))
        if kind == "lynx":
            tip = s["ear"][-1]
            bits.append(fauna.tube([(tip[0] * side, tip[1], tip[2] - 0.015), (tip[0] * side * 1.05, tip[1] + 0.005, tip[2] + 0.045)], 0.006, black, None, 0.001, 6))
    x, y, z, r = s["nose"]
    bits.append(fauna.ball((x, y, z), (r * 2.1, r * 1.5, r * 1.5), black))
    groups = ["head"] * len(bits)
    if kind == "bear":
        for side, tag in ((1, "L"), (-1, "R")):
            for leg in ("front", "back"):
                fx, fy, fz = s[leg + "_joints"][-1]
                for i in range(5):
                    cx = side * fx + (i - 2) * 0.032
                    bits.append(fauna.tube([(cx, fy - 0.02, 0.045), (cx, fy - 0.075, 0.012)], 0.009, black, None, 0.002, 6))
                    groups.append(f"{leg}_foot_{tag}")
    mats, bverts, bfaces, bmat = [], [], [], []
    for o, grp in zip(bits, groups):
        bpy.context.view_layer.update()
        k = len(bverts)
        bverts += [o.matrix_world @ v.co for v in o.data.vertices]
        if o.data.materials[0] not in mats:
            mats.append(o.data.materials[0])
        for p in o.data.polygons:
            bfaces.append([k + i for i in p.vertices])
            bmat.append(mats.index(o.data.materials[0]))
        bw += [[(grp, 1.0)]] * len(o.data.vertices)
        bpy.data.objects.remove(o)
    detail = bpy.data.meshes.new(kind + "bits")
    detail.from_pydata(bverts, [], bfaces)
    for m in mats:
        detail.materials.append(m)
    detail.polygons.foreach_set("material_index", bmat)
    detail.polygons.foreach_set("use_smooth", [True] * len(bfaces))
    return bones, [(body, vw), (fur, fw), (detail, bw)]


class Animal:
    def __init__(self, kind, size=1.0, seed=1):
        if kind not in _proto:
            _proto[kind] = _build(kind)
        bones, meshes = _proto[kind]
        self.kind, self.size = kind, size
        self.root = R._link(kind, None, scale=(size,) * 3)
        arm = bpy.data.armatures.new(kind)
        self.arm = R._link("rig", arm, self.root)
        bpy.context.view_layer.objects.active = self.arm
        bpy.ops.object.mode_set(mode="EDIT")
        for name, (a, b, parent, _) in bones.items():
            e = arm.edit_bones.new(name)
            e.head, e.tail = a, b
            e.align_roll(V((1, 0, 0)).cross((b - a).normalized()))  # local X stays world X
            if parent:
                e.parent = arm.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        for pb in self.arm.pose.bones:
            pb.rotation_mode = "XYZ"
        for me, weights in meshes:
            o = R._link(me.name, me, self.root)
            index = {name: o.vertex_groups.new(name=name) for name in bones}
            if not me.get("weighted"):
                buckets = {}
                for i, vw in enumerate(weights):
                    for name, w in vw:
                        buckets.setdefault((name, round(w, 2)), []).append(i)
                for (name, w), ids in buckets.items():
                    index[name].add(ids, w, "REPLACE")
                me["weighted"] = True
            o.modifiers.new("rig", "ARMATURE").object = self.arm
        s = KINDS[kind]
        self.leg = s["front_joints"][0][2]
        self.phase = random.Random(seed).random()

    def _set(self, frame, name, rot):
        pb = self.arm.pose.bones[name]
        pb.rotation_euler = rot
        pb.keyframe_insert("rotation_euler", frame=frame)

    def walk(self, frame, t, gait="walk", speed=None):
        run = gait == "run"
        reach, duty = (0.62, 0.32) if run else (0.36, 0.62)
        if speed is None:
            speed = 5.0 if run else 0.8
        hz = speed / self.size * duty / (2 * self.leg * math.sin(reach))
        c0 = t * hz + self.phase
        order = {"back_L": 0.0, "back_R": 0.12, "front_L": 0.48, "front_R": 0.60} if run else \
                {"back_L": 0.0, "front_L": 0.25, "back_R": 0.5, "front_R": 0.75}
        for key, off in order.items():
            leg, tag = key.split("_")
            back = leg == "back"
            if gait == "stand":
                a = f = 0.0
            else:
                p = (c0 + off) % 1.0
                if p < duty:
                    a, f = -reach + 2 * reach * p / duty, 0.0
                else:
                    q = (p - duty) / (1 - duty)
                    a, f = reach - 2 * reach * q * q * (3 - 2 * q), math.sin(math.pi * q)
            bend = f * (1.15 if run else 0.75)
            if back:
                rots = (a - bend * 0.35, bend * 1.05, -bend * 0.8 + a * 0.25)
            else:
                rots = (a - bend * 0.25, -bend * 0.75, bend * 1.7 - a * 0.2)
            for part, r in zip(("up", "low", "foot"), rots):
                self._set(frame, f"{leg}_{part}_{tag}", (r, 0, 0))
        w = TAU * c0
        flex = 0.16 * math.sin(w + 0.6) if run else 0.0
        breath = 0.012 * math.sin(t * 2.4) if gait == "stand" else 0.02 * math.sin(2 * w)
        self._set(frame, "hips", (flex * 0.8 + breath, 0, 0 if run or gait == "stand" else 0.05 * math.sin(w)))
        self._set(frame, "chest", (-flex * 1.6 - breath, 0, 0 if run or gait == "stand" else -0.09 * math.sin(w)))
        self._set(frame, "neck", (flex * 0.8 + (0 if gait == "stand" else 0.04 * math.sin(2 * w)), 0, 0))
        self._set(frame, "tail", ((-0.55 if run else 0.0) + 0.06 * math.sin(t * 2), 0, 0.12 * math.sin(t * 2.3 + 1)))
        self._set(frame, "tail2", ((-0.3 if run else 0.0) + 0.08 * math.sin(t * 2 - 0.8), 0, 0.18 * math.sin(t * 2.3)))
        lift = self.leg * (0.10 * math.sin(w + 2.4) if run else 0.0 if gait == "stand" else 0.012 * math.sin(2 * w))
        kit.key_tr(self.arm, frame, loc=(0, 0, lift))

    def look(self, frame, yaw, pitch=0.0):
        """yaw > 0 turns to the animal's left (+x when it faces -Y); pitch > 0 looks down."""
        self._set(frame, "head", (pitch * 0.7, 0, -yaw * 0.6))
        pb = self.arm.pose.bones["neck"]
        pb.rotation_euler = (pb.rotation_euler.x + pitch * 0.3, 0, -yaw * 0.4)
        pb.keyframe_insert("rotation_euler", frame=frame)
