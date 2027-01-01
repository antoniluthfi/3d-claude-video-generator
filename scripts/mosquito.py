"""A striped (Aedes-like) mosquito, good close up. Size 1: head to abdomen tip about 1; faces +X, up is +Z.

    m = Mosquito(0.075); m.at(frame, loc, rot, beat=True)        # beat=False: standing, wings folded
    Mosquito(0.05, seed, SPECIES[3])                             # six colourings
"""
import math
import random
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector as V  # noqa: E402

import parts  # noqa: E402
import realism as R  # noqa: E402

_mats = {}


def _banded(name, dark, light, freq, width, axis=0, rough=0.45):
    """Dark chitin with pale rings across `axis`."""
    if name in _mats:
        return _mats[name]
    m, g, b = R.surface(name, rough)
    co = g.add("TexCoord").outputs["Object"]
    sep = g.N.new("ShaderNodeSeparateXYZ")
    g.L.new(co, sep.inputs[0])
    wave = g.math("SINE", g.math("MULTIPLY", sep.outputs[axis], freq))
    pale = g.math("GREATER_THAN", wave, width)
    mix = g.N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    g.L.new(pale, mix.inputs[0])
    mix.inputs[6].default_value = (*R.srgb(dark), 1)
    mix.inputs[7].default_value = (*R.srgb(light), 1)
    g.L.new(mix.outputs[2], b.inputs["Base Color"])
    g.L.new(g.bump(g.noise(co, 40, 4), 0.5, 0.02), b.inputs["Normal"])
    _mats[name] = m
    return m


def _tube(name, points, radii, material, parent, sides=10):
    verts, faces = R._tube([V(p) for p in points], radii, sides)
    return R._link(name, R._mesh(name, verts, faces, material, True), parent)


def _blob(name, centre, radii, material, parent):
    n, sides = 14, 24
    verts = []
    for i in range(n + 1):
        a = math.pi * i / n - math.pi / 2
        for j in range(sides):
            b = 2 * math.pi * j / sides
            verts.append((radii[0] * math.sin(a), radii[1] * math.cos(a) * math.cos(b), radii[2] * math.cos(a) * math.sin(b)))
    faces = [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j)
             for i in range(n) for j in range(sides)]
    o = R._link(name, R._mesh(name, verts, faces, material, True), parent)
    o.location = centre
    return o


def _fuzz(name, count, centre, radii, length, material, parent, rng):
    """Short hairs standing on an ellipsoid, as one mesh."""
    verts, faces = [], []
    c, r = V(centre), V(radii)
    for _ in range(count):
        n = V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        p = c + V((n.x * r.x, n.y * r.y, n.z * r.z))
        out = (V((n.x / r.x, n.y / r.y, n.z / r.z)).normalized() + V((-0.5, 0, 0))).normalized()
        side = out.orthogonal().normalized() * 0.0016
        k = len(verts)
        verts += [p + side, p - side, p + out * length * rng.uniform(0.5, 1.2)]
        faces.append((k, k + 1, k + 2))
    R._link(name, R._mesh(name, verts, faces, material), parent)


def _wing(side, parent, film, vein):
    hinge = R._link("hinge", None, parent, (0.0, side * 0.07, 0.1))
    outline = [(0.02, 0.0), (0.0, 0.12), (-0.1, 0.34), (-0.28, 0.58), (-0.5, 0.75), (-0.66, 0.79),
               (-0.73, 0.72), (-0.68, 0.6), (-0.48, 0.38), (-0.24, 0.16), (-0.09, 0.03)]
    verts = [(x, side * y, 0.0) for x, y in outline]
    R._link("wing", R._mesh("wing", verts, [list(range(len(verts)))], film), hinge)
    for tip in ((-0.64, 0.76), (-0.7, 0.66), (-0.52, 0.48), (-0.32, 0.27)):
        mid = (tip[0] * 0.45 + 0.03, tip[1] * 0.4)
        _tube("vein", [(0, 0, 0.002), (mid[0], side * mid[1], 0.002), (tip[0], side * tip[1], 0.002)],
              [0.006, 0.004, 0.002], vein, hinge, 6)
    _tube("edge", [(x, side * y, 0.002) for x, y in outline], [0.004] * len(outline), vein, hinge, 6)
    return hinge


# body dark, body light, belly dark, belly light, legs dark, legs light, hair
AEDES = ("1C1712", "C9C2B2", "261C14", "D8D0BC", "17130F", "CFC8B6", "8A7A5E")
SPECIES = (AEDES, ("4A3220", "7A5A3C", "3E2A1A", "9A7A54", "3A2818", "5A4028", "A08050"),
           ("5E4A30", "8A7048", "4E3A22", "6E5434", "2E2218", "C8B890", "B09668"),
           ("123A4A", "2E7A86", "1A2E5A", "3A6AA0", "141C2E", "D0D0C8", "4A8A90"),
           ("6A4A14", "B88A2E", "3A2810", "C09A44", "241A10", "B08A3A", "D0A848"),
           ("2A1C2E", "6A4A6E", "1C1420", "A89AAE", "18121C", "D8D0DC", "7A6280"))


