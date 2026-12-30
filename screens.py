"""Full-screen animated cutaways for story.py: b-roll {"draw": "stage", "args": [...]}. Everything shown is invented; no real mail or calendar is read.

Each function returns one 1080x1920 picture for frame f of n. Keep things between y 330 and 1330: captions sit below that.
"""
import math, random
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
WIN = "C:/Windows/Fonts/"
FACES = {"black": WIN + "ariblk.ttf", "ui": WIN + "segoeui.ttf", "bold": WIN + "segoeuib.ttf", "code": WIN + "consola.ttf",
         "title": str(Path(__file__).resolve().parent / "fonts" / "Montserrat-SemiBold.ttf")}


@lru_cache(None)
def font(kind, size):
    return ImageFont.truetype(FACES[kind], size)


@lru_cache(None)
def emoji(e, size):
    im = Image.new("RGBA", (size * 2, size * 2))
    ImageDraw.Draw(im).text((size // 3, size // 3), e.replace("\ufe0f", ""), font=ImageFont.truetype(WIN + "seguiemj.ttf", size), embedded_color=True)
    return im.crop(im.getbbox())


def ease(x):
    x = min(1, max(0, x))
    return 1 - (1 - x) ** 3


def slam(t):
    return [1.9, 1.5, 1.2, 0.94, 0.97, 1.0][max(0, t)] if t < 6 else 1.0


@lru_cache(None)
def backdrop(top, bottom):
    im = Image.new("RGB", (1, 2))
    im.putpixel((0, 0), top); im.putpixel((0, 1), bottom)
    return im.resize((W, H), Image.BICUBIC)


def paste(im, art, cx, cy, size=1.0):
    if size != 1:
        art = art.resize((max(1, round(art.width * size)), max(1, round(art.height * size))), Image.BILINEAR)
    im.paste(art, (round(cx - art.width / 2), round(cy - art.height / 2)), art)


@lru_cache(None)
def words(text, kind, size, fill, wide=820):
    """Centred text on a see-through picture, on as many lines as it needs."""
    ft, lines = font(kind, size), [""]
    for w in text.split():
        if ft.getlength(f"{lines[-1]} {w}") > wide and lines[-1]:
            lines.append("")
        lines[-1] = f"{lines[-1]} {w}".strip()
    step = round(size * 1.15)
    im = Image.new("RGBA", (round(max(map(ft.getlength, lines))) + 20, step * len(lines) + 20))
    for i, l in enumerate(lines):
        ImageDraw.Draw(im).text((im.width / 2, 10 + step * (i + 0.5)), l, font=ft, fill=fill, anchor="mm")
    return im


COLORS = {1: ((36, 99, 235), (12, 30, 92)), 2: ((22, 163, 116), (4, 54, 48)), 3: ((234, 62, 52), (98, 8, 30)),
          4: ((245, 140, 20), (128, 44, 4)), 5: ((147, 60, 234), (46, 10, 98))}


def stage(f, n, number, name, icon):
    """STAGE 3 slams in, with five dots showing how far along we are."""
    im = backdrop(*COLORS[number]).copy()
    paste(im, words("STAGE", "black", 120, "#FFFFFF"), W / 2, 420, ease(f / 5))
    paste(im, words(str(number), "black", 520, "#FFE500"), W / 2 - (130 if f >= 4 else 0) * ease((f - 4) / 5), 740, slam(f))
    if f >= 4:
        paste(im, emoji(icon, 260), W / 2 + 190, 750, slam(f - 4))
        paste(im, words(name, "black", 92, "#FFFFFF"), W / 2, 1120, slam(f - 4))
    d = ImageDraw.Draw(im)
    for i in range(5):
        x = W / 2 + (i - 2) * 90
        d.ellipse((x - 20, 1290, x + 20, 1330), fill="#FFE500" if i < number else None, outline="#FFFFFF", width=5)
    if f < 3:
        im = Image.blend(im, Image.new("RGB", (W, H), "white"), [0.8, 0.45, 0.2][f])
    dx = [0, 0, 0, 14, -10, 6][f] if f < 6 else 0
    return im.transform((W, H), Image.AFFINE, (1, 0, dx, 0, 1, dx)) if dx else im


def cursor(d, x, y):
    p = [(0, 0), (0, 74), (18, 58), (30, 88), (44, 82), (32, 53), (56, 53)]
    d.polygon([(x + a, y + b) for a, b in p], fill="#111111", outline="#FFFFFF", width=4)


def plan(f, n):
    """A made-up checkout: the pointer comes in and presses the button."""
    im = backdrop((250, 246, 238), (232, 220, 200)).copy()
    d, hit = ImageDraw.Draw(im), round(n * 0.55)
    d.rounded_rectangle((130, 390, 950, 1290), 48, fill="#FFFFFF", outline="#D9CFBE", width=4)
    paste(im, emoji("🤖", 170), W / 2, 530)
    paste(im, words("Claude plan", "bold", 70, "#222222"), W / 2, 690)
    paste(im, words("$20", "black", 200, "#111111"), W / 2, 850, 1 + 0.05 * math.sin(f / 4))
    paste(im, words("every month", "ui", 52, "#666666"), W / 2, 985)
    down = hit <= f < hit + 4
    d.rounded_rectangle((210 + 8 * down, 1080 + 5 * down, 870 - 8 * down, 1220 - 5 * down), 40, fill="#16A34A" if f >= hit + 3 else "#D97745")
    paste(im, words("Goodbye, $20" if f >= hit + 3 else "Fine. Take it.", "bold", 60, "#FFFFFF"), W / 2, 1150)
    e = ease(f / max(1, hit - 2))
    cursor(d, 960 - 260 * e, 1420 - 270 * e)
    if f >= hit + 3:
        for i in range(7):
            t = f - hit - 3
            paste(im, emoji("💸", 90), 200 + i * 115, 1080 - t * (16 + i * 7 % 13) - i % 3 * 50)
    return im


CODE = ["#include <stdio.h>", "", "int main(void) {", "  int grades[5];", "  for (int i = 0; i <= 5; i++)", "    grades[i] = 100", "  printf(\"%d\\n\", grade);",
        "  return O;", "}"]
FIXED = {4: "  for (int i = 0; i < 5; i++)", 5: "    grades[i] = 100;", 6: "  printf(\"%d\\n\", grades[0]);", 7: "  return 0;"}


def debug(f, n):
    """Homework code: red lines turn green one after another."""
    im = backdrop((18, 20, 30), (18, 20, 30)).copy()
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((90, 360, 990, 1300), 32, fill="#1E2130", outline="#3A3F58", width=3)
    d.rounded_rectangle((90, 360, 990, 440), 32, fill="#2A2E42")
    for i, c in enumerate(("#FF5F57", "#FEBC2E", "#28C840")):
        d.ellipse((124 + i * 46, 386, 152 + i * 46, 414), fill=c)
    d.text((W / 2, 400), "homework.c", font=font("ui", 36), fill="#AEB4CC", anchor="mm")
    left = 4
    for i, line in enumerate(CODE):
        y, at = 470 + i * 72, n * (0.3 + 0.13 * (i - 4))
        if i in FIXED:
            done = f >= at
            left -= done
            d.rectangle((92, y - 6, 988, y + 60), fill="#143D2B" if done else ("#5A1B26" if f // 5 % 2 or f > 12 else "#7A2030"))
            line = FIXED[i] if done else line
        d.text((112, y), str(i + 1), font=font("code", 42), fill="#5B6180")
        d.text((170, y), line, font=font("code", 45), fill="#E6E9F5")
    d.rounded_rectangle((130, 1160, 950, 1270), 28, fill="#16A34A" if not left else "#DC2626")
    paste(im, words("0 errors" if not left else f"{left} error{'s' * (left > 1)}", "bold", 60, "#FFFFFF"), W / 2, 1213)
    return im


@lru_cache(None)
def week():
    """A made-up week with every label smeared out."""
    rnd, im = random.Random(4), Image.new("RGB", (900, 940), "#FFFFFF")
    d = ImageDraw.Draw(im)
    for x in range(5):
        d.text((90 + x * 180, 40), "MTWTF"[x], font=font("bold", 44), fill="#333333", anchor="mm")
        d.line((x * 180, 80, x * 180, 940), fill="#DDDDDD", width=3)
    for y in range(80, 940, 107):
        d.line((0, y, 900, y), fill="#E6E6E6", width=3)
    for x, y, h, c in ((0, 0, 2, "#4F8DF7"), (0, 4, 1, "#33B679"), (1, 1, 2, "#F5B301"), (1, 5, 2, "#8E63CE"), (2, 0, 1, "#33B679"),
                       (3, 0, 1, "#F5B301"), (3, 5, 2, "#33B679"), (4, 1, 3, "#4F8DF7"), (4, 6, 1, "#8E63CE")):
        block(d, x * 180, 80 + y * 107, h, c, rnd)
    return im


def block(d, x, y, h, c, rnd):
    d.rounded_rectangle((x + 6, y + 5, x + 174, y + h * 107 - 5), 14, fill=c)
    for i in range(2):
        d.rounded_rectangle((x + 20, y + 22 + i * 32, x + rnd.randint(90, 155), y + 40 + i * 32), 9, fill="#FFFFFF")


def calendar(f, n):
    """Two things clash on Wednesday; the red one shakes, then slides to a free spot."""
    im = backdrop((214, 236, 255), (150, 190, 235)).copy()
    im.paste(week().filter(ImageFilter.GaussianBlur(3)), (90, 370))
    d, go = ImageDraw.Draw(im), n * 0.55
    e = ease((f - go) / 8)
    block(d, 90 + 360, 370 + 80 + 3 * 107, 2, "#4F8DF7", random.Random(1))
    shake = 9 * math.sin(f * 1.9) if f < go else 0
    block(d, 90 + 360 + shake + 180 * e, 370 + 80 + 3 * 107 + 45 * (1 - e) - 107 * e, 2, "#33B679" if e > 0.9 else "#E5262B", random.Random(2))
    if e > 0.9:
        paste(im, emoji("✅", 240), 90 + 630, 820, slam(int(f - go - 5)))
    elif f < go:
        paste(im, emoji("⚠️", 170), 90 + 450 + shake, 640)
    return im


def chat(f, n, ask, reply, icon="", who="🤖"):
    """You ask, it types, it answers. `who` is the face of the one answering."""
    im = backdrop((24, 24, 32), (40, 34, 56)).copy()
    d, at = ImageDraw.Draw(im), round(n * 0.62)
    q, up = words(ask, "bold", 66, "#FFFFFF", 560), ease(f / 6)
    d.rounded_rectangle((950 - q.width - 60, 420 + 60 * (1 - up), 950, 420 + q.height + 50 + 60 * (1 - up)), 46, fill="#1D6BFF")
    paste(im, q, 950 - q.width / 2 - 30, 445 + q.height / 2 + 60 * (1 - up))
    y = 420 + q.height + 130
    paste(im, emoji(who, 110), 160, y + 70)
    if f < at:
        d.rounded_rectangle((240, y, 470, y + 130), 46, fill="#FFFFFF")
        for i in range(3):
            c = y + 65 - 14 * max(0, math.sin(f / 3 - i))
            d.ellipse((290 + i * 50, c - 14, 318 + i * 50, c + 14), fill="#888888")
        return im
    a, s = words(reply, "black", 84, "#111111", 600), slam(f - at)
    s = 1 if s > 1.3 else s
    box = Image.new("RGBA", (a.width + 80, a.height + 60))
    ImageDraw.Draw(box).rounded_rectangle((0, 0, box.width - 1, box.height - 1), 46, fill="#FFFFFF")
    box.alpha_composite(a, (40, 30))
    paste(im, box, 240 + box.width / 2, y + box.height / 2, s)
    if icon:
        paste(im, emoji(icon, 210), W / 2 + 40, min(1220, y + box.height + 170), slam(f - at))
    return im


@lru_cache(None)
def mail():
    rnd, im = random.Random(9), Image.new("RGB", (900, 1700), "#FFFFFF")
    d = ImageDraw.Draw(im)
    for i in range(14):
        y = i * 120
        d.ellipse((30, y + 22, 106, y + 98), fill=rnd.choice(("#4F8DF7", "#33B679", "#F5B301", "#8E63CE", "#E67C73")))
        d.rounded_rectangle((136, y + 26, 136 + rnd.randint(180, 330), y + 54), 12, fill="#333333")
        d.rounded_rectangle((136, y + 70, 136 + rnd.randint(380, 600), y + 92), 10, fill="#AAAAAA")
        d.line((0, y + 119, 900, y + 119), fill="#E4E4E4", width=3)
    return im.filter(ImageFilter.GaussianBlur(5))


def inbox(f, n):
    """A blurred inbox gets ticked off from the top. The bars were never real text."""
    im = backdrop((255, 226, 214), (236, 150, 130)).copy()
    im.paste(mail().crop((0, 0, 900, 820)), (90, 500))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((90, 360, 990, 500), 30, fill="#C5221F")
    done = min(6, int(f / max(1, n * 0.8) * 7))
    d.text((130, 430), "Inbox", font=font("bold", 70), fill="#FFFFFF", anchor="lm")
    d.text((950, 430), str(round(1204 * (1 - ease(f / (n * 0.85))))), font=font("black", 70), fill="#FFE500", anchor="rm")
    for i in range(done + 1):
        if i < 7 and f / max(1, n * 0.8) * 7 > i + 0.3:
            paste(im, emoji("✅", 84), 910, 560 + i * 120)
    return im


def feed(f, n):
    """An endless wall of other people's reels, all of them huge."""
    im, rnd = backdrop((8, 8, 12), (8, 8, 12)).copy(), random.Random(3)
    d, off = ImageDraw.Draw(im), 2600 * ease(f / n) 
    icons = "🏋️🍕🚗🐶💃🏀🎸🌮🏝️😂🐱🎮".replace("\ufe0f", "")
    for r in range(9):
        for c in range(3):
            hue, k = rnd.random(), rnd.choice(icons)
            views = rnd.choice(("1.2M", "890K", "4.7M", "312K", "2.1M", "9.8M", "640K"))
            y = r * 520 - off + 60 * (c % 2)
            y = y + 520 * 9 if y < -520 else y
            if y > H:
                continue
            col = tuple(round(70 + 130 * (0.5 + 0.5 * math.sin(6.28 * (hue + j / 3)))) for j in range(3))
            d.rectangle((c * 360 + 4, y, c * 360 + 356, y + 512), fill=col)
            paste(im, emoji(k, 150), c * 360 + 180, y + 220)
            d.polygon([(c * 360 + 24, y + 440), (c * 360 + 24, y + 484), (c * 360 + 60, y + 462)], fill="#FFFFFF")
            d.text((c * 360 + 74, y + 462), views, font=font("bold", 50), fill="#FFFFFF", anchor="lm")
    return im


def views(f, n):
    """The number runs away."""
    im = backdrop((20, 10, 50), (190, 30, 90)).copy()
    paste(im, emoji("👀", 300), W / 2, 520, 1 + 0.06 * math.sin(f / 2.5))
    x = min(1, f / (n * 0.9))
    paste(im, words(f"{round(10 ** (1 + 5.7 * x)):,}", "black", 150, "#FFE500", 2000), W / 2, 820, 1 + 0.03 * math.sin(f * 1.3))
    paste(im, words("VIEWS", "black", 110, "#FFFFFF"), W / 2, 980)
    d, pts = ImageDraw.Draw(im), [(140 + 780 * i / 40, 1310 - 210 * (i / 40) ** 3) for i in range(int(40 * x) + 1)]
    if len(pts) > 1:
        d.line(pts, fill="#4ADE80", width=16, joint="curve")
    return im


def editor(f, n, frames, said):
    """This very video inside the editor: preview playing in step, transcript lighting up, clips on a timeline."""
    files = shots(frames)
    im = backdrop((16, 17, 24), (16, 17, 24)).copy()
    d = ImageDraw.Draw(im)
    e = ease((f - 3) / 9)
    pic = Image.open(files[min(f, len(files) - 1)])
    if e < 0.02:
        return pic.convert("RGB")
    d.rounded_rectangle((60, 340, 1020, 1330), 28, fill="#232530")
    d.text((100, 380), "editing", font=font("bold", 38), fill="#E6E9F5", anchor="lm")
    for i, w in enumerate(said):
        on = f / n * len(said) >= i
        y = 440 + i * 62
        d.rounded_rectangle((590, y, 600 + 40 + font("bold", 38).getlength(w), y + 52), 12, fill="#FFE500" if on else "#363A4B")
        d.text((615, y + 25), w, font=font("bold", 38), fill="#111111" if on else "#9AA0B8", anchor="lm")
    for i, (a, b, c) in enumerate(((0, .22, "#4F8DF7"), (.23, .4, "#4F8DF7"), (.41, .72, "#4F8DF7"), (.73, 1, "#4F8DF7"),
                                   (.05, .15, "#F5B301"), (.3, .5, "#F5B301"), (.62, .7, "#F5B301"), (.8, .95, "#F5B301"))):
        y = 1140 + 84 * (i > 3)
        d.rounded_rectangle((90 + 900 * a, y, 90 + 900 * b, y + 70), 12, fill=c)
    x = 90 + 900 * (0.55 + 0.4 * f / n)
    d.rectangle((x - 4, 1115, x + 4, 1310), fill="#FF3B30")
    w = round(1080 + (380 - 1080) * e)
    h = round(w * 16 / 9)
    im.paste(pic.resize((w, h), Image.BILINEAR), (round(130 * e), round(430 * e)))
    return im


@lru_cache(None)
def shots(folder):
    return sorted(Path(folder).glob("*.jpg"))


def dot(f, n, src, box):
    """A picture of your own, with a red ring drawn around `box`."""
    im = still(src).copy()
    x0, y0, x1, y1 = box
    ImageDraw.Draw(im).arc((x0, y0, x1, y1), -90, -90 + 360 * ease((f - 6) / 9), fill="#FF2020", width=14)
    return im


@lru_cache(None)
def still(src):
    im = Image.open(src).convert("RGB")
    return im.resize((W, round(im.height * W / im.width)), Image.LANCZOS).crop((0, 0, W, H))


def days(f, n):
    """The queue of daily videos: one tile after another gets done."""
    im = backdrop((20, 22, 34), (52, 24, 84)).copy()
    d = ImageDraw.Draw(im)
    for i in range(9):
        x, y, done = 115 + i % 3 * 290, 380 + i // 3 * 310, f / (n * 0.85) * 9 > i
        d.rounded_rectangle((x, y, x + 270, y + 285), 30, fill="#7C3AED" if done else "#343850")
        paste(im, words(f"DAY {i + 1}", "black", 54, "#FFFFFF"), x + 135, y + 70)
        paste(im, emoji("🎬" if not done else "✅", 110), x + 135, y + 185)
    return im


@lru_cache(None)
def cork(page, corners, photos):
    """A pin board with a photographed page in the middle (cut out along `corners`) and snapshots around it."""
    rnd = random.Random(5)
    im = Image.effect_noise((1050, 1850), 60).convert("L").resize((2100, 3700), Image.BICUBIC)
    im = Image.merge("RGB", [im.point(lambda v, a=a, k=k: round(a + (v - 128) * k)) for a, k in ((176, .35), (124, .3), (78, .25))])
    pic = Image.open(page).convert("RGB")
    cut = Image.new("L", pic.size)
    ImageDraw.Draw(cut).polygon([tuple(c) for c in corners], fill=255)
    dark = Image.new("RGB", pic.size, (30, 15, 5))
    im.paste(dark, (160, 1330), cut.filter(ImageFilter.GaussianBlur(14)).point(lambda v: v // 2))
    im.paste(pic, (140, 1300), cut)
    for src, x, y, w, turn in photos:
        p = Image.open(src).convert("RGB")
        p = p.resize((w, round(p.height * w / p.width)), Image.LANCZOS)
        card = Image.new("RGBA", (w + 50, p.height + 130), "#FBF8F0")
        card.paste(p, (25, 25))
        card = card.rotate(turn, Image.BICUBIC, expand=True)
        im.paste((40, 22, 10), (x + 14, y + 18), card.getchannel("A").point(lambda v: v // 2))
        im.paste(card, (x, y), card)
    return im


def board(f, n, page, corners, photos, spots, step, name=""):
    """The camera runs along red string to spot number `step` and rings it. step 0 pulls back to show the whole plan."""
    # `spots` are [x, y, radius] on the page picture.
    im = cork(page, tuple(map(tuple, corners)), tuple(map(tuple, photos))).copy()
    d, at = ImageDraw.Draw(im), [(140 + x, 1300 + y, r) for x, y, r in spots]
    pins = [(x + r * 0.75, y - r * 0.95) for x, y, r in at]
    last = step or len(at)
    go = ease((f - 1) / 9)

    def string(a, b, part=1.0):
        k = max(1, round(24 * part))
        pts = [(a[0] + (b[0] - a[0]) * i / 24, a[1] + (b[1] - a[1]) * i / 24 + 26 * math.sin(math.pi * i / 24)) for i in range(k + 1)]
        d.line([(x + 5, y + 9) for x, y in pts], fill=(60, 30, 20), width=9)
        d.line(pts, fill=(214, 18, 28), width=9, joint="curve")

    def ring(x, y, r, part):
        pts = [(x + r * (1 + .05 * math.sin(3 * a)) * math.cos(a), y + r * (1 + .04 * math.cos(2 * a)) * math.sin(a))
               for a in (-1.9 + 6.9 * part * i / 60 for i in range(61))]
        d.line(pts, fill=(226, 20, 30), width=11, joint="curve")

    for i in range(1, last):
        string(pins[i - 1], pins[i], go if i == last - 1 and step else 1)
    if not step:
        for i, (_, x, y, w, _) in enumerate(photos):
            string((x + w / 2, y + 40), pins[min(i + 1, len(pins) - 1)], ease((f - 4 * i) / 10))
    for i in range(last):
        part = ease((f - 7) / 9) if i == last - 1 and step else 1
        if part > 0:
            ring(*at[i], part)
        x, y = pins[i]
        if i < last - 1 or go > 0.8 or not step:
            d.ellipse((x - 17, y - 9, x + 25, y + 33), fill=(60, 30, 20))
            d.ellipse((x - 20, y - 20, x + 20, y + 20), fill=(235, 40, 40))
            d.ellipse((x - 11, y - 13, x + 1, y - 1), fill=(255, 190, 190))
    here = at[last - 1]
    if step:
        was = at[max(0, step - 2)]
        x, y = was[0] + (here[0] - was[0]) * go, was[1] + (here[1] - was[1]) * go
        w = 2 * here[2] * 1.75 * (1.25 - 0.25 * go if step == 1 else 1 + 0.5 * math.sin(math.pi * go)) * (1 - 0.0012 * f)
    else:
        e = ease(f / max(1, n * 0.5))
        x, y, w = here[0] + (1050 - here[0]) * e, here[1] + (1850 - here[1]) * e, 700 + 1360 * e
    h = w * H / W
    x0, y0 = min(max(0, x - w / 2), 2100 - w), min(max(0, y - h * (0.45 if step else 0.5)), 3700 - h)
    out = im.transform((W, H), Image.AFFINE, (w / W, 0, x0, 0, h / H, y0), Image.BICUBIC)
    if step and f >= 2:
        t = words(f"STEP {step}", "black", 120, "#FFE500")
        tag = Image.new("RGBA", (t.width + 60, t.height + 10), (17, 17, 17, 255))
        tag.alpha_composite(t, (30, 0))
        paste(out, tag.rotate(3, Image.BICUBIC, expand=True), W / 2, 420, slam(f - 2))
        if name and f >= 8:
            t = words(name, "black", 76, "#FFFFFF")
            tag = Image.new("RGBA", (t.width + 50, t.height + 10), (214, 18, 28, 255))
            tag.alpha_composite(t, (25, 0))
            paste(out, tag.rotate(-2, Image.BICUBIC, expand=True), W / 2, 1290, slam(f - 8))
    return out


def tunnel(f, n, frames):
    """You watching the video of you watching the video."""
    files = shots(frames)
    pic = Image.open(files[min(f, len(files) - 1)]).convert("RGB")
    out, e = pic.copy(), ease(f / 14)
    for i in range(1, 6):
        k = 0.74 ** i + (1 - e) * (1 - 0.74 ** i) * 1.05
        if k >= 1:
            continue
        w, h = round(W * k), round(H * k)
        small = Image.new("RGB", (w + 2 * max(4, round(26 * k)), h + 2 * max(4, round(26 * k))), "#0B0B0D")
        small.paste(pic.resize((w, h), Image.BILINEAR), ((small.width - w) // 2, (small.height - h) // 2))
        turn = small.convert("RGBA").rotate(2.5 * math.sin(f / 9 + i), Image.BICUBIC, expand=True)
        out.paste(turn, ((W - turn.width) // 2, round(H * 0.47 - turn.height / 2)), turn)
    return out


@lru_cache(None)
def letter(seed):
    """An invented letter: the lines are bars, never words."""
    rnd, im = random.Random(seed), Image.new("RGBA", (620, 760), "#FFFFFF")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 619, 759), outline="#C9C9C9", width=4)
    d.rounded_rectangle((50, 50, 250, 90), 14, fill=rnd.choice(("#4F8DF7", "#33B679", "#8E63CE", "#E67C73")))
    for i in range(11):
        d.rounded_rectangle((50, 150 + i * 50, rnd.randint(380, 570), 172 + i * 50), 9, fill="#B9BDC8")
    stamp = words("NO", "black", 200, "#D61C1C", 2000)
    ImageDraw.Draw(stamp).rectangle((4, 24, stamp.width - 5, stamp.height - 12), outline="#D61C1C", width=16)
    im.alpha_composite(stamp.rotate(16, Image.BICUBIC, expand=True), (110, 260))
    return im


def letters(f, n):
    """Rejection letters pile up."""
    im = backdrop((58, 62, 80), (20, 22, 32)).copy()
    for i in range(12):
        t = f - i * max(1.5, n * 0.8 / 12)
        if t >= 0:
            r = random.Random(i)
            paste(im, letter(i).rotate(r.uniform(-24, 24), Image.BICUBIC, expand=True), W / 2 + r.uniform(-170, 170), 830 + r.uniform(-190, 170), slam(int(t)))
    return im


def island(f, n):
    """One small island. The laptop leaves."""
    im = backdrop((90, 190, 255), (255, 214, 150)).copy()
    d = ImageDraw.Draw(im)
    paste(im, emoji("☀️", 230), 830, 470, 1 + 0.03 * math.sin(f / 5))
    d.rectangle((0, 1150, W, H), fill=(24, 120, 190))
    for r in range(8):
        for c in range(7):
            x = c * 190 + (r % 2) * 95 + 24 * math.sin(f / 9 + r) - 60
            d.arc((x, 1200 + r * 95, x + 110, 1240 + r * 95), 200, 340, fill=(120, 200, 240), width=8)
    d.ellipse((190, 1050, 890, 1330), fill=(240, 208, 140))
    paste(im, emoji("🌴", 520), 350, 850)
    paste(im, emoji("🧍", 330), 620, 960 - 10 * abs(math.sin(f / 4)))
    go = n * 0.42
    if f < go:
        paste(im, emoji("💻", 190), 780, 1020)
    else:
        t = f - go
        paste(im, emoji("💻", 190).rotate(t * 17, expand=True), 780 + t * 13, 1020 - t * 34 + t * t * 1.5)
        paste(im, emoji("😱", 170), 620, 700, slam(int(t)))
    return im


def blocks(f, n):
    """A little block world builds itself. Original art, no real game's textures."""
    im = backdrop((120, 190, 255), (190, 228, 255)).copy()
    d, rnd, c = ImageDraw.Draw(im), random.Random(8), 120
    d.rectangle((760, 420, 900, 560), fill="#FFF3B0")
    for x, y in ((90, 520), (520, 390)):
        d.rectangle((x, y, x + 240, y + 60), fill="#FFFFFF"); d.rectangle((x + 60, y - 40, x + 190, y + 20), fill="#FFFFFF")
    tall = [3, 3, 4, 5, 4, 3, 2, 3, 3]
    k = 0
    for x in range(9):
        for y in range(tall[x] + 4):
            t = f - k * n * 0.5 / 60
            k += 1
            if t < 0:
                continue
            top = y == tall[x] + 3
            x0, y0 = x * c, H - 330 - y * c - (1 - ease(t / 5)) * 700
            base = (134, 96, 67) if y > 2 else (125, 125, 125)
            for i in range(5):
                for j in range(5):
                    v = rnd.randint(-14, 14)
                    col = (95, 170, 70) if top and j < 2 else base
                    d.rectangle((x0 + i * 24, y0 + j * 24, x0 + i * 24 + 24, y0 + j * 24 + 24), fill=tuple(q + v for q in col))
    d.rectangle((0, H - 210, W, H), fill=(90, 90, 90))
    if f > n * 0.5:
        paste(im, emoji("🎥", 230), 520, 760, slam(int(f - n * 0.5)))
    return im


JOKES = (("REF SAYS PLAY ON", "🙈", "ME WITH NO SHOES LEFT"), ("BENCH PLAYER", "🧊", "ICE IN HIS VEINS (LITERALLY)"), ("ONE MORE GAME", "🌅", "IT IS NOW MORNING"),
         ("NEW COACH", "📋", "DRAWS A SMILEY FACE"), ("DOWN BY 40", "🕺", "STILL CELEBRATING"))


def memes(f, n):
    """A feed of made-up basketball memes flying past."""
    im = backdrop((14, 14, 18), (30, 30, 40)).copy()
    d, off = ImageDraw.Draw(im), 2300 * ease(f / n)
    for i, (a, e, b) in enumerate(JOKES):
        y = 380 + i * 760 - off * 0.95
        if -760 < y < H:
            d.rectangle((110, y, 970, y + 720), fill=("#C2410C", "#1D4ED8", "#7E22CE", "#15803D", "#B91C1C")[i])
            paste(im, words(a, "black", 74, "#FFFFFF"), W / 2, y + 90)
            paste(im, emoji("🏀", 130), W / 2 - 200, y + 380)
            paste(im, emoji(e, 260), W / 2 + 60, y + 350)
            paste(im, words(b, "black", 62, "#FFFFFF"), W / 2, y + 620)
    d.rectangle((0, 1330, W, H), fill="#0E0E12")          # keeps the captions readable
    return im


def locked(f, n):
    """A made-up sign-in that says no three times."""
    im = backdrop((30, 34, 52), (12, 12, 20)).copy()
    d, go = ImageDraw.Draw(im), min(2, int(f / (n / 3)))
    t = f - go * n / 3
    shake = 22 * math.sin(t * 2.4) * max(0, 1 - max(0, t - n * 0.12) / 7) if t > n * 0.12 else 0
    d.rounded_rectangle((110 + shake, 420, 970 + shake, 1290), 46, fill="#FFFFFF")
    paste(im, emoji("🔒", 200), W / 2 + shake, 580)
    paste(im, words("Password", "bold", 60, "#222222"), W / 2 + shake, 760)
    d.rounded_rectangle((190 + shake, 830, 890 + shake, 960), 24, fill="#F1F1F4", outline="#D61C1C" if t > n * 0.12 else "#BBBBBB", width=6)
    paste(im, words(("password1", "password2", "letmein123")[go], "code", 72, "#222222"), W / 2 + shake, 895)
    if t > n * 0.12:
        paste(im, words(("Wrong.", "Still wrong.", "It is gone.")[go], "black", 66, "#D61C1C"), W / 2 + shake, 1110, slam(int(t - n * 0.12)))
    return im


def notify(f, n):
    """Everybody finds the account at once. No real names."""
    im = backdrop((66, 103, 178), (20, 30, 70)).copy()
    d = ImageDraw.Draw(im)
    rows = (("👵", "Grandma", "is watching your video"), ("👨", "Your uncle", "shared your video"), ("👩", "Mom", "tagged the whole family"),
            ("👴", "Grandpa", "commented: who is this"), ("🧑‍🏫", "Old teacher", "saw your video"), ("👥", "Everyone", "saw your video"))
    for i, (e, who, what) in enumerate(rows):
        t = f - i * n * 0.7 / len(rows)
        if t < 0:
            break
        y = 360 + i * 160 + 60 * (1 - ease(t / 5))
        d.rounded_rectangle((90, y, 990, y + 144), 36, fill="#FFFFFF")
        paste(im, emoji(e[0], 90), 165, y + 72)
        d.text((240, y + 46), who, font=font("bold", 46), fill="#111111", anchor="lm")
        d.text((240, y + 100), what, font=font("ui", 40), fill="#555555", anchor="lm")
    return im


def people(f, n, rows):
    """Your friends' accounts, as cards: [picture, name, handle, followers]. The follower numbers count up."""
    im = backdrop((255, 214, 10), (255, 140, 0)).copy()
    d = ImageDraw.Draw(im)
    for i, (src, name, handle, count) in enumerate(rows):
        t = f - i * 5
        if t < 0:
            break
        y, x = 380 + i * 480, (1 - ease(t / 7)) * (1200 if i % 2 else -1200)
        d.rounded_rectangle((104 + x, y + 12, 984 + x, y + 442), 50, fill=(150, 80, 0))
        d.rounded_rectangle((90 + x, y, 970 + x, y + 430), 50, fill="#FFFFFF")
        pic = Image.open(src).convert("RGBA").resize((270, 270), Image.LANCZOS)
        im.paste(pic, (round(130 + x), y + 80), pic)
        d.text((440 + x, y + 90), name, font=font("title", 60), fill="#111111", anchor="lm")
        d.text((440 + x, y + 160), handle, font=font("ui", 44), fill="#666666", anchor="lm")
        number = float(count.rstrip("K")) * ease(t / (n * 0.6))
        d.text((440 + x, y + 265), (f"{number:.1f}K" if "." in count else f"{number:.0f}K"), font=font("black", 110), fill="#1D6BFF", anchor="lm")
        d.text((440 + x, y + 365), "followers", font=font("bold", 44), fill="#111111", anchor="lm")
    return im


def zeros(f, n):
    """Starting from nothing."""
    im = backdrop((10, 10, 14), (40, 10, 20)).copy()
    for i, w in enumerate(("VIEWS", "FOLLOWERS", "EVERYTHING")):
        t = f - i * n * 0.36
        if t >= 0:
            paste(im, words("0", "black", 270, "#FFE500"), 260, 480 + i * 320, slam(int(t)))
            paste(im, words(w, "black", 72, "#FFFFFF", 2000), 660, 500 + i * 320, slam(int(t)))
    return im


def kept(f, n):
    """Two calendars: one keeps filling in, one stops."""
    im = backdrop((22, 24, 38), (44, 30, 80)).copy()
    d = ImageDraw.Draw(im)
    done = int(28 * min(1, f / (n * 0.8)))
    for k, (title, stop, col) in enumerate((("THEM", 99, "#22C55E"), ("ME", 9, "#EF4444"))):
        y0 = 400 + k * 490
        d.text((130, y0), title, font=font("black", 76), fill="#FFFFFF", anchor="lm")
        for i in range(28):
            x, y = 130 + i % 7 * 118, y0 + 65 + i // 7 * 88
            d.rounded_rectangle((x, y, x + 104, y + 76), 16, fill=col if i < min(done, stop) else "#3B3F58")
    return im


@lru_cache(None)
def snap(src, w):
    """A picture as an instant photo, exactly as posted."""
    p = Image.open(src).convert("RGB")
    p = p.resize((w, round(p.height * w / p.width)), Image.LANCZOS)
    card = Image.new("RGBA", (w + 60, p.height + 170), "#FBF8F0")
    card.paste(p, (30, 30))
    return card


def snaps(f, n, photos):
    """Instant photos land one after another: [picture, width, tilt]."""
    im = backdrop((255, 90, 60), (150, 10, 60)).copy()
    for i, (src, w, turn) in enumerate(photos):
        t = f - i * n / len(photos)
        if t >= 0:
            art = snap(src, w).rotate(turn, Image.BICUBIC, expand=True)
            paste(im, art, W / 2 + (i * 2 - 1) * 30, 850, slam(int(t)))
    return im
