"""Animated captions and big numbers with fframes (the Rust program in ../overlay).

assemble.py calls render(); it returns the finished silent picture, or None with the reason printed, and
assemble.py then draws plain text with ffmpeg instead. The program is compiled once per machine (about
2 minutes) into a cache folder outside the skill, and again only when overlay/ changes.

python overlay.py    compile now and say what is missing
"""
import glob
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys

SOURCE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "overlay")
CACHE = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.cache"), "3d-claude-video-generator")
WINDOWS = os.name == "nt"
FFMPEG_DEV = [r"C:\tools\ffmpeg-n9*shared*", r"D:\tools\ffmpeg-n9*shared*"]


class Unavailable(Exception):
    """fframes cannot be used here; the message says why."""


def environment():
    env = dict(os.environ)
    env["PATH"] = os.path.expanduser("~/.cargo/bin") + os.pathsep + env.get("PATH", "")
    if WINDOWS:
        dev = env.get("FFMPEG_DIR") or next((d for p in FFMPEG_DEV for d in sorted(glob.glob(p), reverse=True)), None)
        if not dev or not os.path.isdir(os.path.join(dev, "lib")):
            raise Unavailable("FFmpeg 9 shared build not found: unpack ffmpeg-n9.x-win64-gpl-shared into "
                              r"C:\tools or D:\tools, or set FFMPEG_DIR")
        env["FFMPEG_DIR"] = dev
        env["PATH"] = os.path.join(dev, "bin") + os.pathsep + env["PATH"]
        env.setdefault("LIBCLANG_PATH", r"C:\Program Files\LLVM\bin")
    return env


