"""The approved semi-realistic assets under one light. Compare every new asset with these pictures.

    python scripts/render.py examples/catalogue --stills animals:0.3 cars:1.3 plants:2.3 small:3.3 street:4.0,4.95 ruins:5.3 reactor:6.0,6.9 \\
        engine:7.3 airfield:8.3 touchdown:9.3 cumulus:10.3 \
        monument:11.3 sate:12.3 highlands:13.3 giant:14.3 cracked:15.3 planetoid:16.3 lane:17.3 \
        fish:18.3 flyers:19.3 hand:20.3 herd:21.3 \
        eruption:22.3 basin:23.3 batak:24.3 ashes:25.3 cottage:26.3 sumatra:27.3 rider:28.3 cockpit:29.3 \
        sinking:30.3 anatomy:31.3 angler:32.3 deep:33.3 seabed:34.3 survey:35.3 silt:36.6 trench:37.3
"""
import math
import os
import random
import sys

sys.path.insert(0, os.environ["SKILL_SCRIPTS"])  # set by render.py
import bpy  # noqa: E402
import shotkit as kit  # noqa: E402
import airport  # noqa: E402
import animals as small_animals  # noqa: E402
import ash  # noqa: E402
import body  # noqa: E402
import car  # noqa: E402
import city  # noqa: E402
import clouds  # noqa: E402
import cosmos  # noqa: E402
import dwellers  # noqa: E402
import fauna  # noqa: E402
import firetruck  # noqa: E402
import flora  # noqa: E402
import floor  # noqa: E402
import hands  # noqa: E402
import house  # noqa: E402
import kampung  # noqa: E402
import lake  # noqa: E402
import landmarks  # noqa: E402
import lookbook  # noqa: E402
import mood  # noqa: E402
import mosquito  # noqa: E402
import organs  # noqa: E402
import motorbike  # noqa: E402
import realism as R  # noqa: E402
import reliefmap  # noqa: E402
import sea  # noqa: E402
import terrain  # noqa: E402
from creatures import Animal  # noqa: E402
from parts import camera, lamp, sun, times  # noqa: E402
from ruins import PowerStation, ruin  # noqa: E402
from street import Street  # noqa: E402
from mathutils import Vector as V  # noqa: E402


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


def engine(shot):
    """Fire engine next to a car for size."""
    shot.interior = True
    lookbook.stage()
    truck, flash, wheels = firetruck.fire_truck((0.3, 4.5, 0), math.radians(-38))
    car.car((-1.2, -1.6, 0), math.radians(-35), "3B5E86")
    for fr, t, k in times(shot):
        flash(fr, t)
    camera(shot, lambda fr, t, k: ((1.5, -20, 3.8), (0.2, 2, 1.5), 41))


def daylight():
    R.sky("3F78B8", "C9D8E2", 0.6)
    sun(3.2, (1, .92, .8), 48, 28)


def land():
    """Dry land round the lawn."""
    R._link("land", R._mesh("land", [(-9e3, -9e3, -2), (9e3, -9e3, -2), (9e3, 9e3, -2), (-9e3, 9e3, -2)], [(0, 1, 2, 3)],
                            R.mottled("land", (.10, .085, .035), (.33, .23, .12), 0.012, bump=0)))


def airfield(shot):
    daylight()
    land()
    airport.airport(aerial=True, height=lambda x, y: -2)
    camera(shot, lambda fr, t, k: ((-160, -150, 190), (560, 60, 0), 34))


