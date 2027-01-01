# Style brief (before modelling)

## Default: semi-realistic, fitted to the content
Use semi-realistic unless the user asks for something else. It means the six techniques of the reference the user chose, each only where the content allows:

| Technique | When |
|---|---|
| Dense instanced detail: thousands of small things (grass, stones, cables, windows, clutter) | every scenery shot; no bare planes or plain boxes |
| Textured, worn surfaces: brick, rust, scratches, cracks (scripts/realism.py, scripts/parts.py) | every surface near the camera |
| Glow from lamps, signs, windows, fire, magma | wherever something in the scene really gives light (bloom is automatic) |
| Colour grading | every shot (automatic) |
| Wet mirror ground | only rain, or a night scene that calls for it |
| Visible light beams and haze | only rain, fog, dust or smoke that the scene has |

The context decides time, weather and palette: a clear day stays clear, space has no haze, and the look never turns every video into a rainy night.

Change style only when the user asks, or when the content is itself flat (diagrams, maps, phone screens: "cinematic": false on those shots). A topic that would read better as toy-like (light, childish, comic): say so once with the reason and let the user choose.

## What to state
State these in a few lines and record them; when the user asks for alternatives, offer 2-3 directions that differ in mood, not just colour, each with:

- **Mood** in one phrase, and why it suits the topic.
- **Rendering look**: e.g. clean toy-like, natural daylight, night with hard practical lights, underwater haze.
- **Palette**: 3-4 hex colours, each with its job (main object, environment, danger, highlight).
- **Text**: caption font (a file that exists on this machine, checked before offering it), caption colour, highlight colour for big numbers and for the word being spoken.
- **Sound**: music feel and two signature effects.

Record the choice in project.json; assemble.py reads it. Leave "font" out to get Impact or the closest bold font on that machine, or give a path to a .ttf:

```json
"style": {"caption_size": 52, "caption_y": 0.6,
          "caption_color": "white", "highlight": "0xFFD21E"}
```

Optional: "caption_active" gives the spoken word its own colour; "renderer": "ffmpeg" switches to plain text without animation.

Use the palette and look in shots.py. The default that worked for the first video: clean stylised daylight, white Impact captions with black outline, yellow big numbers.

## Toy or semi-realistic

State which one each direction is; it decides how much modelling the video needs.

- **Toy-like**: flat colours, simple shapes, standard view. Fast to build and render; suits explainers, streets, phones.
- **Semi-realistic**: the approved assets and style rules in references/assets.md, scripts/realism.py textures, plants, terrain and sky, scaly dinosaurs from scripts/dino.py, raytracing and filmic colour (shot.interior = True, outdoors too). Suits disasters, space, nature, prehistory. Renders slower.

Mixing a toy object into a semi-realistic set stands out, so check them side by side in the test shot.

## Weather and time (the finishing look)

shotkit puts scripts/cinematic.py on every shot. Decide weather and time for each shot together with the script, show them in the storyboard's shot table, and set them in project.json, per video and/or per shot (the shot wins):

```json
{"time": "day", "shots": [{"id": "7", "start": 20.8, "end": 24.5, "time": "dusk", "weather": "rain"},
                          {"id": "8", "start": 24.5, "end": 27.3, "indoor": true}]}
```

| Key | Values | What it adds |
|---|---|---|
| (always) | | colour grade, bloom, light wear on still surfaces |
| "time" | "day" (default), "dusk", "night" | dusk and night: a soft sheen on dry ground, warmer grade |
| "weather" | "clear" (default), "rain", "fog" | rain: puddles, falling rain, haze, darker sky. fog: haze only |
| "indoor" | true | rooms, cockpits, cabins: no rain, puddles or haze |
| "cinematic" | false | leaves the shot as built: diagrams, maps, flat explainers, phone screens |

- A clear day gets no haze, rain or wet ground.
- Add rain only when the story or mood calls for it, and ask when unsure. It changes what the video says about the scene: nobody's claim or joke may depend on a dry day.
- Do not put "rain" at the top of a video that also has space, map or indoor shots; set it on the shots that need it.
- Lamps only throw visible shafts in rain or fog, and only if the shot has its own lights.
- Rain or fog roughly doubles render time per frame (measured: about 1.5-2 s dry, 3.3-4.5 s with rain and haze, on integrated graphics). The draft has no mirror reflections, so judge wet ground from stills.

## Real places

When a video shows Earth, a globe or a map, use real geography (recognisable continents, with Indonesia or Asia facing the camera for an Indonesian audience), not invented noise-generated land. Use scripts/earth.py, which wraps NASA Blue Marble (public domain) on a ball or cube; its docstring has the download address. Ask the user before downloading it, unless the project can copy it from an earlier one they approved.
