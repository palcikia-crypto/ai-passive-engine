"""
Брендинг: логотип бота и аватар канала (Pillow, без внешних API).

    python studio/make_brand.py --out-dir branding
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "video"))
from make_video import load_font  # noqa: E402


def _vgrad(s, top, bot):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (s, s), top)
    d = ImageDraw.Draw(img)
    for y in range(s):
        t = y / s
        d.line([(0, y), (s, y)],
               fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))
    return img


def _glow(img, cx, cy, r, color, alpha, blur):
    from PIL import Image, ImageDraw, ImageFilter
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (alpha,))
    return Image.alpha_composite(img, lay.filter(ImageFilter.GaussianBlur(blur)))


def _bolt(d, cx, cy, s, col):
    pts = [(cx + s * 0.18, cy - s * 0.55), (cx - s * 0.28, cy + s * 0.08),
           (cx - s * 0.02, cy + s * 0.08), (cx - s * 0.18, cy + s * 0.55),
           (cx + s * 0.28, cy - s * 0.08), (cx + s * 0.02, cy - s * 0.08)]
    d.polygon(pts, fill=col)


def _ring(d, cx, cy, r, col, w):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=w)


def _coin(d, cx, cy, r):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(202, 138, 4))
    d.ellipse([cx - r * 0.8, cy - r * 0.8, cx + r * 0.8, cy + r * 0.8], fill=(245, 195, 70))
    f = load_font(int(r * 1.1))
    tw = d.textlength("₽", font=f)
    d.text((cx - tw / 2, cy - r * 0.62), "₽", font=f, fill=(92, 45, 8))


def make_logo(path, size=640):
    s = size
    img = _vgrad(s, (16, 14, 38), (6, 7, 16)).convert("RGBA")
    img = _glow(img, int(s * 0.30), int(s * 0.28), s // 2, (124, 58, 237), 90, s // 7)
    img = _glow(img, int(s * 0.72), int(s * 0.74), s // 2, (245, 158, 11), 70, s // 7)
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    cx, cy = s // 2, s // 2
    _ring(d, cx, cy, int(s * 0.40), (245, 158, 11, 255), max(6, s // 55))
    _ring(d, cx, cy, int(s * 0.335), (124, 58, 237, 200), max(3, s // 110))
    d.rounded_rectangle([cx - s * 0.27, cy - s * 0.27, cx + s * 0.27, cy + s * 0.27],
                        radius=s // 7, fill=(14, 17, 32, 235),
                        outline=(245, 158, 11, 255), width=max(4, s // 70))
    _bolt(d, cx - s * 0.02, cy, s * 0.42, (253, 224, 71, 255))
    f = load_font(int(s * 0.085))
    tw = d.textlength("PROFIT ENGINE", font=f)
    d.text(((s - tw) / 2, s * 0.855), "PROFIT ENGINE", font=f, fill=(245, 195, 70))
    img.convert("RGB").save(path, "JPEG", quality=94)
    return path


def make_avatar(path, size=640):
    s = size
    img = _vgrad(s, (13, 12, 32), (6, 7, 16)).convert("RGBA")
    img = _glow(img, int(s * 0.70), int(s * 0.30), s // 2, (245, 158, 11), 80, s // 7)
    img = _glow(img, int(s * 0.25), int(s * 0.75), s // 2, (37, 99, 235), 70, s // 7)
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    cx, cy = s // 2, s // 2
    _ring(d, cx, cy, int(s * 0.42), (245, 158, 11, 255), max(8, s // 48))
    _coin(d, cx, cy - s * 0.13, int(s * 0.20))
    _bolt(d, cx - s * 0.01, cy + s * 0.26, s * 0.26, (56, 189, 248, 255))
    img.convert("RGB").save(path, "JPEG", quality=94)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="branding")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    p1 = make_logo(os.path.join(args.out_dir, "bot_logo.jpg"))
    p2 = make_avatar(os.path.join(args.out_dir, "channel_avatar.jpg"))
    print("OK:", p1)
    print("OK:", p2)


if __name__ == "__main__":
    main()
