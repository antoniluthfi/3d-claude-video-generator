"""Tighten pauses and speed up the narration with ffmpeg (free, no API call).

python retime.py <project_dir>
Writes audio/narration_final.wav and audio/words_final.json, then prints sentence timings
(use them to lock the storyboard). project.json: "tempo" (1.2), "max_gap" (0.15), "spoken".
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tools  # noqa: E402

project = sys.argv[1]
with open(os.path.join(project, "project.json"), encoding="utf-8") as fh:
    cfg = json.load(fh)
audio = os.path.join(project, "audio")
ffmpeg = tools.find("ffmpeg", cfg)
tempo, max_gap = cfg.get("tempo", 1.2), cfg.get("max_gap", 0.15)
with open(os.path.join(audio, "words.json"), encoding="utf-8") as fh:
    words = json.load(fh)

cuts = [(a["end"] + 0.09, b["start"] - 0.06) for a, b in zip(words, words[1:])
        if b["start"] - a["end"] > max_gap]


def retimed(t):
    return (t - sum(max(0.0, min(t, e) - s) for s, e in cuts)) / tempo


filters = "aresample=48000"
if cuts:
    drop = "+".join(f"between(t,{s:.3f},{e:.3f})" for s, e in cuts)
    filters += f",asetnsamples=240,aselect='not({drop})',asetpts=N/SR/TB"
subprocess.run([ffmpeg, "-v", "error", "-y", "-i", os.path.join(audio, "narration.mp3"),
                "-af", f"{filters},atempo={tempo}", os.path.join(audio, "narration_final.wav")], check=True)

# put caption forms back where a pronounced form was sent to the voice
texts = [w["text"] for w in words]
spoken = [(shown, said.split()) for shown, said in cfg.get("spoken", {}).items()]
out, i = [], 0
while i < len(words):
    text, last = texts[i], i
    for shown, parts in spoken:
        got = [t.rstrip('.,:;!?"') for t in texts[i:i + len(parts)]]
        if got == parts:
            last = i + len(parts) - 1
            text = shown + texts[last][len(got[-1]):]
            break
    out.append({"text": text, "start": round(retimed(words[i]["start"]), 3),
                "end": round(retimed(words[last]["end"]), 3)})
    i = last + 1

with open(os.path.join(audio, "words_final.json"), "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=1)
sentence, start = [], None
for w in out:
    start = w["start"] if start is None else start
    sentence.append(w["text"])
    if w["text"].rstrip('"')[-1] in ".?!…":
        print(f"{start:6.2f}-{w['end']:6.2f}  {' '.join(sentence)}")
        sentence, start = [], None
