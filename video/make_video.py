"""Сборка вертикального Shorts-видео с русской озвучкой — бесплатно, без ключей.

Сцены: абзацы output/post.md + субтитры в стиле TikTok на каждой сцене.
Фоны: Workers AI SDXL -> Pollinations flux -> чистый градиент (локально).
Голос: один голос на всё видео (edge-tts -> gTTS -> тишина).
Сборка: ffmpeg (или imageio-ffmpeg как fallback).
"""

import argparse
import asyncio
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def find_ffmpeg():
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        sys.exit("ffmpeg не найден: pip install imageio-ffmpeg или поставь ffmpeg")


def read_post(path):
    with open(path, encoding="utf-8") as f:
        raw = f.read().strip()
    parts = raw.split("\n", 1)
    title = parts[0].lstrip("# ").strip()
    body = parts[1].strip() if len(parts) > 1 else ""
    scenes = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    return title, scenes or [title]


def make_designed_bg(path, size, seed):
    """Премиальный motion-design фон: глубокий градиент, золотое свечение, стекло, виньетка."""
    from PIL import Image, ImageDraw, ImageFilter
    w, h = size
    top = (14 + (seed * 7) % 10, 18 + (seed * 11) % 12, 30 + (seed * 19) % 22)
    bot = (7, 9, 15)
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))

    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    gx = w if seed % 2 else 0
    gy = int(h * (0.12 + 0.1 * (seed % 3)))
    r = int(w * 0.9)
    od.ellipse([gx - r, gy - r, gx + r, gy + r], fill=(196, 158, 66, 26))
    ax = 0 if seed % 2 else w
    ay = int(h * (0.72 + 0.08 * ((seed + 1) % 3)))
    od.ellipse([ax - r, ay - r, ax + r, ay + r], fill=(58, 110, 220, 22))
    ov = ov.filter(ImageFilter.GaussianBlur(w // 10))
    img = Image.alpha_composite(img.convert("RGBA"), ov)

    lines_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lines_l)
    step = max(48, w // 12)
    for x in range(-h, w + h, step):
        ld.line([(x, 0), (x + h, h)], fill=(255, 255, 255, 7), width=2)
    px0, py0 = int(w * 0.08), int(h * 0.62)
    pw, ph = int(w * 0.84), int(h * 0.16)
    ld.rounded_rectangle([px0, py0, px0 + pw, py0 + ph],
                         radius=ph // 5, fill=(255, 255, 255, 12),
                         outline=(212, 175, 55, 60), width=2)
    img = Image.alpha_composite(img, lines_l.filter(ImageFilter.GaussianBlur(1)))

    vw, vh = 48, 84
    vig = Image.new("L", (vw, vh), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([vw // 5, vh // 5, vw - vw // 5, vh - vh // 5], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(vw // 8)).resize((w, h))
    vig = vig.point(lambda v: 165 - v)
    black = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    img = Image.composite(black, img, vig)

    try:
        noise = Image.effect_noise((w, h), 14).convert("L")
        img = Image.blend(img.convert("RGB"),
                          Image.merge("RGB", (noise, noise, noise)), 0.03)
    except Exception:
        pass
    img.convert("RGB").save(path, "JPEG", quality=90)
    return True


def load_cfg():
    import yaml
    path = os.path.join(ROOT, "brain", "topics.yaml")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return (yaml.safe_load(f) or {}).get("config") or {}
    return {}


def load_font(px):
    from PIL import ImageFont
    bundled = os.path.join(ROOT, "video", "fonts", "DejaVuSans-Bold.ttf")
    for fp in [bundled,
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]:
        if os.path.exists(fp):
            return ImageFont.truetype(fp, px)
    try:
        return ImageFont.load_default(size=px)
    except TypeError:
        return ImageFont.load_default()


def _wrap(draw, text, font, max_w):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split():
            test = (cur + " " + word).strip()
            if draw.textlength(test, font=font) <= max_w:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    return lines


def draw_caption(img, text, zone):
    """Текст на премиальной плашке с золотым акцент-баром. zone: 'top' | 'bottom'."""
    if not (text and text.strip()):
        return img
    from PIL import Image, ImageDraw
    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    px = max(30, w // 22)
    font = load_font(px)
    max_w = int(w * 0.88)
    lines = _wrap(d, text, font, max_w)
    lh = font.getbbox("Агj")[3] + int(px * 0.42)
    total = lh * len(lines)
    x0 = int(w * 0.06)
    if zone == "top":
        y = int(h * 0.10)
    else:
        y = h - total - int(h * 0.16)
    pad = int(px * 0.55)
    d.rounded_rectangle(
        [x0 - pad, y - pad, w - x0 + pad, y + total + pad],
        radius=px // 2, fill=(8, 10, 18, 135))
    d.rounded_rectangle(
        [x0 - pad, y - pad, x0 - pad + max(6, px // 5), y + total + pad],
        radius=px // 6, fill=(212, 175, 55, 235))
    yy = y
    for line in lines:
        lw = d.textlength(line, font=font)
        d.text(((w - lw) // 2, yy), line, font=font,
               fill=(255, 255, 255, 255),
               stroke_width=max(2, px // 12), stroke_fill=(0, 0, 0, 255))
        yy += lh
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def queue_background(i, bg_path):
    """Фон из очереди Colab (assets/queue) — если файлов хватает."""
    import glob
    files = sorted(glob.glob(os.path.join(ROOT, "assets", "queue", "*.jpg")) +
                   glob.glob(os.path.join(ROOT, "assets", "queue", "*.png")))
    if len(files) <= i:
        return None
    shutil.copyfile(files[i], bg_path)
    return files[i]


def make_endcard(path, size, cfg):
    """Концевая заставка-премиум: градиент, золотые линии, свечение, призыв."""
    from PIL import Image, ImageDraw, ImageFilter
    w, h = size
    img = Image.new("RGB", (w, h), (11, 14, 24))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(11 + int(14 * t), 14 + int(8 * t), 24 + int(22 * t)))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    r = int(w * 0.85)
    gd.ellipse([w // 2 - r, int(h * 0.34) - r, w // 2 + r, int(h * 0.34) + r],
               fill=(196, 158, 66, 30))
    glow = glow.filter(ImageFilter.GaussianBlur(w // 9))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    d = ImageDraw.Draw(img)
    big = load_font(w // 11)
    small = load_font(w // 26)
    cta = cfg.get("cta") or "Подписывайся, чтобы не пропустить новое"
    lines = _wrap(d, cta, big, int(w * 0.80))
    lhh = big.getbbox("Агj")[3] + w // 36
    total = lhh * len(lines)
    y = h // 2 - total // 2 - h // 14
    ly = y - int(h * 0.045)
    d.line([(w * 0.22, ly), (w * 0.78, ly)], fill=(212, 175, 55, 255), width=max(3, w // 200))
    d.ellipse([w * 0.485, ly - w // 90, w * 0.515, ly + w // 90], fill=(212, 175, 55, 255))
    for line in lines:
        lw = d.textlength(line, font=big)
        d.text(((w - lw) / 2, y), line, font=big, fill=(255, 255, 255),
               stroke_width=w // 260, stroke_fill=(0, 0, 0))
        y += lhh
    d.line([(w * 0.30, y + int(h * 0.02)), (w * 0.70, y + int(h * 0.02))],
           fill=(212, 175, 55, 255), width=max(3, w // 200))
    wm = cfg.get("watermark") or ""
    if wm:
        pw = int(d.textlength(wm, font=small)) + w // 12
        ph = int(small.getbbox("Агj")[3] + h // 60)
        px, py = (w - pw) // 2, y + int(h * 0.055)
        d.rounded_rectangle([px, py, px + pw, py + ph], radius=ph // 2,
                            fill=(255, 255, 255, 20), outline=(255, 255, 255, 70), width=2)
        d.text(((w - d.textlength(wm, font=small)) / 2, py + ph // 6),
               wm, font=small, fill=(228, 232, 245))
    link = cfg.get("footer") or ""
    if link:
        lw = d.textlength(link, font=small)
        d.text(((w - lw) / 2, h - h // 9), link, font=small, fill=(96, 165, 250))
    img.save(path, "JPEG", quality=92)


RU_THEMES = [
    ("нейросет", "ai"), ("искусственн", "ai"), ("ии", "ai"), ("llm", "ai"),
    ("автоматиз", "automation"), ("робот", "automation"),
    ("telegram", "smartphone"), ("телеграм", "smartphone"),
    ("канал", "smartphone"), ("подписк", "smartphone"),
    ("бот", "automation"),
    ("colab", "datacenter"), ("gpu", "datacenter"), ("сервер", "datacenter"),
    ("cloudflare", "datacenter"), ("датацентр", "datacenter"),
    ("github", "coding"), ("гитхаб", "coding"), ("python", "coding"),
    ("код", "coding"), ("промпт", "coding"), ("цифров", "coding"),
    ("доход", "money"), ("зарабат", "money"), ("деньг", "money"),
    ("финанс", "money"), ("монетизац", "money"), ("рынок", "money"),
    ("gumroad", "shopping"), ("продав", "shopping"), ("магазин", "shopping"),
    ("товар", "shopping"), ("шаблон", "shopping"), ("гайд", "shopping"),
    ("бизнес", "business"), ("стартап", "business"), ("сервис", "business"),
    ("ошибк", "business"), ("нович", "business"), ("обучен", "business"),
    ("безопасн", "security"), ("секрет", "security"),
    ("контент", "video"), ("видео", "video"),
]

def topic_keywords(text):
    """Локально (без сети) определяет тему текста -> ключ темы для фото."""
    import re
    for w in re.findall(r"[а-яёa-z]+", (text or "").lower()):
        for key, theme in RU_THEMES:
            if w.startswith(key):
                return theme
    return "business"


def make_background(prompt, path, size, seed, theme=None, fallback_query=None):
    """Тематический дизайнерский 3D-фон (процедурная графика, без фото)."""
    try:
        studio_dir = os.path.join(ROOT, "studio")
        if studio_dir not in sys.path:
            sys.path.insert(0, studio_dir)
        from make_scene import make_scene_bg
        make_scene_bg(path, size=size, seed=seed, theme=theme or "business")
        return "designed-scene"
    except Exception as e:
        print("scene:", str(e)[:100], "- простой градиент")
        make_designed_bg(path, size, seed)
        return "designed-bg"


def compose_scene(bg_path, out_path, title, caption, is_first, watermark=""):
    from PIL import Image
    img = Image.open(bg_path).convert("RGB")
    if is_first:
        img = draw_caption(img, title, "top")
    if len(caption) > 140:
        cut = caption[:137].rsplit(" ", 1)[0]
        caption = cut.rstrip(",.;:—") + "…"
    img = draw_caption(img, caption, "bottom")
    if watermark:
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        font = load_font(max(22, img.size[0] // 30))
        tw = d.textlength(watermark, font=font)
        x = img.size[0] - tw - int(img.size[0] * 0.05)
        y = int(img.size[1] * 0.035)
        d.text((x, y), watermark, font=font, fill=(255, 255, 255, 255),
               stroke_width=2, stroke_fill=(0, 0, 0, 220))
    img.save(out_path, "JPEG", quality=90)


TTS_JUNK = re.compile(
    "[\u2022\u00b7\u25aa\u25ab\u25cf\u25cb\u25a0\u25a1\u25fc\u25fb\u2b1b\u2b1c"
    "\u2043\u2726\u2727\u2751\u2752\u25b6\u25c0\u2192\u2190\u2191\u2193\u00bb\u00ab"
    "\u2032\u2033\u00a7\u00b6\u2020\u2021\u2705\u274c\u2714\u2716]")


def tts_clean(text):
    """Убирает из текста для озвучки всё, что TTS читает словами ("точка", "квадрат"...)."""
    t = text or ""
    t = re.sub("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D"
               "\u20E3\u2049\u2122]", " ", t)
    t = TTS_JUNK.sub(" ", t)
    t = t.replace("\u2026", ", ").replace("\u2014", ", ").replace("\u2013", "-")
    t = re.sub(r"\.{2,}", ".", t)
    t = re.sub(r"[#*_`|>~]", " ", t)
    t = re.sub(r"\s*\n\s*", ", ", t)
    t = re.sub(r"\s{2,}", " ", t).strip(" ,")
    return t


def tts(text, voice, path):
    import edge_tts
    async def run():
        com = edge_tts.Communicate(text, voice, rate="+8%")
        await com.save(path)
    asyncio.run(run())


VOICES = ["ru-RU-DmitryNeural", "ru-RU-SvetlanaNeural"]


def audio_duration(path):
    from mutagen.mp3 import MP3
    return MP3(path).info.length


def make_voice(ffmpeg, text, preferred, path):
    """preferred может обновляться между сценами: голос "липнет" к первому удачному."""
    text = tts_clean(text)
    if preferred not in VOICES:
        preferred = VOICES[0]
    for voice in [preferred] + [v for v in VOICES if v != preferred]:
        for attempt in range(3):
            try:
                tts(text, voice, path)
                if audio_duration(path) > 0.3:
                    return voice
            except Exception as e:
                print("  TTS", voice, "попытка", attempt + 1, ":", str(e)[:100])
                time.sleep(3)
    try:
        from gtts import gTTS
        gTTS(text=text, lang="ru").save(path)
        if audio_duration(path) > 0.3:
            return "gTTS-ru"
    except Exception as e:
        print("  TTS gTTS:", str(e)[:100])
    subprocess.run([ffmpeg, "-y", "-f", "lavfi",
                    "-i", "anullsrc=r=44100:cl=mono", "-t", "6",
                    "-q:a", "9", path], capture_output=True)
    return "silent"


def build_scene(ffmpeg, img, audio, dur, path, size, motion="in"):
    w, h = size
    if motion == "out":
        zoom = "max(1.22-0.0011*on,1.0)"
    else:
        zoom = "min(1.0+0.0011*on,1.22)"
    pans = {
        "pan_left": "iw/2-(iw/zoom/2)-on*0.35",
        "pan_right": "iw/2-(iw/zoom/2)+on*0.35",
    }
    x_expr = pans.get(motion, "iw/2-(iw/zoom/2)")
    vf = (
        "[0:v]scale={w}:{h},setsar=1,fps=30,"
        "zoompan=z='{zoom}':x='{x_expr}'"
        ":y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps=30,"
        "fade=t=in:st=0:d=0.25[v]"
    ).format(w=w, h=h, zoom=zoom, x_expr=x_expr)
    cmd = [ffmpeg, "-y", "-loop", "1", "-t", "%.2f" % dur, "-i", img,
           "-i", audio, "-filter_complex", vf,
           "-map", "[v]", "-map", "1:a",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
           "-ar", "44100", "-shortest", path]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("ffmpeg ошибка на сцене:\n" + r.stderr[-1500:])


def concat(ffmpeg, files, out):
    lst = out + ".txt"
    with open(lst, "w") as f:
        for p in files:
            f.write("file '" + os.path.abspath(p) + "'\n")
    r = subprocess.run([ffmpeg, "-y", "-f", "concat", "-safe", "0",
                        "-i", lst, "-c", "copy", out],
                       capture_output=True, text=True)
    os.remove(lst)
    if r.returncode != 0:
        sys.exit("ffmpeg concat ошибка:\n" + r.stderr[-1500:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--post", default=os.path.join(ROOT, "output", "post.md"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--voice", default="ru-RU-DmitryNeural")
    ap.add_argument("--scenes", type=int, default=4)
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--workdir", default=None)
    args = ap.parse_args()

    if not os.path.exists(args.post):
        sys.exit("Нет " + args.post + " — сначала запусти brain/generate.py")

    size = tuple(int(x) for x in args.size.split("x"))
    title, scenes = read_post(args.post)
    count = max(1, min(args.scenes, len(scenes)))
    scenes = scenes[:count]

    out = args.out or os.path.join(
        ROOT, "output", "videos", dt.date.today().isoformat() + ".mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    work = args.workdir or out + ".work"
    os.makedirs(work, exist_ok=True)
    ffmpeg = find_ffmpeg()

    prompts = list(scenes)
    cfg = load_cfg()
    watermark = cfg.get("watermark") or ""
    used_queue = []

    files = []
    poster_path = None
    try:
        studio_dir = os.path.join(ROOT, "studio")
        if studio_dir not in sys.path:
            sys.path.insert(0, studio_dir)
        import make_poster as mp
        poster_path = os.path.join(work, "poster.jpg")
        mp.make_poster(title, topic_keywords(title), poster_path, size=size,
                       cta=None, watermark=watermark)
        print("Постер-интро: OK")
    except Exception as e:
        print("Постер не удался (", str(e)[:80], ") — обычные фоны")
        poster_path = None

    voice_used = args.voice
    for i, (scene, prompt) in enumerate(zip(scenes, prompts)):
        print("Сцена", i + 1, "/", count)
        bg = os.path.join(work, "bg_%d.jpg" % i)
        frame = os.path.join(work, "frame_%d.jpg" % i)
        audio = os.path.join(work, "voice_%d.mp3" % i)
        part = os.path.join(work, "scene_%d.mp4" % i)

        if i == 0 and poster_path and os.path.exists(poster_path):
            shutil.copyfile(poster_path, bg)
            src = "poster (интро)"
            compose_scene(bg, frame, "", scene, is_first=False,
                          watermark="")
        else:
            q = queue_background(i, bg)
            if q:
                src = "colab-sdxl (очередь)"
                used_queue.append(q)
            else:
                theme = topic_keywords(title + " " + scene[:200])
                src = make_background(prompt, bg, size, seed=i + 7, theme=theme)
            compose_scene(bg, frame, title, scene, is_first=(i == 0),
                          watermark=watermark)
        print("  фон:", src)

        voice_used = make_voice(ffmpeg, scene, voice_used, audio)
        print("  голос:", voice_used)
        dur = audio_duration(audio) + 0.7
        build_scene(ffmpeg, frame, audio, dur, part, size,
                    motion=("in", "out", "pan_right", "pan_left")[i % 4])
        files.append(part)

    cta = cfg.get("cta")
    if cta:
        print("Концевая заставка (CTA)")
        bg = os.path.join(work, "bg_cta.jpg")
        frame = os.path.join(work, "frame_cta.jpg")
        audio = os.path.join(work, "voice_cta.mp3")
        part = os.path.join(work, "scene_cta.mp4")
        make_endcard(bg, size, cfg)
        compose_scene(bg, frame, "", "", is_first=False, watermark="")
        subprocess.run([ffmpeg, "-y", "-f", "lavfi",
                        "-i", "anullsrc=r=44100:cl=mono", "-t", "2.5",
                        "-q:a", "9", audio], capture_output=True)
        build_scene(ffmpeg, frame, audio, 2.5, part, size, motion="out")
        files.append(part)

    for q in used_queue:
        try:
            os.remove(q)
        except OSError:
            pass

    concat(ffmpeg, files, out)
    shutil.rmtree(work, ignore_errors=True)
    print("OK:", out, "(%.1f MB)" % (os.path.getsize(out) / 1e6))


if __name__ == "__main__":
    main()

# v5: scene-generator backgrounds + tts_clean

# v5

# v6: 3D-фоны через make_scene (emoji3d)
