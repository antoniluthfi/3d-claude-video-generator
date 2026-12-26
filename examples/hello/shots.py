"""Smallest possible project: a box that turns, then hops. Copy this to start a new video."""
import math
import os
import sys

sys.path.insert(0, os.environ["SKILL_SCRIPTS"])  # set by render.py
import shotkit as kit  # noqa: E402  (empties the Blender file)
import bpy  # noqa: E402


def stage():
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("sky")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.1, 0.25, 0.5, 1)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    scene.collection.objects.link(sun)
    sun.data.energy, sun.rotation_euler = 3.0, (math.radians(45), 0, math.radians(30))
    bpy.ops.mesh.primitive_plane_add(size=40)
    bpy.ops.mesh.primitive_cube_add(size=1.5, location=(0, 0, 0.75))
    box = bpy.context.object
    paint = bpy.data.materials.new("paint")
    paint.use_nodes = True
    paint.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.8, 0.25, 0.02, 1)
    box.data.materials.append(paint)
    return box


def turn(shot):
    box = stage()
    cam, key = kit.make_camera()
    for frame in shot.frames:
        u = shot.seconds(frame) - shot.start
        kit.key_tr(box, frame, rot=(0, 0, u * 1.5))
        key(frame, (5 - u, -6, 3), (0, 0, 0.8), 40)


def hop(shot):
    box = stage()
    cam, key = kit.make_camera()
    for frame in shot.frames:
        u = shot.seconds(frame) - shot.start
        kit.key_tr(box, frame, loc=(0, 0, 0.75 + 1.5 * abs(math.sin(u * math.pi))))
        key(frame, (0, -8, 2.5), (0, 0, 1.4), 40)


kit.run({"1": turn, "2": hop})
