# Style brief (agree before modelling)

Offer 2-3 directions that differ in mood, not just colour, recommend one, and wait for the choice. For each give, in a few lines:

- **Mood** in one phrase, and why it suits the topic.
- **Rendering look**: e.g. clean toy-like, natural daylight, night with hard practical lights, underwater haze.
- **Palette**: 3-4 hex colours, each with its job (main object, environment, danger, highlight).
- **Text**: caption font (a file that exists on this machine, checked before offering it), caption colour, highlight colour for big numbers.
- **Sound**: music feel and two signature effects.

Record the choice in project.json; assemble.py reads it. Leave "font" out to get Impact or the closest bold font on that machine, or give a path to a .ttf:

```json
"style": {"caption_size": 52, "caption_y": 0.6,
          "caption_color": "white", "highlight": "0xFFD21E"}
```

Use the palette and look in shots.py. The default that worked for the first video: clean stylised daylight, white Impact captions with black outline, yellow big numbers.

## Toy or semi-realistic

State which one each direction is; it decides how much modelling the video needs.

- **Toy-like**: flat colours, simple shapes, standard view. Fast to build and render; suits explainers, streets, phones.
- **Semi-realistic**: scripts/realism.py textures, plants, terrain and sky, scaly dinosaurs from scripts/dino.py, raytracing and filmic colour (shot.interior = True, outdoors too). Suits disasters, space, nature, prehistory. Renders slower.

Mixing a toy object into a semi-realistic set stands out, so check them side by side in the test shot.

## Real places

When a video shows Earth, a globe or a map, use real geography (recognisable continents, with Indonesia or Asia facing the camera for an Indonesian audience), not invented noise-generated land. Use scripts/earth.py, which wraps NASA Blue Marble (public domain) on a ball or cube; its docstring has the download address. Ask the user before downloading it, unless the project can copy it from an earlier one they approved.