def touchdown(shot):
    """The runway from the ground: worn paving, real grass, a burst of tyre smoke."""
    daylight()
    land()
    airport.airport(height=lambda x, y: -2, town=(1,))
    airport.turf(92, 125, -45, -30.2)
    truck, flash, wheels = firetruck.fire_truck((150, -6, 0), math.radians(205))
    smoke = clouds.puff_material(0.26, 0.5, 0.1)
    rng = random.Random(5)
    ball = None
    for i in range(70):
        s = rng.uniform(0.4, 1.3)
        if not ball:
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
            ball = bpy.context.object
            ball.data.materials.append(smoke)
            ball.data.shade_smooth()
        o = R._link("puff", ball.data, None, (157 + rng.uniform(-1, 11), -3 + rng.uniform(-2.5, 2.5), s * 0.7), (0, 0, i), (s * 1.2, s, s * .8))
    for fr, t, k in times(shot):
        flash(fr, t)
    camera(shot, lambda fr, t, k: ((118, -36, 1.9), (150, -7, 2.6), 46))


def cumulus(shot):
    daylight()
    land()
    rng = random.Random(3)
    clouds.cumulus([(rng.uniform(-260, 260), 120 + i * 95, 180 + rng.uniform(0, 60), rng.uniform(30, 60)) for i in range(9)], white=0.5, glow=0.08)
    camera(shot, lambda fr, t, k: ((0, -160, 330), (0, 300, 190), 34))


def wider_ground():
    """lookbook's soil ends 100 m out; large buildings are seen from further than that."""
    R._link("wide", R._mesh("wide", [(-2e3, -2e3, -0.2), (2e3, -2e3, -0.2), (2e3, 2e3, -0.2), (-2e3, 2e3, -0.2)],
                            [(0, 1, 2, 3)], R.mottled("wide", R.srgb("4A4A32"), R.srgb("77704A"), 0.45)))


def monument(shot):
    """Monas with approved trees at its foot, for size."""
    shot.interior = True
    lookbook.stage()
    wider_ground()
    rng = random.Random(4)
    landmarks.monas()
    for _ in range(90):
        x, y = rng.uniform(-90, 90), rng.uniform(-80, 70)
        if max(abs(x), abs(y)) > 36:
            flora.far_tree(x, y, 0, rng.uniform(7, 12), rng)
    camera(shot, lambda fr, t, k: ((95, -230, 70), (0, 0, 62), 46))


def sate(shot):
    shot.interior = True
    lookbook.stage()
    wider_ground()
    rng = random.Random(6)
    landmarks.gedung_sate()
    for _ in range(160):
        a = rng.uniform(0, math.tau)
        flora.far_tree(math.cos(a) * rng.uniform(82, 100), math.sin(a) * rng.uniform(36, 55), 0, rng.uniform(7, 11), rng)
    camera(shot, lambda fr, t, k: ((90, -350, 130), (0, 0, 22), 46))


def highlands(shot):
    """The volcano basin that closes off an inland city."""
    daylight()
    R.soil(5000, "37451F", "6C7440")
    rng = random.Random(14)
    landmarks.volcano_ring(rng)
    for _ in range(2200):
        flora.far_tree(rng.uniform(-420, 420), rng.uniform(-520, 420), 0, rng.uniform(8, 14), rng)
    camera(shot, lambda fr, t, k: ((0, -700, 190), (0, 300, 100), 34))


def giant(shot):
    """The Sun (left, small) beside a red supergiant; not to scale."""
    cosmos.starfield()
    big, big_time = cosmos.star("giant", 5.0)
    little, little_time = cosmos.star("sun", 0.8, "yellow")
    big.location, little.location = (0.5, 0, -1.0), (-3.4, -3, 5.5)
    for fr, t, k in times(shot):
        cosmos.key_value(big_time, t, fr)
        cosmos.key_value(little_time, t, fr)
    camera(shot, lambda fr, t, k: ((0, -30, 0), (0, 0, 0), 55))


