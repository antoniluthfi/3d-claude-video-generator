"""Phone screens as pictures: chat, photo feed, offline, call, QR payment, lock screen, notifications.

python ui.py <project>      draws every screen into <project>/assets/ui/ (needs Pillow)

Original designs with no real app names or logos; keep it that way. The wording is a setting: project.json
"ui": {"contact", "history", "message", "clock", "merchant", "amount", "posts", "stories", "notes", "text"}
(any part may be left out, see DEFAULTS and TEXT). Feed pictures: assets/ui/photos/<name>.png, best made
from stills of your own shots; a missing one becomes a plain gradient. phone.py puts the screens in 3D.
"""
import json
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFont

OUT = "."
W, H = 720, 1520  # same aspect as the glass in phone.py

TEXT = {  # fixed wording of the screens; override any of it with project.json "ui": {"text": {...}}
    "today": "Hari ini", "last_seen": "terakhir dilihat", "type_here": "Ketik pesan", "feed_title": "Momen",
    "likes": "suka", "offline": "Tidak ada koneksi internet", "offline_hint": "Periksa jaringan lalu coba lagi.",
    "retry": "Coba lagi", "scan": "Scan QR untuk bayar", "processing": "Memproses...", "failed": "Pembayaran Gagal",
    "later": "24 jam kemudian", "now": "sekarang", "calling": "Memanggil...", "speaker": "Speaker",
    "mute": "Bisukan", "keypad": "Tombol",
}

