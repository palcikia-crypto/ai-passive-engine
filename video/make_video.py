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
STYLE = (", premium business aesthetic, elegant corporate style, dark navy and gold"
         " color palette, professional photography, vertical composition, highly"
         " detailed, cinematic lighting, no text, no letters")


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


def _http_get(url, timeout=90, tries=3):
    """GET с ретраями и паузой на 429/5xx."""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ai-passive-engine/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503):
                time.sleep(12 * (i + 1))
                continue
            raise
        except Exception as e:
            last = e
            time.sleep(5)
    raise last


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
            raw = _http_get(u, 120)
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

THEME_CATEGORIES = {
    "ai": ["Robotics", "Data centers", "Humanoid robots"],
    "automation": ["Robotics", "Industrial robots", "Data centers"],
    "datacenter": ["Data centers", "Server rooms"],
    "coding": ["Laptops", "Source code", "Computer keyboards"],
    "money": ["Banknotes", "Coins", "Stock exchanges"],
    "smartphone": ["Smartphones", "Mobile phones"],
    "shopping": [ "Shopping carts", "Online shopping"],
    "security": ["Padlocks", "Key locks"],
    "video": ["Video cameras", "Camcorders"],
    "business": ["Laptops"],
}

COMMONS_STOPWORDS = ("diagram", "chart", "graph", "logo", "screenshot",
                     "scheme", "map of", "book", "poster", "cover",
                     "stamp", "envelope", "coat of arms", "flag of",
                     "conference", "lecture", "presentation", "certificate",)


def topic_keywords(text):
    """Локально (без сети) определяет тему текста -> ключ темы для фото."""
    import re
    for w in re.findall(r"[а-яёa-z]+", (text or "").lower()):
        for key, theme in RU_THEMES:
            if w.startswith(key):
                return theme
    return "business"


def _commons_category_files(cats, seed):
    titles = []
    for cat in cats[:3]:
        api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json"
               "&list=categorymembers&cmtype=file&cmlimit=30&cmtitle=Category:"
               + urllib.parse.quote(cat))
        try:
            data = json.loads(_http_get(api, 60).decode())
        except Exception:
            continue
        low = [t for t in (m["title"] for m in (data.get("query") or {}).get("categorymembers") or [])
               if not any(s in t.lower() for s in COMMONS_STOPWORDS)]
        titles.extend(low)
        if len(titles) >= 30:
            break
    if not titles:
        return []
    infos = []
    for i in range(0, len(titles), 10):
        chunk = titles[i:i + 10]
        api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json"
               "&titles=" + urllib.parse.quote("|".join(chunk)) +
               "&prop=imageinfo&iiprop=url%7Cmime%7Csize&iiurlwidth=1280")
        data = json.loads(_http_get(api, 60).decode())
        for p in ((data.get("query") or {}).get("pages") or {}).values():
            for info in p.get("imageinfo") or []:
                if (info.get("mime") or "") != "image/jpeg":
                    continue
                w, h = info.get("width") or 0, info.get("height") or 0
                if w < 800 or w <= h:
                    continue
                u = (info.get("thumburl") or info.get("url") or "").split("?")[0]
                if u:
                    infos.append((w, u))
    infos.sort(reverse=True)
    return [u for _, u in infos]


def _commons_save(urls, path, size, seed, limit=6):
    from PIL import Image, ImageDraw
    import io
    order = urls[seed % min(len(urls), 8):] + urls[:seed % min(len(urls), 8)]
    for u in order[:limit]:
        try:
            raw = _http_get(u, 120)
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


def commons_photo(theme, path, size, seed, fallback_query=None):
    """Фото по теме: кураторские категории Commons -> поиск -> False."""
    cats = THEME_CATEGORIES.get(theme) or THEME_CATEGORIES["business"]
    try:
        urls = _commons_category_files(cats, seed)
        if urls and _commons_save(urls, path, size, seed):
            return True
    except Exception as e:
        print("Commons categories:", str(e)[:100])
    if fallback_query:
        try:
            return _commons_query(fallback_query, path, size, seed + 3)
        except Exception:
            return False
    return False


def make_background(prompt, path, size, seed, theme=None, fallback_query=None):
    if cf_image(prompt, path, seed):
        return "workers-ai-sdxl"
    if theme and commons_photo(theme, path, size, seed, fallback_query):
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

    print("Планирую сцены...")
    if os.environ.get("CLOUDFLARE_ACCOUNT_ID") and os.environ.get("CLOUDFLARE_API_TOKEN"):
        prompts = image_prompts(title, scenes)
    else:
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
