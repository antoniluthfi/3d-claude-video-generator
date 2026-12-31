"""Checks that used to be done by eye and ear: shots that barely move, and music too close to the voice.

python qa.py <project>                uses frames/, or draft/frames if there is no full render
python qa.py <project> --draft        uses draft/frames
python qa.py <project> --video FILE   reads a finished video instead (its captions count as change)

A flagged shot is a prompt to look at it, not proof that it is wrong. Passing does not mean that the
motion reads well or that the mix sounds good: somebody still has to watch and listen.
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tools  # noqa: E402

W, H = 90, 160  # pictures are compared at this size
SHIFT = 6  # camera shake up to this many pixels of that size is cancelled out
STILL = 0.04  # a shot is flagged when fewer than this share of pixels change
CHANGED = 18  # grey levels (of 255) before a pixel counts as changed
GAP_DB = 15.0  # music "about" this far below the narration: flagged 1 dB short of it or more
RATE = 16000


def change(a, b):
    """Share of pixels that differ once the best small shift between the two pictures is undone."""
    core = a[SHIFT:-SHIFT, SHIFT:-SHIFT]
    best = 1.0
    for dy in range(2 * SHIFT + 1):
        for dx in range(2 * SHIFT + 1):
            other = b[dy:dy + core.shape[0], dx:dx + core.shape[1]]
            best = min(best, float((np.abs(core - other) > CHANGED).mean()))
    return best


def soften(image):
    """A slight blur, so that shake of a fraction of a pixel does not count as change at every edge."""
    return np.asarray(image.filter(ImageFilter.GaussianBlur(1)), dtype=np.int16)


def from_frames(folder, numbers):
    out = []
    for n in numbers:
        path = os.path.join(folder, f"{n:04d}.png")
        if not os.path.exists(path):
            return None
        out.append(soften(Image.open(path).convert("L").resize((W, H))))
    return out


def from_video(ffmpeg, path, times):
    out = []
    for t in times:
        raw = subprocess.run([ffmpeg, "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf",
                              f"scale={W}:{H},format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        if len(raw) != W * H:
            return None
        out.append(soften(Image.frombytes("L", (W, H), raw)))
    return out


def motion(cfg, ffmpeg, project, draft, video):
    fps = cfg.get("fps", 30)
    full = os.path.join(project, "frames")
    low = os.path.join(project, "draft", "frames")
    folder = low if draft or not os.path.isdir(full) else full
    if not video and not os.path.isdir(folder):
        print("motion   SKIPPED: no frames/ or draft/frames (render a draft, or pass --video)")
        return 0
    print(f"motion   from {video or folder}")
    flagged = 0
    for shot in cfg["shots"]:
        a, b = shot["start"], shot["end"]
        count = max(3, int((b - a) / 0.6) + 1)
        times = np.linspace(a + 0.05, b - 0.1, count)
        if video:
            pictures = from_video(ffmpeg, video, times)
        else:  # a draft has only the odd frames
            numbers = [int(t * fps) + 1 for t in times]
            if folder == low:
                numbers = [n - (n + 1) % 2 for n in numbers]
            pictures = from_frames(folder, numbers)
        if pictures is None:
            print(f"  shot {shot['id']:>4}  SKIPPED: not rendered")
            flagged += 1
            continue
        # furthest any picture gets from the first one, or from the one before it
        most = max(max(change(pictures[0], p), change(q, p)) for q, p in zip(pictures, pictures[1:]))
        still = most < STILL
        flagged += still
        print(f"  shot {shot['id']:>4}  {a:5.1f}-{b:5.1f} s  changes {most:5.1%}" + ("   <-- nearly still, look at it" if still else ""))
    return flagged


def decode(ffmpeg, inputs, graph):
    raw = subprocess.run([ffmpeg, "-v", "error", *inputs, "-filter_complex", graph, "-map", "[out]", "-ac", "1",
                          "-ar", str(RATE), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def sound(cfg, ffmpeg, project):
    audio = os.path.join(project, "audio")
    voice, music = os.path.join(audio, "narration_final.wav"), os.path.join(audio, "music.wav")
    words = os.path.join(audio, "words_final.json")
    if not all(map(os.path.exists, (voice, music, words))):
        print("sound    SKIPPED: needs audio/narration_final.wav, music.wav and words_final.json")
        return 0
    end = cfg["end"]
    speech = f"[0:a]volume={tools.VOICE_GAIN},apad,atrim=0:{end}"
    said = decode(ffmpeg, ["-i", voice], speech + "[out]")
    bed = decode(ffmpeg, ["-i", voice, "-i", music],
                 f"{speech}[key];[1:a]volume={cfg.get('music_volume', tools.MUSIC_VOLUME)}[bed];[bed][key]{tools.DUCK}[out]")
    with open(words, encoding="utf-8") as fh:
        spoken = [(w["start"], w["end"]) for w in json.load(fh) if w["start"] < end]
    size = min(len(said), len(bed))
    mask = np.zeros(size, bool)
    for a, b in spoken:
        mask[int(a * RATE):int(b * RATE)] = True

    def level(x, part):
        return 10 * np.log10(np.mean(np.square(x[:size][part], dtype=np.float64)) + 1e-12)

    gap = level(said, mask) - level(bed, mask)
    # the loudest music under any stretch of speech: one swell can hide a sentence while the average passes
    window, worst, at = 2 * RATE, None, 0.0
    for i in range(0, size - window + 1, RATE):
        part = np.zeros(size, bool)
        part[i:i + window] = mask[i:i + window]
        if part.sum() >= RATE:
            here = level(said, part) - level(bed, part)
            if worst is None or here < worst:
                worst, at = here, i / RATE
    low = gap < GAP_DB - 1
    print(f"sound    music is {gap:.1f} dB below the narration" + (f"   <-- short of {GAP_DB:.0f}, lower music_volume" if low else ""))
    if worst is not None:
        print(f"         loudest music under speech at {at:.0f}-{at + 2:.0f} s: {worst:.1f} dB (worth a listen)")
    return int(low)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    project = os.path.abspath(args[0])
    video = os.path.abspath(args[args.index("--video") + 1]) if "--video" in args else None
    with open(os.path.join(project, "project.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    ffmpeg = tools.find("ffmpeg", cfg)
    flagged = motion(cfg, ffmpeg, project, "--draft" in args, video) + sound(cfg, ffmpeg, project)
    print(f"{flagged} thing(s) to look at" if flagged else "nothing flagged")
    sys.exit(1 if flagged else 0)
