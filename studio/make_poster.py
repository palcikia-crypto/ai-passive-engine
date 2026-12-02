"""
Генератор премиальных постеров в стиле неон/дарк (Pillow, без внешних API).

Использование:
    python studio/make_poster.py --post output/post.md --out output/poster.jpg
    python studio/make_poster.py --title "Заголовок" --size 1080x1920 --out /tmp/p.jpg
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "video"))
from make_video import load_font, topic_keywords  # noqa: E402

THEME_STYLE = {
    "ai": {"accent": (124, 58, 237), "accent2": (37, 99, 235), "label": "ИИ • НЕЙРОСЕТИ", "motif": "neuro"},
    "automation": {"accent": (37, 99, 235), "accent2": (16, 185, 129), "label": "АВТОМАТИЗАЦИЯ", "motif": "neuro"},
    "datacenter": {"accent": (37, 99, 235), "accent2": (6, 182, 212), "label": "ОБЛАКО • GPU", "motif": "server"},
    "coding": {"accent": (16, 185, 129), "accent2": (124, 58, 237), "label": "КОД • РАЗРАБОТКА", "motif": "code"},
    "money": {"accent": (245, 158, 11), "accent2": (16, 185, 129), "label": "ДЕНЬГИ • ДОХОД", "motif": "coins"},
    "smartphone": {"accent": (124, 58, 237), "accent2": (236, 72, 153), "label": "TELEGRAM • БОТЫ", "motif": "phone"},
    "shopping": {"accent": (236, 72, 153), "accent2": (245, 158, 11), "label": "ПРОДАЖИ • ОНЛАЙН", "motif": "coins"},
    "security": {"accent": (59, 130, 246), "accent2": (16, 185, 129), "label": "БЕЗОПАСНОСТЬ", "motif": "lock"},
    "video": {"accent": (236, 72, 153), "accent2": (124, 58, 237), "label": "КОНТЕНТ • ВИДЕО", "motif": "play"},
    "business": {"accent": (124, 58, 237), "accent2": (37, 99, 235), "label": "БИЗНЕС • СТАРТ", "motif": "chart"},
}


def _wrap(d, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _glow(img, cx, cy, r, color, alpha, blur):
    from PIL import Image, ImageFilter
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    from PIL import ImageDraw
    d = ImageDraw.Draw(lay)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (alpha,))
    return Image.alpha_composite(img, lay.filter(ImageFilter.GaussianBlur(blur)))


def _vgrad(w, h, top, bot):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))
    return img


def _coin(d, cx, cy, r):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(212, 160, 35))
    d.ellipse([cx - r * 0.82, cy - r * 0.82, cx + r * 0.82, cy + r * 0.82],
              fill=(245, 195, 70))
    d.ellipse([cx - r * 0.55, cy - r * 0.7, cx + r * 0.1, cy - r * 0.2],
              fill=(255, 225, 140))


def _phone_mockup(img, x, y, w, h, accent, accent2):
    from PIL import Image, ImageDraw, ImageFilter
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x + 14, y + 18, x + w + 14, y + h + 18],
                        radius=w // 8, fill=(0, 0, 0, 160))
    d.rounded_rectangle([x, y, x + w, y + h], radius=w // 8,
                        fill=(13, 16, 26), outline=accent + (255,), width=4)
    sx0, sy0, sx1, sy1 = x + w // 14, y + h // 18, x + w - w // 14, y + h - h // 14
    d.rounded_rectangle([sx0, sy0, sx1, sy1], radius=w // 12, fill=(20, 25, 40))
    d.rounded_rectangle([x + w // 3, y + h // 40, x + 2 * w // 3, y + h // 30],
                        radius=h // 60, fill=(45, 52, 72))
    top = sy0 + h // 14
    d.text((sx0 + w // 18, top), "СТАТИСТИКА", font=load_font(max(16, w // 24)),
           fill=(200, 208, 228))
    chart_x0, chart_y0 = sx0 + w // 18, top + h // 12
    chart_w, chart_h = (sx1 - sx0) - w // 9, h // 5
    d.rounded_rectangle([chart_x0, chart_y0, chart_x0 + chart_w, chart_y0 + chart_h],
                        radius=10, fill=(26, 32, 50))
    pts, n = [], 7
    for i in range(n):
        px = chart_x0 + i * chart_w / (n - 1)
        py = chart_y0 + chart_h - (0.25 + 0.6 * ((i * 7 + 3) % n) / n) * chart_h
        pts.append((px, py))
    d.line(pts, fill=accent2 + (255,), width=max(3, w // 110), joint="curve")
    for px, py in pts:
        d.ellipse([px - w // 160, py - w // 160, px + w // 160, py + w // 160],
                  fill=(255, 255, 255))
    for j, (txt, col) in enumerate([("ДА", (16, 185, 129)), ("НЕТ", (239, 68, 68))]):
        bx0 = sx0 + w // 18 + j * ((sx1 - sx0) // 2 - w // 24)
        bw = (sx1 - sx0) // 2 - w // 18
        by0 = chart_y0 + chart_h + h // 24
        bh = h // 12
        d.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=bh // 3, fill=col + (230,))
        f = load_font(max(14, w // 22))
        d.text((bx0 + bw / 2 - d.textlength(txt, font=f) / 2, by0 + bh / 8),
               txt, font=f, fill=(255, 255, 255))
    by1 = by0 + bh + h // 30
    f = load_font(max(12, w // 30))
    d.text((sx0 + w // 18, by1), "+ 27 008 ₽ за неделю", font=f, fill=(52, 211, 153))
    return img


def _motif(img, theme, st, w, h):
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(img)
    m = st["motif"]
    if m == "phone":
        pw = int(w * 0.52)
        ph = int(pw * 1.9)
        _phone_mockup(img, w - pw - int(w * 0.07), int(h * 0.40), pw, ph,
                      st["accent"], st["accent2"])
    elif m == "coins":
        cx, cy = int(w * 0.72), int(h * 0.55)
        for k, (dx, dy, r) in enumerate([(0, 0, w // 11), (-w // 16, w // 22, w // 14),
                                         (w // 16, w // 20, w // 14), (0, w // 12, w // 13)]):
            _coin(d, cx + dx, cy + dy, r)
        _chart(d, w, h, st, cx=int(w * 0.30), cy=int(h * 0.72), cw=int(w * 0.34), ch=int(h * 0.10))
    elif m == "server":
        x0, y0 = int(w * 0.60), int(h * 0.42)
        bw, bh = int(w * 0.30), int(h * 0.30)
        for row in range(4):
            ry = y0 + row * bh // 4
            d.rounded_rectangle([x0, ry, x0 + bw, ry + bh // 4 - h // 200],
                                radius=8, fill=(24, 30, 48), outline=st["accent"] + (160,), width=2)
            for led in range(4):
                lx = x0 + bw - w // 30 - led * w // 40
                col = (52, 211, 153) if (led + row) % 3 else (250, 204, 21)
                d.ellipse([lx, ry + bh // 12, lx + w // 110, ry + bh // 12 + w // 110], fill=col)
    elif m == "code":
        x0, y0 = int(w * 0.58), int(h * 0.42)
        bw, bh = int(w * 0.32), int(h * 0.26)
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=w // 40,
                            fill=(17, 22, 36), outline=st["accent"] + (200,), width=3)
        f = load_font(max(12, w // 42))
        for i, ln in enumerate(["</>", "def bot():", "  run()"]):
            d.text((x0 + w // 60, y0 + h // 90 + i * h // 28), ln, font=f,
                   fill=(52, 211, 153) if i == 0 else (148, 163, 184))
    elif m == "lock":
        cx, cy = int(w * 0.74), int(h * 0.56)
        r = w // 9
        d.rounded_rectangle([cx - r, cy, cx + r, cy + int(r * 1.5)], radius=r // 4,
                            fill=(37, 50, 82), outline=st["accent"] + (255,), width=4)
        d.arc([cx - r // 2, cy - r, cx + r // 2, cy + r // 4], 180, 360,
              fill=st["accent"] + (255,), width=max(4, w // 130))
        d.ellipse([cx - r // 5, cy + r // 2, cx + r // 5, cy + r // 2 + r // 3],
                  fill=st["accent"])
    elif m == "play":
        cx, cy, r = int(w * 0.74), int(h * 0.55), w // 8
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=st["accent"] + (235,))
        d.polygon([(cx - r // 3, cy - r // 2), (cx - r // 3, cy + r // 2),
                   (cx + r // 2, cy)], fill=(255, 255, 255))
    elif m == "neuro":
        import random
        random.seed(42)
        cx, cy = int(w * 0.74), int(h * 0.55)
        nodes = [(cx + int(dx * w * 0.16), cy + int(dy * h * 0.10))
                 for dx, dy in [(-1, -1), (0, -0.5), (1, -1), (-0.6, 0.6), (0.6, 0.6), (0, 1.2), (1, 0.5), (-1, 0.4)]]
        for i, (nx, ny) in enumerate(nodes):
            for mx, my in nodes[i + 1:]:
                d.line([(nx, ny), (mx, my)], fill=st["accent2"] + (70,), width=2)
        for nx, ny in nodes:
            d.ellipse([nx - w // 110, ny - w // 110, nx + w // 110, ny + w // 110],
                      fill=st["accent"])
    else:
        _chart(d, w, h, st, cx=int(w * 0.70), cy=int(h * 0.60), cw=int(w * 0.36), ch=int(h * 0.16))
    return img


def _chart(d, w, h, st, cx, cy, cw, ch):
    x0, y0 = cx - cw // 2, cy - ch // 2
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=12, fill=(22, 28, 46, 200))
    n = 6
    bw = cw // (n * 2)
    for i in range(n):
        bh = int(ch * (0.3 + 0.6 * ((i * 5 + 2) % n) / n))
        bx = x0 + bw + i * (cw // n)
        col = (16, 185, 129) if i % 3 != 2 else st["accent"]
        d.rounded_rectangle([bx, y0 + ch - bh, bx + bw, y0 + ch - 6], radius=4, fill=col)


def make_poster(title, theme, path, size=(1080, 1350), badge=None, cta=None, watermark=""):
    from PIL import ImageDraw
    st = THEME_STYLE.get(theme) or THEME_STYLE["business"]
    w, h = size
    img = _vgrad(w, h, (16, 13, 34), (7, 8, 16)).convert("RGBA")
    img = _glow(img, int(w * 0.85), int(h * 0.30), w // 2, st["accent"], 60, w // 8)
    img = _glow(img, int(w * 0.12), int(h * 0.72), w // 2, st["accent2"], 42, w // 8)
    d = ImageDraw.Draw(img)

    d.rounded_rectangle([w * 0.07, h * 0.055, w * 0.07 + w * 0.52, h * 0.055 + h * 0.045],
                        radius=h * 0.022, outline=st["accent"] + (255,), width=3,
                        fill=(st["accent"][0], st["accent"][1], st["accent"][2], 40))
    f_badge = load_font(int(w * 0.028))
    label = badge or st["label"]
    d.text((w * 0.07 + w * 0.025, h * 0.055 + h * 0.008), label, font=f_badge,
           fill=(240, 244, 255))

    f_head = load_font(int(w * 0.082))
    lines = _wrap(d, title, f_head, int(w * 0.86))[:4]
    y = h * 0.14
    for line in lines:
        d.text((w * 0.07 + 4, y + 4), line, font=f_head, fill=(0, 0, 0, 180))
        d.text((w * 0.07, y), line, font=f_head, fill=(255, 255, 255))
        y += f_head.getbbox("Агj")[3] + w * 0.018

    d.line([(w * 0.07, y + h * 0.012), (w * 0.20, y + h * 0.012)],
           fill=st["accent"] + (255,), width=max(4, w // 180))

    img = _motif(img, theme, st, w, h)
    d = ImageDraw.Draw(img)

    if cta:
        f_cta = load_font(int(w * 0.036))
        cw = int(d.textlength(cta, font=f_cta)) + w * 0.09
        cy0 = h - h * 0.105
        d.rounded_rectangle([w * 0.07, cy0, w * 0.07 + cw, cy0 + h * 0.055],
                            radius=h * 0.027, fill=(st["accent"][0], st["accent"][1],
                                                    st["accent"][2], 235))
        d.text((w * 0.07 + w * 0.045, cy0 + h * 0.012), cta, font=f_cta, fill=(255, 255, 255))
    if watermark:
        f_wm = load_font(int(w * 0.026))
        tw = d.textlength(watermark, font=f_wm)
        d.text((w - tw - w * 0.05, h - h * 0.052), watermark, font=f_wm,
               fill=(160, 170, 200))
    img.convert("RGB").save(path, "JPEG", quality=92)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--post", default=None)
    ap.add_argument("--title", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="1080x1350")
    ap.add_argument("--cta", default="Смотри в канале →")
    ap.add_argument("--watermark", default="")
    args = ap.parse_args()

    title = args.title
    if args.post and os.path.exists(args.post):
        with open(args.post, encoding="utf-8") as f:
            title = f.readline().lstrip("# ").strip()
    if not title:
        sys.exit("Нет заголовка: передай --title или --post")
    size = tuple(int(x) for x in args.size.split("x"))
    theme = topic_keywords(title)
    p = make_poster(title, theme, args.out, size=size,
                    cta=args.cta or None, watermark=args.watermark or None)
    print("OK:", p, "(%s, тема: %s)" % (args.size, theme))


if __name__ == "__main__":
    main()
