"""
Генератор премиум-постеров v2 (Pillow, без внешних API).

4 раскладки (hero / phone / stat / checklist) x 5 палитр x 10 тем-мотивов —
каждый пост выглядит по-разному, детерминированно по seed (заголовок + дата).

Использование:
    python studio/make_poster.py --post output/post.md --out output/poster.jpg
    python studio/make_poster.py --title "Заголовок" --seed 7 --out /tmp/p.jpg
"""

import argparse
import datetime
import hashlib
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "video"))
from make_video import load_font, topic_keywords  # noqa: E402

# палитры (accent, accent2, glow1, glow2) — независимы от темы
PALETTES = [
    {"name": "gold",  "a": (245, 158, 11),  "b": (16, 185, 129),  "g1": (245, 158, 11),  "g2": (59, 130, 246)},
    {"name": "neon",  "a": (139, 92, 246),  "b": (236, 72, 153),  "g1": (124, 58, 237),  "g2": (37, 99, 235)},
    {"name": "azure", "a": (56, 189, 248),  "b": (129, 140, 248), "g1": (37, 99, 235),   "g2": (14, 165, 233)},
    {"name": "lime",  "a": (52, 211, 153),  "b": (250, 204, 21),  "g1": (16, 185, 129),  "g2": (124, 58, 237)},
    {"name": "fire",  "a": (251, 146, 60),  "b": (244, 63, 94),   "g1": (249, 115, 22),  "g2": (168, 85, 247)},
    {"name": "cyber", "a": (34, 211, 238),  "b": (217, 70, 239),  "g1": (6, 182, 212),   "g2": (147, 51, 234)},
    {"name": "royal", "a": (99, 102, 241),  "b": (245, 158, 11),  "g1": (79, 70, 229),   "g2": (219, 39, 119)},
    {"name": "mint",  "a": (45, 212, 191),  "b": (96, 165, 250),  "g1": (20, 184, 166),  "g2": (37, 99, 235)},
]

THEME_LABEL = {
    "ai": "ИИ • НЕЙРОСЕТИ", "automation": "АВТОМАТИЗАЦИЯ", "datacenter": "ОБЛАКО • GPU",
    "coding": "КОД • РАЗРАБОТКА", "money": "ДЕНЬГИ • ДОХОД", "smartphone": "TELEGRAM • БОТЫ",
    "shopping": "ПРОДАЖИ • ОНЛАЙН", "security": "БЕЗОПАСНОСТЬ", "video": "КОНТЕНТ • ВИДЕО",
    "business": "БИЗНЕС • СТАРТ",
}

THEME_MOTIF = {
    "ai": "neuro", "automation": "neuro", "datacenter": "server", "coding": "code",
    "money": "coins", "smartphone": "phone", "shopping": "coins", "security": "lock",
    "video": "play", "business": "chart",
}
EXTRA_MOTIFS = ["rocket", "trophy", "coins", "chart"]

CTAS = ["Смотри в канале →", "Забери гайд →", "Читай схему →", "Подробности тут →",
        "Забирай бесплатно →"]


def _pick_seed(title, seed=None):
    if seed is not None:
        return int(seed)
    day = datetime.date.today().isoformat()
    return int(hashlib.md5((title + day).encode("utf-8")).hexdigest()[:8], 16)


def _wrap(d, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for word in words:
        t = (cur + " " + word).strip()
        if d.textlength(t, font=font) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _glow(img, cx, cy, r, color, alpha, blur):
    from PIL import Image, ImageDraw, ImageFilter
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (alpha,))
    return Image.alpha_composite(img, lay.filter(ImageFilter.GaussianBlur(blur)))


def _vgrad(w, h, top, bot):
    from PIL import Image, ImageDraw
    base = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(base)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)],
               fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))
    return base


def _coin(d, cx, cy, r):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(212, 160, 35))
    d.ellipse([cx - r * 0.82, cy - r * 0.82, cx + r * 0.82, cy + r * 0.82], fill=(245, 195, 70))
    d.ellipse([cx - r * 0.55, cy - r * 0.7, cx + r * 0.1, cy - r * 0.2], fill=(255, 225, 140))


def _card3d(d, x0, y0, x1, y1, radius, fill=(22, 28, 46), edge=(255, 255, 255, 26)):
    d.rounded_rectangle([x0 + 10, y0 + 14, x1 + 10, y1 + 14], radius=radius, fill=(0, 0, 0, 130))
    d.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill, outline=edge, width=2)