def cracked(shot):
    """Burning ground under the sky inside a star, with the rocket standing on it."""
    shot.interior = True
    cosmos.gas_sky(shot, dim=0.8)
    sun(2.2, (1.0, 0.55, 0.25), 55, -30)
    ground, heat, height = terrain.crust("crust", -20, 20, -8, 40, 0.09, seed=4)
    rock = R.mottled("stonerock", R.srgb("1C1210"), R.srgb("4A3026"), 3.0, 0.85, 0.6)
    terrain.stones(260, -7, 7, -5, 14, height, rock, keep=1.0)
    embers = terrain.Embers(160, -7, 7, -3, 12)
    root, flame = cosmos.rocket((1.6, 7, height(1.6, 7)), 0.6)
    flame.scale = (0, 0, 0)
    for fr, t, k in times(shot):
        cosmos.key_value(heat, 1.0, fr)
        embers.key(fr, t)
    camera(shot, lambda fr, t, k: ((0, -7, 3.4), (0, 5, 0.8), 36))


def planetoid(shot):
    shot.interior = True
    cosmos.starfield()
    sun(3.6, (1.0, 0.86, 0.68), 52, -40)
    sun(0.5, (0.6, 0.72, 1.0), 60, 55, shadow=False)
    terrain.planetoid()
    rng = random.Random(8)
    for x, y in ((-3.4, 1.5), (-2.2, 3.4), (3.6, 2.2)):
        flora.tree(x, y, rng.uniform(2.6, 3.6), rng)
    flora.meadow(rng, -4, 4, -4, 4)
    camera(shot, lambda fr, t, k: ((0, -52, 10), (0, 0, -6), 55))


def lane(shot):
    """The kampung lane, with an approved car for size."""
    shot.interior = True
    lookbook.stage()
    kampung.street(ground=0.0)
    car.car((-0.6, 4.2, 0), math.radians(8), "3B5E86")
    camera(shot, lambda fr, t, k: ((0, -8, 3.0), (0, 9, 1.6), 40))


def fish(shot):
    """Three kinds of fish and two mosquito larvae; size 1 is 1 m here, scale them down in a shot."""
    shot.interior = True
    lookbook.stage()
    school = [small_animals.Fish(1.0, kind, i) for i, kind in enumerate(list(small_animals.FISH)[:3])]  # dwellers adds two more
    larvae = [small_animals.Larva(0.8, i) for i in range(2)]
    for fr, t, k in times(shot):
        for i, f in enumerate(school):
            f.at(fr, t + i, V((0, 0, 1.45 - 0.5 * i)), math.radians(195))
        for i, one in enumerate(larvae):
            one.root.location = (i * 0.6 - 0.3, 0, 2.55)
            one.wriggle(fr, t + i)
    camera(shot, lambda fr, t, k: ((0, -4.2, 1.5), (0, 0, 1.4), 50))


def flyers(shot):
    """Bat, moth and dragonfly, each enlarged to fill the frame; not to scale with each other."""
    shot.interior = True
    lookbook.stage()
    bat, moth, fly = small_animals.Bat(0.62), small_animals.Moth(0.62), small_animals.Dragonfly(0.9)
    for fr, t, k in times(shot):
        bat.at(fr, t + 0.05, V((0, 0, 2.1)), (0.1, -0.7, -math.pi / 2 + 0.5))
        moth.at(fr, -0.02, V((0.1, 0, 1.25)), (0.5, -0.7, -math.pi / 2 + 0.5))
        fly.at(fr, t, V((0.1, 0, 0.5)), math.radians(215), -0.2)
    camera(shot, lambda fr, t, k: ((0, -4.2, 1.7), (0, 0, 1.3), 50))


def hand(shot):
    """The viewer's hand reaching for a mosquito, at real hand size (the mosquito is enlarged)."""
    shot.interior = True
    lookbook.stage()
    bug = mosquito.Mosquito(0.075)
    mine = hands.hand("point", hands.cloth("sleeve", "1A2A44", "2C4264"))
    for fr, t, k in times(shot):
        bug.at(fr, (-0.045, 0, 1.0), (0, 0, math.radians(-25)), beat=False)
        small_animals.key(mine, fr, (-0.005, 0, 1.045), (0, math.radians(22), math.radians(150)))
    lamp((-0.3, -0.4, 1.4), 1.5, (1, 0.85, 0.7), 0.3)
    camera(shot, lambda fr, t, k: ((0, -0.72, 1.16), (0.03, 0, 1.03), 50))


