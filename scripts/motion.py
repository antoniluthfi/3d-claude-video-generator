"""Movement with weight, for objects and the camera (runs inside Blender, next to shotkit).

shotkit.ease starts and stops everything the same way, so a shot that uses nothing else looks weightless.
Pick the curve by what the thing is doing (times in seconds, same clock as t):

    import motion as mo
    mo.spring(t, 2.0)                 0 -> 1 from t = 2, overshoots and settles: levers, doors, signs, a latch
    mo.windup(1.0, 1.8, t)            0 -> 1 with a small pull back first: a jump, a throw, a vehicle pulling away
    mo.fall(1.0, 1.6, t)              0 -> 1 that keeps gaining speed: drops, dives, things that hit something
    mo.glide(0.0, 2.0, t)             0 -> 1 that arrives slowly: braking, a drone coming to rest
    mo.recoil(t, 1.6)                 0 before the hit, then a decaying swing: suspension, a wing, a hanging lamp
    mo.stagger(i, 0.06)               delay for part i, so that repeated parts do not move as one

    cam = mo.Camera(clip_start=0.1)   replaces kit.make_camera; also rolls, shakes, focuses
    chase = mo.Follow(1.8)            a camera operator: lags behind a moving target, then catches up
    for fr in shot.frames:
        t = shot.seconds(fr) - shot.start
        aim = chase(car.location, 1 / shot.fps)
        cam.key(fr, (9, -7, 1.2), aim, 40, roll=2, t=t, handheld=0.4, hits=[(1.6, 1.0)])

Motion blur is set per video or per shot in project.json: "motion_blur": 0.4 (see references/motion.md).
"""
import math

import bpy
from mathutils import Matrix, Quaternion, Vector, noise


def _unit(a, b, t):
    return max(0.0, min(1.0, (t - a) / (b - a)))


# ---------------------------------------------------------------- curves
def spring(t, start, freq=2.2, damping=0.4):
    """0 -> 1 after start. freq: swings per second; damping: 0.2 wobbly, 0.4 lively, 0.8 firm."""
    s = t - start
    if s <= 0:
        return 0.0
    w = math.tau * freq
    d = w * math.sqrt(1 - damping * damping)
    return 1 - math.exp(-damping * w * s) * (math.cos(d * s) + damping * w / d * math.sin(d * s))


def recoil(t, hit, freq=2.5, damping=0.25):
    """Swing after a hit: 0 before it, first peak close to 1, then alternating and dying out."""
    s = t - hit
    if s <= 0:
        return 0.0
    w = math.tau * freq
    return math.exp(-damping * w * s) * math.sin(w * s) / math.exp(-damping * math.pi / 2)


def windup(a, b, t, back=0.12, share=0.3):
    """0 -> 1 that first pulls back by `back` during the first `share` of the time."""
    u = _unit(a, b, t)
    if u < share:
        return -back * math.sin(u / share * math.pi / 2) ** 2
    v = (u - share) / (1 - share)
    return -back + (1 + back) * v * v * (3 - 2 * v)


def fall(a, b, t, power=2.0):
    return _unit(a, b, t) ** power


def glide(a, b, t, power=3.0):
    return 1 - (1 - _unit(a, b, t)) ** power


def stagger(i, step=0.06, spread=0.03, seed=0):
    """Delay in seconds for the i-th of several like parts: in order, but not mechanically even."""
    return max(0.0, i * step + spread * noise.noise(Vector((i * 3.17 + 0.5, seed + 0.5, 0.5))))


def drift(t, speed=1.0, seed=0.0):
    """Slow organic wandering, each axis about -1..1: hovering, breathing, swaying."""
    return Vector([noise.noise(Vector((t * speed * (1 + 0.13 * i), seed + 11.3 * i, 0.7))) * 1.6 for i in range(3)])


