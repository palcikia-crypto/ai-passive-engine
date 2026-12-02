"""
Генератор премиум-фонов v6: настоящие 3D-объекты (Noto 3D) на градиентах.

Без внешних API и без стоковых фото. Каждый кадр детерминирован по seed:
тема -> набор 3D-ассетов, палитра, раскладка, повороты, частицы.

Использование:
    python studio/make_scene.py --theme money --seed 3 --out /tmp/scene.jpg
"""
import argparse
import hashlib
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "studio", "emoji3d")

PALETTES = [
    {"name": "royal",  "top": (10, 12, 34),  "mid": (28, 20, 74),  "bot": (8, 8, 20),   "g1": (124, 58, 237), "g2": (236, 72, 153)},
    {"name": "gold",   "top": (26, 16, 4),   "mid": (69, 39, 8),   "bot": (12, 8, 2),   "g1": (245, 158, 11), "g2": (16, 185, 129)},
    {"name": "azure",  "top": (4, 14, 32),   "mid": (12, 42, 84),  "bot": (4, 8, 18),   "g1": (37, 99, 235),  "g2": (14, 165, 233)},
    {"name": "cyber",  "top": (4, 18, 26),   "mid": (8, 48, 60),   "bot": (3, 8, 14),   "g1": (6, 182, 212),  "g2": (147, 51, 234)},
    {"name": "fire",   "top": (28, 8, 10),   "mid": (84, 20, 28),  "bot": (12, 4, 6),   "g1": (249, 115, 22), "g2": (244, 63, 94)},
    {"name": "mint",   "top": (4, 20, 18),   "mid": (10, 52, 46),  "bot": (3, 10, 9),   "g1": (20, 184, 166), "g2": (96, 165, 250)},
    {"name": "violet", "top": (16, 6, 30),   "mid": (44, 16, 78),  "bot": (8, 4, 16),   "g1": (139, 92, 246), "g2": (34, 211, 238)},
    {"name": "lime",   "top": (8, 22, 8),    "mid": (22, 60, 24),  "bot": (4, 10, 4),   "g1": (52, 211, 153), "g2": (250, 204, 21)},
    {"name": "ink",    "top": (8, 10, 16),   "mid": (22, 28, 46),  "bot": (4, 5, 9),    "g1": (99, 102, 241), "g2": (245, 158, 11)},
    {"name": "rose",   "top": (26, 8, 22),   "mid": (70, 22, 56),  "bot": (10, 4, 8),   "g1": (236, 72, 153), "g2": (251, 146, 60)},
]

THEME_SETS = {
    "money":      {"hero": ["moneybag", "gem", "dollar", "coin", "credit"],
                   "sat": ["coin", "card", "chart", "bank", "dollar", "gem"]},
    "ai":         {"hero": ["robot", "brain", "magic"],
                   "sat": ["bulb", "lab", "laptop", "pc", "brain", "crown"]},
    "automation": {"hero": ["robot", "repeat", "tools"],
                   "sat": ["bulb", "laptop", "pc", "target", "fire"]},
    "coding":     {"hero": ["laptop", "snake", "pc"],
                   "sat": ["package", "tools", "target", "bulb", "pc"]},
    "smartphone": {"hero": ["phone", "sendphone"],
                   "sat": ["chat", "bell", "target", "card", "tada"]},
    "datacenter": {"hero": ["server", "pc", "globe"],
                   "sat": ["plug", "satellite", "pc", "laptop", "globe"]},
    "shopping":   {"hero": ["cart", "bags"],
                   "sat": ["tag", "package", "card", "credit", "dollar"]},
    "security":   {"hero": ["lock", "shield", "padlock"],
                   "sat": ["key", "detective", "lock", "shield", "target"]},
    "video":      {"hero": ["clapper", "videocam", "camera"],
                   "sat": ["film", "target", "camera", "fire"]},
    "business":   {"hero": ["briefcase", "rocket", "trophy"],
                   "sat": ["bars", "upchart", "handshake", "crown", "bank", "chart"]},
}