def herd(shot):
    """Caribou beside an approved wolf for size, with mood.depth haze behind them."""
    shot.interior = True
    lookbook.stage()
    mood.depth(9, 90, "C9C2BC", 0.6)
    near = [(small_animals.Caribou(1.0, 2), -0.1, 0.8, 40), (small_animals.Caribou(0.95, 5), -1.9, 7.0, 20), (small_animals.Caribou(1.0, 7), 1.6, 15.0, -30)]
    wolf = Animal("wolf")
    for fr, t, k in times(shot):
        for deer, x, y, rz in near:
            deer.walk(fr, t, 1.2)
            kit.key_tr(deer.root, fr, loc=(x, y, 0), rot=(0, 0, math.radians(rz)))
        wolf.walk(fr, t, "stand")
        kit.key_tr(wolf.root, fr, loc=(-0.5, -1.7, 0), rot=(0, 0, math.radians(60)))
    camera(shot, lambda fr, t, k: ((0, -9.0, 2.0), (0, 0, 1.2), 50))


def eruption(shot):
    """Ash column with its umbrella, and a cloud rolling towards the camera."""
    shot.interior = True
    lookbook.stage()
    wider_ground()
    column = ash.Column((30, 900, 0), 560, 55, ash.material("ash", "8C847E", heat=0.5))
    wall = ash.Wall(ash.material("front", "A0968C", bright=0.8), 150, 30, 60, 200)
    flakes = ash.Fall(200, (-6, -18, 0), (6, -8, 7), 0.013)
    for fr, t, k in times(shot):
        column.at(fr, t + 9)
        wall.at(fr, t, 0)
        flakes.at(fr, t)
    lean = bpy.data.objects.new("turn", None)  # the wall runs along +x: turn it towards the camera
    bpy.context.scene.collection.objects.link(lean)
    lean.rotation_euler, lean.location = (0, 0, -math.pi / 2), (0, 90, 0)
    for o, *_ in wall.items:
        o.parent = lean
    camera(shot, lambda fr, t, k: ((0, -24, 2.2), (0, 90, 34), 26))
    ash.face_camera()


def basin(shot):
    """The caldera lake from its pier."""
    shot.interior = True
    R.sky("2C6BB4", "C4DCEA", 0.75)
    sun(4.8, (1, .86, .68), 47, -118)
    sun(0.8, (.6, .75, 1), 50, 60, shadow=False)
    mood.depth(300, 7000, "A8C6DC", 0.4)
    lake.lake(random.Random(4), trees=300)
    lake.boat(2.1, 11.5, 0.12)
    camera(shot, lambda fr, t, k: ((0.1, 7.5, 2.9), (0, 40, 1.4), 26))


def batak(shot):
    """Rumah bolon with an approved car for size."""
    shot.interior = True
    lookbook.stage()
    lake.batak_house(0.6, 8, 0, 0.5)
    car.car((-1.6, -2.4, 0), math.radians(-35), "3B5E86")
    camera(shot, lambda fr, t, k: ((0, -19, 3.4), (0, 4, 3.9), 40))


def ashes(shot):
    """The village house and its yard under ash."""
    shot.interior = True
    R.sky("4A4644", "8E8278", 0.8)
    sun(1.7, (1, .86, .72), 52, -42, 6)
    sun(0.9, (.7, .76, .9), 40, 50, shadow=False)
    mood.depth(7, 30, "8A8076", 0.9)
    house.house(0, 0, 0, ashy=True)
    house.yard(random.Random(7))
    camera(shot, lambda fr, t, k: ((-1.6, -7.6, 3.4), (0, 1.0, 1.7), 24))


def cottage(shot):
    """The same house clean, with an approved scooter for size."""
    shot.interior = True
    lookbook.stage()
    house.house(0, 2, 0.12)
    motorbike.Motorbike(rider=True).ride(shot.frames[0], 0, 0.3, y=-2.2)
    camera(shot, lambda fr, t, k: ((-1.6, -8.8, 2.6), (0, 1.0, 1.5), 27))