class Follow:
    """Chases a moving value like a mass on a spring. Call once per frame, in frame order.

    freq 0.8 is a heavy crane, 2 a camera operator, 5 tight. damping 1 never overshoots, 0.5 swings past.
    A target moving at constant speed v is trailed by damping * v / (pi * freq): keep that inside the frame.
    """

    def __init__(self, freq=2.0, damping=1.0, start=None, velocity=None):
        self.w, self.d = math.tau * freq, damping
        self.x = None if start is None else Vector(start)
        self.v = Vector((0, 0, 0)) if velocity is None else Vector(velocity)

    def __call__(self, target, dt):
        target = Vector(target)
        if self.x is None:
            self.x = target.copy()
        n = max(1, math.ceil(dt * self.w * 8))
        for _ in range(n):
            self.v += (self.w * self.w * (target - self.x) - 2 * self.d * self.w * self.v) * (dt / n)
            self.x += self.v * (dt / n)
        return self.x.copy()


# ---------------------------------------------------------------- camera
def shake(t, handheld=0.0, hits=()):
    """(right, up, roll) in degrees. handheld 0.3 calm, 1 running; hits: (time, strength 0..1.5)."""
    slow, quick = drift(t, 1.1, 3.0), drift(t, 4.3, 20.0)
    out = (slow * 0.55 + quick * 0.13) * handheld
    for at, strength in hits:
        s = t - at
        if 0 <= s < 1.5:
            fade = math.exp(-4.5 * s)
            out += drift(t, 11.0, 40.0) * (strength * 0.75 * fade)
            out.y -= strength * 1.1 * fade * math.cos(math.tau * 6 * s)  # the ground kicks the camera first
    return out


class Camera:
    """Vertical-fit camera. Shake is an angle, so it looks the same at any distance; long lenses get less."""

    def __init__(self, clip_start=0.03, clip_end=90000):
        self.o = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        self.o.data.clip_start, self.o.data.clip_end = clip_start, clip_end
        self.o.data.sensor_fit, self.o.data.sensor_height = "VERTICAL", 36
        self.o.rotation_mode = "QUATERNION"
        bpy.context.scene.collection.objects.link(self.o)
        bpy.context.scene.camera = self.o
        self.last = None

    def key(self, frame, pos, aim, lens, roll=0.0, t=None, handheld=0.0, hits=(), focus=None, fstop=2.8):
        """roll in degrees. focus: a point or a distance; leave out to keep everything sharp."""
        pos, aim, data = Vector(pos), Vector(aim), self.o.data
        q = (aim - pos).to_track_quat("-Z", "Y")
        x = y = 0.0
        if handheld or hits:
            if t is None:
                raise ValueError("Camera.key needs t for handheld or hits")
            x, y, tilt = shake(t, handheld, hits) * min(1.0, 35 / lens)
            roll += tilt
        q = q @ Quaternion((0, 1, 0), math.radians(-x)) @ Quaternion((1, 0, 0), math.radians(y)) \
            @ Quaternion((0, 0, 1), math.radians(roll))
        if self.last and self.last.dot(q) < 0:
            q.negate()  # the short way round, or motion blur smears the whole frame
        self.last = q
        self.o.location, self.o.rotation_quaternion, data.lens = pos, q, lens
        self.o.keyframe_insert("location", frame=frame)
        self.o.keyframe_insert("rotation_quaternion", frame=frame)
        data.keyframe_insert("lens", frame=frame)
        if focus is not None:
            data.dof.use_dof = True
            data.dof.aperture_fstop = fstop
            data.dof.focus_distance = focus if isinstance(focus, (int, float)) else (Vector(focus) - pos).length
            data.dof.keyframe_insert("focus_distance", frame=frame)


# ---------------------------------------------------------------- objects
def about(point, rotation):
    """Matrix that turns something about `point` in its parent's space (a hinge away from its origin)."""
    p = Vector(point)
    return Matrix.Translation(p) @ rotation.to_matrix().to_4x4() @ Matrix.Translation(-p)


def blur(shutter):
    """Motion blur; shutter in frames. Called by shotkit for "motion_blur" in project.json."""
    scene = bpy.context.scene
    scene.render.use_motion_blur = bool(shutter)
    if shutter:
        scene.render.motion_blur_shutter = float(shutter)
        scene.eevee.motion_blur_steps = 1
