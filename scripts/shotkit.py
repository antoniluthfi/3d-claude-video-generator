"""Helpers for a project's Blender shot script (runs inside Blender).

Project shots.py:

    import os, sys; sys.path.insert(0, os.environ["SKILL_SCRIPTS"])     # set by render.py
    import shotkit as kit

    def intro(shot):          # build the scene, then keyframe every frame in shot.frames
        cam, key = kit.make_camera()
        for fr in shot.frames:
            u = shot.seconds(fr) - shot.start
            key(fr, (8 - u, -8, 4), (0, 0, 1), 35)

    kit.run({"1": intro})     # ids and times come from project.json
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cinematic  # noqa: E402
import motion  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)


def ease(a, b, t):
    u = max(0.0, min(1.0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return Vector(a).lerp(Vector(b), u)


def jitter(t, amp):
    return Vector((noise.noise(Vector((t * 7, 1, 0))), noise.noise(Vector((t * 8, 2, 0))),
                   noise.noise(Vector((t * 9, 3, 0))))) * amp


def quat(direction):
    return Vector(direction).normalized().to_track_quat("X", "Z")


def key_tr(o, frame, loc=None, rot=None):
    if loc is not None:
        o.location = loc
        o.keyframe_insert("location", frame=frame)
    if rot is not None:
        o.rotation_euler = rot
        o.keyframe_insert("rotation_euler", frame=frame)


def show(root, visible, frame):
    for o in [root] + list(root.children_recursive):
        o.hide_render = o.hide_viewport = not visible
        o.keyframe_insert("hide_render", frame=frame)
        o.keyframe_insert("hide_viewport", frame=frame)


def make_camera(clip_start=0.03):
    """Vertical-fit camera aimed at a target; returns (camera, key(frame, pos, aim, lens))."""
    scene = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.clip_start, cam.data.clip_end = clip_start, 90000
    cam.data.sensor_fit, cam.data.sensor_height = "VERTICAL", 36
    target = bpy.data.objects.new("target", None)
    for o in (cam, target):
        scene.collection.objects.link(o)
    track = cam.constraints.new("TRACK_TO")
    track.target = target
    track.track_axis, track.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    scene.camera = cam

    def key(frame, pos, aim, lens):
        cam.location, target.location, cam.data.lens = pos, aim, lens
        cam.keyframe_insert("location", frame=frame)
        target.keyframe_insert("location", frame=frame)
        cam.data.keyframe_insert("lens", frame=frame)

    return cam, key


class Shot:
    def __init__(self, sid, spec, fps):
        self.id, self.start, self.end = sid, spec["start"], spec["end"]
        self.interior = spec.get("interior", False)
        self.fps = fps
        self.frames = range(round(self.start * fps) + 1, round(self.end * fps) + 1)

    def seconds(self, frame):
        return (frame - 1) / self.fps


def run(builders):
    """builders: {shot id: function(shot)}. Args after --: --project DIR --shot ID [--draft] [--still F...]."""
    args = sys.argv[sys.argv.index("--") + 1:]
    project = args[args.index("--project") + 1]
    sid = args[args.index("--shot") + 1]
    with open(os.path.join(project, "project.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    spec = next(s for s in cfg["shots"] if s["id"] == sid)
    shot = Shot(sid, spec, cfg.get("fps", 30))
    builders[sid](shot)

    scene = bpy.context.scene
    r = scene.render
    r.engine = "BLENDER_EEVEE_NEXT"
    r.resolution_x, r.resolution_y = cfg.get("size", [720, 1280])
    r.fps = shot.fps
    r.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = cfg.get("samples", 20)
    scene.eevee.use_shadows = True
    scene.eevee.use_raytracing = shot.interior
    if shot.interior:  # enclosed sets need AgX to keep highlights; open exteriors read better in Standard
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.view_settings.exposure = 0.25
    else:
        scene.view_settings.view_transform = "Standard"
    scene.frame_start, scene.frame_end = shot.frames[0], shot.frames[-1]
    draft = "--draft" in args
    if draft:  # motion and timing preview: half size, every second frame, no raytracing
        r.resolution_percentage = 50
        scene.eevee.taa_render_samples = 4
        scene.eevee.use_raytracing = False
        first = shot.frames[0] + (shot.frames[0] - 1) % 2  # odd frames across all shots
        scene.frame_start, scene.frame_step = first, 2
    motion.blur(0 if draft else spec.get("motion_blur", cfg.get("motion_blur", 0)))
    look = cinematic.settings(cfg, spec)
    if look:
        cinematic.apply(look, list(shot.frames), shot.fps, draft)
    if "--still" in args:
        for fr in args[args.index("--still") + 1:]:
            scene.frame_set(int(fr))
            r.filepath = os.path.join(project, "stills", f"{int(fr):05d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        r.filepath = os.path.join(project, "draft" if draft else "", "frames", "")
        bpy.ops.render.render(animation=True)
