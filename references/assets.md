# Semi-realistic asset library and style rules

Users kept sending videos back because newly modelled assets did not match the semi-realistic look agreed in earlier videos. So: use an approved asset first, and compare every new one with the approved set **before** it goes into a shot.

Look at `references/catalogue.jpg` before modelling. It shows the approved set (left to right: animals, cars, plants, small things; street when lived in, the same street after 20 years, ruins, reactor, fire engine, airport from the air and from the runway edge, clouds, Monas, Gedung Sate, volcano basin; a red supergiant beside the Sun, cracked burning ground with the rocket, a small planet, the kampung lane; fish and mosquito larvae, bat with moth and dragonfly, the viewer's hand with a mosquito, caribou with a wolf in haze; volcanic ash, the caldera lake, a Batak house, a village house under ash and clean, North Sumatra from the air, a scooter rider seen from outside and through their own eyes; a person sinking, the lungs, an anglerfish, jellyfish with snailfish, lanternfish and amphipods, a plastic bag on the sea bed, a survey robot, feet landing in mud, a trench with Everest in it). `examples/catalogue/shots.py` builds it and is also the shortest usage example of each asset.

## Approved assets

| Need | Use |
|---|---|
| wolf, bear, lynx that stand, walk, run, look | `creatures.Animal(kind, size, seed)` |
| caribou with antlers | `animals.Caribou(size, seed)`, then `.walk(frame, t, speed)`, `.look` |
| fish (mosquitofish, rasbora, barb), mosquito larvae | `animals.Fish(size, kind, seed)`, `animals.Larva(size, seed)` |
| bat, moth, dragonfly | `animals.Bat(size)` (`fur=False` for the background), `animals.Moth`, `animals.Dragonfly` |
| mosquito, six colourings | `mosquito.Mosquito(size, seed, mosquito.SPECIES[i])` |
| the viewer's hand close up, pointing or gripping | `hands.hand("point" or "grip", hands.cloth(name, a, b))` |
| depth haze, sunbeams in water or dust | `mood.depth(start, length, colour, most)`, `mood.shafts(...)` |
| car, taxi, abandoned wreck | `car.car(loc, rz, colour, taxi=, wreck=, lights=)` |
| tree, grass, meadow (all can grow by scaling the returned root) | `flora.tree`, `flora.grass`, `flora.meadow` |
| street with houses, ageing from lived in to overgrown | `street.Street(lit=)`, then `.age(u, frame)` |
| crumbling concrete blocks | `ruins.ruin(x, y, w, h, rng)`, then `city.flush()` |
| nuclear plant with a dome that melts through | `ruins.PowerStation()`, then `.key(frame, t, heat)` |
| scooter with rider, small mammal, birds | `fauna.py` |
| rock, mountain, sky, soil, pine, palm, ferns, smoke, meteor | `realism.py` |
| airport with terminal, tower, vehicles, trees and town, from the air or the ground | `airport.airport(aerial=, finish=, height=, aircraft=)`, `airport.turf` |
| fire engine with flashing lamps and turning wheels | `firetruck.fire_truck(loc, rz, text=)` |
| running firefighters, far away only | `firetruck.crew(paths, shot)` |
| clouds beside or below the camera, tyre smoke, dust | `clouds.cumulus(places)`, `clouds.puff_material(alpha)` |
| hundreds of trees in the distance | `flora.far_tree(x, y, z, h, rng)` |
| flood wave | `water.Flood` |
| Jakarta: the National Monument (132 m) | `landmarks.monas(x, y, z, scale)` |
| Bandung: Gedung Sate | `landmarks.gedung_sate(x, y, rz)` |
| forested volcanoes, a highland basin | `landmarks.volcano(x, y, h, w, rng)`, `landmarks.volcano_ring(rng, radius)` |
| surfaces that get dirty and mossy, boxes, lathes, lamps, text | `parts.py` |
| a giant boiling star, the Sun, stars in space | `cosmos.star(name, radius, "red" or "yellow")`, `cosmos.starfield()` |
| the sky seen from inside a star, gas rushing past | `cosmos.gas_sky(shot)`, `cosmos.Streaks` |
| stubby rocket with a flame; see-through light and flashes | `cosmos.rocket(loc, size)`, `cosmos.glow` |
| ground broken into plates, glowing cracks, craters, loose stones, sparks | `terrain.crust` (`hot=0` for cold ground), `terrain.stones`, `terrain.Embers` |
| a small round world in space | `terrain.planetoid(radius, sink)` |
| a kampung lane with tiled roofs, windows, poles and wires | `kampung.street(ground)` |
| volcanic ash: eruption column, rolling cloud, dust bursts, falling flakes; also steam and mist | `ash.Column`, `ash.Wall`, `ash.burst`, `ash.Fall`, `ash.dust_cloud`, and always `ash.face_camera()` last |
| one village house seen close, clean or under ash, with an ash-covered yard | `house.house(x, y, rz, ashy=)`, `house.yard(rng)` |
| Batak house (rumah bolon), slim lake boat | `lake.batak_house(x, y, z, rz)`, `lake.boat` |
| Lake Toba with its caldera walls, Samosir and a pier | `lake.lake(rng)`, `lake.water()` |
| North Sumatra from the air, real relief; other regions after `satmap.py` | `reliefmap.Map()` |
| under water at any depth: colours, haze, surface from below, bubbles, drifting specks, sunbeams | `sea.Sea().at(frame, depth)`, `sea.Surface`, `sea.Bubbles`, `sea.Snow`, `sea.shafts`, and always `sea.submerge()` last |
| a person seen from outside, sinking or standing, in cotton shirt and jeans that move | `body.Body()`, then `.sink(...)` or `.pose(...)` with `.cloth(...)` |
| the viewer's open hands, bare forearms | `body.open_hand(side, curl)` (`side` -1 right, 1 left) |
| ribs, spine, windpipe and shrinking lungs inside that person | `organs.Window(you)`, then `.at(frame, squeeze)` |
| anglerfish, snailfish, lanternfish, glowing jellyfish, siphonophore, amphipod, sea cucumber | `dwellers.Angler`, `.Snailfish`, `.lanternfish`, `.Jelly`, `.colony`, `.Amphipod`, `.cucumber`; a silver school fish is `animals.Fish(1, "scad")` after importing `dwellers` |
| sea bed with stones, burrows and tracks | `floor.mud()`, which returns the height function |
| mud or dust kicked up, a real volume from a fluid simulation | `floor.Plume(start_frame)`, then `.at(...)` for the crumbs |
| thin plastic carrier bag, survey robot with lamps | `floor.Bag()`, `floor.Robot()` |
| a deep-sea trench cut open, Mount Everest (1 unit = 1 km) | `floor.outside()`, `floor.trench()`, `floor.everest()` |
| a person riding a scooter, or the viewer riding it | `motorbike.Motorbike(rider=True or False)`, then `.ride(frame, t, x, speed)` |

`city.py` and `characters.py` are simpler in style: `city.tree`, `city.motorbike` and `city.person` are for far away or toy-like videos. In semi-realistic shots use `flora.tree`, `car.car` and `fauna.bike`.

A new animal of a similar build is a new entry in `creatures.KINDS` plus its colours in `_colour`, not a new module. Fish, insects and other small animals are built with the tools in `animals.py` (`Build`, `painted`, `scaly`, `rayed`, `membrane`). Start at that level: users sent back animals made of plain sheets and ellipsoids.

## Style rules

1. **One continuous form.** Bodies are lofts fused into one mesh, never balls and capsules pushed into each other.
2. **No perfect surface.** Colour varies between two related tones (`realism.mottled`, `parts.aging`), with a fine bump. `parts.flat` is only for glass, lamps, ink, rubber and tiny parts.
3. **Muted colour.** Natural things use low saturation. One strong accent per shot at most (the red scooter, the yellow taxi).
4. **Real size in metres**: car 4.4 m long, door 2.1 m, wolf 0.65 m at the shoulder, storey 3 m. Put it next to an approved asset to check.
5. **Three levels of detail**: silhouette, parts (frames, seams, pipes, handles), surface (wear, blades, fur). Something that fills more than a third of the frame needs all three.
6. **No bare edges.** Ground reaches past the frame, buildings have something behind them, plants hide where things meet the ground.
7. **Many small parts for soft things.** Foliage, grass and fur are thousands of thin pieces with rounded shading, not textured balls or flat cards.
8. **Light**: a warm low sun plus a weak cool fill without shadow, `shot.interior = True` for raytracing and filmic colour.

9. **Dark is not black.** Deep water, night and caves keep a deep blue or other tone in which shapes can be read; a black scene was sent back.
10. **Simulate cloth, erode mountains.** Clothes drawn by hand looked inflated, and cones with noise looked fake. `sea_bake.py` (Blender cloth and fluid) and `erode.py` (rivers and landslides, numpy) save results to `assets/sea`, so shots stay fast. Copy their method for other clothes or mountains.

## Adding a new asset

1. Check the table; adapt an approved asset if one is close.
2. If not, model it in the project and render an asset sheet, a small folder in the project with its own project.json (`"script": "../lookbook_new.py"`):

   ```python
   shot.interior = True
   lookbook.stage()                         # the same light as the catalogue
   car.car((2.5, 3, 0), 0.6)                # an approved neighbour, for size and finish
   my_new_thing((0, 0, 0))
   ```

3. Compare the still with `references/catalogue.jpg` against the rules above. For animals look at the face, feet and joints up close, standing and moving. Fix it here, not in the shot.
4. Show the user the sheet when an asset is central to the story.
5. After the user approves the finished video, offer to move the new asset into scripts/, add it to examples/catalogue and this table, and render a new catalogue.jpg.

## Known limits

- `firetruck.crew` are recoloured game characters: the helmet is yellow hair and one model wears shorts. Use them from about 40 m away.
- `airport` brings no aircraft (pass your own with `aircraft=`) and no ground beyond the lawn. Use `aerial=True` from the air, or the painted lines flicker.
- `clouds`: touching or near clouds show their balls, and a strong sun burns them out (lower `white` and `glow`).
- The faces of the `creatures` animals, the caribou included, are stylised, and ears and muzzle look simple when they fill the frame: keep them at mid distance. Fish, insects and the bat hold up close.
- `hands.hand` has two fixed poses and no bending fingers. The mosquito, fish and insects are made at size 1: scale them for the shot.
- `mood.depth` replaces the compositor nodes and tints the sky too. Too much of it hides the subject: check a still before using more than 0.55 in air.
- Transparent fins and wings need the DITHERED surface method; with BLENDED they vanished against water.
- `cosmos.star` reads as a star only when the whole disc and its rim are in frame; closer it is just orange texture. Key its time value, or the surface is frozen.
- `terrain.crust`: the heat value is 0 until keyed, so the cracks stay dark. Fine steps over a large area are slow; use the returned height function to stand things on it.
- `kampung.street` is meant to be seen from the front (from -Y), at window or street distance; the backs of the houses are plain.
- `ash` cards are flat pictures with fixed light: they ignore the lamps (dim them with `ash.level`), cast no shadow, and show it when the camera flies through them. Keep `heat` under about 0.6, or the ash looks like lava.
- `house`: use clean or ashy houses in one shot, not both. Only the front is detailed.
- `lake.lake` is built round its pier at the origin, at a tenth of the real length. Batak houses hold up from about 10 m away.
- `reliefmap` is for heights above about 100 km; its colours are an illustration, and ETOPO must be credited.
- `sea.submerge()` fades every material into the water, so call it after everything is built. Glowing things that must stay bright need a material name starting with one of `sea.DRY`, such as `nofog_`.
- `body.Body` is for views from behind, above, below or some metres away: the face is only a simple shape. Its colours are arguments; another cut of clothes needs a new `sea_bake.py` run.
- `floor.Plume` needs its camera within `reach` metres (7 by default), lasts 96 frames and is slow: a shot with two of them took 46 minutes for 154 frames on the laptop.
- `dwellers` and `floor.Robot` are made for the dark: check them before using them in daylight.
- `floor.trench` and `floor.everest` are illustrations for the cut view from the front: heights and depths are to scale, the trench slopes are steepened.
- `motorbike`: the kickstand stays down, the wheels do not visibly turn and the dial always says gear 2. Keep the rider's shots short or at mid distance; the face is always behind the visor.
- `Street` builds thousands of objects: the first frame takes long, later ones are normal.
- `PowerStation` and `Street` are built round the origin. To use one beside another set, parent its parentless objects to an empty and move that.

## Phone in the hand

`phone.phone()` (rounded body) with `phone.holding_hand(p)`: use this pair whenever the viewer holds their own phone. A blocky hand with a square-cornered phone was sent back.
