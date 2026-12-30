"""Frames + narration + music + sound effects + captions -> output/<project folder name>.mp4

python assemble.py <project>                full assembly from frames/
python assemble.py <project> --draft        preview from draft/frames -> output/draft.mp4
python assemble.py <project> --draft --guides   same, with the areas apps cover shaded
python assemble.py <project> --audio-only   remix sound only, keeping the existing picture
                                            (works after frames/ was deleted)

Uses audio/narration_final.wav, audio/words_final.json and, if present, audio/music.wav and
audio/sfx.wav. project.json: "end" (s), "music_volume" (0.42), "sfx_volume" (0.75),
"style": {"font", "caption_size", "caption_color", "caption_active", "caption_y", "highlight", "renderer"} (all optional),
    "renderer": "fframes" (default, animated text, see overlay.py) or "ffmpeg" (plain text),
"name" (file name of the video, default the project folder name),
"overlays": [{"text": "100", "start": 48.3, "end": 49.3, "size": 210, "color": "0xFFD21E", "y": 0.27}]
    a single number counts up and what follows it goes underneath; "count": false / "stack": false turn that off
"caption_moves": [{"start": 36.5, "end": 42.6, "y": 0.63}] moves captions while something else needs their place
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

project = os.path.abspath(sys.argv[1])
audio_only = "--audio-only" in sys.argv
draft = "--draft" in sys.argv
if audio_only and draft:
    sys.exit("use either --draft or --audio-only")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overlay  # noqa: E402
import tools  # noqa: E402

with open(os.path.join(project, "project.json"), encoding="utf-8") as fh:
    cfg = json.load(fh)
ffmpeg = tools.find("ffmpeg", cfg)
fps, end = cfg.get("fps", 30), cfg["end"]
audio = os.path.join(project, "audio")
video = os.path.join(project, "output", "draft.mp4") if draft else tools.output_video(project, cfg)
guides = "--guides" in sys.argv
if guides and not draft:
    sys.exit("--guides is for drafts only")
style = cfg.get("style", {})
font = tools.font(style.get("font")).replace("\\", "/").replace(":", "\\:")
scale = cfg.get("size", [720, 1280])[0] * (0.5 if draft else 1) / 720  # text follows the picture size
with open(os.path.join(audio, "words_final.json"), encoding="utf-8") as fh:
    words = [w for w in json.load(fh) if w["start"] < end - 0.1]
tmp = tempfile.mkdtemp()

# captions: up to 3 words / 22 characters, broken at punctuation
chunks, cur = [], []
for w in words:
    if cur and len(" ".join(x["text"] for x in cur + [w])) > 22:
        chunks.append(cur)
        cur = []
    cur.append(w)
    if w["text"].rstrip('"')[-1] in ".,:!?" or len(cur) == 3:
        chunks.append(cur)
        cur = []
if cur:
    chunks.append(cur)

draw = []


def text(body, start, stop, size, color="white", y=0.6, border=4):
    size, border = round(size * scale), max(1, round(border * scale))
    name = f"t{len(draw)}.txt"
    with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
        fh.write(body)
    draw.append(f"drawtext=fontfile='{font}'"
                f":textfile={name}:expansion=none:fontsize={size}:fontcolor={color}:borderw={border}"
                f":bordercolor=black@0.85:x=(w-text_w)/2:y=h*{y}:enable='gte(t,{start})*lt(t,{stop})'")


for i, chunk in enumerate(chunks):
    body = " ".join(w["text"] for w in chunk)
    body = " ".join(s[:1].upper() + s[1:] for s in body.split())
    text(body, chunk[0]["start"], chunks[i + 1][0]["start"] if i + 1 < len(chunks) else end,
         style.get("caption_size", 52), style.get("caption_color", "white"),
         next((m["y"] for m in cfg.get("caption_moves", []) if m["start"] <= chunk[0]["start"] < m["end"]),
              style.get("caption_y", 0.6)))
for o in cfg.get("overlays", []):
    text(o["text"], o["start"], o["end"], o.get("size", 210), o.get("color", style.get("highlight", "0xFFD21E")), o.get("y", 0.27), 8)

if guides:  # keep text and faces out of the shaded parts
    for box in ("x=0:y=0:w=iw:h=ih*0.14", "x=0:y=ih*0.65:w=iw:h=ih*0.35",
                "x=0:y=ih*0.14:w=iw*0.11:h=ih*0.51", "x=iw*0.89:y=ih*0.14:w=iw*0.11:h=ih*0.51"):
        draw.append(f"drawbox={box}:color=red@0.3:t=fill")

inputs, graph, mix = [], [], ["[voice]"]
if audio_only:
    legacy = os.path.join(project, "output", "video.mp4")  # projects made before videos were named
    if not os.path.exists(video) and os.path.exists(legacy):
        video = legacy
    old = os.path.join(tmp, "picture.mp4")
    shutil.move(video, old)
    inputs += ["-i", old]
    picture = ["-map", "0:v", "-c:v", "copy"]
else:
    step = 2 if draft else 1  # a draft has every second frame
    source = os.path.join(project, "draft" if draft else "", "frames")
    wanted = range(1, round(end * fps) + 1, step)
    missing = [n for n in wanted if not os.path.exists(os.path.join(source, f"{n:04d}.png"))]
    if missing:  # ffmpeg would silently stop the picture at the first gap
        sys.exit(f"{len(missing)} frames missing in {source}, first {missing[:5]}: render those shots")
    if draft:  # number the odd frames consecutively for ffmpeg
        for i, n in enumerate(wanted, 1):
            shutil.copy(os.path.join(source, f"{n:04d}.png"), os.path.join(tmp, f"{i:04d}.png"))
        source = tmp
    animated = overlay.render(cfg, chunks, source, fps / step, end, tools.font(style.get("font")), ffmpeg, tmp, draft, guides)
    if animated:
        inputs += ["-i", animated]
        picture = ["-map", "0:v", "-c:v", "copy"]
    else:  # plain text drawn by ffmpeg
        inputs += ["-framerate", str(fps / step), "-i", os.path.join(source, "%04d.png")]
        graph.append("[0:v]" + ",".join(draw) + "[v]")
        picture = ["-map", "[v]", "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p"]

inputs += ["-i", os.path.join(audio, "narration_final.wav")]
music, sfx = os.path.join(audio, "music.wav"), os.path.join(audio, "sfx.wav")
index = 2
voice = f"[1:a]volume=1.1,apad,atrim=0:{end}"
if os.path.exists(sfx):
    inputs += ["-i", sfx]
    graph.append(f"[{index}:a]volume={cfg.get('sfx_volume', 0.75)}[fx]")
    mix.append("[fx]")
    index += 1
if os.path.exists(music):
    inputs += ["-i", music]
    graph.append(voice + ",asplit=2[voice][key]")
    graph.append(f"[{index}:a]volume={cfg.get('music_volume', 0.42)}[bed]")
    graph.append("[bed][key]sidechaincompress=threshold=0.025:ratio=5:attack=15:release=350[duck]")
    mix.append("[duck]")
else:
    graph.append(voice + "[voice]")
graph.append("".join(mix) + f"amix=inputs={len(mix)}:duration=longest:normalize=0,alimiter=limit=0.95[a]")

os.makedirs(os.path.dirname(video), exist_ok=True)
try:
    subprocess.run([ffmpeg, "-v", "error", "-y", *inputs, "-filter_complex", ";".join(graph), *picture,
                    "-map", "[a]", "-t", str(end), "-c:a", "aac", "-b:a", "160k", video], check=True, cwd=tmp)
except subprocess.CalledProcessError:
    if audio_only:  # put the previous video back
        shutil.move(old, video)
    raise
print("written", video)