class Mosquito:
    def __init__(self, size=1.0, seed=0, look=AEDES):
        rng = random.Random(seed)
        self.root = R._link("mosquito", None)
        self.root.scale = (size, size, size)
        body = _banded("msq_body" + look[0], look[0], look[1], 34.0, 0.86)
        belly = _banded("msq_belly" + look[2], look[2], look[3], 44.0, 0.55)
        legs = _banded("msq_leg" + look[4], look[4], look[5], 26.0, 0.8, axis=2)
        eye = parts.flat("msq_eye", "0B1014", 0.08, 0.4)
        dark = parts.flat("msq_dark", "14100C", 0.5)
        film = parts.flat("msq_film", "C8D6DE", 0.08, 0.1)
        film.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.26
        film.surface_render_method = "BLENDED"

        _blob("thorax", (0, 0, 0.01), (0.17, 0.11, 0.13), body, self.root)
        hair = parts.flat("msq_hair" + look[6], look[6], 0.6)
        _fuzz("fur", 700, (0, 0, 0.01), (0.17, 0.11, 0.13), 0.045, hair, self.root, rng)
        _fuzz("fur", 160, (0.21, 0, 0.0), (0.075, 0.075, 0.072), 0.028, hair, self.root, rng)
        for i in range(14):
            u = i / 13
            r = max(0.01, 0.095 * math.sin(math.pi * (0.16 + 0.82 * u)) ** 0.8)
            _fuzz("fur", 45, (-0.12 - 0.64 * u, 0, -0.01 - 0.09 * u + 0.05 * math.sin(math.pi * u)),
                  (0.03, r, r), 0.03, hair, self.root, rng)
        _blob("head", (0.21, 0, 0.0), (0.075, 0.075, 0.072), dark, self.root)
        for s in (-1, 1):
            _blob("eye", (0.225, s * 0.046, 0.008), (0.048, 0.045, 0.05), eye, self.root)
        # abdomen: a tapered, segmented sack drooping a little behind the thorax
        pts, radii = [], []
        for i in range(36):
            u = i / 35
            pts.append((-0.12 - 0.64 * u, 0, -0.01 - 0.09 * u + 0.05 * math.sin(math.pi * u)))
            ring = 1 - 0.09 * (abs(math.sin(u * math.pi * 7)) < 0.25)
            radii.append(max(0.008, 0.095 * math.sin(math.pi * (0.16 + 0.82 * u)) ** 0.8) * ring)
        _tube("abdomen", pts, radii, belly, self.root, 16)
        # proboscis, palps, feathery antennae
        _tube("proboscis", [(0.26, 0, -0.03), (0.44, 0, -0.11), (0.68, 0, -0.24)], [0.016, 0.011, 0.006], dark, self.root, 8)
        for s in (-1, 1):
            _tube("palp", [(0.26, s * 0.02, -0.02), (0.37, s * 0.035, -0.055)], [0.012, 0.008], legs, self.root, 6)
            feeler = [V((0.27, s * 0.025, 0.035)), V((0.42, s * 0.1, 0.13)), V((0.55, s * 0.2, 0.17))]
            _tube("antenna", feeler, [0.007, 0.005, 0.002], dark, self.root, 6)
            for k in range(1, 12):
                u = k / 12
                p = feeler[0].lerp(feeler[1], u * 2) if u < 0.5 else feeler[1].lerp(feeler[2], u * 2 - 1)
                for d in ((0.0, 0.0, 1.0), (0.0, s * 1.0, -0.3), (0.3, -s * 0.6, -0.7)):
                    q = p + V(d).normalized() * rng.uniform(0.03, 0.055)
                    _tube("hair", [p, q], [0.0016, 0.0006], dark, self.root, 4)
        # six long legs: out and up to the knee, down to the ankle, then the foot flat
        for x, reach, back in ((0.09, 0.30, 0.25), (0.0, 0.42, -0.04), (-0.08, 0.36, -0.5)):
            for s in (-1, 1):
                hip = (x, s * 0.06, -0.08)
                knee = (x + back * 0.35, s * (0.06 + reach * 0.62), 0.10 if back < -0.3 else 0.02)
                ankle = (x + back * 0.8, s * (0.06 + reach), -0.33)
                toe = (x + back * 0.8 + (0.13 if back > 0 else -0.13), s * (0.1 + reach * 1.12), -0.43)
                _tube("femur", [hip, knee], [0.02, 0.013], legs, self.root, 8)
                _tube("tibia", [knee, ankle], [0.013, 0.008], legs, self.root, 8)
                _tube("tarsus", [ankle, toe], [0.008, 0.004], legs, self.root, 6)
                _blob("joint", knee, (0.016, 0.016, 0.016), dark, self.root)
        vein = parts.flat("msq_vein", "3A3630", 0.5)
        self.wings = [_wing(s, self.root, film, vein) for s in (-1, 1)]

    def flap(self, frame, beat=True):
        """Wings at two alternating angles read as a blur at 30 fps; folded flat when standing."""
        for s, w in zip((-1, 1), self.wings):
            a = (0.75 if frame % 2 else -0.12) if beat else 0.06
            w.rotation_euler = (s * a, 0, -s * 0.25 if beat else s * -0.75)
            w.keyframe_insert("rotation_euler", frame=frame)

    def at(self, frame, loc, rot=(0, 0, 0), beat=True):
        self.root.location, self.root.rotation_euler = loc, rot
        self.root.keyframe_insert("location", frame=frame)
        self.root.keyframe_insert("rotation_euler", frame=frame)
        self.flap(frame, beat)