ACCENTS = ["fire", "dizzy", "tada", "arrowup", "crown", "credit", "gem", "bulb",
           "rocket", "coin", "bell", "key", "chart", "dollar", "target"]

LAYOUTS = ("stage", "duo", "corner", "orbit", "cascade")

_cache = {}


def _asset(name):
    p = os.path.join(ASSETS, name + ".png")
    if not os.path.exists(p):
        return None
    if name not in _cache:
        img = Image.open(p).convert("RGBA")
        img = img.crop(img.getbbox())
        _cache[name] = img
    return _cache[name]


def _vgrad(w, h, top, mid, bot):
    base = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(base)
    for y in range(h):
        t = y / max(1, h - 1)
        if t < 0.55:
            k = t / 0.55
            c = tuple(int(top[i] + (mid[i] - top[i]) * k) for i in range(3))
        else:
            k = (t - 0.55) / 0.45
            c = tuple(int(mid[i] + (bot[i] - mid[i]) * k) for i in range(3))
        d.line([(0, y), (w, y)], fill=c)
    return base


def _glow(img, cx, cy, r, color, alpha, blur):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse([cx - r, cy - r, cx + r, cy + r],
                                fill=color + (alpha,))
    return Image.alpha_composite(img, lay.filter(ImageFilter.GaussianBlur(blur)))


