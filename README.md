# 3d-claude-video-generator

A [Claude Code](https://claude.com/claude-code) skill that turns a "what if" topic into a vertical 3D short
(720x1280, 30 fps, about a minute): script, storyboard, narration, Blender shots, captions, music and sound
effects. Everything is built from code, so no 3D modelling experience is needed.

> Ringkasan: skill untuk membuat video 3D vertikal bertema "bagaimana jika" dengan Claude Code dan Blender.
> Narasi bisa memakai ElevenLabs atau rekaman suaramu sendiri.

## What it is good at, and what it is not

- Good: vehicles, rooms, machines, landscapes, planet-scale ideas, first-person hands, low-poly game-style people.
- Weak: photorealism, facial expressions, realistic humans.
- Every new topic needs new models and animation. The skill reuses the workflow, the tools and a small library of
  matching assets (animals, cars, plants, a street, ruins, an airport, a fire engine, clouds, stars and a rocket, cracked ground, a kampung lane), not finished scenes.

## Requirements

| What | Notes |
|---|---|
| Claude Code | or another agent that reads `SKILL.md` skills (only Claude Code has been tried) |
| Blender 4.5 LTS | 5.x is not supported yet |
| ffmpeg | on PATH, or set `FFMPEG` |
| Rust + fframes | animated captions; optional, plain ffmpeg text is used without it. Windows also needs MSVC build tools, LLVM and an [FFmpeg 9 shared build](https://github.com/BtbN/FFmpeg-Builds/releases) in `C:\tools` or `D:\tools`. Run `python scripts/overlay.py` to compile it |
| Python 3 + numpy | `pip install -r requirements.txt` |
| Narration | ElevenLabs API key (paid per use), **or** your own recording |

**Tested on Windows 11 only.** macOS and Linux paths are included but have not been run; reports are welcome.

Render time on a laptop with integrated graphics: about 6 minutes for a draft and 25 to 60 minutes for the
full video. A dedicated GPU is faster.

## Install

```bash
git clone <this repository> ~/.claude/skills/3d-claude-video-generator
cd ~/.claude/skills/3d-claude-video-generator
python scripts/tools.py      # shows which Blender, ffmpeg and font were found
```

If something is missing, set `BLENDER` or `FFMPEG` to the program file.

## Use

Ask Claude Code for a video, for example:

> Make a video: what if the Earth were a cube?

Claude first asks which sources to use (yours, or ones it finds for you to approve), writes the script and storyboard from them, has you approve a table of every claim before anything is recorded, asks you to approve the style, shows still frames, then a draft, and
only then renders the full video. It comes with an upload kit: titles, caption, hashtags, description with sources and a cover image.

## Try the pipeline by hand

```bash
python scripts/render.py examples/hello --stills 1:1.0 2:2.5              # check frames
python scripts/voice.py examples/hello --audio path/to/your-recording.wav  # or --env .env for ElevenLabs
python scripts/retime.py examples/hello
python scripts/render.py examples/hello --draft
python scripts/assemble.py examples/hello --draft                          # examples/hello/output/draft.mp4
```

With `--audio`, caption timings are estimated from the pauses in your recording, so expect small drifts.

![Ready-made assets](references/catalogue.jpg)

## Assets that are not included

Nothing third-party is stored in this repository. When a video needs them, the skill asks you before downloading:

- **World map:** NASA Blue Marble (public domain). Address in `scripts/earth.py`.
- **Phone screens** are drawn by `scripts/ui.py` (original designs, no real app logos).
- **Characters:** [Quaternius](https://quaternius.com) models (CC0). Where to get them: `scripts/characters.py`.
  Check the author and licence of each model, since mirror sites also host CC-BY work by others.

Your narration voice, the font and anything you add yourself keep their own terms.

## Layout

```
SKILL.md       the workflow Claude follows
references/    sources, script pattern, style brief (with the weather and time settings), asset library and style rules, checklist of known mistakes
scripts/       rendering, assembly, narration, sound, and ready-made scene pieces
overlay/       the fframes (Rust) program that draws animated captions and big numbers
examples/      the smallest working project, and a catalogue of the ready-made assets
```

## Licence

MIT, for the code and documents in this repository.
