# Checks and known traps

Each item below is something a viewer or the user actually caught, or a bug that cost a re-render. Look for them in stills, and again in the finished video.

## Arms and hands (POV)
- Wrists must be nearly straight. A sharp bend behind the hand reads as a misplaced elbow. viewer_arms.pose_arm handles this with natural=True.
- Arms come from the body: enter from the bottom corners, never end as a floating stump.
- Fingertip or palm really touches the button or grip at the moment of the action; check that exact frame.
- One contact pivot per arm, so a change of hand shape does not make the hand jump.

## Motion and variety
- `python scripts/qa.py <project>` flags shots that barely change (camera shake does not count). Look at each one; it cannot tell whether the motion that is there reads well.
- Every shot changes while it plays (action, reveal, pull-back, reaction), not only camera shake. A side view of a climb and a view over a ridge both looked frozen until wheels turned, stones rolled, the camera pulled back and the scene was uncovered.
- Neighbouring shots differ in framing. Three riding shots in a row from the same seat, with only colour and a number changing, feel like one long shot: cut to an outside view or a different angle.

- Falls, stops and impacts have a before and an after (references/motion.md), and the camera reacts to them.
- With "motion_blur" on: no streaks from objects that jump back to the start of a loop.

## Water, fire, smoke and other natural effects
- Never a flat coloured block that moves. Give it a moving surface, a visible leading edge (foam, sparks), pieces that react (floating debris, spray) and something it affects (a house going under). Water: scripts/water.py.

## Style consistency
- New assets that look different from the agreed style were the most repeated reason for revision rounds. Compare each with references/catalogue.jpg (rules in references/assets.md) before building shots with it.

## Attached parts
- Nothing floats or interpenetrates visibly: flaps, doors, wheels, handles, shoulder patches. Look from the shot's own camera and closely.
- A panel on a swept or slanted edge must rotate about **that edge** (rotate in the panel's own frame), not about a world axis, or one end lifts and the other drops. Overlap slightly into the parent so no gap shows.

## Continuity
- A value the viewer changed (dial, gauge, switch, lever, damage) stays changed in every later shot. Keep a table of state by time.
- When replacing a text object, select it by parent as well as by content; the same number often exists on another screen.
- A person moved or removed stays moved.

## Framing and reading
- The thing the narration names is visible while it is named, not hidden behind the hand.
- Captions fit the width (long words) and do not cover the action.
- Watch the finished video at the moments with a board, screen or notifications: captions must not sit on them (project.json "caption_moves").
- assemble.py printed no "plain ffmpeg captions used" warning.
- A counting number takes two lines: look at it over its shot, it must not hide what the narration names.
- Check a `--draft --guides` pass: no caption, big number or key action inside the shaded areas.

## Blender and ffmpeg
- Blender cuts material and object names at 63 characters. A cache keyed by a long name silently made tens of thousands of duplicate materials and one still took over 9 minutes: key caches by value (see city.py).
- Hundreds of objects are slow: merge still parts into one mesh per material (city.py does this, call city.flush()).
- 4.5 EEVEE Next engine id is BLENDER_EEVEE_NEXT. Integrated GPU: about 1-3 s per frame.
- Distant exteriors: set camera clip_start to about 1.0 and separate flat layers (runway paint over tarmac) by at least 0.3 m, or they flicker.
- Importing another script runs it: guard entry points with `if __name__ == "__main__"`.
- Animate visibility with hide_render keyframes; a later keyframe on a child overrides an earlier one on the parent.
- Flatten terrain under anything man-made by wrapping the height function before building the terrain.

## Characters
- Procedural capsule bodies look like mannequins; the user noticed. Use rigged CC0 game characters for any figure that is seen clearly: scripts/characters.py (where to get them, how to animate and seat them). Ask before downloading, check author and licence per model, record them in assets/.
- Imported models arrive as dark metal and vanish against a night sky: set glow, and lighten for a dark suit on a dark background.
- Look closely at feet, hands and neck on a large still, at more than one moment of the animation: in the Quaternius rig the shoes are not parented to the legs and were left behind (the user caught it). characters.py carries them along; check any new model or pose the same way.
- A crowd of only adult men gets noticed. Mix in women, children and elders (characters.py), recolor clothes so copies do not read as one person, and match skin tones deliberately.
- A new model pack may use other units, bone names or odd idle clips: render it next to an existing figure, standing, walking and posed, before using it.
- Check size against the surroundings before rendering: put a figure next to a house or tree in one still. A 115 m neighbour among 12 m houses got through every earlier check and read as a giant. To show people from far away, keep them near house size, make them many (characters.Crowd) and zoom in.
- Big enough to read: a face or a gesture needs the figure to fill roughly a fifth of the frame height at the moment it matters.
- First-person arms come from viewer_arms.py, or from hands.py (real skin, fixed pose) when the hand is close; match the sleeve colour to the character seen from outside.

## Sound
Narration on top: music about 15 dB or more below it while speaking. qa.py measures this (adjust "music_volume", then `assemble.py --audio-only`) and names the loudest stretch; then ask the user to listen. It does not measure sound effects.

## Graphics

- No explanatory text, price tag, status sign, arrow or question mark is modelled in 3D; they are project.json "graphics" (SKILL.md, "What is drawn by fframes"). A shop or brand name on a building is the exception.
- assemble.py printed no "WARNING: overlap", and sampled frames show no graphic over a face, the named object or a sign in the scene.
