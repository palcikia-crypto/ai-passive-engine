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

POLLINATIONS_TEXT = "https://text.pollinations.ai/openai"
POLLINATIONS_IMG = ("https://image.pollinations.ai/prompt/{}?width={}&height={}"
                    "&nologo=true&model=flux&seed={}")

SHOT_STYLES = [
    "wide cinematic establishing shot",
    "close-up detail shot, shallow depth of field",
    "dramatic low-angle shot, moody lighting",
    "overhead top-down view, clean composition",
]
STYLE = ", vertical composition, highly detailed, cinematic lighting, digital art"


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


def pollinations_text(prompt, timeout=60):
    body = json.dumps({
        "model": "openai",
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(
        POLLINATIONS_TEXT, data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode())
    if isinstance(data, dict):
        return (data.get("choices", [{}])[0].get("message", {}).get("content")
                or data.get("text") or "")
    return str(data)


def translate_ru_en(text):
    """Безключевой перевод через Google Translate (клиентский gtx-эндпоинт)."""
    q = urllib.parse.quote(text[:400])
    url = ("https://translate.googleapis.com/translate_a/single"
           "?client=gtx&sl=ru&tl=en&dt=t&q=" + q)
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode())
            out = "".join(seg[0] for seg in data[0] if seg and seg[0])
            if out.strip():
                return out.strip()
        except Exception as e:
            print("Перевод, попытка", attempt + 1, ":", str(e)[:100])
            time.sleep(3)
    return None


def translate_mymemory(text):
    """Запасной безключевой переводчик."""
    q = urllib.parse.quote(text[:400])
    url = "https://mymemory.translated.net/get?q=" + q + "&langpair=ru|en"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode())
    out = (data.get("responseData") or {}).get("translatedText") or ""
    return out.strip() if out.strip() and "MYMEMORY WARNING" not in out else None


def translate_any(text):
    try:
        t = translate_ru_en(text)
        if t:
            return t
    except Exception:
        pass
    try:
        return translate_mymemory(text)
    except Exception:
        return None


def _cover(img, size):
    from PIL import ImageOps
    return ImageOps.fit(img.convert("RGB"), size)


def _commons_saturation(img):
    from PIL import Image
    small = img.convert("RGB").resize((64, 64))
    hsv = small.convert("HSV")
    pixels = list(hsv.getdata())
    if not pixels:
        return 0
    return sum(p[1] for p in pixels) / len(pixels)