DEFAULTS = {
    "contact": "Ibu",
    "clock": "07:42",
    "history": [["them", "Nak, sudah sampai kos?", "06.51"], ["me", "Sudah, Bu", "06.54"],
                ["them", "Sudah makan?", "06.58"]],
    "message": ["Bu, aku baik-baik", "aja di sini"],  # the lines of the message being typed and sent
    "merchant": "Warung Bu Sri",
    "amount": "Rp23.000",
    "stories": ["Cerita Anda", "ibu", "bayu", "nadia", "rio", "tari"],
    "posts": [["rani.jalanjalan", "Bandung", "neighbours", "1.284", "sore di teras, ngobrol sama tetangga"],
              ["dimas_selam", "Bunaken", "sea", "3.902", "ketemu ikan di dasar laut"],
              ["kota.malam", "Jakarta", "city", "8.117", "rame banget malam ini"],
              ["sita.kuliner", "Yogyakarta", "street", "642", "cari makan dulu"],
              ["bumi.kita", "Luar angkasa", "globe", "12.540", "rumah kita dari atas"]],
    "notes": [["Ibu", "Nak, kamu di mana?", "\U0001F4AC", "#25B366"],
              ["Keluarga Besar", "Tante Rini: 99+ pesan baru", "\U0001F468\u200d\U0001F469\u200d\U0001F467", "#25B366"],
              ["Bank", "Dana masuk Rp150.000", "\U0001F3E6", "#2D7DF6"],
              ["Pak Bos", "Meeting jam 9 jadi ya!", "\u2709", "#E0A020"],
              ["Ojek Online", "Driver ditemukan", "\U0001F6F5", "#1FA95B"],
              ["Video", "Siaran langsung dimulai", "\u25B6", "#E5364B"]],
}
CFG = dict(DEFAULTS)
COLORS = ["#E08A3C", "#2F7FD0", "#C2477F", "#2E9E76", "#7A4FB0", "#C07A2C"]
FACES = {"": ["C:/Windows/Fonts/segoeui.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
         "b": ["C:/Windows/Fonts/segoeuib.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
         "e": ["C:/Windows/Fonts/seguiemj.ttf", "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"]}
FACES["s"] = ["C:/Windows/Fonts/seguisb.ttf"] + FACES["b"]


def font(size, weight=""):
    for path in FACES[weight]:
        if os.path.isfile(path):
            return ImageFont.truetype(path, size)
    raise SystemExit(f"no font found for the phone screens, looked in: {FACES[weight]}")


def emoji(img, xy, ch, size):
    path = next((f for f in FACES["e"] if os.path.isfile(f)), None)
    if not path:
        return  # no emoji font: the coloured tile stays empty
    try:
        ImageDraw.Draw(img).text(xy, ch, font=ImageFont.truetype(path, size), embedded_color=True, anchor="mm")
    except OSError:  # bitmap emoji fonts only come in one size
        pass


def save(img, name):
    img.save(os.path.join(OUT, name + ".png"))


def avatar(img, x, y, r, color, letter):
    d = ImageDraw.Draw(img)
    d.ellipse((x - r, y - r, x + r, y + r), fill=color)
    d.text((x, y - 2), letter, font=font(int(r * 1.05), "s"), fill="white", anchor="mm")


def status_bar(d, clock, color="white", online=False):
    d.text((44, 34), clock, font=font(30, "s"), fill=color, anchor="lm")
    for i in range(4):  # phone signal
        d.rectangle((548 + i * 13, 44 - 6 - i * 6, 556 + i * 13, 44), fill=color)
    if not online:  # no data connection
        d.line((606, 24, 626, 44), fill="#FF5A68", width=5)
        d.line((626, 24, 606, 44), fill="#FF5A68", width=5)
    d.rounded_rectangle((640, 23, 690, 45), 6, outline=color, width=3)
    d.rectangle((645, 28, 672, 40), fill=color)
    d.rectangle((692, 29, 696, 39), fill=color)


def clock_icon(d, x, y, r, color, width=3):
    d.ellipse((x - r, y - r, x + r, y + r), outline=color, width=width)
    d.line((x, y - r * 0.6, x, y, x + r * 0.5, y), fill=color, width=width, joint="curve")


def ticks(d, x, y, color="#53BDEB"):
    for dx in (0, 11):
        d.line((x + dx, y, x + dx + 7, y + 8, x + dx + 22, y - 10), fill=color, width=3)


# ---------------------------------------------------------------- chat
def wallpaper():
    img = Image.new("RGB", (W, H), "#0B141A")
    d = ImageDraw.Draw(img)
    for row, y in enumerate(range(170, H - 130, 92)):
        for col, x in enumerate(range(30 + (row % 2) * 46, W, 96)):
            k = (row * 3 + col) % 4
            c = "#152029"
            if k == 0:
                d.ellipse((x, y, x + 26, y + 26), outline=c, width=3)
            elif k == 1:
                d.rounded_rectangle((x, y, x + 30, y + 22), 7, outline=c, width=3)
            elif k == 2:
                d.polygon(((x + 13, y), (x + 28, y + 26), (x - 2, y + 26)), outline=c, width=3)
            else:
                d.arc((x, y, x + 30, y + 30), 20, 300, fill=c, width=3)
    return img


def bubble(d, x0, y0, x1, y1, color, mine):
    d.rounded_rectangle((x0, y0, x1, y1), 22, fill=color)
    if mine:
        d.polygon(((x1 - 18, y0), (x1 + 15, y0), (x1 - 4, y0 + 24)), fill=color)
    else:
        d.polygon(((x0 + 18, y0), (x0 - 15, y0), (x0 + 4, y0 + 24)), fill=color)


def chat(typed="", sent=False):
    img = wallpaper()
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 164), fill="#1F2C34")
    status_bar(d, CFG["clock"])
    d.line((46, 98, 26, 114, 46, 130), fill="white", width=5, joint="curve")
    d.line((28, 114, 64, 114), fill="white", width=5)
    avatar(img, 112, 114, 37, "#E08A3C", CFG["contact"][0].upper())
    d.text((166, 100), CFG["contact"], font=font(36, "s"), fill="white", anchor="lm")
    d.text((166, 137), TEXT["last_seen"] + " " + CFG["history"][-1][2], font=font(23), fill="#8696A0", anchor="lm")
    d.rounded_rectangle((540, 100, 580, 128), 6, outline="white", width=4)  # video call
    d.polygon(((582, 108), (598, 98), (598, 130), (582, 120)), fill="white")
    d.arc((630, 96, 668, 134), 100, 200, fill="white", width=8)  # call
    for i in range(3):
        d.ellipse((694, 97 + i * 14, 701, 104 + i * 14), fill="white")

    d.rounded_rectangle((290, 196, 430, 240), 14, fill="#182229")
    d.text((360, 217), TEXT["today"], font=font(23), fill="#8696A0", anchor="mm")

    def theirs(y, lines, stamp):
        width = max(d.textlength(t, font=font(34)) for t in lines) + 56
        height = 46 * len(lines) + 52
        bubble(d, 34, y, 34 + max(width, 190), y + height, "#1F2C34", False)
        for i, t in enumerate(lines):
            d.text((60, y + 16 + 46 * i), t, font=font(34), fill="#E9EDEF")
        d.text((34 + max(width, 190) - 18, y + height - 24), stamp, font=font(21), fill="#8696A0", anchor="rm")
        return y + height + 18

    def mine(y, lines, stamp, pending=False):
        width = max(d.textlength(t, font=font(34)) for t in lines) + 62
        height = 46 * len(lines) + 56
        x0 = 686 - max(width, 250)
        bubble(d, x0, y, 686, y + height, "#005C4B", True)
        for i, t in enumerate(lines):
            d.text((x0 + 26, y + 16 + 46 * i), t, font=font(34), fill="#E9EDEF")
        if pending:
            d.text((616, y + height - 26), stamp, font=font(22), fill="#A7C4BD", anchor="rm")
            clock_icon(d, 648, y + height - 26, 14, "#D5E5E1")
        else:
            d.text((610, y + height - 26), stamp, font=font(22), fill="#A7C4BD", anchor="rm")
            ticks(d, 628, y + height - 28)
        return y + height + 18

    y = 264
    for who, line, stamp in CFG["history"]:
        y = (mine if who == "me" else theirs)(y, [line], stamp)
    if sent:
        mine(y, CFG["message"], CFG["clock"].replace(":", "."), pending=True)

    d.rounded_rectangle((16, H - 118, 604, H - 30), 44, fill="#1F2C34")
    emoji(img, (62, H - 74), "\U0001F60A", 40)
    if typed:
        d.text((104, H - 74), typed, font=font(32), fill="#E9EDEF", anchor="lm")
        x = 108 + d.textlength(typed, font=font(32))
        d.line((x, H - 92, x, H - 56), fill="#00A884", width=3)
    else:
        d.text((104, H - 74), TEXT["type_here"], font=font(32), fill="#8696A0", anchor="lm")
    d.ellipse((616, H - 118, 704, H - 30), fill="#00A884")
    if typed:
        d.polygon(((642, H - 96), (688, H - 74), (642, H - 52), (650, H - 74)), fill="white")
    else:
        d.rounded_rectangle((650, H - 98, 670, H - 66), 10, fill="white")
        d.arc((640, H - 92, 680, H - 54), 0, 180, fill="white", width=4)
        d.line((660, H - 54, 660, H - 46), fill="white", width=4)
    return img


