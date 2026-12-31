"""Find Blender, ffmpeg and a caption font on whatever machine this runs on.

Order for each program: project.json ("blender" / "ffmpeg"), environment (BLENDER / FFMPEG), PATH,
then the usual install folders. Run `python tools.py` to see what was found.
"""
import glob
import os
import shutil
import subprocess
import sys

BLENDER_PLACES = [
    r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender 4.*\blender.exe",
    r"C:\tools\blender-4.*\blender.exe",
    r"D:\tools\blender-4.*\blender.exe",
    "/Applications/Blender.app/Contents/MacOS/Blender",
    "~/blender-4.*/blender",
    "/opt/blender-4.*/blender",
    "/usr/bin/blender",
    "/snap/bin/blender",
]
FFMPEG_PLACES = [r"C:\tools\ffmpeg.exe", r"D:\tools\ffmpeg.exe", r"C:\ffmpeg\bin\ffmpeg.exe", "/opt/homebrew/bin/ffmpeg",
                 "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg"]
FONTS = ["C:/Windows/Fonts/impact.ttf", "/System/Library/Fonts/Supplemental/Impact.ttf",
         "/Library/Fonts/Impact.ttf", "/usr/share/fonts/truetype/msttcorefonts/Impact.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"]


# the sound mix, shared by assemble.py and qa.py so that the check measures what gets written
VOICE_GAIN = 1.1
MUSIC_VOLUME = 0.42
DUCK = "sidechaincompress=threshold=0.025:ratio=5:attack=15:release=350"


def on_battery():
    """True when the machine is known to run on battery; False when plugged in or unknown."""
    try:
        if os.name == "nt":
            import ctypes

            class Power(ctypes.Structure):
                _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
                            ("saver", ctypes.c_ubyte), ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]

            power = Power()
            return bool(ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(power))) and power.ac == 0
        if sys.platform == "darwin":
            out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout
            return "Battery Power" in out
        states = []
        for path in glob.glob("/sys/class/power_supply/A*/online"):
            with open(path) as fh:
                states.append(fh.read().strip())
        return bool(states) and "1" not in states
    except OSError:
        return False


def find(name, cfg=None):
    """name: "blender" or "ffmpeg"."""
    for source, value in (("project.json", (cfg or {}).get(name)), (name.upper(), os.environ.get(name.upper()))):
        if value:
            if not (os.path.isfile(value) or shutil.which(value)):
                raise SystemExit(f"{source} points to a {name} that does not exist: {value}")
            return value
    found = shutil.which(name)
    if found:
        return found
    for pattern in BLENDER_PLACES if name == "blender" else FFMPEG_PLACES:
        hits = sorted(glob.glob(os.path.expanduser(pattern)))
        if hits:
            return hits[-1]
    raise SystemExit(f'{name} not found. Install it, put it on PATH, or set {name.upper()} '
                     f'(or "{name}" in project.json) to the program file.')


def font(wanted=None):
    if wanted:
        if not os.path.isfile(wanted):
            raise SystemExit(f"caption font not found: {wanted}")
        return wanted
    for path in FONTS:
        if os.path.isfile(path):
            return path
    raise SystemExit('no caption font found: set "style": {"font": "/path/to/a/bold.ttf"} in project.json')


def output_video(project, cfg):
    """output/<project folder name>.mp4 (or "name" in project.json), so files are recognisable."""
    project = os.path.abspath(project)
    return os.path.join(project, "output", (cfg.get("name") or os.path.basename(project)) + ".mp4")


if __name__ == "__main__":
    for label, get in (("blender", lambda: find("blender")), ("ffmpeg", lambda: find("ffmpeg")), ("font", font)):
        try:
            print(f"{label:8} {get()}")
        except SystemExit as missing:
            print(f"{label:8} MISSING: {missing}")
    import overlay
    try:
        print(f"fframes  {overlay.program()[0]}")
    except overlay.Unavailable as missing:
        print(f"fframes  MISSING, plain captions will be used: {missing}")
