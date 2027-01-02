"""Mountains and sea-floor slopes carved by running water (stream power + landslides), saved for floor.py.

    python scripts/erode.py everest|trench      # about a minute; writes assets/sea/*.npz"""
import os
import sys

import numpy as np

rng = np.random.default_rng(7)
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sea")


def fbm(h, w, cells, octaves=6, rough=.5, ridged=False):
    out, amp, tot = np.zeros((h, w)), 1.0, 0
    for o in range(octaves):
        n = cells * 2 ** o
        g = rng.random((int(n * h / max(h, w)) + 4, int(n * w / max(h, w)) + 4)) * 2 - 1
        y, x = np.linspace(0, n * h / max(h, w), h), np.linspace(0, n * w / max(h, w), w)
        i, j = y.astype(int), x.astype(int)
        u, v = y - i, x - j
        u, v = (u * u * (3 - 2 * u))[:, None], (v * v * (3 - 2 * v))[None]
        a = g[np.ix_(i, j)] * (1 - v) + g[np.ix_(i, j + 1)] * v
        b = g[np.ix_(i + 1, j)] * (1 - v) + g[np.ix_(i + 1, j + 1)] * v
        k = a * (1 - u) + b * u
        out += amp * ((1 - np.abs(k) * 2) if ridged else k)
        tot += amp
        amp *= rough
    return out / tot


def resize(a, h, w):
    def ax(a, n, axis):
        m = a.shape[axis]
        t = np.linspace(0, m - 1, n)
        i = np.clip(t.astype(int), 0, m - 2)
        f = t - i
        s = [1, 1]; s[axis] = n
        f = f.reshape(s)
        g = lambda k: np.take(a, np.clip(i + k, 0, m - 1), axis)
        p0, p1, p2, p3 = g(-1), g(0), g(1), g(2)
        return .5 * (2 * p1 + (p2 - p0) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * f ** 3)
    return ax(ax(a, h, 0), w, 1)


OFF = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def rivers(z, base, dx, steps, k, up=0.0, m=.45, talus=1.3):
    """base: cells held at their height. Returns height and drainage area."""
    H, W = z.shape
    idx = np.arange(H * W).reshape(H, W)
    up = np.broadcast_to(up, z.shape)
    for s in range(steps):
        z = np.where(base, z, z + up)
        P = np.pad(z, 1, constant_values=1e9)
        I = np.pad(idx, 1)
        best, rec, dist = np.zeros((H, W)), idx.copy(), np.ones((H, W))
        for a, b in OFF:
            d = dx * (2 ** .5 if a and b else 1)
            sl = (z - P[1 + a:H + 1 + a, 1 + b:W + 1 + b]) / d
            g = sl > best
            best = np.where(g, sl, best); dist = np.where(g, d, dist)
            rec = np.where(g, I[1 + a:H + 1 + a, 1 + b:W + 1 + b], rec)
        order = np.argsort(z.ravel())
        r = rec.ravel().tolist()
        A = [dx * dx] * (H * W)
        ol = order.tolist()
        for i in reversed(ol):
            if r[i] != i: A[r[i]] += A[i]
        F = (k * np.array(A) ** m / dist.ravel()).tolist()
        zl, bl = z.ravel().tolist(), base.ravel().tolist()
        for i in ol:
            if not bl[i] and r[i] != i:
                zl[i] = (zl[i] + F[i] * zl[r[i]]) / (1 + F[i])
        z = np.array(zl).reshape(H, W)
        for _ in range(2):  # slopes that are too steep slide
            P = np.pad(z, 1, mode="edge"); mv = np.zeros_like(z)
            for a, b in OFF:
                d = dx * (2 ** .5 if a and b else 1)
                dz = P[1 + a:H + 1 + a, 1 + b:W + 1 + b] - z
                mv += np.sign(dz) * np.maximum(np.abs(dz) - talus * d, 0) * .08
            z = np.where(base, z, z + mv)
    return z, np.array(A).reshape(H, W)


def finish(name, z, A, n, w, fine, dx):
    z2, a2 = resize(z, n, w), np.maximum(resize(np.log(A), n, w), np.log(A).min())
    gy, gx = np.gradient(z2, dx)
    steep = np.clip(np.hypot(gx, gy) / 1.2, 0, 1)
    z2 = z2 + fine * steep * fbm(n, w, 90, 4, .6, True) * 1.0 + fine * .4 * steep * fbm(n, w, 30, 5)
    np.savez_compressed(f"{OUT}/{name}.npz", z=z2.astype(np.float32), a=a2.astype(np.float32))
    print(name, z2.min(), z2.max(), a2.min(), a2.max())


