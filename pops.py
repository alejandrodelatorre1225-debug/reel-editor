"""Moving extras shared by reel.py and story.py: pop-up cards above the head, and zooms that keep the picture alive.

A pop is {emoji, say, look: "bad"|"good"|"button", count: true}. Cards stay in a strip above the face, away from captions.
"""
import math, re, subprocess
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

TOP, HIGH, WIDE = 195, 300, 1080          # the strip pop-ups live in, as pixels of a 1080x1920 frame
FONT, EMOJI = "C:/Windows/Fonts/ariblk.ttf", "C:/Windows/Fonts/seguiemj.ttf"
TITLE = str(Path(__file__).resolve().parent / "fonts" / "Montserrat-SemiBold.ttf")   # free for commercial use, see fonts/OFL.txt
LOOKS = {None: ("#FFFFFF", "#111111"), "bad": ("#E5262B", "#FFFFFF"), "good": ("#FFE500", "#111111"), "button": ("#1D6BFF", "#FFFFFF")}

# What reel.py shows by itself when one of these words is said.
AUTO = {"money": "💰", "job": "💼", "jobs": "💼", "internship": "💼", "internships": "💼", "interview": "📅", "rejected": "❌",
        "rejection": "❌", "code": "💻", "coding": "💻", "github": "💻", "robot": "🤖", "ai": "🤖", "claude": "🤖", "motor": "⚙️",
        "engineering": "⚙️", "build": "🔨", "built": "🔨", "building": "🔨", "game": "🎮", "volleyball": "🏐", "basketball": "🏀",
        "video": "🎬", "videos": "🎬", "youtube": "▶️", "instagram": "📱", "phone": "📱", "views": "👀", "idea": "💡", "learned": "🧠",
        "learn": "🧠", "school": "🎓", "graduate": "🎓", "college": "🎓", "gym": "💪", "food": "🍔", "sleep": "😴", "broke": "💥",
        "broken": "💥", "failed": "💥", "works": "✅", "worked": "✅", "won": "🏆", "win": "🏆", "fast": "⚡", "fire": "🔥",
        "progress": "📈", "follow": "➕", "time": "⏰", "love": "❤️", "music": "🎵", "travel": "✈️", "car": "🚗"}


def auto(words, removed, fps, after=0):
    """Pops for reel.py: words are finished-video times [start frame, end frame, text]. At most one every 1.5 s."""
    out, free = [], after
    for a, b, w in words:
        key = re.sub(r"[^a-z]", "", w.lower())
        if key in AUTO and a >= free:
            out.append((round(a), round(a + 1.2 * fps), dict(emoji=AUTO[key], say=re.sub(r"[^\w' ]", "", w).upper())))
            free = a + 1.5 * fps
    return out


@lru_cache(None)
def card(emoji, say, look):
    fill, ink = LOOKS[look]
    size = 66
    font = ImageFont.truetype(FONT, size)
    face = ImageFont.truetype(EMOJI, 104 if say else 170)
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    if emoji:                             # cut the emoji to its own edges, so it sits in the middle of the card
        art = Image.new("RGBA", (500, 400))
        ImageDraw.Draw(art).text((80, 80), emoji.replace("\ufe0f", ""), font=face, embedded_color=True)
        art = art.crop(art.getbbox())
    ew = art.width if emoji else 0
    while say and probe.textlength(say, font=font) + ew + 120 > 900:
        size -= 4
        font = ImageFont.truetype(FONT, size)
    tw = probe.textlength(say, font=font) if say else 0
    w, h = round(ew + tw + (90 if say else 20) + (24 if emoji and say else 0)), 160 if say else 220
    im = Image.new("RGBA", (w + 24, h + 24))
    dr = ImageDraw.Draw(im)
    if say:
        dr.rounded_rectangle((14, 16, w + 14, h + 16), 42, fill=(0, 0, 0, 110))
        dr.rounded_rectangle((8, 8, w + 8, h + 8), 42, fill=fill)
    x = 8 + (45 if say else 10)
    if emoji:
        im.alpha_composite(art, (round(x), round(8 + (h - art.height) / 2)))
        x += ew + 24
    if say:
        dr.text((x, 8 + h / 2), say, font=font, fill=ink, anchor="lm")
    return im


@lru_cache(None)
def title(text):
    """The opening title: Montserrat on a plain white box. It holds still."""
    font, pad = ImageFont.truetype(TITLE, 62), (44, 30)
    lines = re.split(r"\\N|\n", text)
    if len(lines) == 1 and font.getlength(text) > 760:      # two lines of about the same length
        w = text.split()
        i = min(range(1, len(w)), key=lambda k: max(font.getlength(" ".join(w[:k])), font.getlength(" ".join(w[k:]))), default=1)
        lines = [" ".join(w[:i]), " ".join(w[i:])]
    size = 62
    while max(map(font.getlength, lines)) > 800 and size > 30:
        size -= 2
        font = ImageFont.truetype(TITLE, size)
    step = round(size * 1.22)
    im = Image.new("RGBA", (round(max(map(font.getlength, lines))) + 2 * pad[0], step * len(lines) + 2 * pad[1]), "#FFFFFF")
    for i, line in enumerate(lines):
        ImageDraw.Draw(im).text((im.width / 2, pad[1] + step * (i + 0.5)), line, font=font, fill="#000000", anchor="mm")
    return im