# ---------------------------------------------------------------- photo feed
def heart(d, x, y, s, color, fill):
    pts = [(x, y + s), (x - s * 1.1, y - s * 0.1), (x - s * 0.9, y - s * 0.75), (x - s * 0.4, y - s * 0.85),
           (x, y - s * 0.35), (x + s * 0.4, y - s * 0.85), (x + s * 0.9, y - s * 0.75), (x + s * 1.1, y - s * 0.1)]
    d.polygon(pts, fill=fill, outline=color)
    d.line(pts + pts[:1], fill=color, width=4, joint="curve")


def photo(name, box=(720, 720), crop_y=0.12):
    path = os.path.join(OUT, "photos", name + ".png")
    if not os.path.isfile(path):
        return gradient(random.Random(name).choice(COLORS), "#141A26").resize(box)
    im = Image.open(path).convert("RGB")
    side = im.width
    top = int((im.height - side) * crop_y * 2)
    return im.crop((0, top, side, top + side)).resize(box)


def feed():
    posts = CFG["posts"]
    top, block = 320, 990
    img = Image.new("RGB", (W, top + block * len(posts) + 200), "black")
    d = ImageDraw.Draw(img)
    for i, name in enumerate(CFG["stories"]):
        x, color = 82 + i * 136, "#555F6D" if not i else COLORS[(i - 1) % len(COLORS)]
        d.ellipse((x - 60, 190 - 60, x + 60, 190 + 60), outline="#E8663C" if i else "#3A4049", width=6)
        avatar(img, x, 190, 50, color, name[0].upper())
        d.text((x, 280), name, font=font(23), fill="#E8E8E8", anchor="mm")
    for k, (user, place, pic, likes, caption) in enumerate(posts):
        y, color = top + k * block, COLORS[k % len(COLORS)]
        avatar(img, 54, y + 45, 30, color, user[0].upper())
        d.text((100, y + 30), user, font=font(28, "s"), fill="white", anchor="lm")
        d.text((100, y + 66), place, font=font(22), fill="#B8BCC2", anchor="lm")
        for i in range(3):
            d.ellipse((664 + i * 14, y + 42, 671 + i * 14, y + 49), fill="white")
        img.paste(photo(pic), (0, y + 92))
        yy = y + 92 + 720 + 38
        heart(d, 46, yy, 20, "#FF3B5C" if k % 2 == 0 else "white", "#FF3B5C" if k % 2 == 0 else "black")
        d.ellipse((96, yy - 20, 138, yy + 20), outline="white", width=4)
        d.polygon(((100, yy + 12), (94, yy + 26), (114, yy + 20)), fill="white")
        d.polygon(((168, yy - 18), (214, yy - 20), (190, yy + 22), (186, yy - 2)), outline="white", width=4)
        d.polygon(((660, yy - 22), (694, yy - 22), (694, yy + 22), (677, yy + 6), (660, yy + 22)), outline="white",
                  width=4)
        d.text((26, yy + 48), likes + " " + TEXT["likes"], font=font(26, "s"), fill="white", anchor="lm")
        d.text((26, yy + 88), user, font=font(26, "s"), fill="white", anchor="lm")
        d.text((36 + d.textlength(user, font=font(26, "s")), yy + 88), caption, font=font(26), fill="#E8E8E8",
               anchor="lm")
    return img