if sys.argv[1] == "everest":  # 15 x 15 km, three ridges
    L = 15.0
    def grid(N):
        q = np.linspace(-L / 2, L / 2, N)
        X, Y = np.meshgrid(q, q)
        return X, Y, np.hypot(X, Y) / (L / 2 - .25)
    N = 96
    X, Y, R = grid(N)
    X2, Y2 = X + 1.1 * fbm(N, N, 3, 4), Y + 1.1 * fbm(N, N, 3, 4)
    r, a = np.hypot(X2, Y2), np.arctan2(Y2, X2)
    ridge = np.full_like(r, 9.0)
    for t in (-1.95, .12, 2.35):  # one ridge comes towards the camera
        ridge = np.minimum(ridge, np.where(np.cos(a - t) > 0, np.abs(np.sin(a - t)) * r, r))
    k = np.clip(1 - R, 0, 1)
    rg = np.exp(-(ridge / 1.3) ** 2)
    z = 8.85 * k ** (1.75 - .85 * rg) + 1.5 * fbm(N, N, 5, 4) * np.minimum(1, k * 4) * np.minimum(1, (1 - k) * 4)
    z = np.where(R > 1, 0, np.maximum(z, 0))
    z, A = rivers(z, R > 1, L / N, 34, .060, 0, .5, 1.35)
    N = 260
    X, Y, R = grid(N)
    z = np.where(R > 1, 0, np.maximum(0, resize(z, N, N) + .10 * fbm(N, N, 30, 4) * np.clip((1 - R) * 5, 0, 1)))
    z, A = rivers(z, R > 1, L / N, 20, .040, 0, .45, 1.6)
    print("raw peak", z.max(), np.unravel_index(z.argmax(), z.shape))
    z = z / z.max() * 8.7
    finish("everest", z, A, 820, 820, .036, L / 820)
    d = dict(np.load(f"{OUT}/everest.npz"))
    def blur(a, n):
        for _ in range(3):
            for ax in (0, 1):
                c = np.cumsum(np.pad(a, [(n + 1, n) if i == ax else (0, 0) for i in (0, 1)], mode="edge"), ax)
                a = (np.take(c, range(2 * n + 1, c.shape[ax]), ax) - np.take(c, range(0, c.shape[ax] - 2 * n - 1), ax)) / (2 * n + 1)
        return a
    h = d["z"].astype(float)
    near, far = blur(h, 4), blur(h, 16)
    gy, gx = np.gradient(near, L / 820)
    slope, hollow = np.hypot(gx, gy), (far - near)
    s = .34 * (h - 4.9) + .9 * (np.median(slope[h > 3]) - slope) + 2.2 * hollow + .35 * fbm(820, 820, 14, 5)
    d["snow"] = (np.clip(.5 + s / .5, 0, 1) * np.clip((h + .9 * fbm(820, 820, 10, 5) - 2.3) / .8, 0, 1)).astype(np.float32)
    print("snow share", d["snow"].mean(), "slope", np.percentile(slope[h > 1], [10, 50, 90]))
    np.savez_compressed(f"{OUT}/everest.npz", **d)
else:  # 64 x 28 km; the deep axis runs along y
    W, H, dx = 400, 175, .16
    x, y = np.linspace(-32, 32, W), np.linspace(0, 28, H)
    X, Y = np.meshgrid(x, y)
    ax = .9 * np.sin(Y * .25) + .8 * fbm(H, W, 6, 4)
    d = np.abs(X - ax)
    k = np.clip(d / 7.4, 0, 1)
    z = -10.95 + 5.0 * k ** 1.05 + np.where(X > 0, .9, .3) * np.clip((np.abs(X) - 5) / 6, 0, 1) + (.55 * fbm(H, W, 9, 6) + .25 * fbm(H, W, 20, 5, .6, True)) * np.clip(k * 2, .1, 1)
    base = d < .35
    z = np.where(base, -10.95, z)
    z, A = rivers(z, base, dx, 46, .10, .012 * k, .45, 1.1)
    finish("trench", z, A, 440, 1000, .16, .064)