@lru_cache(None)
def bubble(src, name, small):
    """A round profile picture with the account name and a line under it."""
    im, d = Image.new("RGBA", (300, 296)), None
    d = ImageDraw.Draw(im)
    d.ellipse((58, 2, 242, 186), fill="#FFFFFF")
    pic = Image.open(src).convert("RGBA").resize((172, 172), Image.LANCZOS)
    im.alpha_composite(pic, (64, 8))
    for text, y, size, fill, ink in ((name, 188, 34, "#FFFFFF", "#111111"), (small, 240, 32, "#1D6BFF", "#FFFFFF")):
        if text:
            font = ImageFont.truetype(TITLE, size)
            w = font.getlength(text) + 32
            d.rounded_rectangle((150 - w / 2, y, 150 + w / 2, y + 48), 24, fill=fill)
            d.text((150, y + 24), text, font=font, fill=ink, anchor="mm")
    return im


def strip(path, pops, total, fps):
    """Draw every pop-up into one see-through video, so the final render has a single layer to add."""
    pops = sorted(pops, key=lambda p: p[0])
    pops = [(a, min(b, pops[i + 1][0]) if i + 1 < len(pops) else b, p) for i, (a, b, p) in enumerate(pops)]
    blank, now = bytes(WIDE * HIGH * 4), 0
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{WIDE}x{HIGH}", "-r", str(fps),
                           "-i", "-", "-c:v", "qtrle", str(path)], stdin=subprocess.PIPE)
    for f in range(total):
        while now < len(pops) and f >= pops[now][1]:
            now += 1
        if now == len(pops) or f < pops[now][0]:
            ff.stdin.write(blank)
            continue
        a, b, p = pops[now]
        if p.get("title"):
            im, frame = title(p["title"]), Image.new("RGBA", (WIDE, HIGH))
            frame.alpha_composite(im, ((WIDE - im.width) // 2, max(0, HIGH - im.height)))
            ff.stdin.write(frame.tobytes())
            continue
        if p.get("faces"):                # [[picture, name, line], ...]: left, then right. The last one pops in unless "still".
            frame, n = Image.new("RGBA", (WIDE, HIGH)), len(p["faces"])
            for i, one in enumerate(p["faces"]):
                im, t = bubble(*one), f - a if i == n - 1 and not p.get("still") else 99
                size = [0.3, 0.7, 1.0, 1.0, 1.0, 1.0][t] if t < 6 else 1
                im = im if size == 1 else im.resize((round(im.width * size), round(im.height * size)), Image.BILINEAR)
                frame.alpha_composite(im, ((250, 830)[i] - im.width // 2, (HIGH - im.height) // 2 + round(2 * math.sin(f / 9 + 2 * i))))
            ff.stdin.write(frame.tobytes())
            continue
        t, left, say = f - a, b - f, p.get("say", "")
        if p.get("count"):                # "300+" counts up to 300
            n = int(re.search(r"\d+", say)[0])
            say = re.sub(r"\d+", str(round(n * min(1, (t + 1) / 16))), say, count=1)
        im = card(p.get("emoji", ""), say, p.get("look"))
        size = [0.45, 0.8, 1.06, 1.14, 1.07, 1.0][t] if t < 6 else 1 + 0.02 * math.sin(t / 5)
        if left <= 3 and (now + 1 == len(pops) or pops[now + 1][0] > b):
            size *= [0.35, 0.7, 0.92][left - 1]
        im = im.resize((max(2, round(im.width * size)), max(2, round(im.height * size))), Image.BILINEAR)
        im = im.rotate(2.2 * math.sin(t / 7 + a), Image.BICUBIC, expand=True)
        frame = Image.new("RGBA", (WIDE, HIGH))
        frame.alpha_composite(im, ((WIDE - im.width) // 2, max(0, (HIGH - im.height) // 2)))
        ff.stdin.write(frame.tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("could not draw the pop-ups")


def zoom(n, frames, punch=None, start=0):
    """How close shot number n is: a slow drift, a different one each time, plus a quick punch-in at frame `punch`."""
    z0, z1 = [(1.0, 1.07), (1.13, 1.17), (1.08, 1.01), (1.12, 1.05)][n % 4]
    z = f"({z0}+({z1 - z0:.3f})*(on-{start})/{max(frames, 45)}"
    if punch is not None:
        z += f"+0.11*min(1,max(0,(on-{start + punch})/4))"
    return z + ")"


def move(z):
    """The ffmpeg filter for a zoom expression."""
    # perspective moves by fractions of a pixel, so slow zooms don't shake. The zoom holds on the face, not the middle.
    x0, y0 = f"W*0.52*(1-1/{z})", f"H*0.46*(1-1/{z})"
    x1, y1 = f"{x0}+W/{z}", f"{y0}+H/{z}"
    c = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
    return "perspective=" + ":".join(f"x{i}='{x}':y{i}='{y}'" for i, (x, y) in enumerate(c)) + ":interpolation=cubic:sense=source:eval=frame"
