"""Тематические дизайнерские фоны для сцен видео — вместо стоковых фото.

Процедурная motion-design графика: 3D-мотивы (монеты, ракета, график, робот...),
глубокие градиенты, свечение, изо-сетки, частицы, виньетка, безопасные зоны
под титры. Всё детерминировано seed'ом: комбинаций — тысячи, повторы редки.

CLI:
    python studio/make_scene.py --theme money --seed 3 --out /tmp/scene.jpg
"""

import argparse
import hashlib
import math
import random

from PIL import Image, ImageDraw, ImageFilter

PALETTES = [
    ("gold",   (16, 18, 30), (7, 8, 14),   (232, 185, 74), (255, 226, 130), (238, 242, 252)),
    ("neon",   (12, 10, 34), (5, 4, 16),   (255, 84, 168), (110, 224, 255), (244, 240, 255)),
    ("azure",  (10, 22, 46), (4, 9, 22),   (86, 168, 255), (140, 240, 220), (234, 244, 255)),
    ("lime",   (14, 24, 16), (6, 10, 8),   (168, 230, 90), (250, 220, 80),  (238, 250, 236)),
    ("fire",   (34, 12, 12), (14, 5, 8),   (255, 120, 60), (255, 200, 80),  (255, 240, 232)),
    ("cyber",  (10, 26, 30), (4, 10, 14),  (60, 240, 210), (130, 170, 255), (230, 250, 248)),
    ("royal",  (24, 14, 44), (10, 5, 20),  (186, 140, 255), (255, 200, 110), (242, 236, 255)),
    ("mint",   (10, 30, 28), (4, 12, 12),  (80, 230, 190), (180, 250, 140), (232, 252, 246)),
    ("steel",  (20, 24, 32), (8, 10, 14),  (150, 170, 210), (230, 240, 255), (240, 244, 250)),
    ("wine",   (36, 12, 24), (14, 4, 10),  (255, 110, 140), (255, 190, 120), (252, 236, 242)),
]

THEME_MOTIFS = {
    "money":      ["coins", "chart", "wallet", "diamond", "crown", "target"],
    "ai":         ["robot", "network", "bolt", "diamond", "gears", "target"],
    "automation": ["gears", "bolt", "rocket", "robot", "network", "target"],
    "coding":     ["gears", "network", "server", "target", "diamond", "bolt"],
    "smartphone": ["phone", "bolt", "coins", "network", "cart", "camera"],
    "datacenter": ["server", "gears", "network", "bolt", "chart", "rocket"],
    "shopping":   ["cart", "wallet", "coins", "diamond", "phone", "crown"],
    "security":   ["lock", "shield", "network", "gears", "diamond", "target"],
    "video":      ["camera", "play", "bolt", "phone", "coins", "chart"],
    "business":   ["chart", "coins", "rocket", "crown", "target", "wallet"],
}


def _mul(col, f):
    return tuple(max(0, min(255, int(c * f))) for c in col)


def _grad_v(size, top, bot):
    w, h = size
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)],
               fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))
    return img


