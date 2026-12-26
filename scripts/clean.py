"""Remove what can be rendered again. Keeps scripts, audio, assets, sources and the finished video.

python clean.py <project>          list what would go, with sizes
python clean.py <project> --yes    delete it (only after the user agreed)
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tools  # noqa: E402

LEFTOVERS = ["frames", "draft", "stills", "__pycache__", "contact.jpg", "draft.log", "render.log",
             os.path.join("output", "draft.mp4")]


def size(path):
    if os.path.isfile(path):
        return os.path.getsize(path)
    return sum(os.path.getsize(os.path.join(d, f)) for d, _, files in os.walk(path) for f in files)


project = os.path.abspath(sys.argv[1])
with open(os.path.join(project, "project.json"), encoding="utf-8") as fh:  # refuses a folder that is no project
    cfg = json.load(fh)
if not os.path.isfile(tools.output_video(project, cfg)):
    sys.exit(f"no finished video at {tools.output_video(project, cfg)}: nothing removed")
found = [p for p in (os.path.join(project, n) for n in LEFTOVERS) if os.path.exists(p)]
for path in found:
    print(f"{size(path) / 1e6:9.1f} MB  {os.path.relpath(path, project)}")
if not found:
    print("nothing to remove")
elif "--yes" in sys.argv:
    for path in found:
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    print("removed; changing the picture now needs a new render")
else:
    print("nothing removed yet: add --yes to delete")
