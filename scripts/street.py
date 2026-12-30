"""A street with three houses, lawn, fence and scooter. One "age" value (0 = lived in, 1 = twenty years empty) drives it all.

    s = Street(); s.age(u, frame)   # call every frame; Street(lit=True) has lamps on behind the windows
The front of the house faces -Y, the road runs along X in front of it.
It brings its own sky and sun. Good camera: position (0, -17, 3), aim (0, -2, 2), lens 36.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shotkit as kit  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector as V  # noqa: E402
import city  # noqa: E402
import realism as R  # noqa: E402
import fauna  # noqa: E402
import flora  # noqa: E402
from parts import aging, box, clear, flat, set_age  # noqa: E402

TAU = math.tau


class Street:
    def __init__(self, seed=4, lit=False):
        self.lit = lit
        clear()
        self.rng = rng = random.Random(seed)
        self.moving = []  # (object, kind, start age, end age, data)
        self._materials()
        self._ground()
        self._house(0.0, 0.0, 6.2, 2.9, "main")
        self._house(-7.4, 0.6, 5.6, 2.6, "left")
        self._house(7.3, 0.4, 5.4, 2.7, "right")
        self._props()
        self._green()
        city.flush()
        R.sky("4F86C6", "F4C993", 0.6)
        sun = bpy.data.lights.new("sun", "SUN")
        sun.energy, sun.color, sun.angle = 5.0, (1.0, 0.78, 0.55), math.radians(3)
        R._link("sun", sun, rot=(math.radians(58), 0, math.radians(-38)))
        fill = bpy.data.lights.new("fill", "SUN")
        fill.energy, fill.color = 1.1, (0.55, 0.7, 1.0)
        fill.use_shadow = False
        R._link("fill", fill, rot=(math.radians(65), 0, math.radians(50)))

    def _materials(self):
        self.wall = aging("wall", "E8D6B0", "6E654F", "41532A", scale=0.9)
        self.wall_l = aging("wall_l", "A9CBC0", "5E6A5C", "3A4C26", scale=0.9)
        self.wall_r = aging("wall_r", "D9A592", "6B5248", "445529", scale=0.9)
        self.plinth = aging("plinth", "7D6255", "3E352C", "33441F")
        self.tile = aging("tile", "B4523A", "4E342A", "465425", scale=1.3, bump=0.8)
        self.tile2 = aging("tile2", "9E4531", "3F2C24", "3C4A20", scale=1.7, bump=0.8)
        self.wood = aging("wood", "8A5A34", "3C2E22", None, scale=2.0)
        self.trim = aging("trim", "F1EBDD", "7B7260", "4A5630", scale=2.0)
        self.glass = flat("glass", "FFBE6A", 0.3, 0.0, 2.6) if self.lit else flat("glass", "20384A", 0.08, 0.5)
        self.dark = flat("void", "0B0908", 1.0)
        self.road = aging("asphalt", "3C3D42", "2C2B28", "2F3D1C", 0.9, scale=0.7, bump=0.8)
        self.walk = aging("paving", "9C958A", "5B564B", "3D4E24", 0.9, scale=1.1)
        self.soil = aging("earth", "7A6A4A", "3F4A24", "2E4A1A", 0.95, scale=0.4)
        self.metal = aging("metal", "7E858C", "6A3418", None, 0.45, scale=3.0)
        self.paint = aging("paint", "C5282F", "6B3219", "4A2414", 0.3, scale=4.0)
        self.tyre = flat("tyre", "17171A", 0.9)
        self.lamp = flat("lamp", "FFD08A", 0.4, 0.0, 5.0)

    def _ground(self):
        box((0, 12, -0.1), (80, 40, 0.2), self.soil)
        box((0, -5.6, 0.0), (80, 4.6, 0.04), self.road)
        box((0, -2.55, 0.05), (80, 1.5, 0.12), self.walk)
        for x in range(-24, 25, 3):
            box((x, -5.6, 0.025), (1.4, 0.12, 0.006), self.trim)
        box((0, -14, -0.1), (80, 12, 0.2), self.soil)
        for y in range(6):  # the verge: short grass that shoots up
            for x in range(-11, 12):
                o = flora.grass(x * 0.95 + self.rng.uniform(-.15, .15), -8.4 - y * 0.95, self.rng, 0.5)
                self.moving.append((o, "grow", self.rng.uniform(0.05, 0.5), 0.97, (self.rng.uniform(0.2, 0.34), self.rng.uniform(0.8, 1.25))))
        for k in range(40):  # weeds in the near verge, scattered
            rng = self.rng
            size = rng.uniform(0.1, 0.45)
            o = R.leaves((rng.uniform(-10, 10), rng.uniform(-13, -8.0), 0.02), size, int(size * 300), 0.1, seed=k)
            self.moving.append((o, "grow", rng.uniform(0.12, 0.75), 0.97, (1, 1, rng.uniform(0.5, 1.0))))

    def _house(self, x, y, w, h, which):
        rng = self.rng
        wall = {"main": self.wall, "left": self.wall_l, "right": self.wall_r}[which]
        d = 3.6
        front = y - d / 2
        box((x, y, h / 2), (w, d, h), wall)
        box((x, front - 0.02, 0.18), (w + 0.04, 0.06, 0.36), self.plinth)
        # door and windows: a dark hole behind, glass and frames in front
        door = R._link("doorpivot", None, loc=(x - w * 0.22 - 0.5, front - 0.05, 0))
        box((0.5, 0, 1.08), (0.98, 0.07, 2.12), self.wood, door)
        for z in (0.55, 1.55):
            box((0.5, -0.04, z), (0.66, 0.02, 0.7), self.wood, door)
        box((0.85, -0.07, 1.05), (0.07, 0.06, 0.07), self.metal, door)
        box((x - w * 0.22, front - 0.005, 1.1), (1.0, 0.02, 2.2), self.dark)
        self.moving.append((door, "door", 0.55, 0.75, None))
        wx, wz, ww, wh = x + w * 0.2, 1.55, w * 0.34, 1.25
        box((wx, front - 0.005, wz), (ww, 0.02, wh), self.dark)
        for i in (-1, 0, 1):
            for j in (-1, 1):
                pane = box((wx + i * ww / 3, front - 0.03, wz + j * wh / 4), (ww / 3 - 0.04, 0.015, wh / 2 - 0.04), self.glass)
                self.moving.append((pane, "drop", rng.uniform(0.2, 0.7), 0, front - 0.25))
        for i in (-1.5, -0.5, 0.5, 1.5):
            box((wx + i * ww / 3, front - 0.045, wz), (0.06, 0.05, wh + 0.1), self.trim)
        for j in (-1, 0, 1):
            box((wx, front - 0.045, wz + j * wh / 2), (ww + 0.1, 0.05, 0.06), self.trim)
        box((wx, front - 0.1, wz - wh / 2 - 0.07), (ww + 0.24, 0.16, 0.07), self.trim)
        if which == "main":
            lamp = box((x - w * 0.02, front - 0.09, 2.3), (0.14, 0.1, 0.2), self.lamp)
            self.moving.append((lamp, "off", 0.08, 0, None))
        # gable roof made of single tiles so that they can fall one by one
        rise, over_x, over_y = h * 0.55, 0.3, 0.45
        half = d / 2 + over_y
        slope = math.atan2(rise, half)
        length = math.hypot(half, rise)
        cols, rows = int((w + 2 * over_x) / 0.32), 9
        cw = (w + 2 * over_x) / cols
        holes = [(rng.uniform(0.2, 0.8), rng.uniform(0.3, 0.8)) for _ in range(3 if which == "main" else 2)]
        for side in (-1, 1):
            for c in range(cols):
                for r in range(rows):
                    t = (r + 0.5) / rows  # 0 eave, 1 ridge
                    p = (x - w / 2 - over_x + (c + 0.5) * cw, y + side * half * (1 - t), h + rise * t + 0.03)
                    tile = box(p, (cw * 0.92, length / rows * 1.12, 0.055), self.tile if (c + r) % 3 else self.tile2,
                               rot=(-side * slope - side * 0.05, 0, rng.uniform(-.03, .03)))
                    if side < 0:
                        near = min(math.hypot((c + 0.5) / cols - hx, t - hy) for hx, hy in holes)
                        if near < 0.3:
                            self.moving.append((tile, "fall", 0.3 + near * 1.3 + rng.uniform(0, 0.12), 0,
                                                (V(p), tile.rotation_euler.copy(), rng.uniform(-2, 2))))
            box((x, y + side * half * 0.5, h + rise * 0.5 - 0.09), (w, length - 0.3, 0.02), self.dark,
                rot=(-side * slope, 0, 0))
            for c in range(0, cols + 1, 2):  # rafters, seen through the holes
                box((x - w / 2 - over_x + c * cw, y + side * half * 0.5, h + rise * 0.5 - 0.04), (0.09, length, 0.08),
                    self.wood, rot=(-side * slope, 0, 0))
        box((x, y, h + rise + 0.07), (w + 2 * over_x, 0.18, 0.11), self.tile2)
        box((x, y - half + 0.02, h - 0.02), (w + 2 * over_x, 0.06, 0.14), self.trim)
        for sx in (-1, 1):  # gable ends
            me = bpy.data.meshes.new("gable")
            me.from_pydata([(0, -d / 2, 0), (0, d / 2, 0), (0, 0, rise * d / 2 / half)], [], [(0, 1, 2)])
            me.materials.append(wall)
            R._link("gable", me, loc=(x + sx * w / 2, y, h))

    def _props(self):
        rng = self.rng
        for x in [v * 0.3 for v in range(-34, 35)]:  # picket fence with a gap at the path
            if -2.2 < x < -0.6:
                continue
            post = box((x, -3.05, 0.5), (0.07, 0.05, 0.8), self.trim)
            if rng.random() < 0.55:
                self.moving.append((post, "lean", rng.uniform(0.25, 0.9), 0, (rng.uniform(-.9, .9), rng.uniform(-.5, .5))))
        for x0, x1 in ((-10.2, -2.2), (-0.6, 10.2)):
            box(((x0 + x1) / 2, -3.02, 0.62), (x1 - x0, 0.03, 0.06), self.trim)
        mount = fauna.bike(1.3, -3.9, "C5282F", math.radians(8))
        mount.location.z = 0.04
        self._rust(mount, "C5282F")
        pole = R._link("polepivot", None, loc=(-4.4, -2.9, 0))
        city.rod((0, 0, 0), (0, 0, 6.2), 0.17, self.walk, pole)
        for z in (5.95, 5.6):
            city.cube((0, 0, z), (0.9, 0.07, 0.07), self.walk, pole)
        self.moving.append((pole, "tilt", 0.45, 1.0, 0.13))
        for k, dz in enumerate((5.98, 5.62)):
            for side in (-1, 1):  # wires that sag as the years pass
                pts = [V((-4.4 + side * 14 * i / 16, -2.9 + 0.1 * k, dz - 0.35 * 4 * (i / 16) * (1 - i / 16))) for i in range(17)]
                cu = bpy.data.curves.new("wire", "CURVE")
                cu.dimensions, cu.bevel_depth = "3D", 0.012
                sp = cu.splines.new("POLY")
                sp.points.add(16)
                for i, p in enumerate(pts):
                    sp.points[i].co = (*p, 1)
                cu.materials.append(self.tyre)
                wire = R._link("wire", cu)
                self.moving.append((wire, "off", 0.6 + 0.12 * k, 0, None))

    def _rust(self, root, colour):
        """Swap the scooter's paint and chrome for materials that age."""
        paint = R.srgb(colour)
        for o in root.children_recursive:
            if not getattr(o.data, "materials", None):
                continue
            for i, m in enumerate(o.data.materials):
                bsdf = m and m.use_nodes and m.node_tree.nodes.get("Principled BSDF")
                if not bsdf:
                    continue
                col = bsdf.inputs["Base Color"]
                if not col.is_linked and all(abs(col.default_value[k] - paint[k]) < 0.01 for k in range(3)):
                    o.data.materials[i] = self.paint
                elif bsdf.inputs["Metallic"].default_value > 0.85:
                    o.data.materials[i] = self.metal

    def _grow(self, objects, lo, hi, length=0.3):
        for o in objects:
            a = self.rng.uniform(lo, hi)
            self.moving.append((o, "grow", a, a + length, tuple(o.scale)))

    def _green(self):
        rng = self.rng
        before = set(bpy.context.scene.objects)
        R.undergrowth(rng, -11, 11, -3.3, -1.9, grass=200, ferns=14)
        R.undergrowth(rng, -11, 11, -7.6, -3.5, grass=130, ferns=0)
        R.undergrowth(rng, -11, -3.4, 1.9, 4, grass=60, ferns=10)
        self._grow([o for o in bpy.context.scene.objects if o not in before], 0.05, 0.75)
        # creepers climb in loose, branching fans, thickest near the corners
        for x0, w, h, front, count in ((0.0, 6.2, 2.9, -1.8, 13), (-7.4, 5.6, 2.6, -1.2, 7), (7.3, 5.4, 2.7, -1.4, 7)):
            stems = []
            for k in range(count):
                edge = rng.choice((-1, 1)) * w / 2 * (1 - rng.random() ** 2 * 0.9)
                stems.append((x0 + edge, 0.05, h * rng.uniform(0.35, 1.15), 0))
            n = 0
            while stems:
                x, z, top, depth = stems.pop()
                while z < top:
                    size = rng.uniform(0.1, 0.27) * (1.15 - 0.4 * z / h)
                    o = R.leaves((x, front - rng.uniform(0.07, 0.14), z), size, int(size * 420), 0.085, seed=n)
                    a = 0.18 + 0.55 * z / 3.4 + rng.uniform(0, 0.1)
                    self.moving.append((o, "grow", a, a + 0.18, (1, 0.45, 1)))
                    x = max(x0 - w / 2 - 0.1, min(x0 + w / 2 + 0.1, x + rng.gauss(0, 0.17)))
                    z += rng.uniform(0.05, 0.16)
                    n += 1
                    if depth < 2 and rng.random() < 0.11:
                        stems.append((x + rng.uniform(-.3, .3), z, min(top + 0.3, z + rng.uniform(0.4, 1.1)), depth + 1))
        # a tree comes up inside the house and bursts through the roof
        self.tree = flora.tree(0.9, -0.3, 7.6, rng)
        self.moving.append((self.tree, "grow", 0.22, 0.95, (1, 1, 1)))
        # bushes that swallow the corners
        for x, y, r in ((-3.3, -1.9, 0.8), (3.4, -2.0, 1.0), (-10, -1.5, 0.9), (4.3, -1.7, 0.7)):
            for i in range(9):
                o = R.leaves((x + rng.uniform(-.5, .5), y + rng.uniform(-.3, .3), rng.uniform(0.1, r)), r * 0.45, 200, 0.14, seed=i)
                self.moving.append((o, "grow", rng.uniform(0.25, 0.6), 0.95, (1, 1, 1)))
        for i in range(46):  # trees behind the houses, growing wild
            x, y = rng.uniform(-20, 20), rng.uniform(5, 16)
            p = flora.tree(x, y, rng.uniform(3.2, 5.6), rng)
            a = rng.uniform(0.1, 0.5)
            start = 0.75 if i % 3 else 0.35
            self.moving.append((p, "grow", a, a + 0.5, (start, 1.5)))

    def age(self, u, frame):
        """u: 0..1. Sets and keyframes every ageing thing for this frame."""
        set_age(u, frame)
        for o, kind, a, b, data in self.moving:
            if kind == "door":
                k = kit.ease(a, b, u)
                kit.key_tr(o, frame, rot=(0, 0.09 * k, 0.55 * k))
            elif kind == "drop":
                k = kit.ease(a, a + 0.07, u)
                o.location.z, keep = o.location.z, o.get("z")
                if keep is None:
                    o["z"], o["y"] = o.location.z, o.location.y
                kit.key_tr(o, frame, loc=(o.location.x, o["y"] - 0.5 * k, o["z"] * (1 - k) + 0.05 * k),
                           rot=(1.5 * k, 0, 0))
            elif kind == "fall":
                p, rot, spin = data
                k = max(0.0, min(1.0, (u - a) / 0.1))
                floor = 0.3
                kit.key_tr(o, frame, loc=(p.x, p.y - 1.1 * k, p.z + (floor - p.z) * k * k),
                           rot=(rot.x + 2.5 * k, spin * k * 0.6, rot.z + spin * k))
            elif kind == "off" and not (self.lit and o.name.startswith("box")):
                o.hide_render = o.hide_viewport = u > a
                o.keyframe_insert("hide_render", frame=frame)
            elif kind == "lean":
                k = kit.ease(a, a + 0.12, u)
                kit.key_tr(o, frame, rot=(data[1] * k, data[0] * k, 0))
            elif kind == "tilt":
                kit.key_tr(o, frame, rot=(0, data * kit.ease(a, b, u), 0))
            elif kind == "grow":
                k = kit.ease(a, b, u)
                if len(data) == 2:  # (size at the start, size at the end)
                    s = data[0] + (data[1] - data[0]) * k
                    o.scale = (s, s, s)
                else:
                    k = max(k, 0.001)
                    o.scale = tuple(v * k for v in data)
                o.keyframe_insert("scale", frame=frame)