def sumatra(shot):
    """Real relief of North Sumatra, Lake Toba at the origin."""
    shot.interior = True
    R.sky("2C5C94", "B8CCD8", 0.5)
    sun(3.6, (1, .92, .82), 58, -70)
    sun(0.7, (.55, .68, 1), 45, 60, shadow=False)
    mood.depth(230, 900, "A8B8C4", 0.5)
    reliefmap.Map()
    cam, key = kit.make_camera(1.0)
    for fr, t, k in times(shot):
        key(fr, (130, -242, 240), (4, 4, 0), 30)


def rider(shot):
    """Scooter with its rider next to an approved car."""
    shot.interior = True
    lookbook.stage()
    car.car((0.3, 3.4, 0), math.radians(200), "3B5E86")
    bike = motorbike.Motorbike(rider=True)
    bike.ride(shot.frames[0], 0, 0, 30, y=0)
    bike.root.rotation_euler = (0, 0, math.radians(-50))
    bike.root.keyframe_insert("rotation_euler", frame=shot.frames[0])
    camera(shot, lambda fr, t, k: ((0, -6.5, 1.7), (0, 0, 0.85), 50))


def cockpit(shot):
    """What the rider sees: arms, dial, mirrors."""
    shot.interior = True
    lookbook.stage()
    motorbike.Motorbike().ride(shot.frames[0], 0, 0, 42, y=0)
    camera(shot, lambda fr, t, k: ((-0.25, 0, 1.66), (6, 0.15, 0.95), 16.5))


def water(depth, sunlight=1.0, lamp_at=(-1.5, -2.5, 2.5), energy=60, haze=.5):
    """The sea at one depth (0 surface, 1 = 200 m, 2 = no daylight) with a soft lamp from the front."""
    s = sea.Sea()
    s.at(1, depth, haze, sunlight)
    li = lamp(lamp_at, energy, (.75, .92, 1), 1.2, "AREA")
    li.data.size = 1.2
    li.rotation_euler = (-V(lamp_at)).to_track_quat("-Z", "Y").to_euler()
    return s


def sinking(shot):
    """The person seen from outside, sinking under the surface with bubbles and sunbeams."""
    shot.interior = True
    water(.15)
    top, you, bubbles = sea.Surface(2.2), body.Body(), sea.Bubbles(60, 5, .006, .03)
    sea.shafts([(-1.2, 1.5, 1.2), (.6, 2.5, 1.8), (1.8, 3, 1)], 2, -5, 1.2)
    for fr, t, k in times(shot):
        top.at(fr, t)
        you.sink(fr, t + 2, (0, 0, 0), (-45, 10, 150))
        bubbles.at(fr, t, lambda b: (0, 0, .5), -2, 2.2, .8, .2)
    camera(shot, lambda fr, t, k: ((0, -3.6, -.9), (0, 0, .1), 36))
    sea.submerge()


def anatomy(shot):
    """Ribs, windpipe and lungs in an opening of the shirt."""
    shot.interior = True
    water(.3)
    you = body.Body()
    window = organs.Window(you)
    lamp((-.25, -1.1, .5), 7, (1, .95, .9), .5)
    for fr, t, k in times(shot):
        you.sink(fr, t, (0, 0, 0), (-14, 0, 180))
        window.at(fr, 0, t)
    camera(shot, lambda fr, t, k: ((-.2, -1.7, .05), (0, 0, .25), 45))
    sea.submerge()


def angler(shot):
    shot.interior = True
    water(2, 1, (-1.2, -2.2, 1.6), 40)
    fish_ = dwellers.Angler(1.0)
    for fr, t, k in times(shot):
        fish_.at(fr, t, (0, 0, 0), math.radians(-60), gape=.45, power=14)
    camera(shot, lambda fr, t, k: ((0, -2.5, .15), (0, 0, .05), 42))
    sea.submerge()


