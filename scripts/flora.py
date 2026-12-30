"""Trees with real branching and rounded crowns, and thick grass. Prototypes are shared, so many are cheap.

    root = flora.tree(x, y, height, rng)           # returns the root empty: scale it to grow
    patch = flora.grass(x, y, rng, tall=0.5)       # one square metre
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector as V, Quaternion  # noqa: E402
import realism as R  # noqa: E402

TAU = math.tau
_proto = {}


def leaf_material(name, dark, light):
    """Colour drifts through the crown and differs from tree to tree; light passes through a little."""
    m, g, b = R.surface(name, 0.6)
    co = g.add("NewGeometry").outputs["Position"]
    col = g.ramp(g.noise(co, 1.1, 5), [(0.3, R.srgb(dark)), (0.72, R.srgb(light))])
    hsv = g.add("HueSaturation")
    info = g.add("ObjectInfo").outputs["Random"]
    g.set(hsv, "Hue", g.map(info, 0, 1, 0.475, 0.515))
    g.set(hsv, "Value", g.map(info, 0, 1, 0.75, 1.2))
    g.L.new(col, hsv.inputs["Color"])
    g.L.new(hsv.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Specular IOR Level"].default_value = 0.3
    b.inputs["Subsurface Weight"].default_value = 0.0
    b.inputs["Transmission Weight"].default_value = 0.0
    return m


def _leafmesh(name, verts, faces, normals, material):
    me = R._mesh(name, verts, faces, material, True)
    me.normals_split_custom_set_from_vertices(normals)
    return me


def _tree_proto(seed):
    rng = random.Random(seed * 17 + 5)
    if "bark" not in _proto:
        _proto["bark"] = R.mottled("treebark", R.srgb("2B2018"), R.srgb("75624D"), 18, bump=0.9, distance=0.01)
        _proto["leaf"] = leaf_material("treeleaf", "23400F", "7E9A3C")
    tv, tf, tips = [], [], []

    def limb(start, d, length, radius, depth):
        pts, p = [start], start
        steps = 4
        for i in range(steps):
            d = (d + V((rng.gauss(0, .13), rng.gauss(0, .13), rng.gauss(0.05, .07)))).normalized()
            p = p + d * length / steps
            pts.append(p)
        v, f = R._tube(pts, [radius * (1 - .6 * i / steps) for i in range(steps + 1)], 9 if depth == 0 else 6)
        k = len(tv)
        tv.extend(v)
        tf.extend(tuple(k + i for i in q) for q in f)
        if depth >= 3:
            tips.append(p)
            return
        if depth >= 2:
            tips.append(pts[2])
        n = (6, 4, 3)[depth]
        turn = rng.uniform(0, TAU)
        for i in range(n):
            at = pts[-1] if i == 0 else pts[-1].lerp(pts[1 if depth else 2], rng.uniform(.05, .95))
            a = turn + TAU * i / n + rng.uniform(-.4, .4)
            axis = d.orthogonal().normalized()
            axis.rotate(Quaternion(d, a))
            nd = (d * rng.uniform(.45, .85) + axis * rng.uniform(.6, .95) + V((0, 0, .12))).normalized()
            limb(at, nd, length * rng.uniform(.52, .72), radius * .5, depth + 1)

    lean = V((rng.uniform(-.1, .1), rng.uniform(-.1, .1), 1)).normalized()
    limb(V((0, 0, -.02)), lean, .42, .034, 0)
    centre = sum(tips, V((0, 0, 0))) / len(tips)
    lv, lf, ln = [], [], []
    per = max(20, int(9000 / len(tips)))
    for tip in tips:
        spread = rng.uniform(.035, .055)
        for _ in range(per):
            p = tip + V((rng.gauss(0, spread), rng.gauss(0, spread), rng.gauss(0, spread * .75)))
            out = (p - centre).normalized()
            d = (out * .6 + V((rng.gauss(0, .6), rng.gauss(0, .6), rng.gauss(-.25, .5)))).normalized()
            R._blade(lv, lf, p, d, rng.uniform(.018, .032), .0085, .2)
            n = (out + (p - tip).normalized() * .5 + V((0, 0, .25)) + V((rng.gauss(0, .25), rng.gauss(0, .25), rng.gauss(0, .25)))).normalized()
            ln.extend([n] * 4)
    top = max(v.z for v in lv)
    for pts in (tv, lv):
        for v in pts:
            v /= top
    return R._mesh("bark", tv, tf, _proto["bark"], True), _leafmesh("crown", lv, lf, ln, _proto["leaf"])


def tree(x, y, h, rng, kinds=5):
    key = ("tree", rng.randrange(kinds))
    if key not in _proto:
        _proto[key] = _tree_proto(key[1])
    root = R._link("treeroot", None, loc=(x, y, 0), rot=(0, 0, rng.uniform(0, TAU)))
    for me in _proto[key]:
        R._link("treepart", me, root, scale=(h, h, h))
    return root


_far = {}


def far_tree(x, y, z, h, rng, parent=None):
    """The same tree with a ninth of the leaves, each larger: hundreds of them stay cheap from 100 m away."""
    k = rng.randrange(5)
    if k not in _far:
        bark, crown = _tree_proto(k)
        verts, faces = [], []
        for f in list(crown.polygons)[::9]:
            c, n = V(f.center), len(verts)
            verts += [c + (crown.vertices[i].co - c) * 3.0 for i in f.vertices]
            faces.append(tuple(range(n, n + len(f.vertices))))
        mid = sum(verts, V()) / len(verts)
        normals = [((v - mid).normalized() + V((0, 0, 0.35))).normalized() for v in verts]
        _far[k] = bark, _leafmesh("farcrown", verts, faces, normals, _proto["leaf"])
    turn = rng.uniform(0, TAU)
    for me in _far[k]:
        R._link("fartree", me, parent, (x, y, z), (0, 0, turn), (h * rng.uniform(1.0, 1.35), h * rng.uniform(1.0, 1.35), h))


def _grass_proto(seed, tall):
    rng = random.Random(seed + 40)
    if "grass" not in _proto:
        _proto["grass"] = leaf_material("grassblade", "2F4714", "93A548")
        _proto["dry"] = R.mottled("dryblade", R.srgb("7E7440"), R.srgb("C2B070"), 2, bump=0.0)
    out = []
    for m, n in (("grass", 330), ("dry", 40)):
        v, f, nn = [], [], []
        for _ in range(n):
            root = V((rng.uniform(-.58, .58), rng.uniform(-.58, .58), -.01))
            clump = .6 + .7 * abs(math.sin(root.x * 6 + seed) * math.cos(root.y * 5 + seed * 2))
            h = tall * clump * rng.uniform(.5, 1.15)
            d = V((rng.gauss(0, .28), rng.gauss(0, .28), 1)).normalized()
            lean = V((d.x, d.y, 0)) * h * .9
            side = V((-d.y, d.x, 0))
            side = (side.normalized() if side.length > .01 else V((1, 0, 0)))
            side.rotate(Quaternion((0, 0, 1), rng.uniform(-.8, .8)))
            w = rng.uniform(.0045, .0085)
            k = len(v)
            mid, tip = root + d * h * .55, root + d * h + lean * .55
            v += [root - side * w, root + side * w, mid + side * w * .8, tip, mid - side * w * .8]
            f.append((k, k + 1, k + 2, k + 3, k + 4))
            nn += [(V((rng.gauss(0, .3), rng.gauss(0, .3) - .2, 1))).normalized()] * 5
        out.append(_leafmesh(m, v, f, nn, _proto[m]))
    return out


def grass(x, y, rng, tall=0.4, z=0.0):
    """One dense square metre; `tall` is rounded to 0.1 m so meshes are shared."""
    tall = max(.1, round(tall, 1))
    key = ("grass", rng.randrange(4), tall)
    if key not in _proto:
        _proto[key] = _grass_proto(key[1], tall)
    root = R._link("grassroot", None, loc=(x, y, z), rot=(0, 0, rng.randrange(4) * TAU / 4 + rng.uniform(-.2, .2)))
    for me in _proto[key]:
        R._link("grasspart", me, root)
    return root


def meadow(rng, x0, x1, y0, y1, tall=(0.2, 0.5), skip=0.0):
    out = []
    y = y0
    while y < y1:
        x = x0
        while x < x1:
            if rng.random() >= skip:
                out.append(grass(x + rng.uniform(-.15, .15), y + rng.uniform(-.15, .15), rng, rng.uniform(*tall)))
            x += .95
        y += .95
    return out