def _glow(img, cx, cy, r, col, alpha):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (alpha,))
    return Image.alpha_composite(img, ov.filter(ImageFilter.GaussianBlur(r // 3)))


def _shadow(layer_xy, size, cx, cy, rx, alpha=110):
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    d.ellipse([cx - rx, cy + layer_xy[1] * 0.02, cx + rx,
               cy + layer_xy[1] * 0.02 + rx * 0.22], fill=(0, 0, 0, alpha))
    return sh.filter(ImageFilter.GaussianBlur(max(6, rx // 5)))


def _tile(size):
    return Image.new("RGBA", size, (0, 0, 0, 0))


def _r3d(d, box, radius, col, depth=0.10):
    """Скруглённый прямоугольник с псевдо-3D нижней гранью."""
    x0, y0, x1, y1 = box
    dep = int((y1 - y0) * depth)
    d.rounded_rectangle([x0, y0 + dep, x1, y1 + dep], radius=radius, fill=_mul(col, 0.45))
    d.rounded_rectangle(box, radius=radius, fill=col)


def _c3d(d, cx, cy, r, col, depth=0.22):
    dep = int(r * depth)
    d.ellipse([cx - r, cy - r + dep, cx + r, cy + r + dep], fill=_mul(col, 0.45))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)


def m_coins(d, cx, cy, s, a, b):
    for i, (dx, dy) in enumerate([(0, int(s * 0.5)), (int(s * 0.12), int(s * 0.22)), (0, 0)]):
        col = a if i % 2 else b
        _c3d(d, cx + dx, cy + dy - s * 0.2, int(s * 0.42), col)
    d.ellipse([cx - int(s * 0.18), cy - s * 0.38, cx + int(s * 0.18), cy - s * 0.02],
              fill=_mul(a, 1.15))


def m_chart(d, cx, cy, s, a, b):
    w = int(s * 0.12)
    heights = [0.25, 0.45, 0.7, 1.0]
    for i, hh in enumerate(heights):
        x = cx - int(s * 0.5) + i * int(s * 0.27)
        h = int(s * hh)
        _r3d(d, [x, cy + int(s * 0.35) - h, x + w, cy + int(s * 0.35)],
             w // 3, a if i < 3 else b)
    pts = [(cx - int(s * 0.5), cy), (cx - int(s * 0.1), cy - int(s * 0.3)),
           (cx + int(s * 0.15), cy - int(s * 0.12)), (cx + int(s * 0.55), cy - int(s * 0.62))]
    d.line(pts, fill=b, width=max(4, int(s * 0.06)))
    d.polygon([(cx + int(s * 0.55), cy - int(s * 0.62)),
               (cx + int(s * 0.34), cy - int(s * 0.6)),
               (cx + int(s * 0.52), cy - int(s * 0.4))], fill=b)


def m_rocket(d, cx, cy, s, a, b):
    body_w, body_h = int(s * 0.36), int(s * 1.0)
    _r3d(d, [cx - body_w // 2, cy - body_h // 2, cx + body_w // 2, cy + body_h // 2],
         body_w // 3, a)
    d.polygon([(cx - body_w // 2, cy - body_h // 2 + int(s * 0.1)),
               (cx, cy - body_h // 2 - int(s * 0.3)),
               (cx + body_w // 2, cy - body_h // 2 + int(s * 0.1))], fill=b)
    d.polygon([(cx - body_w // 2, cy + body_h // 4),
               (cx - body_w, cy + body_h // 2),
               (cx - body_w // 2, cy + body_h // 2)], fill=_mul(a, 0.7))
    d.polygon([(cx + body_w // 2, cy + body_h // 4),
               (cx + body_w, cy + body_h // 2),
               (cx + body_w // 2, cy + body_h // 2)], fill=_mul(a, 0.7))
    d.ellipse([cx - int(s * 0.09), cy - int(s * 0.18),
               cx + int(s * 0.09), cy], fill=b)
    fl = [(cx - int(s * 0.12), cy + body_h // 2 + 2),
          (cx, cy + body_h // 2 + int(s * 0.35)),
          (cx + int(s * 0.12), cy + body_h // 2 + 2)]
    d.polygon(fl, fill=(255, 170, 60))
    d.polygon([(cx - int(s * 0.06), cy + body_h // 2 + 2),
               (cx, cy + body_h // 2 + int(s * 0.2)),
               (cx + int(s * 0.06), cy + body_h // 2 + 2)], fill=(255, 230, 150))


def m_robot(d, cx, cy, s, a, b):
    hw, hh = int(s * 0.5), int(s * 0.42)
    d.line([(cx, cy - hh - int(s * 0.2)), (cx, cy - hh)], fill=a, width=max(3, int(s * 0.04)))
    _c3d(d, cx, cy - hh - int(s * 0.22), int(s * 0.07), b)
    _r3d(d, [cx - hw, cy - hh, cx + hw, cy + hh], int(s * 0.14), a)
    for ex in (cx - int(s * 0.2), cx + int(s * 0.2)):
        d.ellipse([ex - int(s * 0.07), cy - int(s * 0.14),
                   ex + int(s * 0.07), cy], fill=b)
        d.ellipse([ex - int(s * 0.03), cy - int(s * 0.1),
                   ex - int(s * 0.005), cy - int(s * 0.04)], fill=(255, 255, 255))
    d.rounded_rectangle([cx - int(s * 0.22), cy + int(s * 0.12),
                         cx + int(s * 0.22), cy + int(s * 0.2)],
                        radius=int(s * 0.03), fill=_mul(a, 0.6))


def m_phone(d, cx, cy, s, a, b):
    w, h = int(s * 0.5), int(s * 0.95)
    _r3d(d, [cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2], int(s * 0.1), a)
    d.rounded_rectangle([cx - w // 2 + int(s * 0.05), cy - h // 2 + int(s * 0.07),
                         cx + w // 2 - int(s * 0.05), cy + h // 2 - int(s * 0.07)],
                        radius=int(s * 0.06), fill=(14, 16, 26))
    for i in range(3):
        y = cy - h // 4 + i * int(h // 4)
        d.rounded_rectangle([cx - w // 3, y, cx - w // 3 + int(w * 0.6),
                             y + int(s * 0.05)], radius=int(s * 0.02), fill=b)
    d.rounded_rectangle([cx - int(s * 0.06), cy - h // 2 + int(s * 0.02),
                         cx + int(s * 0.06), cy - h // 2 + int(s * 0.05)],
                        radius=int(s * 0.02), fill=_mul(a, 0.7))


def m_server(d, cx, cy, s, a, b):
    bw, bh = int(s * 0.9), int(s * 0.22)
    for i in range(3):
        y = cy - int(s * 0.36) + i * int(s * 0.34)
        _r3d(d, [cx - bw // 2, y, cx + bw // 2, y + bh], int(s * 0.05), a)
        for k in range(3):
            d.ellipse([cx + bw // 2 - int(s * 0.2) + k * int(s * 0.08), y + bh // 2 - int(s * 0.03),
                       cx + bw // 2 - int(s * 0.14) + k * int(s * 0.08), y + bh // 2 + int(s * 0.03)],
                      fill=b if (i + k) % 2 else _mul(b, 0.6))
        d.line([(cx - bw // 2 + int(s * 0.1), y + bh // 2),
                (cx - bw // 4, y + bh // 2)], fill=_mul(b, 0.8), width=max(2, int(s * 0.02)))


def m_lock(d, cx, cy, s, a, b):
    r = int(s * 0.3)
    d.arc([cx - r, cy - int(s * 0.42), cx + r, cy + r], 180, 360,
          fill=a, width=max(5, int(s * 0.09)))
    bw, bh = int(s * 0.78), int(s * 0.6)
    _r3d(d, [cx - bw // 2, cy, cx + bw // 2, cy + bh], int(s * 0.1), a)
    d.ellipse([cx - int(s * 0.07), cy + int(s * 0.16),
               cx + int(s * 0.07), cy + int(s * 0.3)], fill=b)
    d.rectangle([cx - int(s * 0.02), cy + int(s * 0.26), cx + int(s * 0.02),
                 cy + int(s * 0.42)], fill=b)


def m_shield(d, cx, cy, s, a, b):
    pts = [(cx, cy - s * 0.5), (cx + s * 0.42, cy - s * 0.32),
           (cx + s * 0.36, cy + s * 0.2), (cx, cy + s * 0.52),
           (cx - s * 0.36, cy + s * 0.2), (cx - s * 0.42, cy - s * 0.32)]
    d.polygon([(x, y + s * 0.04) for x, y in pts], fill=_mul(a, 0.5))
    d.polygon(pts, fill=a)
    d.line([(cx - s * 0.14, cy), (cx - s * 0.02, cy + s * 0.16),
            (cx + s * 0.2, cy - s * 0.16)], fill=b, width=max(5, int(s * 0.08)))


def m_cart(d, cx, cy, s, a, b):
    d.line([(cx - s * 0.5, cy - s * 0.34), (cx - s * 0.28, cy - s * 0.34),
            (cx - s * 0.12, cy + s * 0.2), (cx + s * 0.34, cy + s * 0.2),
            (cx + s * 0.46, cy - s * 0.14), (cx - s * 0.2, cy - s * 0.14)],
           fill=a, width=max(4, int(s * 0.05)))
    for wx in (cx - int(s * 0.04), cx + int(s * 0.24)):
        _c3d(d, wx, cy + int(s * 0.38), int(s * 0.08), b)


def m_camera(d, cx, cy, s, a, b):
    _r3d(d, [cx - s * 0.5, cy - s * 0.28, cx + s * 0.5, cy + s * 0.3],
         int(s * 0.09), a)
    d.polygon([(cx - s * 0.5, cy - s * 0.1), (cx - s * 0.72, cy - s * 0.24),
               (cx - s * 0.72, cy + s * 0.18), (cx - s * 0.5, cy + s * 0.06)], fill=_mul(a, 0.75))
    d.ellipse([cx - s * 0.16, cy - s * 0.16, cx + s * 0.16, cy + s * 0.16], fill=b)
    d.ellipse([cx - s * 0.08, cy - s * 0.08, cx + s * 0.08, cy + s * 0.08],
              fill=(12, 14, 22))
    d.ellipse([cx - s * 0.05, cy - s * 0.06, cx, cy - s * 0.01], fill=(255, 255, 255))


def m_gears(d, cx, cy, s, a, b):
    def gear(gx, gy, r, col):
        teeth = 8
        pts = []
        for i in range(teeth * 2):
            ang = math.pi * i / teeth
            rr = r if i % 2 == 0 else r * 0.78
            pts.append((gx + rr * math.cos(ang), gy + rr * math.sin(ang)))
        d.polygon(pts, fill=col)
        d.ellipse([gx - r * 0.35, gy - r * 0.35, gx + r * 0.35, gy + r * 0.35],
                  fill=(12, 14, 22))
    gear(cx + s * 0.18, cy + s * 0.1, s * 0.3, a)
    gear(cx - s * 0.22, cy - s * 0.12, s * 0.22, b)


def m_network(d, cx, cy, s, a, b):
    nodes = [(0, -0.4), (-0.42, -0.05), (0.42, -0.05), (-0.22, 0.38), (0.22, 0.38), (0, 0.05)]
    pts = [(cx + nx * s, cy + ny * s) for nx, ny in nodes]
    for i, p in enumerate(pts):
        for q in pts[i + 1:]:
            d.line([p, q], fill=_mul(a, 0.55), width=max(2, int(s * 0.02)))
    for i, p in enumerate(pts):
        r = int(s * (0.09 if i != 5 else 0.12))
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=b if i == 5 else a)


def m_bolt(d, cx, cy, s, a, b):
    pts = [(cx + s * 0.1, cy - s * 0.5), (cx - s * 0.22, cy + s * 0.05),
           (cx + s * 0.02, cy + s * 0.05), (cx - s * 0.1, cy + s * 0.5),
           (cx + s * 0.22, cy - s * 0.08), (cx - s * 0.02, cy - s * 0.08)]
    d.polygon([(x + s * 0.03, y + s * 0.03) for x, y in pts], fill=_mul(a, 0.5))
    d.polygon(pts, fill=a)
    d.polygon([(cx + s * 0.08, cy - s * 0.4), (cx - s * 0.12, cy),
               (cx + s * 0.0, cy)], fill=_mul(b, 0.9))


def m_crown(d, cx, cy, s, a, b):
    pts = [(cx - s * 0.5, cy + s * 0.3), (cx - s * 0.5, cy - s * 0.25),
           (cx - s * 0.22, cy), (cx, cy - s * 0.42), (cx + s * 0.22, cy),
           (cx + s * 0.5, cy - s * 0.25), (cx + s * 0.5, cy + s * 0.3)]
    d.polygon([(x, y + s * 0.04) for x, y in pts], fill=_mul(a, 0.5))
    d.polygon(pts, fill=a)
    d.rounded_rectangle([cx - s * 0.5, cy + s * 0.3, cx + s * 0.5, cy + s * 0.42],
                        radius=int(s * 0.03), fill=_mul(a, 0.8))
    for jx in (cx - s * 0.24, cx, cx + s * 0.24):
        d.ellipse([jx - s * 0.05, cy + s * 0.12, jx + s * 0.05, cy + s * 0.22], fill=b)


def m_diamond(d, cx, cy, s, a, b):
    top = [(cx - s * 0.4, cy - s * 0.2), (cx + s * 0.4, cy - s * 0.2)]
    pts = [top[0], (cx - s * 0.18, cy - s * 0.4), (cx + s * 0.18, cy - s * 0.4),
           top[1], (cx + s * 0.48, cy), (cx, cy + s * 0.5), (cx - s * 0.48, cy)]
    d.polygon([(x, y + s * 0.04) for x, y in pts], fill=_mul(a, 0.5))
    d.polygon(pts, fill=a)
    d.line([top[0], top[1]], fill=b, width=max(3, int(s * 0.03)))
    d.line([(cx - s * 0.48, cy), (cx + s * 0.48, cy)], fill=_mul(b, 0.8),
           width=max(2, int(s * 0.02)))
    d.line([(cx - s * 0.18, cy - s * 0.4), (cx, cy + s * 0.5)], fill=_mul(b, 0.6),
           width=max(2, int(s * 0.02)))
    d.line([(cx + s * 0.18, cy - s * 0.4), (cx, cy + s * 0.5)], fill=_mul(b, 0.6),
           width=max(2, int(s * 0.02)))


def m_wallet(d, cx, cy, s, a, b):
    bw, bh = int(s * 0.9), int(s * 0.6)
    _r3d(d, [cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2], int(s * 0.09), a)
    d.rounded_rectangle([cx + bw * 0.05, cy - bh * 0.18, cx + bw // 2 + int(s * 0.06),
                         cy + bh * 0.18], radius=int(s * 0.06), fill=_mul(a, 0.8))
    d.ellipse([cx + bw * 0.12, cy - s * 0.06, cx + bw * 0.28, cy + s * 0.06], fill=b)
    for i in range(3):
        d.rounded_rectangle([cx - bw * 0.4, cy - bh * 0.34 + i * int(s * 0.1),
                             cx + bw * 0.1, cy - bh * 0.28 + i * int(s * 0.1)],
                            radius=int(s * 0.02), fill=_mul(b, 0.9 - i * 0.15))


def m_target(d, cx, cy, s, a, b):
    for i, r in enumerate([0.5, 0.36, 0.22]):
        col = a if i % 2 == 0 else (12, 14, 22)
        d.ellipse([cx - s * r, cy - s * r, cx + s * r, cy + s * r],
                  fill=col, outline=_mul(b, 0.7), width=max(2, int(s * 0.02)))
    d.ellipse([cx - s * 0.08, cy - s * 0.08, cx + s * 0.08, cy + s * 0.08], fill=b)
    d.line([(cx + s * 0.5, cy - s * 0.5), (cx + s * 0.06, cy - s * 0.06)],
           fill=b, width=max(4, int(s * 0.05)))


def m_play(d, cx, cy, s, a, b):
    r = int(s * 0.5)
    _c3d(d, cx, cy, r, a, depth=0.12)
    d.polygon([(cx - s * 0.14, cy - s * 0.22), (cx - s * 0.14, cy + s * 0.22),
               (cx + s * 0.2, cy)], fill=b)


MOTIF_FN = {
    "coins": m_coins, "chart": m_chart, "rocket": m_rocket, "robot": m_robot,
    "phone": m_phone, "server": m_server, "lock": m_lock, "shield": m_shield,
    "cart": m_cart, "camera": m_camera, "gears": m_gears, "network": m_network,
    "bolt": m_bolt, "crown": m_crown, "diamond": m_diamond, "wallet": m_wallet,
    "target": m_target, "play": m_play,
}

LAYOUTS = ("stage", "orbit", "iso", "wave", "spot", "halo")


def _decor(img, d, rnd, size, pal):
    w, h = size
    accent = pal[3]
    style = rnd.randrange(4)
    if style == 0:
        step = w // rnd.choice([10, 12, 14])
        for x in range(-h // 2, w + h // 2, step):
            d.line([(x, 0), (x + h // 3, h)], fill=accent + (10,), width=2)
    elif style == 1:
        step = w // 16
        for gx in range(w // 10, w, step):
            for gy in range(h // 14, int(h * 0.8), step):
                r = max(2, w // 500)
                d.ellipse([gx - r, gy - r, gx + r, gy + r], fill=accent + (26,))
    elif style == 2:
        for i in range(rnd.randrange(3, 6)):
            r = rnd.randrange(w // 12, w // 5)
            x, y = rnd.randrange(w), rnd.randrange(int(h * 0.7))
            d.ellipse([x - r, y - r, x + r, y + r], outline=accent + (28,),
                      width=max(2, w // 300))
    else:
        for i in range(3):
            y0 = int(h * (0.55 + i * 0.13))
            pts = [(x, y0 + int(math.sin(x / w * math.pi * 2 + i) * h * 0.02))
                   for x in range(0, w + 20, 20)]
            d.line(pts, fill=accent + (22,), width=max(2, w // 300))


def make_scene_bg(path, size=(1080, 1920), seed=0, theme="business"):
    w, h = size
    key = "%s|%s|%s" % (theme, seed, w)
    rnd = random.Random(int(hashlib.md5(key.encode()).hexdigest(), 16))
    name, top, bot, accent, accent2, textc = PALETTES[rnd.randrange(len(PALETTES))]
    motifs = THEME_MOTIFS.get(theme) or THEME_MOTIFS["business"]
    layout = LAYOUTS[rnd.randrange(len(LAYOUTS))]
    hero, s1, s2 = rnd.sample(motifs, 3)

    img = _grad_v(size, top, bot).convert("RGBA")

    for _ in range(rnd.randrange(2, 4)):
        cx, cy = rnd.randrange(w), rnd.randrange(int(h * 0.75))
        r = rnd.randrange(w // 4, w // 2)
        img = _glow(img, cx, cy, r, accent if rnd.random() < 0.6 else accent2, rnd.randrange(16, 34))

    layer = _tile(size)
    d = ImageDraw.Draw(layer)
    _decor(img, d, rnd, size, PALETTES[PALETTES.index((name, top, bot, accent, accent2, textc))])
    img = Image.alpha_composite(img, layer)

    def place(motif, cx, cy, s, ang):
        tile = _tile((int(s * 2.2), int(s * 2.2)))
        td = ImageDraw.Draw(tile)
        MOTIF_FN[motif](td, tile.size[0] // 2, tile.size[1] // 2 - int(s * 0.06),
                        s, accent, accent2)
        if ang:
            tile = tile.rotate(ang, expand=False, resample=Image.BICUBIC)
        sh = _shadow((0, s), tile.size, tile.size[0] // 2, int(tile.size[1] * 0.62),
                     int(s * 0.7))
        return Image.alpha_composite(sh, tile), tile.size

    def paste(motif, cx, cy, s, ang=0):
        comp, tsize = place(motif, cx, cy, s, ang)
        img.paste(comp, (int(cx - tsize[0] / 2), int(cy - tsize[1] / 2)), comp)

    if layout == "stage":
        paste(hero, w // 2, int(h * 0.4), int(w * 0.30))
        paste(s1, int(w * 0.18), int(h * 0.6), int(w * 0.14), ang=rnd.choice([-8, 8]))
        paste(s2, int(w * 0.82), int(h * 0.58), int(w * 0.14), ang=rnd.choice([-8, 8]))
    elif layout == "orbit":
        paste(hero, w // 2, int(h * 0.42), int(w * 0.28))
        rr = int(w * 0.4)
        for i, m in enumerate((s1, s2)):
            ang = math.pi * (0.25 + 0.5 * i) + rnd.random()
            paste(m, int(w // 2 + rr * math.cos(ang)), int(h * 0.42 + rr * 0.5 * math.sin(ang)),
                  int(w * 0.12), ang=10)
        d2 = ImageDraw.Draw(img)
        d2.ellipse([w // 2 - rr, int(h * 0.42) - rr // 2, w // 2 + rr,
                    int(h * 0.42) + rr // 2], outline=accent + (40,), width=3)
    elif layout == "iso":
        d2 = ImageDraw.Draw(img)
        step = w // 9
        for gx in range(0, w + step, step):
            d2.line([(gx, int(h * 0.25)), (w // 2 + (gx - w // 2) * 2, int(h * 0.75))],
                    fill=accent + (16,), width=2)
        paste(hero, w // 2, int(h * 0.38), int(w * 0.30))
        paste(s1, int(w * 0.2), int(h * 0.56), int(w * 0.15), ang=6)
        paste(s2, int(w * 0.8), int(h * 0.54), int(w * 0.15), ang=-6)
    elif layout == "wave":
        paste(hero, w // 2, int(h * 0.36), int(w * 0.28))
        for i, m in enumerate((s1, s2)):
            paste(m, int(w * (0.25 + 0.5 * i)), int(h * (0.58 + 0.06 * i)),
                  int(w * 0.13), ang=rnd.choice([-10, 10]))
    elif layout == "spot":
        img = _glow(img, w // 2, int(h * 0.38), int(w * 0.55), accent2, 40)
        paste(hero, w // 2, int(h * 0.38), int(w * 0.32))
        paste(s1, int(w * 0.15), int(h * 0.62), int(w * 0.12), ang=-10)
        paste(s2, int(w * 0.85), int(h * 0.6), int(w * 0.12), ang=10)
    else:
        paste(hero, w // 2, int(h * 0.4), int(w * 0.26))
        for i in range(4):
            ang = i * math.pi / 2 + 0.4
            m = (s1, s2)[i % 2]
            paste(m, int(w // 2 + w * 0.33 * math.cos(ang)),
                  int(h * 0.4 + h * 0.09 * math.sin(ang)), int(w * 0.1))
        d2 = ImageDraw.Draw(img)
        d2.ellipse([w // 2 - int(w * 0.34), int(h * 0.4) - int(w * 0.34),
                    w // 2 + int(w * 0.34), int(h * 0.4) + int(w * 0.34)],
                   outline=accent + (34,), width=3)

    for _ in range(rnd.randrange(14, 26)):
        x, y = rnd.randrange(w), rnd.randrange(int(h * 0.85))
        r = rnd.randrange(2, max(3, w // 220))
        d = ImageDraw.Draw(img)
        d.ellipse([x - r, y - r, x + r, y + r],
                  fill=(textc + (rnd.randrange(30, 90),)))

    band = Image.new("RGBA", size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    for y in range(int(h * 0.62), h):
        t = (y - h * 0.62) / (h * 0.38)
        bd.line([(0, y), (w, y)], fill=(0, 0, 0, int(150 * t)))
    for y in range(0, int(h * 0.12)):
        t = 1 - y / (h * 0.12)
        bd.line([(0, y), (w, y)], fill=(0, 0, 0, int(120 * t)))
    img = Image.alpha_composite(img, band)

    vw, vh = 40, 70
    vig = Image.new("L", (vw, vh), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([vw // 6, vh // 6, vw - vw // 6, vh - vh // 6], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(vw // 7)).resize((w, h)).point(lambda v: 150 - v)
    img = Image.composite(Image.new("RGBA", size, (0, 0, 0, 255)), img, vig)

    img.convert("RGB").save(path, "JPEG", quality=90)
    print("scene:", path, layout, name, theme, hero)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", default="business")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    size = tuple(int(x) for x in args.size.split("x"))
    make_scene_bg(args.out, size=size, seed=args.seed, theme=args.theme)


if __name__ == "__main__":
    main()