def feed_frame():
    """Fixed bars over the scrolling feed."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 130), fill="black")
    status_bar(d, CFG["clock"], online=False)
    d.text((28, 94), TEXT["feed_title"], font=font(46, "b"), fill="white", anchor="lm")
    heart(d, 596, 94, 19, "white", "black")
    d.polygon(((650, 78), (698, 74), (672, 116), (668, 94)), outline="white", width=4)
    d.rectangle((0, H - 116, W, H), fill="black")
    y = H - 64
    d.polygon(((72, y - 24), (46, y - 2), (46, y + 24), (98, y + 24), (98, y - 2)), fill="white")
    d.ellipse((196, y - 22, 232, y + 14), outline="white", width=5)
    d.line((227, y + 9, 242, y + 24), fill="white", width=5)
    d.rounded_rectangle((336, y - 24, 384, y + 24), 12, outline="white", width=5)
    d.line((346, y, 374, y), fill="white", width=5)
    d.line((360, y - 14, 360, y + 14), fill="white", width=5)
    d.rounded_rectangle((484, y - 24, 532, y + 24), 10, outline="white", width=5)
    d.polygon(((500, y - 12), (500, y + 12), (521, y)), fill="white")
    avatar(img, 648, y, 26, "#555F6D", "K")
    return img


def offline():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 130, W, H - 116), fill=(6, 8, 12, 240))
    d.text((360, 560), TEXT["offline"], font=font(40, "s"), fill="white", anchor="mm")
    d.text((360, 620), TEXT["offline_hint"], font=font(28), fill="#A8AFB8", anchor="mm")
    d.rounded_rectangle((230, 680, 490, 760), 16, fill="#2D7DF6")
    d.text((360, 718), TEXT["retry"], font=font(32, "s"), fill="white", anchor="mm")
    return img


# ---------------------------------------------------------------- call, payment, lock screen
def gradient(top, bottom):
    ramp = Image.linear_gradient("L").resize((W, H))
    return Image.composite(Image.new("RGB", (W, H), bottom), Image.new("RGB", (W, H), top), ramp)


def call(state):
    img = gradient("#20364F", "#0A1220")
    d = ImageDraw.Draw(img)
    status_bar(d, CFG["clock"])
    avatar(img, 360, 340, 120, "#E08A3C", CFG["contact"][0].upper())
    d.text((360, 540), CFG["contact"], font=font(70, "s"), fill="white", anchor="mm")
    d.text((360, 620), state, font=font(36), fill="#4BE08F" if state.startswith("00") else "#B8C4D4", anchor="mm")
    for i, label_ in enumerate((TEXT["speaker"], TEXT["mute"], TEXT["keypad"])):
        x = 140 + i * 220
        d.ellipse((x - 62, 918, x + 62, 1042), fill="#2B3F5A")
        for k in range(3 if i == 2 else 1):
            for j in range(3 if i == 2 else 1):
                r = 8 if i == 2 else 26
                cx, cy = x + (k - 1) * 26 * (i == 2), 980 + (j - 1) * 26 * (i == 2)
                d.ellipse((cx - r, cy - r, cx + r, cy + r), fill="white")
        d.text((x, 1090), label_, font=font(28), fill="#D0D8E4", anchor="mm")
    d.ellipse((290, 1250, 430, 1390), fill="#FF3B4E")
    d.arc((322, 1300, 398, 1370), 215, 325, fill="white", width=16)
    return img


def qr_pay():
    img = Image.new("RGB", (W, H), "#0B0F16")
    d = ImageDraw.Draw(img)
    status_bar(d, CFG["clock"])
    d.text((360, 130), TEXT["scan"], font=font(38, "s"), fill="white", anchor="mm")
    cam = (60, 260, 660, 860)
    d.rounded_rectangle(cam, 24, fill="#3A2C22")
    d.rounded_rectangle((160, 340, 560, 800), 14, fill="#F2F2F2")
    d.text((360, 385), "QRIS", font=font(52, "b"), fill="#D5202F", anchor="mm")
    rng = random.Random(5)
    for i in range(21):
        for j in range(21):
            corner = (i < 7 and j < 7) or (i < 7 and j > 13) or (i > 13 and j < 7)
            a, b = i if i < 7 else i - 14, j if j < 7 else j - 14
            on = (max(abs(a - 3), abs(b - 3)) != 2) if corner else rng.random() < 0.48
            if on:
                d.rectangle((192 + i * 16, 440 + j * 16, 207 + i * 16, 455 + j * 16), fill="#111111")
    for x, sx in ((90, 1), (630, -1)):
        for y, sy in ((290, 1), (830, -1)):
            d.line((x, y + 70 * sy, x, y, x + 70 * sx, y), fill="#21E6FF", width=9, joint="curve")
    d.text((360, 940), CFG["merchant"], font=font(42, "s"), fill="white", anchor="mm")
    d.text((360, 1020), CFG["amount"], font=font(78, "b"), fill="white", anchor="mm")
    d.rounded_rectangle((60, 1340, 660, 1440), 50, fill="#1E2B3E")
    d.text((360, 1388), TEXT["processing"], font=font(34, "s"), fill="#8FA3BF", anchor="mm")
    return img


def qr_fail():
    img = Image.new("RGB", (W, H), "#0B0F16")
    d = ImageDraw.Draw(img)
    status_bar(d, CFG["clock"])
    d.ellipse((240, 380, 480, 620), fill="#FF3B4E")
    for a, b in (((305, 445), (415, 555)), ((415, 445), (305, 555))):
        d.line((*a, *b), fill="white", width=26)
    d.text((360, 720), TEXT["failed"], font=font(52, "b"), fill="white", anchor="mm")
    d.text((360, 800), TEXT["offline"], font=font(32), fill="#A8AFB8", anchor="mm")
    d.text((360, 920), CFG["amount"], font=font(64, "s"), fill="#6B7585", anchor="mm")
    d.rounded_rectangle((60, 1340, 660, 1440), 50, fill="#2D7DF6")
    d.text((360, 1388), TEXT["retry"], font=font(34, "s"), fill="white", anchor="mm")
    return img


def lock():
    img = gradient("#1B2B55", "#3A1F4D")
    d = ImageDraw.Draw(img)
    status_bar(d, CFG["clock"], online=True)
    d.text((360, 190), CFG["clock"], font=font(150), fill="white", anchor="mm")
    d.text((360, 295), TEXT["later"], font=font(34), fill="#D8DEF0", anchor="mm")
    return img


def note(title, body, icon, color):
    img = Image.new("RGBA", (660, 164), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 659, 163), 36, fill=(236, 240, 250, 255))
    d.rounded_rectangle((24, 40, 108, 124), 22, fill=color)
    emoji(img, (66, 82), icon, 48)
    d.text((134, 56), title, font=font(34, "b"), fill="#10141C", anchor="lm")
    d.text((134, 108), body, font=font(30), fill="#333B4A", anchor="lm")
    d.text((636, 52), TEXT["now"], font=font(24), fill="#7A8296", anchor="rm")
    return img


def render(project):
    global OUT
    project = os.path.abspath(project)
    with open(os.path.join(project, "project.json"), encoding="utf-8") as fh:
        settings = json.load(fh).get("ui", {})
    TEXT.update(settings.get("text", {}))
    CFG.update({k: v for k, v in settings.items() if k != "text"})
    OUT = os.path.join(project, "assets", "ui")
    os.makedirs(OUT, exist_ok=True)
    full = " ".join(CFG["message"])
    for i in range(10):  # typing, one picture per step
        save(chat(full[:round(len(full) * i / 9)]), f"chat_{i}")
    save(chat(sent=True), "chat_sent")
    save(feed(), "feed")
    save(feed_frame(), "feed_frame")
    save(offline(), "offline")
    save(call(TEXT["calling"]), "call_wait")
    save(call("00:01"), "call_ok")
    save(qr_pay(), "qr_pay")
    save(qr_fail(), "qr_fail")
    save(lock(), "lock")
    for i, n in enumerate(CFG["notes"]):
        save(note(*n), f"note_{i}")
    print("screens written to", OUT)


if __name__ == "__main__":
    render(sys.argv[1])
