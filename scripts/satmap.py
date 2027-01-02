"""Real relief -> a finer relief and a satellite-like picture, for reliefmap.py. Needs numpy and Pillow; takes under a minute.

    python scripts/satmap.py <folder> [--lake METRES,ROW0,ROW1,COL0,COL1]

<folder>/etopo.npy holds heights in metres on a 1 arc-minute grid, north up (NOAA ETOPO 2022, DOI 10.25921/fd45-gt74:
credit it in sources.md and the description). Writes relief.npz and sat.jpg beside it. --lake finds a lake above sea level
as the flat part of the relief near that height. North Sumatra is ready in assets/sumatra (96 E, 5.5 N is its top left
corner), made with --lake 901,140,205,140,200. The colours are an illustration, not a satellite photo.
"""
import argparse
import os

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--lake")
args = ap.parse_args()
HERE = args.folder
rng = np.random.default_rng(4)
raw = np.load(os.path.join(HERE, "etopo.npy")).astype(np.float32)
H, W = raw.shape
K = 4


def up(a, h, w, mode=Image.BICUBIC):
    return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((w, h), mode))


def fbm(h, w, cell, octaves, rough=0.55, ridged=False):
    out, amp, total = np.zeros((h, w), np.float32), 1.0, 0.0
    for _ in range(octaves):
        n = up(rng.normal(size=(int(h / cell) + 3, int(w / cell) + 3)), h, w)
        n = 1 - 2 * np.abs(np.clip(n, -1, 1)) if ridged else n
        out += amp * n
        total += amp
        amp *= rough
        cell = max(1.0, cell / 2)
    return out / total


def blur(a, r):
    for axis in (0, 1):
        k = np.exp(-0.5 * (np.arange(-3 * r, 3 * r + 1) / r) ** 2)
        a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 3 * r, "edge"), k / k.sum(), "valid"), axis, a)
    return a.astype(np.float32)


h, w = H * K, W * K
z = up(raw, h, w)
gy, gx = np.gradient(blur(up(raw, H, W), 2))
steep = np.clip(up(np.hypot(gx, gy), h, w) / 130, 0, 1)
land = z > 0
ridge = fbm(h, w, 22, 5, 0.58, True)
fine = z + land * steep * (230 * ridge)
for _ in range(14):  # rain: water runs to the lowest neighbour and cuts valleys there
    lap = (np.roll(fine, 1, 0) + np.roll(fine, -1, 0) + np.roll(fine, 1, 1) + np.roll(fine, -1, 1)) / 4 - fine
    fine -= land * steep * np.clip(lap, 0, 60) * 0.55
basin = np.zeros_like(raw)
level, i0, i1, j0, j1 = [int(v) for v in args.lake.split(",")] if args.lake else (0, 0, 0, 0, 0)
basin[i0:i1, j0:j1] = np.abs(raw[i0:i1, j0:j1] - level) < 4
basin = blur(up(blur(basin, 1), h, w), 2)
lake = np.clip((basin - 0.34) / 0.10, 0, 1)
fine = np.where(lake > 0.2, level, fine)
fine = np.where(land, np.maximum(fine, 2), z)
np.savez_compressed(os.path.join(HERE, "relief.npz"), heights=np.rint(fine[::2, ::2]).astype(np.int16))

c = lambda s: np.array([int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)  # noqa: E731


def mix(a, b, t):
    return a * (1 - t[..., None]) + b * t[..., None]


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


n1, n2, n3 = fbm(h, w, 90, 6), fbm(h, w, 14, 4), fbm(h, w, 3, 2)
img = np.ones((h, w, 3), np.float32) * c("3A5230")
img = mix(img, c("5E6E40"), ss(-0.2, 0.7, n1 + 0.4 * n2) * 0.75)                       # fields and plantations
img = mix(img, c("8A8258"), ss(0.45, 0.95, n2 + 0.5 * n1) * ss(500, 60, z) * 0.55)    # bare plots and towns
img = mix(img, c("1E3420"), ss(250, 1100, z) * (0.75 + 0.2 * np.clip(n2, -1, 1)))         # mountain forest
img = mix(img, c("6E6A4A"), ss(1700, 2600, z + 200 * n2) * 0.45)
img *= (1 + 0.16 * np.clip(n3, -2, 2) + 0.10 * np.clip(n2, -2, 2))[..., None]
blocks = up(rng.random((h // 7, w // 7)), h, w, Image.NEAREST)
img *= (1 + (0.20 * (blocks - 0.5)) * ss(300, 30, z) * ss(0, 0.5, n1 + 0.3))[..., None]     # patchwork of plantations near the coast
dy, dx = np.gradient(fine)
shade = np.clip(1 + (dx * 0.72 + dy * 0.5) / 260, 0.45, 1.5)
img *= shade[..., None]
valley = blur(fine, 5) - fine
img *= (1 - 0.35 * ss(20, 220, valley))[..., None]
# the sea: depth decides, with silt along the shallow east coast
depth = -np.minimum(z, 0)
sea = np.ones_like(img) * c("0A2238")
sea = mix(sea, c("12405A"), ss(900, 60, depth))
sea = mix(sea, c("2C6E78"), ss(55, 8, depth + 10 * n2) * 0.8)
sea = mix(sea, c("7E8E76"), ss(14, 1, depth + 5 * n2) * 0.55)
sea *= (1 + 0.05 * n2)[..., None]
img = mix(img, c("17445A"), lake)
edge = np.minimum.reduce(np.broadcast_arrays(np.arange(h)[:, None], h - 1 - np.arange(h)[:, None], np.arange(w)[None], w - 1 - np.arange(w)[None]))
sea = mix(np.ones_like(sea) * c("0C2A42"), sea, ss(0, 160, edge.astype(np.float32)))
coast = ss(-4, 6, z + 2 * n3)
img = sea * (1 - coast[..., None]) + img * coast[..., None]
Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(os.path.join(HERE, "sat.jpg"), quality=93)
print(img.shape)