def _phone_mockup(img, x, y, w, h, a, b, seed=1):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    rnd = random.Random(seed)
    d.rounded_rectangle([x + 16, y + 20, x + w + 16, y + h + 20], radius=w // 8, fill=(0, 0, 0, 170))
    d.rounded_rectangle([x, y, x + w, y + h], radius=w // 8, fill=(13, 16, 26), outline=a + (255,), width=4)
    sx0, sy0, sx1, sy1 = x + w // 14, y + h // 18, x + w - w // 14, y + h - h // 14
    d.rounded_rectangle([sx0, sy0, sx1, sy1], radius=w // 12, fill=(20, 25, 40))
    d.rounded_rectangle([x + w // 3, y + h // 40, x + 2 * w // 3, y + h // 30],
                        radius=h // 60, fill=(45, 52, 72))
    top = sy0 + h // 14
    d.text((sx0 + w // 18, top), "СТАТИСТИКА", font=load_font(max(16, w // 24)), fill=(200, 208, 228))
    ch_x0, ch_y0 = sx0 + w // 18, top + h // 12
    ch_w, ch_h = (sx1 - sx0) - w // 9, h // 5
    d.rounded_rectangle([ch_x0, ch_y0, ch_x0 + ch_w, ch_y0 + ch_h], radius=10, fill=(26, 32, 50))
    n = 7
    pts = []
    for i in range(n):
        px = ch_x0 + i * ch_w / (n - 1)
        py = ch_y0 + ch_h - (0.25 + 0.6 * rnd.random()) * ch_h
        pts.append((px, py))
    d.line(pts, fill=b + (255,), width=max(3, w // 110), joint="curve")
    for px, py in pts:
        d.ellipse([px - w // 160, py - w // 160, px + w // 160, py + w // 160], fill=(255, 255, 255))
    for j, (txt, col) in enumerate([("ДА", (16, 185, 129)), ("НЕТ", (239, 68, 68))]):
        bx0 = sx0 + w // 18 + j * ((sx1 - sx0) // 2 - w // 24)
        bw = (sx1 - sx0) // 2 - w // 18
        by0 = ch_y0 + ch_h + h // 24
        bh = h // 12
        d.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=bh // 3, fill=col + (230,))
        f = load_font(max(14, w // 22))
        d.text((bx0 + bw / 2 - d.textlength(txt, font=f) / 2, by0 + bh / 8), txt,
               font=f, fill=(255, 255, 255))
    f = load_font(max(12, w // 30))
    d.text((sx0 + w // 18, by0 + bh + h // 30), "+ %d ₽ за неделю" % rnd.randint(9, 99) * 1000,
           font=f, fill=(52, 211, 153))
    return img


def _rocket(d, st, cx, cy, s):
    a, b = st["a"], st["b"]
    d.polygon([(cx, cy - s), (cx + s * 0.42, cy), (cx + s * 0.30, cy + s * 0.75),
               (cx - s * 0.30, cy + s * 0.75), (cx - s * 0.42, cy)], fill=(226, 232, 250))
    d.polygon([(cx - s * 0.42, cy), (cx - s * 0.85, cy + s * 0.55), (cx - s * 0.30, cy + s * 0.55)],
              fill=a + (255,))
    d.polygon([(cx + s * 0.42, cy), (cx + s * 0.85, cy + s * 0.55), (cx + s * 0.30, cy + s * 0.55)],
              fill=a + (255,))
    d.ellipse([cx - s * 0.16, cy - s * 0.45, cx + s * 0.16, cy - s * 0.13], fill=b + (255,))
    flame = [(cx - s * 0.22, cy + s * 0.78), (cx + s * 0.22, cy + s * 0.78),
             (cx, cy + s * 1.30 + s * 0.1 * ((int(cx) % 3)))]
    d.polygon(flame, fill=(250, 204, 21))


def _trophy(d, st, cx, cy, s):
    a = st["a"]
    d.rounded_rectangle([cx - s * 0.55, cy - s * 0.75, cx + s * 0.55, cy + s * 0.35],
                        radius=s // 8, fill=(250, 204, 21))
    d.rounded_rectangle([cx - s * 0.42, cy - s * 0.62, cx + s * 0.42, cy + s * 0.22],
                        radius=s // 10, fill=(253, 224, 71))
    d.arc([cx - s * 1.05, cy - s * 0.55, cx - s * 0.45, cy + s * 0.05], 270, 90,
          fill=(250, 204, 21), width=max(4, int(s * 0.09)))
    d.arc([cx + s * 0.45, cy - s * 0.55, cx + s * 1.05, cy + s * 0.05], 90, 270,
          fill=(250, 204, 21), width=max(4, int(s * 0.09)))
    d.rectangle([cx - s * 0.08, cy + s * 0.35, cx + s * 0.08, cy + s * 0.62], fill=(250, 204, 21))
    d.rounded_rectangle([cx - s * 0.38, cy + s * 0.62, cx + s * 0.38, cy + s * 0.78],
                        radius=s // 14, fill=(202, 138, 4))


def _chart(d, st, cx, cy, cw, ch):
    _card3d(d, cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2, 12)
    n = 6
    bw = cw // (n * 2)
    for i in range(n):
        bh = int(ch * (0.3 + 0.6 * ((i * 5 + 2) % n) / n))
        bx = cx - cw // 2 + bw + i * (cw // n)
        col = (16, 185, 129) if i % 3 != 2 else st["a"]
        d.rounded_rectangle([bx, cy + ch // 2 - bh - 6, bx + bw, cy + ch // 2 - 6], radius=4, fill=col)


def _motif(img, motif, st, w, h, seed=1):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    a, b = st["a"], st["b"]
    if motif == "phone":
        pw = int(w * 0.46)
        _phone_mockup(img, int(w * 0.52), int(h * 0.38), pw, int(pw * 1.9), a, b, seed)
    elif motif == "coins":
        cx, cy = int(w * 0.74), int(h * 0.56)
        for dx, dy, r in [(0, 0, w // 11), (-w // 16, w // 22, w // 14),
                          (w // 16, w // 20, w // 14), (0, w // 12, w // 13)]:
            _coin(d, cx + dx, cy + dy, r)
        _chart(d, st, int(w * 0.30), int(h * 0.74), int(w * 0.34), int(h * 0.10))
    elif motif == "server":
        x0, y0 = int(w * 0.60), int(h * 0.44)
        bw, bh = int(w * 0.30), int(h * 0.30)
        for row in range(4):
            ry = y0 + row * bh // 4
            d.rounded_rectangle([x0, ry, x0 + bw, ry + bh // 4 - h // 200], radius=8,
                                fill=(24, 30, 48), outline=a + (160,), width=2)
            for led in range(4):
                lx = x0 + bw - w // 30 - led * w // 40
                col = (52, 211, 153) if (led + row) % 3 else (250, 204, 21)
                d.ellipse([lx, ry + bh // 12, lx + w // 110, ry + bh // 12 + w // 110], fill=col)
    elif motif == "code":
        x0, y0 = int(w * 0.58), int(h * 0.44)
        bw, bh = int(w * 0.32), int(h * 0.26)
        _card3d(d, x0, y0, x0 + bw, y0 + bh, w // 40, fill=(17, 22, 36), edge=a + (200,))
        f = load_font(max(12, w // 42))
        for i, ln in enumerate(["</>", "def bot():", "  run()"]):
            d.text((x0 + w // 60, y0 + h // 90 + i * h // 28), ln, font=f,
                   fill=(52, 211, 153) if i == 0 else (148, 163, 184))
    elif motif == "lock":
        cx, cy = int(w * 0.74), int(h * 0.58)
        r = w // 9
        d.rounded_rectangle([cx - r, cy, cx + r, cy + int(r * 1.5)], radius=r // 4,
                            fill=(37, 50, 82), outline=a + (255,), width=4)
        d.arc([cx - r // 2, cy - r, cx + r // 2, cy + r // 4], 180, 360,
              fill=a + (255,), width=max(4, w // 130))
        d.ellipse([cx - r // 5, cy + r // 2, cx + r // 5, cy + r // 2 + r // 3], fill=a)
    elif motif == "play":
        cx, cy, r = int(w * 0.74), int(h * 0.58), w // 8
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=a + (235,))
        d.polygon([(cx - r // 3, cy - r // 2), (cx - r // 3, cy + r // 2),
                   (cx + r // 2, cy)], fill=(255, 255, 255))
    elif motif == "neuro":
        rnd = random.Random(seed)
        cx, cy = int(w * 0.74), int(h * 0.58)
        nodes = [(cx + int(dx * w * 0.16), cy + int(dy * h * 0.10))
                 for dx, dy in [(-1, -1), (0, -0.5), (1, -1), (-0.6, 0.6),
                                (0.6, 0.6), (0, 1.2), (1, 0.5), (-1, 0.4)]]
        for i, (nx, ny) in enumerate(nodes):
            for mx, my in nodes[i + 1:]:
                d.line([(nx, ny), (mx, my)], fill=b + (70,), width=2)
        for nx, ny in nodes:
            d.ellipse([nx - w // 110, ny - w // 110, nx + w // 110, ny + w // 110], fill=a)
    elif motif == "rocket":
        _rocket(d, st, int(w * 0.74), int(h * 0.56), w // 10)
        _chart(d, st, int(w * 0.30), int(h * 0.75), int(w * 0.32), int(h * 0.10))
    elif motif == "trophy":
        _trophy(d, st, int(w * 0.74), int(h * 0.55), w // 8)
    else:
        _chart(d, st, int(w * 0.70), int(h * 0.60), int(w * 0.36), int(h * 0.16))
    return img


def _badge(d, x, y, text, a, w):
    f = load_font(int(w * 0.028))
    tw = d.textlength(text, font=f)
    pad = w * 0.025
    d.rounded_rectangle([x, y, x + tw + pad * 2, y + w * 0.055], radius=w * 0.027,
                        fill=(a[0], a[1], a[2], 46), outline=a + (255,), width=3)
    d.text((x + pad, y + w * 0.010), text, font=f, fill=(240, 244, 255))
    return y + w * 0.055


def _headline(d, title, x, y, max_w, w, max_lines=4, base=0.085, max_bottom=None):
    size = int(w * base)
    while size > int(w * 0.038):
        f = load_font(size)
        lines = _wrap(d, title, f, max_w)
        step = f.getbbox("Агj")[3] + w * 0.016
        fits_lines = len(lines) <= max_lines
        fits_height = max_bottom is None or (y + len(lines) * step) <= max_bottom
        if fits_lines and fits_height:
            break
        size = int(size * 0.92)
    f = load_font(size)
    lines = _wrap(d, title, f, max_w)
    step = f.getbbox("Агj")[3] + w * 0.016
    for line in lines:
        d.text((x + 4, y + 5), line, font=f, fill=(0, 0, 0, 190))
        d.text((x, y), line, font=f, fill=(255, 255, 255))
        y += step
    return y, step


def _cta_pill(d, x, y, text, a, w, h):
    f = load_font(int(w * 0.036))
    cw = int(d.textlength(text, font=f)) + w * 0.09
    d.rounded_rectangle([x, y, x + cw, y + h * 0.052], radius=h * 0.026, fill=a + (240,))
    d.text((x + w * 0.045, y + h * 0.011), text, font=f, fill=(255, 255, 255))


def _watermark(d, text, w, h):
    if not text:
        return
    f = load_font(int(w * 0.026))
    tw = d.textlength(text, font=f)
    d.text((w - tw - w * 0.05, h - h * 0.048), text, font=f, fill=(170, 180, 210))


# ---------- раскладки ----------

def _layout_hero(img, title, st, w, h, badge, cta, wm, seed):
    from PIL import ImageDraw
    import make_scene
    img = make_scene.emoji_art(img, st.get("theme", "business"), seed,
                               box=(int(w * 0.42), int(h * 0.30), w, int(h * 0.94)),
                               hero_scale=0.42)
    d = ImageDraw.Draw(img)
    m = int(w * 0.07)
    y = _badge(d, m, int(h * 0.05), badge or st["label"], st["a"], w) + h * 0.055
    y, _ = _headline(d, title, m, y, int(w * 0.86), w, max_bottom=h * 0.55)
    d.line([(m, y + h * 0.012), (m + w * 0.13, y + h * 0.012)],
           fill=st["a"] + (255,), width=max(4, w // 180))
    if cta:
        _cta_pill(d, m, h - h * 0.105, cta, st["a"], w, h)
    _watermark(d, wm, w, h)
    return img


def _layout_phone(img, title, st, w, h, badge, cta, wm, seed):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    m = int(w * 0.07)
    y = _badge(d, m, int(h * 0.05), badge or st["label"], st["a"], w) + h * 0.055
    y, _ = _headline(d, title, m, y, int(w * 0.52), w, max_lines=6, base=0.075, max_bottom=h * 0.60)
    d.line([(m, y + h * 0.012), (m + w * 0.13, y + h * 0.012)],
           fill=st["a"] + (255,), width=max(4, w // 180))
    pw = int(w * 0.47)
    _phone_mockup(img, w - pw - m, int(h * 0.34), pw, int(pw * 1.85), st["a"], st["b"], seed)
    if cta:
        _cta_pill(d, m, h - h * 0.105, cta, st["b"], w, h)
    _watermark(d, wm, w, h)
    return img


def _layout_stat(img, title, st, w, h, badge, cta, wm, seed):
    from PIL import ImageDraw
    rnd = random.Random(seed)
    d = ImageDraw.Draw(img)
    m = int(w * 0.07)
    y = _badge(d, m, int(h * 0.045), badge or st["label"], st["a"], w) + h * 0.05
    y, _ = _headline(d, title, m, y, int(w * 0.86), w, max_lines=3, base=0.072, max_bottom=h * 0.36)
    stats = ["+27 008 ₽", "×2 за месяц", "0 ₽ вложений", "+1 340 подписчиков",
             "30 минут в день", "×3 доход"]
    big = stats[rnd.randrange(len(stats))]
    f = load_font(int(w * 0.14))
    bw = d.textlength(big, font=f) + w * 0.10
    bx0, by0 = m, y + h * 0.035
    d.rounded_rectangle([bx0 + 10, by0 + 16, bx0 + bw + 10, by0 + h * 0.20 + 16],
                        radius=w // 30, fill=(0, 0, 0, 150))
    d.rounded_rectangle([bx0, by0, bx0 + bw, by0 + h * 0.20], radius=w // 30,
                        fill=(18, 22, 38), outline=st["a"] + (255,), width=4)
    d.text((bx0 + w * 0.05, by0 + h * 0.038), big, font=f,
           fill=tuple(min(255, int(c * 1.15)) for c in st["a"]))
    d.text((bx0 + w * 0.05, by0 + h * 0.155), "за первые 30 дней",
           font=load_font(int(w * 0.032)), fill=(170, 180, 210))
    y = by0 + h * 0.235
    f = load_font(int(w * 0.034))
    for ln in ["✓ Без вложений и подписок", "✓ Работает на автомате 24/7",
               "✓ Первый результат — за день"]:
        d.rounded_rectangle([m, y + w * 0.004, m + w * 0.75, y + w * 0.058],
                            radius=w * 0.027, fill=(20, 26, 44, 190))
        d.text((m + w * 0.025, y + w * 0.012), ln, font=f, fill=(226, 232, 250))
        y += w * 0.070
    if cta:
        _cta_pill(d, m, h - h * 0.10, cta, st["a"], w, h)
    _watermark(d, wm, w, h)
    return img


def _layout_checklist(img, title, st, w, h, badge, cta, wm, seed):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    m = int(w * 0.07)
    y = _badge(d, m, int(h * 0.05), badge or st["label"], st["a"], w) + h * 0.055
    y, _ = _headline(d, title, m, y, int(w * 0.86), w, max_lines=4, base=0.078, max_bottom=h * 0.34)
    d.line([(m, y + h * 0.012), (m + w * 0.13, y + h * 0.012)],
           fill=st["a"] + (255,), width=max(4, w // 180))
    y += h * 0.045
    items = ["Шаг 1 — выбери схему и тему", "Шаг 2 — запусти автоматизацию",
             "Шаг 3 — получай выплаты", "Шаг 4 — масштабируй"]
    f = load_font(int(w * 0.037))
    for i, ln in enumerate(items):
        cy = y + w * 0.028
        d.ellipse([m, cy - w * 0.024, m + w * 0.048, cy + w * 0.024], fill=st["a"] + (255,))
        d.text((m + w * 0.014, cy - w * 0.019), str(i + 1), font=load_font(int(w * 0.030)),
               fill=(10, 12, 22))
        d.text((m + w * 0.07, cy - w * 0.021), ln, font=f, fill=(226, 232, 250))
        y += w * 0.075
    cy = y + w * 0.01
    _card3d(d, m, cy, m + w * 0.80, cy + w * 0.115, w // 40,
            fill=(18, 22, 38), edge=st["b"] + (230,))
    d.text((m + w * 0.03, cy + w * 0.018), "Пошаговый гайд — в канале, бесплатно",
           font=load_font(int(w * 0.032)), fill=st["b"])
    if cta:
        _cta_pill(d, m, h - h * 0.10, cta, st["a"], w, h)
    _watermark(d, wm, w, h)
    return img


LAYOUTS = [_layout_hero, _layout_phone, _layout_stat, _layout_checklist]
LAYOUT_NAMES = ["hero", "phone", "stat", "checklist"]


def _theme_names():
    import make_scene
    return set(make_scene.THEME_SETS.keys())


def make_poster(title, theme, path, size=(1080, 1350), badge=None, cta=None,
                watermark="", seed=None, layout=None):
    w, h = size
    s = _pick_seed(title, seed)
    rnd = random.Random(s)
    pal = dict(PALETTES[rnd.randrange(len(PALETTES))])
    st = {"a": pal["a"], "b": pal["b"], "g1": pal["g1"], "g2": pal["g2"]}
    st["label"] = THEME_LABEL.get(theme, "БИЗНЕС • СТАРТ")
    st["theme"] = theme if theme in _theme_names() else "business"
    if layout is None:
        li = rnd.randrange(len(LAYOUTS))
    else:
        li = LAYOUT_NAMES.index(layout) if layout in LAYOUT_NAMES else 0
    motif = st["theme"]
    if li == 1:
        st["motif"] = "phone"

    top = (13 + rnd.randrange(6), 12 + rnd.randrange(6), 26 + rnd.randrange(10))
    img = _vgrad(w, h, top, (6, 7, 14)).convert("RGBA")
    img = _glow(img, int(w * (0.78 + rnd.random() * 0.15)), int(h * (0.25 + rnd.random() * 0.15)),
                w // 2, st["g1"], 58, w // 8)
    img = _glow(img, int(w * (0.08 + rnd.random() * 0.1)), int(h * (0.70 + rnd.random() * 0.12)),
                w // 2, st["g2"], 40, w // 8)
    rnd_shots = [(rnd.randrange(w), rnd.randrange(h), w // 6, st["b"], 20) for _ in range(2)]
    for sx, sy, sr, sc, sa in rnd_shots:
        img = _glow(img, sx, sy, sr, sc, sa, w // 12)

    from PIL import ImageDraw as _ID
    dd = _ID.Draw(img)
    style = rnd.randrange(3)
    if style == 0:
        for k in range(2):
            r0 = int(w * (0.55 + k * 0.22))
            dd.ellipse([w - r0 - int(w * 0.06), int(h * 0.10) - r0 // 2,
                        w - r0 + int(w * 0.06) + r0, int(h * 0.10) + r0 // 2 + r0],
                       outline=st["a"] + (40 + k * 30,), width=max(2, w // 350))
    elif style == 1:
        step = w // 18
        for gx in range(w // 20, w, step * 2):
            for gy in range(h // 12, int(h * 0.35), step * 2):
                dd.ellipse([gx, gy, gx + w // 300, gy + w // 300], fill=st["b"] + (70,))

    img = LAYOUTS[li](img, title, st, w, h, badge, cta, watermark, s)
    img.convert("RGB").save(path, "JPEG", quality=92)
    return path, LAYOUT_NAMES[li], pal["name"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--post", default=None)
    ap.add_argument("--title", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="1080x1350")
    ap.add_argument("--cta", default="")
    ap.add_argument("--watermark", default="")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--layout", default=None, choices=LAYOUT_NAMES)
    args = ap.parse_args()

    title = args.title
    if args.post and os.path.exists(args.post):
        with open(args.post, encoding="utf-8") as f:
            title = f.readline().lstrip("# ").strip()
    if not title:
        sys.exit("Нет заголовка: передай --title или --post")
    size = tuple(int(x) for x in args.size.split("x"))
    theme = topic_keywords(title)
    rnd = random.Random(_pick_seed(title, args.seed))
    cta = args.cta or rnd.choice(CTAS)
    p, layout, pal = make_poster(title, theme, args.out, size=size,
                                 cta=cta, watermark=args.watermark or "",
                                 seed=args.seed, layout=args.layout)
    print("OK: %s (%s, тема: %s, раскладка: %s, палитра: %s)"
          % (p, args.size, theme, layout, pal))


if __name__ == "__main__":
    main()
