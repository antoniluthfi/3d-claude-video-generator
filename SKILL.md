---
name: 3d-claude-video-generator
description: Produce vertical 3D "what if" short videos (TikTok/Reels/Shorts) with Blender - script, storyboard, Indonesian or English narration, 3D shots, captions, original music and sound effects. Use this whenever the user wants to make a content video, an explainer short, a "kalau ... apa yang terjadi" / "what happens if" video, a POV survival scenario, or asks for a video like a viral 3D reference, even if they only give a topic or a reference clip.
---

# 3D "what if" short videos

Turns a topic into a 9:16 video (720x1280, 30 fps, about 60 s) built from code: Blender renders the pictures, fframes adds animated captions and big numbers, ffmpeg mixes the sound. Talk to the user in their language.

## What to promise

Good at: vehicles, rooms, machines, landscapes, planet-scale ideas, first-person hands. Stylised 3D, not photorealistic. Weak at: expressive faces and realistic humans; game-style characters with built-in walk, run and wave are available (see "Characters" in references/checklist.md). Every new topic needs new shot animation and usually some new 3D models; the approved assets in references/assets.md are reused. Say this up front when a topic leans on the weak side.

Full render on a laptop with integrated graphics: about 25 minutes for a 50 s planet-and-road video, about 1 hour for a 62 s cockpit video, 1 to 1.5 hours for a 58 s video full of detailed city streets; a draft takes about 6 minutes (longer for city scenes). Two render.py runs at once with different shot ids worked well on that laptop: 81 minutes for a 62 s semi-realistic video whose shots add up to 157. Heavy shots (thousands of objects such as foam) take longer, rain or fog shots take about twice as long per frame, and revision rounds come on top.

## Setup

Run `python scripts/tools.py` first: it shows which Blender, ffmpeg and font were found. Script paths in this file are relative to this skill's folder.