def _emoji(img, name, size, cx, cy, rot=0, alpha=255, shadow=0.0,
           glow_color=None, glow_alpha=70):
    src = _asset(name)
    if src is None:
        return img
    scale = size / max(src.size)
    tile = src.resize((max(8, int(src.size[0] * scale)),
                       max(8, int(src.size[1] * scale))), Image.LANCZOS)
    tile = tile.filter(ImageFilter.UnsharpMask(radius=2, percent=70, threshold=2))
    if alpha < 255:
        a = tile.getchannel("A").point(lambda v: v * alpha // 255)
        tile.putalpha(a)
    if rot:
        tile = tile.rotate(rot, expand=True, resample=Image.BICUBIC)
    if shadow > 0:
        sil = Image.new("RGBA", tile.size, (0, 0, 0, 0))
        sil.paste(Image.new("RGBA", tile.size, (0, 0, 0, 160)),
                  mask=tile.getchannel("A"))
        sil = sil.filter(ImageFilter.GaussianBlur(max(2, size * 0.05)))
        img.alpha_composite(sil, (cx - tile.size[0] // 2 + int(size * 0.05),
                                  cy - tile.size[1] // 2 + int(size * 0.09)))
    if glow_color:
        img = _glow(img, cx, cy, int(size * 0.66), glow_color, glow_alpha, size // 3)
    img.alpha_composite(tile, (cx - tile.size[0] // 2, cy - tile.size[1] // 2))
    return img


def _glass_card(img, cx, cy, w, h, accent):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([cx - w // 2 + 12, cy - h // 2 + 18, cx + w // 2 + 12, cy + h // 2 + 18],
                        radius=min(w, h) // 6, fill=(0, 0, 0, 110))
    d.rounded_rectangle([cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2],
                        radius=min(w, h) // 6, fill=(255, 255, 255, 18),
                        outline=accent + (70,), width=3)
    return Image.alpha_composite(img, lay.filter(ImageFilter.GaussianBlur(1)))


def _decor(img, accent, seed, alpha=14):
    w, h = img.size
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    rnd = random.Random(seed)
    kind = rnd.choice(("dots", "lines", "rings"))
    if kind == "dots":
        step = max(48, w // 14)
        for y in range(step // 2, h, step):
            for x in range(step // 2, w, step):
                d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=accent + (alpha,))
    elif kind == "lines":
        for i in range(-h, w + h, max(90, w // 8)):
            d.line([(i, 0), (i + h, h)], fill=accent + (alpha,), width=2)
    else:
        for i in range(4):
            r = int(w * (0.18 + 0.11 * i))
            d.ellipse([w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r],
                      outline=accent + (alpha + 6,), width=2)
    return Image.alpha_composite(img, lay)


def _particles(img, accents, seed, n=None):
    w, h = img.size
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    rnd = random.Random(seed ^ 0xA11CE)
    n = n or rnd.randint(22, 40)
    for _ in range(n):
        x, y = rnd.randrange(w), rnd.randrange(h)
        r = rnd.randint(2, 7)
        col = accents[rnd.randrange(len(accents))]
        a = rnd.randint(40, 120)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col + (a,))
    return Image.alpha_composite(img, lay.filter(ImageFilter.GaussianBlur(1)))


def _safe_zones(img):
    w, h = img.size
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    top = int(h * 0.18)
    for y in range(top):
        a = int(150 * (1 - y / top))
        d.line([(0, y), (w, y)], fill=(2, 3, 8, a))
    bot0 = int(h * 0.72)
    for y in range(bot0, h):
        a = int(170 * ((y - bot0) / (h - bot0)))
        d.line([(0, y), (w, y)], fill=(2, 3, 8, a))
    return Image.alpha_composite(img, lay)


def _vignette(img, strength=110):
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse([-w * 0.25, -h * 0.18, w * 1.25, h * 1.18], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(min(w, h) // 6))
    dark = Image.new("RGBA", (w, h), (1, 2, 6, strength))
    dark.putalpha(Image.eval(mask, lambda v: strength * (255 - v) // 255))
    return Image.alpha_composite(img, dark)


def emoji_art(img, theme, seed, box=None, hero_scale=0.46, with_card=True):
    """Рисует 3D-композицию (герой + сателлиты) на RGBA-изображении.
    box = (x0, y0, x1, y1) — рабочая область; по умолчанию средняя зона кадра."""
    rnd = random.Random(seed)
    theme = theme if theme in THEME_SETS else "business"
    pal = PALETTES[rnd.randrange(len(PALETTES))]
    layout = LAYOUTS[rnd.randrange(len(LAYOUTS))]
    W, H = img.size
    if box:
        x0, y0, x1, y1 = box
    else:
        x0, y0, x1, y1 = 0, int(H * 0.18), W, int(H * 0.72)
    bw, bh = x1 - x0, y1 - y0
    cx0, cy0 = x0 + bw // 2, y0 + bh // 2
    base = min(bw, bh)
    m = base // 14
    tset = THEME_SETS[theme]

    if layout == "stage":
        hero = rnd.choice(tset["hero"])
        hs = int(base * hero_scale)
        hx, hy = cx0, cy0
        sats = [rnd.choice(tset["sat"] if i or rnd.random() < 0.55 else ACCENTS)
                for i in range(rnd.randint(2, 3))]
        spots = [(x0 + m, y0 + m), (x1 - m, y0 + m), (x1 - m, y1 - m)]
        duo = None
    elif layout == "duo":
        heroes = rnd.sample(tset["hero"], 2)
        hero, duo = heroes[0], heroes[1]
        hs = int(base * (hero_scale - 0.06))
        hx, hy = int(x0 + bw * 0.34), int(y0 + bh * 0.30)
        sats = [rnd.choice(tset["sat"] + ACCENTS) for _ in range(rnd.randint(1, 2))]
        spots = [(x1 - m, y1 - m)]
    elif layout == "corner":
        hero = rnd.choice(tset["hero"])
        hs = int(base * (hero_scale + 0.08))
        hx, hy = int(x1 - bw * 0.30), int(y1 - bh * 0.34)
        sats = [rnd.choice(tset["sat"] if i or rnd.random() < 0.5 else ACCENTS)
                for i in range(rnd.randint(2, 3))]
        spots = [(x0 + m, y0 + m), (int(x0 + bw * 0.45), y0 + m),
                 (x1 - m, y0 + int(bh * 0.4))]
        duo = None
    elif layout == "orbit":
        hero = rnd.choice(tset["hero"])
        hs = int(base * (hero_scale - 0.02))
        hx, hy = cx0, cy0
        sats = [rnd.choice(tset["sat"] if i < 3 else ACCENTS) for i in range(4)]
        spots = []
        for i in range(4):
            ang = math.pi * 2 * i / 4 + rnd.uniform(-0.3, 0.3)
            spots.append((int(cx0 + math.cos(ang) * base * 0.40),
                          int(cy0 + math.sin(ang) * base * 0.40)))
        duo = None
    else:
        hero = rnd.choice(tset["hero"])
        hs = int(base * (hero_scale - 0.06))
        hx, hy = int(x0 + bw * 0.35), int(y0 + bh * 0.68)
        sats = []
        spots = []
        duo = None
        second = rnd.choice(tset["hero"] + tset["sat"])
        third = rnd.choice(ACCENTS)
        extra = [(second, int(hs * 0.95)), (third, int(hs * 0.62))]
        cspots = [(int(x0 + bw * 0.74), int(y0 + bh * 0.34)),
                  (int(x0 + bw * 0.20), int(y0 + bh * 0.22))]
    img = _glow(img, hx, hy, int(hs * 1.15),
                pal["g1"] if rnd.random() < 0.6 else pal["g2"], 105, hs // 2)
    if with_card and layout in ("stage", "corner", "orbit"):
        img = _glass_card(img, hx, hy, int(hs * 1.5), int(hs * 1.5), pal["g1"])
    img = _emoji(img, hero, hs, hx, hy, rot=rnd.randint(-8, 8), shadow=1.0,
                 glow_color=pal["g2"], glow_alpha=70)
    if layout == "duo" and duo:
        img = _emoji(img, duo, int(hs * 0.78), int(x0 + bw * 0.74),
                     int(y0 + bh * 0.70), rot=rnd.randint(-10, 10), shadow=0.8)
    if layout == "cascade":
        for name, size, (sx, sy), rr in (
                (extra[0][0], extra[0][1], cspots[0], rnd.randint(-10, 10)),
                (extra[1][0], extra[1][1], cspots[1], rnd.randint(-10, 10))):
            img = _emoji(img, name, size, sx, sy, rot=rr, shadow=0.8)
        spots = []
    sidx = 0
    for (sx, sy) in spots:
        if sidx >= len(sats):
            break
        img = _emoji(img, sats[sidx], int(hs * rnd.uniform(0.24, 0.42)),
                     sx, sy, rot=rnd.randint(-14, 14),
                     alpha=rnd.randint(210, 255), shadow=0.4)
        sidx += 1
    return img


def make_scene_bg(path, size=(1080, 1920), seed=0, theme="business"):
    w, h = int(size[0]), int(size[1])
    seed = int(hashlib.md5(("%s|%s" % (theme, seed)).encode()).hexdigest()[:8], 16)
    rnd = random.Random(seed)
    theme = theme if theme in THEME_SETS else "business"
    pal = PALETTES[rnd.randrange(len(PALETTES))]
    img = _vgrad(w, h, pal["top"], pal["mid"], pal["bot"]).convert("RGBA")

    for _ in range(rnd.randint(2, 3)):
        col = (pal["g1"], pal["g2"], pal["mid"])[rnd.randrange(3)]
        img = _glow(img, rnd.randrange(w), rnd.randrange(int(h * 0.2), int(h * 0.8)),
                    rnd.randint(int(w * 0.22), int(w * 0.42)), col,
                    rnd.randint(46, 84), rnd.randint(70, 130))

    img = _decor(img, pal["g1"], seed)
    img = emoji_art(img, theme, seed)
    img = _particles(img, [pal["g1"], pal["g2"], (240, 244, 255)], seed)
    img = _safe_zones(img)
    img = _vignette(img)
    img.convert("RGB").save(path, "JPEG", quality=92)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", default="business")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    w, h = (int(v) for v in a.size.lower().split("x"))
    make_scene_bg(a.out, size=(w, h), seed=a.seed, theme=a.theme)
    print("OK:", a.out)


if __name__ == "__main__":
    main()

# v6: 3D-эмодзи композиции вместо векторных мотивов
