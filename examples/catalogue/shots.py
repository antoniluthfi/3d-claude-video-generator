"""The approved semi-realistic assets under one light. Compare every new asset with these pictures.

    python scripts/render.py examples/catalogue --stills animals:0.3 cars:1.3 plants:2.3 small:3.3 street:4.0,4.95 ruins:5.3 reactor:6.0,6.9
"""
import math
import os
import random
import sys

sys.path.insert(0, os.environ["SKILL_SCRIPTS"])  # set by render.py
import shotkit as kit  # noqa: E402
import car  # noqa: E402
import city  # noqa: E402
import fauna  # noqa: E402
import flora  # noqa: E402
import lookbook  # noqa: E402
import realism as R  # noqa: E402
from creatures import Animal  # noqa: E402
from parts import camera, sun, times  # noqa: E402
from ruins import PowerStation, ruin  # noqa: E402
from street import Street  # noqa: E402


def animals(shot):
    shot.interior = True
    lookbook.stage()
    cast = [(Animal("wolf"), -0.55, 0.0, 60, "stand"), (Animal("bear"), 0.2, 2.9, 60, "walk"),
            (Animal("lynx"), 0.62, -0.9, 50, "stand"), (Animal("wolf", 1, 2), -0.2, -2.6, 75, "run")]
    for fr, t, k in times(shot):
        for a, x, y, rz, gait in cast:
            a.walk(fr, t, gait)
            a.look(fr, -0.5 if gait == "stand" else 0)
            kit.key_tr(a.root, fr, loc=(x, y, 0), rot=(0, 0, math.radians(rz)))
    camera(shot, lambda fr, t, k: ((0, -9, 2.6), (0, 0, 0.55), 62))


def cars(shot):
    shot.interior = True
    lookbook.stage()
    car.car((-0.4, 0, 0), math.radians(-35), "E8B21A", taxi=True)
    car.car((0.6, 5.2, 0), math.radians(200), "3B5E86")
    rust = R.mottled("rust", R.srgb("3A2014"), R.srgb("8C5A34"), 2.4, rough=0.8, bump=0.5)
    paint = R.mottled("oldpaint", R.srgb("5A3A28"), R.srgb("7C93A0"), 1.3, rough=0.55, bump=0.3)
    car.car((0.2, 10.5, 0), math.radians(-160), paint=paint, wreck=True, rust=rust)
    camera(shot, lambda fr, t, k: ((0, -11, 3.2), (0, 3.0, 0.7), 50))


def plants(shot):
    shot.interior = True
    lookbook.stage()
    rng = random.Random(2)
    for i, x in enumerate((-4, 0, 4)):
        flora.tree(x, 6 + i, 7, rng)
    flora.meadow(rng, -4, 4, -5, 9)
    camera(shot, lambda fr, t, k: ((0, -12, 2.0), (0, 5, 3.0), 36))


def small(shot):
    """Scooter, small mammal, bird and rooster from fauna.py, next to a car for size."""
    shot.interior = True
    lookbook.stage()
    car.car((0.3, 3.4, 0), math.radians(200), "3B5E86")
    fauna.bike(-0.1, 0.6, "C5282F", math.radians(-20))
    pets = [(fauna.mammal(), 0.3, (0.75, -1.0, 0.09), -50), (fauna.bird("rooster"), 0.45, (-0.75, -0.9, 0), 50),
            (fauna.bird("bird"), 0.22, (0.05, -1.5, 0), 20)]
    for fr, t, k in times(shot):
        for made, size, loc, rz in pets:
            root = made[0]
            root.scale = (size,) * 3
            kit.key_tr(root, fr, loc=loc, rot=(0, 0, math.radians(rz)))
            if len(made) == 4:
                fauna.wing_pose(made[3], fr, 0.0, 0.0)
    camera(shot, lambda fr, t, k: ((0, -6.5, 1.7), (0, 0, 0.45), 55))


def street(shot):
    """The same street from lived in to twenty years empty."""
    shot.interior = True
    s = Street()
    for fr, t, k in times(shot):
        s.age(k, fr)
    camera(shot, lambda fr, t, k: ((0, -17, 3), (0, -2, 2), 36))


def ruins(shot):
    shot.interior = True
    lookbook.stage()
    rng = random.Random(12)
    for x, y, w, h in ((-7, 22, 8, 13), (8, 26, 9, 18), (0, 44, 11, 26)):
        ruin(x, y, w, h, rng)
    city.flush()
    flora.meadow(rng, -6, 6, -4, 12)
    camera(shot, lambda fr, t, k: ((0, -9, 2), (0, 20, 8), 34))


def reactor(shot):
    shot.interior = True
    R.sky("16233C", "C9714C", 0.22)
    sun(2.6, (1.0, 0.62, 0.38), 74, -62)
    sun(0.25, (0.45, 0.55, 1.0), 80, -70, shadow=False)
    plant = PowerStation()
    for fr, t, k in times(shot):
        plant.key(fr, t, k)
    camera(shot, lambda fr, t, k: ((4, -20, 2.6), (0.3, 9, 8.2), 31))


kit.run({"animals": animals, "cars": cars, "plants": plants, "small": small, "street": street, "ruins": ruins, "reactor": reactor})
