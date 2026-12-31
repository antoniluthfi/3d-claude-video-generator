"""Render shots, or check stills, for a project (runs on the host, starts Blender per shot).

python render.py <project>                      every shot in project.json, full
python render.py <project> 4 7                  only these shots
python render.py <project> --draft [ids]        fast low-resolution preview into draft/frames
python render.py <project> --stills 4:12.5 7:19.6,22.3   check frames by time (seconds of the video) + contact sheet

project.json shots: {"id": "4", "start": 11.4, "end": 13.6, "interior": true, "script": "shots.py"}
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tools  # noqa: E402

project = os.path.abspath(sys.argv[1])
rest = sys.argv[2:]
with open(os.path.join(project, "project.json"), encoding="utf-8") as fh:
    cfg = json.load(fh)
blender = tools.find("blender", cfg)
ffmpeg = tools.find("ffmpeg", cfg)
# shots.py imports the skill's helpers from here, so projects do not hard-code where the skill lives
os.environ["SKILL_SCRIPTS"] = os.path.dirname(os.path.abspath(__file__))
fps = cfg.get("fps", 30)
shots = {s["id"]: s for s in cfg["shots"]}


def blend(sid, extra):
    script = os.path.join(project, shots[sid].get("script", "shots.py"))
    cmd = [blender, "-b", "--python-exit-code", "1", "-P", script, "--",
           "--project", project, "--shot", sid] + extra
    res = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if res.returncode:
        sys.exit(f"shot {sid} FAILED\n" + (res.stdout + res.stderr)[-3000:])


if rest[:1] == ["--stills"]:
    for spec in rest[1:]:  # times count from the start of the video; a wrong one renders a frozen frame
        sid, _, times = spec.partition(":")
        if sid not in shots or not times:
            sys.exit(f"--stills {spec}: write id:time[,time] with an id from project.json ({', '.join(shots)})")
        a, b = shots[sid]["start"], shots[sid]["end"]
        bad = [t for t in times.split(",") if not a <= float(t) < b]
        if bad:
            sys.exit(f"--stills {spec}: shot {sid} runs from {a} to {b} s of the video, not {', '.join(bad)}")
    stills = os.path.join(project, "stills")
    shutil.rmtree(stills, ignore_errors=True)
    for spec in rest[1:]:
        sid, times = spec.split(":")
        blend(sid, ["--still"] + [str(round(float(t) * fps) + 1) for t in times.split(",")])
        print("shot", sid, "ok")
    files = sorted(glob.glob(os.path.join(stills, "*.png")))
    with tempfile.TemporaryDirectory() as tmp:
        for i, f in enumerate(files):
            shutil.copy(f, os.path.join(tmp, f"{i:03d}.png"))
        cols = min(4, len(files))
        subprocess.run([ffmpeg, "-v", "error", "-y", "-i", os.path.join(tmp, "%03d.png"), "-vf",
                        f"scale=360:-2,tile={cols}x{-(-len(files) // cols)}:padding=6:color=white",
                        "-frames:v", "1", os.path.join(project, "contact.jpg")], check=True)
    print("look at", os.path.join(project, "contact.jpg"))
else:
    extra = [a for a in rest if a == "--draft"]
    ids = [a for a in rest if a != "--draft"]
    if extra and not ids:
        shutil.rmtree(os.path.join(project, "draft"), ignore_errors=True)
    if not extra and tools.on_battery():
        print("WARNING: running on battery. A full render can be many times slower: plug in the charger.", flush=True)
    for sid in ids or list(shots):
        began = time.time()
        blend(sid, extra)
        print(f"shot {sid} done in {time.time() - began:.0f} s", flush=True)
