"""A kampung lane: plastered houses with tiled roofs, framed windows, trees, poles and sagging wires
(runs inside Blender).

    kampung.street(ground=-1.4)    # built along +Y from about y = 7 to 14, meant to be seen from -Y
"""
import math
import random

import bpy
from mathutils import Vector as V

import flora
import parts
import realism as R

WALLS = (("8C8471", "B4AC96"), ("6F8489", "97ACB0"), ("9A6E52", "C29474"), ("7C8A66", "A4B28A"), ("A89A74", "CFC09A"))


def street(ground=-1.4):
    rng = random.Random(3)
    trim = R.mottled("h_trim", R.srgb("B8B2A4"), R.srgb("E0DACB"), 3.0, 0.6, 0.2)
    door = R.mottled("h_door", R.srgb("3A2012"), R.srgb("70462A"), 5.0, 0.6, 0.4)
    glass = parts.flat("h_glass", "25323A", 0.08, 0.3)
    lit = parts.flat("h_lit", "FFC26A", 0.4, emit=1.6)
    tiles = [R.mottled(f"h_tile{i}", R.srgb(a), R.srgb(b), 5.0, 0.75, 0.7)
             for i, (a, b) in enumerate((("5A2414", "9A4428"), ("6A2E18", "AE5630"), ("401C12", "7C3A24")))]
    metal = parts.flat("h_metal", "5A5C5E", 0.45, 0.7)
    wire = parts.flat("h_wire", "101012", 0.5)
    parts.box((0, 11, ground - 0.1), (30, 18, 0.2), R.mottled("h_road", R.srgb("2C2825"), R.srgb("5A524A"), 2.0, 0.95, 0.8))

    def house(x, y, w, h, k):
        pale, deep = WALLS[k % len(WALLS)]
        wall = R.mottled(f"h_wall{k % len(WALLS)}", R.srgb(pale), R.srgb(deep), 1.3, 0.9, 0.35)
        d, z = 1.7, ground
        front = y - d / 2
        parts.box((x, y, z + h / 2), (w, d, h), wall)
        parts.box((x, front - 0.015, z + 0.14), (w + 0.05, 0.05, 0.28), metal)     # plinth
        rise, over = w * 0.34, 0.16
        for s in range(10):                                                        # gable, in courses
            u = s / 10
            parts.box((x, y, z + h + rise * (u + 0.05)), (w * (1 - u) - 0.04, d - 0.04, rise / 10 + 0.004), wall)
        slope = math.atan2(rise, w / 2)
        length = math.hypot(w / 2 + over, rise * (1 + over * 2 / w))
        for side in (-1, 1):
            for row in range(9):                                                   # overlapping tile courses
                u = (row + 0.5) / 9
                cx = x + side * (w / 2 + over) * (1 - u)
                cz = z + h - over * math.tan(slope) + (rise + over * math.tan(slope)) * u
                for c in range(9):
                    parts.box((cx + side * 0.02, front - 0.12 + (d + 0.24) * (c + 0.5) / 9, cz + 0.035),
                              (length / 9 * 1.2, (d + 0.24) / 9 - 0.015, 0.05), tiles[(row * 3 + c * 5 + k) % 3],
                              rot=(0, side * slope * 1.08, 0))
        parts.cylinder((x, y, z + h + rise + 0.04), 0.06, d + 0.3, tiles[2], (math.pi / 2, 0, 0))
        for i, (dx, lamp) in enumerate(((-w * 0.24, k % 2 == 0), (w * 0.24, k % 3 == 1))):
            for level in ([0.95] if h < 2.1 else [0.85, 1.75]):
                cx, cz = x + dx, z + level
                if level < 1 and i == k % 2:                                       # door instead of a window
                    parts.box((cx, front - 0.02, z + 0.68), (0.46, 0.05, 1.12), door)
                    parts.box((cx, front - 0.05, z + 1.28), (0.6, 0.12, 0.07), trim)
                    parts.box((cx + 0.14, front - 0.06, z + 0.66), (0.04, 0.04, 0.04), metal)
                    continue
                parts.box((cx, front - 0.012, cz), (0.48, 0.035, 0.52), trim)
                parts.box((cx, front - 0.033, cz), (0.39, 0.02, 0.43), lit if lamp else glass)
                parts.box((cx, front - 0.05, cz), (0.025, 0.02, 0.43), trim)
                parts.box((cx, front - 0.05, cz + 0.04), (0.39, 0.02, 0.025), trim)
                parts.box((cx, front - 0.07, cz - 0.29), (0.56, 0.12, 0.04), trim)
        if k % 2:                                                                  # air conditioner
            parts.box((x + w * 0.02, front - 0.12, z + h - 0.28), (0.42, 0.18, 0.2), trim)
            for s in range(5):
                parts.box((x + w * 0.02, front - 0.215, z + h - 0.34 + s * 0.035), (0.3, 0.01, 0.012), metal)
        else:                                                                      # antenna
            top = z + h + rise
            parts.cylinder((x + w * 0.2, y, top + 0.25), 0.012, 0.9, metal)
            for s in range(3):
                parts.box((x + w * 0.2, y, top + 0.45 + s * 0.1), (0.36 - s * 0.08, 0.015, 0.012), metal)

    spots = ((-4.9, 9.6), (-2.7, 8.0), (-0.75, 10.6), (1.05, 7.9), (3.0, 9.4), (5.1, 8.6))
    for k, (x, y) in enumerate(spots):
        house(x, y, rng.uniform(1.6, 1.9), rng.uniform(1.75, 2.35), k)
    for x, y in ((-6.5, 13.5), (-3.2, 13.0), (1.8, 13.8), (4.4, 12.6), (6.8, 12.0)):
        house(x, y, 1.9, rng.uniform(2.0, 2.6), int(abs(x)))
    for x, y in ((-1.75, 8.9), (2.15, 11.6), (-3.9, 11.8)):
        flora.tree(x, y, rng.uniform(2.4, 3.2), rng).location.z = ground
    for x, y in ((-1.62, 7.1), (3.9, 7.3)):                                        # poles and sagging wires
        parts.cylinder((x, y, ground + 1.8), 0.05, 3.6, metal)
        parts.box((x, y, ground + 3.45), (0.6, 0.05, 0.05), metal)
    for dz, dy in ((3.47, -0.02), (3.47, 0.02), (3.15, 0.0)):
        last = None
        for s in range(25):
            u = s / 24
            p = V((-1.62 + 5.52 * u, 7.1 + 0.2 * u + dy, ground + dz - 0.28 * math.sin(math.pi * u)))
            if last is not None:
                parts.line(last, p, 0.007, wire)
            last = p