- Blender 4.5 LTS (the shot scripts use its EEVEE Next engine; 5.x is untested). ffmpeg (ffprobe is not needed: use `ffmpeg -i`).
- fframes for the text layer (the default): Rust, plus on Windows the MSVC build tools, LLVM and an unpacked FFmpeg 9 `win64-gpl-shared` build in `C:\tools` or `D:\tools` (from https://github.com/BtbN/FFmpeg-Builds/releases). `python scripts/overlay.py` compiles it once (about 2 minutes) and names what is missing. Without it assemble.py prints a WARNING and draws plain, unanimated text with ffmpeg: pass that warning on to the user.
- Python 3 with numpy (for synth.py) and Pillow (for ui.py).
- If something is not found, set the `BLENDER` / `FFMPEG` environment variables or `blender` / `ffmpeg` in project.json. Ask the user before installing or downloading anything.
- Narration: either ElevenLabs (ask the user where their .env is; see .env.example) or the user's own recording (`--audio`). Never print or copy .env contents: commented lines can hold old keys, so do not dump the file even masked. Each ElevenLabs recording spends credits, so record once.

## Project layout

One folder per video, named after its title in lowercase with hyphens (`kalau-bumi-bentuknya-kotak/`); the finished file takes the same name. Do not put two videos' files side by side or leave scripts loose in the parent folder.

```
<project>/
  project.json    shots, timings, settings
  storyboard.md   narration lines start with ">"; then the shot table
  sources.md      agreed references and where each claim comes from
  calc.py         own calculations, if any
  shots.py        Blender scenes (import the skill's helpers via os.environ["SKILL_SCRIPTS"], see examples/hello)
  cues.py         writes audio/music.wav and audio/sfx.wav with synth.py
  assets/  audio/  frames/  stills/
  output/         <folder name>.mp4, cover.jpg, upload.md
```

project.json:

```json
{"fps": 30, "end": 62.2, "spoken": {"AP1": "A-P satu"},
 "shots": [{"id": "1", "start": 0.0, "end": 3.8, "interior": true}],
 "overlays": [{"text": "100", "start": 48.3, "end": 49.3}]}
```

Text layer: captions highlight each word as it is spoken. An overlay with one number counts up to it and puts the rest underneath ("±50 JUTA LITER"); ranges and years are not counted. Per overlay, `"count": false` and `"stack": false` turn that off. Use fframes for more than captions in every video: plan infographics in the storyboard and list them in project.json "graphics" (they need fframes; the ffmpeg fallback leaves them out). Kinds: "tag" (title: a place or context pill), "bars" (title, items of label/value/text, compared), "people" (title, total, marked, note), "measure" (title, value, unit, width in px, grow seconds: a dimension line that travels across the thing while the number counts; hold the camera still, put y 200 px above the line's height and let the number finish as the narrator says it; with "vertical": true it runs downwards from y, width is then its height, and the number stands to its right), "stamp" (title: one loud word or sign; x 0-1, size in px, tilt in degrees; several at different x and y for "everywhere"), "share" (title, one item of value 0-100 and text: its part of a whole), "trend" (title, direction 1 or -1, note; mark it as an illustration when it shows no data), "gauge" (title, unit, from, value, grow seconds: an instrument with a scrolling ruler whose reading runs from one value to the next, for depth, height or speed). Each takes start, end and y (top, default 0.15); check their numbers like narration, and check the draft that none hides a face or the thing being named. fframes only draws this 2D layer: better 3D motion still has to come from shots.py. 
**What is drawn by fframes, not in 3D.** Anything the viewer reads or reads as a symbol: status and price signs ("CLOSED", "SOLD OUT", "FOR SALE"), price tags, up and down arrows, question marks, counters, percentages, comparisons, charts, place and time labels. 3D text is only for a name painted on a building or object that belongs to the scenery (a shop name), and 3D boards, arrows and floating letters put there to explain something are not allowed: they move with the camera, cover the subject and collide with each other. Plan these as project.json "graphics" in the storyboard, one message at a time, above the captions; move or retime whatever assemble.py reports as "WARNING: overlap", then check sampled frames that no graphic hides a face or the thing being named (the script cannot see the 3D picture).

For a chart or map that the overlays cannot express, extend overlay/src/main.rs with a new reusable overlay kind, not with one video's content.

## Workflow

Stop for the user's approval after steps 2, 3, 4, 6, 8 and 9; changing a script, style or motion is cheap there and expensive after a full render.

1. **Understand the reference**, if given: sample frames into a contact sheet (`ffmpeg -vf "fps=1,scale=270:480,tile=8x5"`), read the burned-in captions, note cut rhythm and structure. Treat it as inspiration only: own characters, brand names, script and jokes.
2. **Ask which sources to use before writing anything**, following references/sources.md. Do not draft the script from memory while waiting. Record the agreed sources in <project>/sources.md.
3. **Write script and storyboard** following references/script.md: read the performance log first (references/performance.md), offer three hooks, and run its "Before showing the script" check before asking for approval. Every factual claim and number in the narration must trace to sources.md: a source you actually read, your own calculation (state the assumptions), or a marked story device. Add an accuracy note saying which is which. For every shot, write what changes on screen while it plays.
4. **Check the claims** before spending anything on narration, following "Claim check before recording" in references/sources.md: every number in a table with its assumption and what changes if it is wrong, approved by the user. `python scripts/claims.py <project>` must pass.
5. **Record** (`python scripts/voice.py <project> --env <file>`, `--dry` first; or `--audio <recording>` for the user's own voice), then **tighten** (`python scripts/retime.py <project>`). Lock every shot's start and end to the printed sentence timings and words_final.json, so actions land on the words that name them.
6. **Set the style** before modelling anything, following references/style.md. Semi-realistic is the default: do not ask which style, say in a few lines how it will look for this topic (mood, palette, detail, time and weather per shot) and offer another style only when the user asks or the content calls for it. Record it in project.json and build one test shot in that look for approval before the rest.
7. **Build shots** in shots.py, one builder per shot id (see the docstring in scripts/shotkit.py). Read references/motion.md first and move things with scripts/motion.py (springs, wind-up, impacts, a camera that chases and shakes, motion blur): shots that only use kit.ease look weightless. For a semi-realistic video read references/assets.md and look at references/catalogue.jpg first: use the approved assets, and put any new one on an asset sheet next to them before it goes into a shot. Model procedurally; alternate close-up action with wide consequence; change shot every 2-5 s. Reuse the ready-made pieces before modelling your own: scripts/creatures.py (wolf, bear, lynx, caribou body), scripts/animals.py (fish, mosquito larvae, bat, moth, dragonfly, caribou with antlers), scripts/mosquito.py (mosquitoes), scripts/hands.py (the viewer's hand close up, woven cloth), scripts/mood.py (depth haze, sunbeams), scripts/car.py (car, taxi, wreck), scripts/flora.py (trees, grass, meadow), scripts/street.py (a street that ages over 20 years), scripts/ruins.py (ruined blocks, nuclear plant), scripts/airport.py (runway, terminal, apron, town), scripts/firetruck.py (fire engine and crew), scripts/clouds.py (heaped clouds, tyre smoke), scripts/cosmos.py (giant star and Sun, star field, sky inside a star, rocket), scripts/terrain.py (cracked ground with glowing cracks, stones, embers, a small planet), scripts/kampung.py (a lane of houses with tiled roofs, poles and wires), scripts/ash.py (volcanic ash, dust, steam), scripts/house.py (a village house up close, clean or under ash), scripts/lake.py (Lake Toba, Batak houses, boats, a pier), scripts/reliefmap.py (North Sumatra from the air), scripts/motorbike.py (a scooter with its rider, or ridden by the viewer), scripts/sea.py (under water at any depth, with surface, bubbles and sunbeams), scripts/body.py (a person in simulated wet clothes, an open hand), scripts/organs.py (ribs and lungs in an opening of the shirt), scripts/dwellers.py (deep-sea animals), scripts/floor.py (sea bed, plastic bag, survey robot, mud cloud, a trench cut open, Everest), scripts/landmarks.py (Monas, Gedung Sate, forested volcanoes), scripts/parts.py (camera, lights, ageing surfaces, basic shapes), scripts/realism.py (semi-realistic rock, terrain, plants, sky, meteor, planet air, smoke), scripts/dino.py (animated dinosaurs, toy or scaly), scripts/fauna.py (furry small mammal, feathered birds and rooster, detailed scooter with rider), scripts/earth.py (real world map on a ball or cube) scripts/water.py (flood wave with foam, debris and spray) scripts/characters.py (rigged game-style people: walk, wave, sit on a bike; men, women, child and elderly presets, and a Crowd that waves and gives up), scripts/island.py (a small inhabited island seen from above: fields, sea with shallows, villages, boats, clouds), scripts/city.py (buildings with windows and shopfronts, houses, trees, poles, wires, motorbikes, small crowd figures) and scripts/ui.py with scripts/phone.py (a phone showing a chat app, photo feed, call, payment and notifications; phone.holding_hand(p) is the first-person hand holding it). Explanatory signs, tags, arrows and labels are fframes graphics, not 3D objects (see "What is drawn by fframes" above). Phone screens and streets must look like the real thing from the first stills: plain boxes and blank screens were sent back both times.
8. **Prove the look with stills**: `python scripts/render.py <project> --stills 1:0.5 2:4.2,5.9`, open contact.jpg, fix, repeat. The times are seconds from the start of the video, not of the shot. Stills cannot show motion, so also check each shot at two or three times and confirm that something other than camera shake differs between them. Show the user a few shots.
9. **Draft the whole video** before any full render: write cues.py (step 10), then `python scripts/render.py <project> --draft` and `python scripts/assemble.py <project> --draft`. Run `python scripts/qa.py <project> --draft` and deal with what it flags, then send the user output/draft.mp4 to watch: motion, pacing, cut timing and sound problems surface here instead of after an hour of rendering. It is half size, 15 fps and without raytracing, so judge lighting and fine detail from the stills.
10. **Sound**: cues.py builds music that follows the story beats plus sound effects on actions, with the named effects in scripts/synth.py. Music ducks under narration automatically.
11. **Render** `python scripts/render.py <project> [ids]` in the background (each shot is its own Blender process), then **assemble** `python scripts/assemble.py <project>`. Sound-only changes: add `--audio-only`, no frames needed.
12. **Verify** with `python scripts/qa.py <project>` and against references/checklist.md, then report what you checked and what you could not (you cannot hear audio or watch motion; say so and ask the user to watch it).
13. **Upload kit**, following references/upload.md: titles, caption, hashtags, description with sources, cover image. Then add the video to the performance log (references/performance.md).

Keep frames/ while the picture may still change (about 1.3 MB per frame). Once the user is happy, run `python scripts/clean.py <project>` to show what can go, and add `--yes` only after they agree.
