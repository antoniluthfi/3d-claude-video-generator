"""Make the narration: record it with ElevenLabs (ONE call, spends the user's credits), or take your own file.

python voice.py <project_dir> [--env path/to/.env] [--dry]
python voice.py <project_dir> --audio my_recording.wav      no account needed

With --audio the word timings are ESTIMATED: speech is found by its pauses and the storyboard words are
spread over it by length. Captions can drift by a few tenths of a second; edit audio/words.json to correct.

Narration = every line in <project>/storyboard.md that starts with ">".
The .env (or the environment) needs ELEVENLABS_API_KEY, VOICE_ID and optionally MODEL_ID. Values are never printed.
project.json "spoken" maps a caption form to how it must be pronounced, e.g. {"AP1": "A-P satu"}.
Does nothing if the narration already exists.
Refuses to record until claims.py passes (sources written down and approved by the user).
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import claims  # noqa: E402
import tools  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("project")
ap.add_argument("--env", default=os.environ.get("VIDEO_ENV_FILE"))
ap.add_argument("--dry", action="store_true")
ap.add_argument("--audio", help="your own recording of the narration")
ap.add_argument("--skip-claims", action="store_true", help="only if the user says to record without the claim check")
args = ap.parse_args()

with open(os.path.join(args.project, "project.json"), encoding="utf-8") as fh:
    cfg = json.load(fh)
with open(os.path.join(args.project, "storyboard.md"), encoding="utf-8") as fh:
    text = " ".join(ln[1:].strip() for ln in fh if ln.startswith(">"))
for written, spoken in cfg.get("spoken", {}).items():
    text = text.replace(written, spoken)
print(f"{len(text)} characters\n{text}")
issues = [] if args.skip_claims else claims.problems(args.project)
for issue in issues:
    print("claims:", issue)
if args.dry:
    sys.exit()

out = os.path.join(args.project, "audio")
mp3, words_path = os.path.join(out, "narration.mp3"), os.path.join(out, "words.json")
if os.path.exists(mp3) and os.path.exists(words_path):
    sys.exit("narration already exists, no credits spent")


if issues:
    sys.exit("not recorded: settle the claims above first (references/sources.md)")


def estimate(recording):
    """Copy the recording in and guess when each word is said."""
    ffmpeg = tools.find("ffmpeg", cfg)
    os.makedirs(out, exist_ok=True)
    subprocess.run([ffmpeg, "-v", "error", "-y", "-i", recording, "-ac", "1", "-b:a", "192k", mp3], check=True)
    log = subprocess.run([ffmpeg, "-hide_banner", "-i", mp3, "-af", "silencedetect=noise=-35dB:d=0.2", "-f",
                          "null", "-"], capture_output=True, text=True, errors="replace").stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log).groups()
    total = int(h) * 3600 + int(m) * 60 + float(s)
    begins = [max(0.0, float(v)) for v in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(v) for v in re.findall(r"silence_end: ([\d.]+)", log)] + [total]
    speech, at = [], 0.0
    for a, b in zip(begins, ends):
        if a - at > 0.05:
            speech.append((at, a))
        at = b
    if total - at > 0.05:
        speech.append((at, total))
    if not speech:
        sys.exit("no speech found in the recording")
    spoken_time = sum(b - a for a, b in speech)

    def clock(x):  # position in speech-only time -> position in the file
        for a, b in speech:
            if x <= b - a:
                return a + x
            x -= b - a
        return speech[-1][1]

    tokens = text.split()
    weights = [len(t) + 1 for t in tokens]
    words, done = [], 0
    for token, weight in zip(tokens, weights):
        a = done / sum(weights) * spoken_time
        done += weight
        b = done / sum(weights) * spoken_time
        words.append({"text": token, "start": round(clock(a + 0.001), 3), "end": round(clock(b), 3)})
    with open(words_path, "w", encoding="utf-8") as fh:
        json.dump(words, fh, ensure_ascii=False, indent=1)
    print(f"saved {len(words)} words with estimated timings, {total:.2f} s; check the captions in the draft")


if args.audio:
    estimate(args.audio)
    sys.exit()

env = {k: os.environ[k] for k in ("ELEVENLABS_API_KEY", "VOICE_ID", "MODEL_ID") if os.environ.get(k)}
if args.env:
    with open(args.env, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip("\"'")
if not env.get("ELEVENLABS_API_KEY") or not env.get("VOICE_ID"):
    sys.exit("ELEVENLABS_API_KEY and VOICE_ID are needed (--env, VIDEO_ENV_FILE or environment), or use --audio")

req = urllib.request.Request(
    f"https://api.elevenlabs.io/v1/text-to-speech/{env['VOICE_ID']}/with-timestamps",
    data=json.dumps({
        "text": text,
        "model_id": env.get("MODEL_ID") or "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.3,
                           "use_speaker_boost": True, "speed": 1.0},
    }).encode(),
    headers={"xi-api-key": env["ELEVENLABS_API_KEY"], "Content-Type": "application/json"},
)
try:
    with urllib.request.urlopen(req, timeout=300) as res:
        data = json.load(res)
except urllib.error.HTTPError as err:
    sys.exit(f"ElevenLabs {err.code}: {err.read().decode()[:400]}")

os.makedirs(out, exist_ok=True)
with open(mp3, "wb") as fh:
    fh.write(base64.b64decode(data["audio_base64"]))

al = data["alignment"]
words, word, start, end = [], "", 0, 0
for ch, s, e in zip(al["characters"], al["character_start_times_seconds"],
                    al["character_end_times_seconds"]):
    if ch.isspace():
        if word:
            words.append({"text": word, "start": start, "end": end})
        word = ""
        continue
    if not word:
        start = s
    word += ch
    end = e
if word:
    words.append({"text": word, "start": start, "end": end})
with open(words_path, "w", encoding="utf-8") as fh:
    json.dump(words, fh, ensure_ascii=False, indent=1)
print(f"saved {len(words)} words, {words[-1]['end']:.2f} s")
