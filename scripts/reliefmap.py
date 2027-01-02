"""A piece of the real Earth from the air: true relief with satellite-like colours. 1 unit = 1 km.

    land = reliefmap.Map(centre=(98.85, 2.60))      # North Sumatra, with Lake Toba at the origin; +X east, +Y north
    land.at(lon, lat) -> x, y                       # where a place is on the map
    land.height(x, y) -> z                          # the surface, exaggerated by lift; 0 at sea
    camera about (150, -262, 205) looking at (4, 4, 0), lens 30; far haze: mood.depth(230, 900, "6A5850", 0.5)

Other regions: put an etopo.npy in a folder, run satmap.py on it and pass folder=, corner=(west, north).
Credit NOAA ETOPO 2022 (DOI 10.25921/fd45-gt74) and say that the colours are an illustration.
"""
import os

import bpy
import numpy as np

import parts
import realism as R

KM = 111.0  # per degree, close enough near the equator
CELLS = 120  # per degree
SUMATRA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sumatra")


class Map:
    def __init__(self, folder=SUMATRA, corner=(96.0, 5.5), centre=(98.85, 2.60), lift=0.0062):
        self.centre, self.corner, self.lift = centre, corner, lift
        self.data = fine = np.load(os.path.join(folder, "relief.npz"))["heights"].astype(np.float32)
        fh, fw = fine.shape
        x0, y1 = self.at(*corner)
        X, Y = np.meshgrid(x0 + np.arange(fw) * KM / CELLS, y1 - np.arange(fh) * KM / CELLS)
        co = np.stack([X, Y, np.maximum(fine, 0) * lift], -1).reshape(-1, 3)
        at = np.arange(fh * fw).reshape(fh, fw)
        quads = np.stack([at[1:, :-1], at[1:, 1:], at[:-1, 1:], at[:-1, :-1]], -1).reshape(-1, 4)
        me = bpy.data.meshes.new("relief")
        me.vertices.add(len(co))
        me.vertices.foreach_set("co", co.astype(np.float32).ravel())
        me.loops.add(quads.size)
        me.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
        me.polygons.add(len(quads))
        me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
        me.update(calc_edges=True)
        me.shade_smooth()
        me.materials.append(self._ground(folder, x0, y1, KM * fw / CELLS, KM * fh / CELLS))
        self.land = R._link("relief", me)
        far = [(-2500, -2500, -0.4), (2500, -2500, -0.4), (2500, 2500, -0.4), (-2500, 2500, -0.4)]
        R._link("sea", R._mesh("sea", far, [(0, 1, 2, 3)], parts.flat("deepsea", "0C2A42", 0.5)))

    def _ground(self, folder, x0, y1, wide, high):
        m, g, b = R.surface("satellite", 0.9)
        pos = g.add("NewGeometry").outputs["Position"]
        tex = g.N.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(folder, "sat.jpg"))
        tex.extension = "EXTEND"
        g.L.new(g.vmath("MULTIPLY", g.vmath("SUBTRACT", pos, (x0, y1 - high, 0)), (1 / wide, 1 / high, 0)), tex.inputs["Vector"])
        g.L.new(tex.outputs["Color"], b.inputs["Base Color"])
        sep = g.add("SeparateXYZ")
        g.L.new(pos, sep.inputs[0])
        wet = g.map(sep.outputs[2], 0.0, 0.02, 1.0, 0.0)
        g.L.new(g.math("SUBTRACT", 0.92, g.math("MULTIPLY", wet, 0.55)), b.inputs["Roughness"])
        g.L.new(g.bump(g.noise(pos, 1.6, 8, 0.7), 0.35, 0.35), b.inputs["Normal"])
        return m

    def at(self, lon, lat):
        return (lon - self.centre[0]) * KM, (lat - self.centre[1]) * KM

    def height(self, x, y):
        rows, cols = self.data.shape
        x0, y1 = self.at(*self.corner)
        c = max(0, min(cols - 1.01, (x - x0) / KM * CELLS))
        r = max(0, min(rows - 1.01, (y1 - y) / KM * CELLS))
        i, j, fy, fx = int(r), int(c), r - int(r), c - int(c)
        d = self.data
        v = (d[i, j] * (1 - fx) + d[i, j + 1] * fx) * (1 - fy) + (d[i + 1, j] * (1 - fx) + d[i + 1, j + 1] * fx) * fy
        return max(0.0, float(v)) * self.lift