def program():
    """(path of the compiled program, environment to run it in); compiles when needed."""
    env = environment()
    digest = hashlib.sha256()
    for name in ("Cargo.toml", "Cargo.lock", os.path.join("src", "main.rs")):
        with open(os.path.join(SOURCE, name), "rb") as fh:
            digest.update(fh.read().replace(b"\r\n", b"\n"))
    digest.update(env.get("FFMPEG_DIR", "").encode())
    exe = os.path.join(CACHE, "target", "release", "overlay" + (".exe" if WINDOWS else ""))
    stamp = os.path.join(CACHE, "built.txt")
    if os.path.isfile(exe) and os.path.isfile(stamp):
        with open(stamp) as fh:
            if fh.read() == digest.hexdigest():
                return exe, env
    cargo = shutil.which("cargo", path=env["PATH"])
    if not cargo:
        raise Unavailable("Rust is not installed (https://rustup.rs)")
    if WINDOWS and not os.path.isfile(os.path.join(env["LIBCLANG_PATH"], "libclang.dll")):
        raise Unavailable("LLVM is not installed (winget install LLVM.LLVM)")
    print("compiling the caption program (first time about 2 minutes)", flush=True)
    os.makedirs(CACHE, exist_ok=True)
    res = subprocess.run([cargo, "build", "--release", "--locked", "--manifest-path", os.path.join(SOURCE, "Cargo.toml"),
                          "--target-dir", os.path.join(CACHE, "target")],
                         env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode:
        raise Unavailable("it did not compile:\n" + res.stderr[-2500:])
    with open(stamp, "w") as fh:
        fh.write(digest.hexdigest())
    return exe, env


def font_name(path):
    """(family, weight) as the font file states them."""
    with open(path, "rb") as fh:
        data = fh.read()
    base = struct.unpack(">I", data[12:16])[0] if data[:4] == b"ttcf" else 0
    count = struct.unpack(">H", data[base + 4:base + 6])[0]
    tables = {}
    for i in range(count):
        tag, _, offset, _ = struct.unpack(">4sIII", data[base + 12 + 16 * i:base + 28 + 16 * i])
        tables[tag] = offset
    names, at = {}, tables[b"name"]
    _, count, strings = struct.unpack(">HHH", data[at:at + 6])
    for i in range(count):
        platform, _, language, name, length, offset = struct.unpack(">6H", data[at + 6 + 12 * i:at + 18 + 12 * i])
        if platform == 3 and name in (1, 16) and (name not in names or language == 0x409):
            start = at + strings + offset
            names[name] = data[start:start + length].decode("utf-16-be")
    weight = struct.unpack(">H", data[tables[b"OS/2"] + 4:tables[b"OS/2"] + 6])[0] if b"OS/2" in tables else 400
    family = names.get(16) or names.get(1)
    if not family:
        raise Unavailable(f"no family name in {path}")
    return family, weight


def color(value):
    """ffmpeg's 0xRRGGBB to #RRGGBB; names stay."""
    return re.sub(r"^0x", "#", value.split("@")[0], flags=re.I)


def number(text, count=None, stack=None):
    """The one number in an overlay text and how to count up to it, or None for plain text.

    Ranges ("10-20 TAHUN") and years are not counted. count / stack: "count" / "stack" of the overlay.
    """
    found = re.findall(r"\d+(?:[.,]\d+)*", text)
    if count is False or len(found) != 1:
        return None
    raw = found[0]
    prefix, suffix = text.split(raw, 1)
    thousands = decimal = ""
    if re.fullmatch(r"[1-9]\d{0,2}([.,])\d{3}(\1\d{3})*", raw):
        thousands = re.search(r"[.,]", raw)[0]
        value, decimals = float(re.sub(r"[.,]", "", raw)), 0
    elif re.fullmatch(r"\d+[.,]\d+", raw):
        decimal = re.search(r"[.,]", raw)[0]
        value, decimals = float(raw.replace(",", ".")), len(raw) - raw.index(decimal) - 1
    elif raw.isdigit():
        value, decimals = float(raw), 0
        if raw != str(int(raw)) or (count is None and len(raw) == 4 and 1000 <= value <= 2100):
            return None  # 007, or a year
    else:
        return None
    if not value:
        return None
    label = None
    if stack is not False and suffix.startswith(" ") and suffix.strip() and not re.search(r"\w", prefix):
        label, suffix = suffix.strip(), ""
    return {"prefix": prefix, "value": value, "decimals": decimals, "thousands": thousands, "decimal": decimal,
            "suffix": suffix, "label": label}


def box(g, height=1280):
    """Rough screen rectangle (left, top, right, bottom) of one graphic, in px."""
    kind, size = g["kind"], g.get("size") or 72
    tall = {"tag": 72, "bars": 84 + 92 * len(g.get("items", [])), "people": 250, "share": 152, "trend": 260,
            "stamp": size * 1.5, "gauge": 132, "measure": 230}.get(kind, 200)
    if kind == "measure" and g.get("vertical"):
        x = g.get("x") or 360
        return x - 24, g["top"], x + 260, g["top"] + (g.get("width") or 260)
    wide = min(482, (0.55 * len(g["title"]) + 1) * size) if kind == "stamp" else (g.get("width") or 560) if kind == "measure" else 390 if kind == "gauge" else 550
    x = g.get("x") or 360
    return x - wide / 2, g["top"], x + wide / 2, g["top"] + tall


def collisions(spec, size):
    """Pairs of things drawn over each other at the same moment: graphics, big numbers and captions."""
    things = [(g["title"], g["start"], g["end"], box(g)) for g in spec["graphics"]]
    for o in spec["overlays"]:
        s = o["size"]
        half = 1.5 * s if o["number"] and o["number"]["label"] else 0.55 * s
        things.append((o["text"], o["start"], o["end"], (79, o["center"] - half, 641, o["center"] + half)))
    captions = [(c["start"], c["end"], t["bottom"] - size * 1.2) for t in spec["tracks"] for c in t["cues"]]
    found = []
    for i, (name, a, b, r) in enumerate(things):
        for other, c, d, q in things[i + 1:]:
            if a < d and c < b and r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3]:
                found.append(f'"{name}" and "{other}" overlap from {max(a, c):.2f} s')
        hit = next((max(a, c) for c, d, top in captions if a < d and c < b and r[1] < top + size * 1.3 and top < r[3]), None)
        if hit is not None:
            found.append(f'"{name}" sits on the captions at {hit:.2f} s')
    return found