def deep(shot):
    """Jellyfish, snailfish, lanternfish and two amphipods; each enlarged, not to scale with each other."""
    shot.interior = True
    water(1.7, 1, energy=90)
    snail, lantern, jelly = dwellers.Snailfish(1.0), dwellers.lanternfish(.7), dwellers.Jelly(.45)
    pods = [dwellers.Amphipod(.5, i) for i in range(2)]
    for fr, t, k in times(shot):
        snail.at(fr, t, (0, 0, .35), math.radians(200))
        lantern.at(fr, t, (.1, 0, -.15), math.radians(195))
        jelly.at(fr, t, (.1, .3, 1.05))
        for i, one in enumerate(pods):
            one.at(fr, t, (-.3 + .6 * i, 0, -.6), 0 if i else 3.6)
    camera(shot, lambda fr, t, k: ((0, -2.9, .1), (0, 0, .1), 42))
    sea.submerge()


def seabed(shot):
    """Mud with stones and burrows, a plastic bag and a sea cucumber."""
    shot.interior = True
    water(2, 1, (-1.2, -1.2, 2.2))
    height, bag = floor.mud(), floor.Bag(1.0)
    dwellers.cucumber((-.45, .35, height(-.45, .35)), .28, .5)
    for fr, t, k in times(shot):
        bag.at(fr, t, (.1, 0, height(.1, 0) + .05), (.15, .1, .4))
    camera(shot, lambda fr, t, k: ((0, -1.9, .75), (0, .1, .2), 36))
    sea.submerge()


def survey(shot):
    """The survey robot above the mud."""
    shot.interior = True
    water(2, 1, (-2, -3, 3))
    floor.mud(stones=30)
    robot = floor.Robot()
    for fr, t, k in times(shot):
        robot.at(fr, (0, 0, .9), (0, 0, -.9))
    camera(shot, lambda fr, t, k: ((.3, -5.2, 1.3), (.1, 0, .85), 40))
    sea.submerge()


def silt(shot):
    """Feet landing in the mud: a simulated cloud, drawn as a real volume."""
    shot.interior = True
    water(2, 1, (-1.5, -2.5, 2.5), 90)
    height, you = floor.mud(), body.Body()
    plume = floor.Plume(shot.frames[0])
    for fr, t, k in times(shot):
        you.cloth(fr, t)
        you.pose(fr, (0, 0, height(0, 0) + .955), (0, 0, 180), arm_l=(-20, -18, 0), arm_r=(-14, 20, 0))
        plume.at(fr, t, 0, height)
    camera(shot, lambda fr, t, k: ((-.5, -3.2, .75), (0, 0, .62), 36))
    sea.submerge()


def trench(shot):
    """The trench cut open with the eroded 8.8 km mountain in it; 1 unit = 1 km."""
    shot.interior = True
    water(.3, 1.5, haze=.16)
    floor.outside()
    floor.trench()
    floor.everest().location = (0, 4.2, -10.95)
    camera(shot, lambda fr, t, k: ((-5, -27, 1.5), (0, 4, -5.2), 32))
    sea.submerge()


kit.run({"animals": animals, "cars": cars, "plants": plants, "small": small, "street": street, "ruins": ruins, "reactor": reactor,
         "engine": engine, "airfield": airfield, "touchdown": touchdown, "cumulus": cumulus,
         "monument": monument, "sate": sate, "highlands": highlands,
         "giant": giant, "cracked": cracked, "planetoid": planetoid, "lane": lane,
         "fish": fish, "flyers": flyers, "hand": hand, "herd": herd,
         "eruption": eruption, "basin": basin, "batak": batak, "ashes": ashes, "cottage": cottage,
         "sumatra": sumatra, "rider": rider, "cockpit": cockpit,
         "sinking": sinking, "anatomy": anatomy, "angler": angler, "deep": deep, "seabed": seabed, "survey": survey,
         "silt": silt, "trench": trench})
