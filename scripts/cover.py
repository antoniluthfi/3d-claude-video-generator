"""Cover / thumbnail image: one moment of the video with a big title -> output/cover.jpg

python cover.py <project> --at 12.5 --title "KALAU BUMI|BENTUKNYA KOTAK?"

"|" breaks lines. The picture comes from frames/ (no captions); after frames/ was deleted it comes
from the finished video, captions included, so pick a moment between captions or render a still.
The title sits inside the middle 3:4 of the picture, which is what profile grids tend to show.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tools  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("project")
ap.add_argument("--at", type=float, required=True, help="seconds into the video")
ap.add_argument("--title", required=True)
args = ap.parse_args()

project = os.path.abspath(args.project)
with open(os.path.join(project, "project.json"), encoding="utf-8") as fh:
    cfg = json.load(fh)
ffmpeg = tools.find("ffmpeg", cfg)
style = cfg.get("style", {})
font = tools.font(style.get("font")).replace("\\", "/").replace(":", "\\:")
width = cfg.get("size", [720, 1280])[0]

frame = os.path.join(project, "frames", f"{round(args.at * cfg.get('fps', 30)) + 1:04d}.png")
if os.path.isfile(frame):
    source = ["-i", frame]
else:
    video = tools.output_video(project, cfg)
    if not os.path.isfile(video):
        sys.exit(f"neither {frame} nor {video} exists")
    source = ["-ss", str(args.at), "-i", video]
    print("frames/ not found: using the finished video, captions may show")

tmp = tempfile.mkdtemp()
lines = [ln.strip() for ln in args.title.split("|") if ln.strip()]
size = min(round(width * 0.15), round(width * 0.86 / (0.52 * max(map(len, lines)))))  # fit the longest line
draw = []
for i, line in enumerate(lines):
    with open(os.path.join(tmp, f"l{i}.txt"), "w", encoding="utf-8") as fh:
        fh.write(line)
    color = style.get("highlight", "0xFFD21E") if i == len(lines) - 1 else "white"
    draw.append(f"drawtext=fontfile='{font}':textfile=l{i}.txt:expansion=none:fontsize={size}"
                f":fontcolor={color}:borderw={max(2, size // 12)}:bordercolor=black@0.9"
                f":x=(w-text_w)/2:y=h*0.18+{round(i * size * 1.25)}")

out = os.path.join(project, "output", "cover.jpg")
os.makedirs(os.path.dirname(out), exist_ok=True)
subprocess.run([ffmpeg, "-v", "error", "-y", *source, "-vf", ",".join(draw), "-frames:v", "1", "-q:v", "2", out],
               check=True, cwd=tmp)
print("written", out)