def specification(cfg, chunks, end, font, draft, guides):
    style, height = cfg.get("style", {}), 1280
    size = style.get("caption_size", 52)

    def caption_y(t):
        return next((m["y"] for m in cfg.get("caption_moves", []) if m["start"] <= t < m["end"]), style.get("caption_y", 0.6))

    tracks, last = {}, 0.0
    for i, chunk in enumerate(chunks):
        stop = chunks[i + 1][0]["start"] if i + 1 < len(chunks) else end
        words = []
        for k, w in enumerate(chunk):  # words must follow each other without overlap
            a = max(w["start"], last)
            b = max(a + 0.02, min(w["end"], chunk[k + 1]["start"] if k + 1 < len(chunk) else stop))
            gap = "\u00a0" if k + 1 < len(chunk) else ""  # wider word space: outline and pop eat the normal one
            words.append({"text": w["text"][:1].upper() + w["text"][1:] + gap, "start": round(a, 3), "end": round(b, 3)})
            last = words[-1]["end"]
        tracks.setdefault(caption_y(chunk[0]["start"]), []).append(
            {"start": words[0]["start"], "end": max(round(stop, 3), last), "words": words})
    overlays = []
    for o in cfg.get("overlays", []):
        s, y = o.get("size", 210), o.get("y", 0.27)
        captions = min(caption_y(t) for t in (o["start"], (o["start"] + o["end"]) / 2, o["end"] - 0.01)) * height
        above = y * height < captions
        overlays.append({"text": o["text"], "start": o["start"], "end": o["end"], "size": s,
                         "color": color(o.get("color", style.get("highlight", "0xFFD21E"))),
                         "center": y * height + s / 2,
                         # stay in the safe area and off the captions
                         "top": 0.14 * height if above else captions + size * 1.5,
                         "bottom": captions - 16 if above else height,
                         "number": number(o["text"], o.get("count"), o.get("stack"))})
    graphics = []
    for g in cfg.get("graphics", []):
        item = {k: g[k] for k in ("kind", "start", "end", "title", "note", "items", "total", "marked", "direction", "size", "tilt", "width", "value", "unit", "grow", "from", "vertical") if k in g}
        if "x" in g:
            item["x"] = g["x"] * 720
        item["top"] = g.get("y", 0.15) * height
        item["color"] = color(g.get("color", style.get("highlight", "0xFFD21E")))
        graphics.append(item)
    family, weight = font_name(font)
    return {"graphics": graphics, "frames": round(end * 30), "draft": draft, "guides": guides, "family": family, "weight": weight,
            "caption_size": size, "caption_color": color(style.get("caption_color", "white")),
            "highlight": color(style.get("caption_active", style.get("highlight", "0xFFD21E"))),
            "tracks": [{"bottom": y * height + size * 1.2, "cues": cues} for y, cues in tracks.items()],
            "overlays": overlays}


def render(cfg, chunks, frames, frame_rate, end, font, ffmpeg, tmp, draft=False, guides=False):
    """frames: folder with 0001.png... Returns the silent mp4 in tmp, or None when fframes cannot be used."""
    if cfg.get("style", {}).get("renderer", "fframes") == "ffmpeg":
        return None
    try:
        width, height = cfg.get("size", [720, 1280])
        if cfg.get("fps", 30) != 30 or width * 16 != height * 9:
            raise Unavailable("it is set up for 9:16 at 30 fps")
        exe, env = program()
        work = os.path.join(tmp, "overlay")
        os.makedirs(os.path.join(work, "media"))
        spec = specification(cfg, chunks, end, font, draft, guides)
        shutil.copy(font, os.path.join(work, "media"))
        subprocess.run([ffmpeg, "-v", "error", "-y", "-framerate", str(frame_rate), "-i", os.path.join(frames, "%04d.png"),
                        "-t", str(end), "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "10", "-g", "30", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
                        "-color_primaries", "bt709", "-color_trc", "bt709", os.path.join(work, "media", "shot.mp4")], check=True)
        env["OVERLAY_DIR"] = work
        out = os.path.join(work, "picture.mp4")
        scale = ["--scale", str(width * (0.5 if draft else 1) / 720)]

        def run(*args):
            res = subprocess.run([exe, *args], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
            return "" if res.returncode == 0 else f"{args[0]} failed:\n" + (res.stdout + res.stderr)[-2500:]

        for problem in collisions(spec, spec["caption_size"]):
            print(f"WARNING: overlap: {problem}", flush=True)
        wanted = spec["caption_size"]
        while True:
            with open(os.path.join(work, "spec.json"), "w", encoding="utf-8") as fh:
                json.dump(spec, fh, ensure_ascii=False)
            problem = run("inspect", "--every", "0.1s", "--fail-on", "warning")
            if "exceeds caption width" not in problem or spec["caption_size"] < wanted * 0.6:
                break
            spec["caption_size"] = int(spec["caption_size"] * 0.92)  # a very long word: smaller text for all
        problem = problem or run("render", "-o", out, *scale)
        if problem:
            raise Unavailable(problem)
        if spec["caption_size"] != wanted:
            print(f"captions drawn at size {spec['caption_size']} instead of {wanted}, so the longest word fits")
        return out
    except (Unavailable, OSError, subprocess.CalledProcessError) as why:
        print(f"WARNING: plain ffmpeg captions used, because fframes could not draw them: {why}", flush=True)
        return None


if __name__ == "__main__":
    try:
        print("caption program ready:", program()[0])
    except Unavailable as why:
        sys.exit(f"fframes unavailable: {why}")