def _commons_query(query, path, size, seed):
    api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json"
           "&generator=search&gsrnamespace=6&gsrlimit=12&prop=imageinfo"
           "&iiprop=url%7Cmime%7Csize&iiurlwidth=1280&gsrsearch="
           + urllib.parse.quote("filetype:bitmap " + query
                                + " -banknote -coin -logo -map -diagram -scan -archive"))
    req = urllib.request.Request(api, headers={"User-Agent": "ai-passive-engine/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode())
    pages = (data.get("query") or {}).get("pages") or {}
    cands = []
    for p in pages.values():
        for info in p.get("imageinfo") or []:
            if (info.get("mime") or "") != "image/jpeg":
                continue
            w = info.get("width") or 0
            if w < 640:
                continue
            u = (info.get("thumburl") or info.get("url") or "").split("?")[0]
            if u:
                cands.append((w, u))
    if not cands:
        return False
    cands.sort(reverse=True)
    from PIL import Image, ImageDraw
    import io
    order = cands[seed % len(cands):] + cands[:seed % len(cands)]
    for _, u in order[:6]:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "ai-passive-engine/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
            img = _cover(Image.open(io.BytesIO(raw)), size)
            if _commons_saturation(img) < 28:
                continue
            overlay = Image.new("RGBA", size, (12, 14, 24, 150))
            img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
            d = ImageDraw.Draw(img)
            for y in range(0, size[1], 26):
                d.line([(0, y), (size[0], y)], fill=(0, 0, 0, 8))
            img.save(path, "JPEG", quality=90)
            return True
        except Exception as e:
            print("Commons download:", str(e)[:80])
    return False


def commons_photo(query, path, size, seed):
    """Реальное деловое фото из Wikimedia Commons — без ключей и лимитов."""
    words = (query or "").split()
    if not words:
        return False
    seen = set()
    for n in (3, 5, 8):
        q = " ".join(words[:n])
        if q and q not in seen:
            seen.add(q)
            try:
                if _commons_query(q, path, size, seed + n):
                    return True
            except Exception as e:
                print("Commons:", str(e)[:100])
    return False


def make_designed_bg(path, size, seed):
    """Премиальный motion-design фон: глубокий градиент + геометрия."""
    from PIL import Image, ImageDraw
    w, h = size
    top = (16 + (seed * 9) % 14, 18 + (seed * 13) % 18, 30 + (seed * 21) % 30)
    bot = (10, 10, 16)
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for k in range(3):
        r = int(w * (0.5 + 0.25 * k))
        x = int(w * (0.15 + 0.3 * k)) - r // 2
        y = int(h * (0.25 + 0.22 * ((seed + k) % 3))) - r // 2
        od.ellipse([x, y, x + r, y + r], fill=(255, 255, 255, 14))
    step = max(40, w // 14)
    for x in range(-h, w + h, step):
        od.line([(x, 0), (x + h, h)], fill=(255, 255, 255, 6), width=2)
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    img.save(path, "JPEG", quality=90)
    return True


def image_prompts(title, scenes):
    """Промпты к сценам: CF llama -> Pollinations -> перевод сцен -> заголовок."""
    texts = "\n".join("- " + s[:250] for s in scenes)
    prompt = (
        "Дано видео и его сцены. Для каждой сцены придумай ОДНУ строку — короткий "
        "промпт на английском для генератора изображений: что именно происходит в "
        "сцене, конкретные предметы и действия, без текста на картинке. "
        "Верни СТРОГО JSON-массив из " + str(len(scenes)) + " строк.\n\n"
        "Тема видео: " + title + "\nСцены:\n" + texts)
    for attempt in range(3):
        try:
            if attempt == 0:
                raw = cf_text(prompt)
            else:
                raw = pollinations_text(prompt)
            if not raw:
                raise RuntimeError("empty")
            m = re.search(r"\[.*\]", raw, re.S)
            arr = json.loads(m.group(0))
            if isinstance(arr, list) and len(arr) >= len(scenes):
                return [re.sub(r"\s+", " ", str(x)).strip()[:400] for x in arr[:len(scenes)]]
        except Exception as e:
            print("Планировщик промптов, попытка", attempt + 1, ":", str(e)[:100])
            time.sleep(15)
    print("Планировщик недоступен — промпты из перевода сцен (точно в тему)")
    prompts = []
    for i, scene in enumerate(scenes):
        en = translate_ru_en(scene)
        if en:
            prompts.append(en + STYLE + ", " + SHOT_STYLES[i % len(SHOT_STYLES)])
        else:
            prompts.append(title + STYLE + ", " + SHOT_STYLES[i % len(SHOT_STYLES)])
    return prompts


def load_cfg():
    import yaml
    path = os.path.join(ROOT, "brain", "topics.yaml")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return (yaml.safe_load(f) or {}).get("config") or {}
    return {}


def cf_text(prompt):
    """Планировщик промптов через Workers AI llama (если есть секреты CF)."""
    acc = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not acc or not token:
        return None
    body = json.dumps({"messages": [{"role": "user", "content": prompt}],
                       "max_tokens": 500}).encode()
    req = urllib.request.Request(
        "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/@cf/meta/llama-3.3-70b-instruct-fp8-fast".format(acc),
        data=body, headers={"Authorization": "Bearer " + token,
                            "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode())
        return data.get("result", {}).get("response")
    except Exception as e:
        print("CF llama:", str(e)[:120])
        return None


def cf_image(prompt, path, seed):
    acc = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not acc or not token:
        return False
    body = json.dumps({"prompt": prompt, "num_steps": 20}).encode()
    req = urllib.request.Request(
        "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/@cf/stable-diffusion-xl-base-1.0".format(acc),
        data=body, headers={"Authorization": "Bearer " + token,
                            "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.loads(r.read().decode())
        import base64
        with open(path, "wb") as f:
            f.write(base64.b64decode(data["result"]["image"]))
        return True
    except Exception as e:
        print("Workers AI SDXL:", str(e)[:120])
        return False


def pollinations_image(prompt, path, size, seed):
    url = POLLINATIONS_IMG.format(urllib.parse.quote(prompt, safe=""),
                                  size[0], size[1], seed)
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=240) as r:
                data = r.read()
            if len(data) > 10000:
                with open(path, "wb") as f:
                    f.write(data)
                return True
        except Exception as e:
            print("Pollinations, попытка", attempt + 1, ":", str(e)[:100])
            time.sleep(4)
    return False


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
    """Текст с чёрной обводкой на полупрозрачной плашке. zone: 'top' | 'bottom'."""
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
        radius=px // 2, fill=(10, 10, 14, 110))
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
    """Концевая заставка: призыв подписаться + ссылка. Всегда аккуратная."""
    from PIL import Image, ImageDraw
    w, h = size
    img = Image.new("RGB", (w, h), (12, 14, 22))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(12 + int(18 * t), 14 + int(10 * t), 22 + int(30 * t)))
    big = load_font(w // 12)
    small = load_font(w // 26)
    cta = cfg.get("cta") or "Подписывайся, чтобы не пропустить новое"
    lines = _wrap(d, cta, big, int(w * 0.82))
    total = sum(big.getbbox("Агj")[3] + w // 40 for _ in lines)
    y = h // 2 - total // 2 - h // 12
    for line in lines:
        lw = d.textlength(line, font=big)
        d.text(((w - lw) / 2, y), line, font=big, fill=(255, 255, 255),
               stroke_width=w // 240, stroke_fill=(0, 0, 0))
        y += big.getbbox("Агj")[3] + w // 40
    wm = cfg.get("watermark") or ""
    if wm:
        lw = d.textlength(wm, font=small)
        d.text(((w - lw) / 2, h // 2 + h // 14), wm, font=small, fill=(140, 150, 175))
    link = cfg.get("footer") or ""
    if link:
        lw = d.textlength(link, font=small)
        d.text(((w - lw) / 2, h - h // 8), link, font=small, fill=(90, 160, 255))
    img.save(path, "JPEG", quality=92)


def make_background(prompt, path, size, seed, kw_en=None):
    if cf_image(prompt, path, seed):
        return "workers-ai-sdxl"
    if pollinations_image(prompt, path, size, seed):
        return "pollinations-flux"
    if kw_en and commons_photo(kw_en, path, size, seed):
        return "commons-photo"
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


def build_scene(ffmpeg, img, audio, dur, path, size, zoom_in=True):
    w, h = size
    if zoom_in:
        zoom = "min(1.0+0.0011*on,1.22)"
    else:
        zoom = "max(1.22-0.0011*on,1.0)"
    vf = (
        "[0:v]scale={w}:{h},setsar=1,fps=30,"
        "zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)'"
        ":y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps=30,"
        "fade=t=in:st=0:d=0.25[v]"
    ).format(w=w, h=h, zoom=zoom)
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

    print("Планирую сцены...")
    prompts = image_prompts(title, scenes)
    cfg = load_cfg()
    watermark = cfg.get("watermark") or ""
    used_queue = []

    files = []
    voice_used = args.voice
    for i, (scene, prompt) in enumerate(zip(scenes, prompts)):
        print("Сцена", i + 1, "/", count)
        bg = os.path.join(work, "bg_%d.jpg" % i)
        frame = os.path.join(work, "frame_%d.jpg" % i)
        audio = os.path.join(work, "voice_%d.mp3" % i)
        part = os.path.join(work, "scene_%d.mp4" % i)

        q = queue_background(i, bg)
        if q:
            src = "colab-sdxl (очередь)"
            used_queue.append(q)
        else:
            kw_en = (prompt or "").strip()
            if not kw_en or sum(ord(c) > 127 for c in kw_en) > len(kw_en) * 0.2:
                kw_en = translate_any(scene[:200]) or ""
            src = make_background(prompt, bg, size, seed=i + 7, kw_en=kw_en)
        compose_scene(bg, frame, title, scene, is_first=(i == 0),
                      watermark=watermark)
        print("  фон:", src)

        voice_used = make_voice(ffmpeg, scene, voice_used, audio)
        print("  голос:", voice_used)
        dur = audio_duration(audio) + 0.7
        build_scene(ffmpeg, frame, audio, dur, part, size, zoom_in=(i % 2 == 0))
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
        build_scene(ffmpeg, frame, audio, 2.5, part, size, zoom_in=True)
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
