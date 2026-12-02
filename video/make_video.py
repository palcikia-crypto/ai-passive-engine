"""Сборка вертикального видео с русской озвучкой — полностью бесплатно и без ключей.

Сцены: абзацы из output/post.md
Картинки: image.pollinations.ai (keyless)
Голос: edge-tts (русские голоса Microsoft, keyless)
Сборка: ffmpeg (или imageio-ffmpeg как fallback)
"""

import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

POLLINATIONS_TEXT = "https://text.pollinations.ai/openai"
POLLINATIONS_IMG = "https://image.pollinations.ai/prompt/{}?width={}&height={}&nologo=true&seed={}"

STYLE = ", vertical composition, high detail, cinematic lighting, digital art"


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


def pollinations_text(prompt):
    body = json.dumps({
        "model": "openai",
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(
        POLLINATIONS_TEXT, data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode())
    if isinstance(data, dict):
        return (data.get("choices", [{}])[0].get("message", {}).get("content")
                or data.get("text") or "")
    return str(data)


def image_prompts(title, scenes, count):
    texts = "\n".join("- " + s[:300] for s in scenes[:count])
    prompt = (
        "Дан заголовок видео и список сцен. Для каждой сцы придумай ОДНУ строку — "
        "короткий промпт на английском для генератора изображений (что изображено, "
        "без текста на картинке). Верни СТРОГО JSON-массив из "
        + str(len(scenes[:count])) + " строк, без пояснений.\n\n"
        "Заголовок: " + title + "\nСцены:\n" + texts)
    try:
        raw = pollinations_text(prompt)
        m = re.search(r"\[.*\]", raw, re.S)
        arr = json.loads(m.group(0))
        if isinstance(arr, list) and len(arr) >= len(scenes[:count]):
            return [str(x) for x in arr[:len(scenes[:count])]]
    except Exception as e:
        print("Промпты через ИИ не вышли:", e)
    return [title + STYLE] * len(scenes[:count])


def cf_image(prompt, path, size, seed):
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
        print("Workers AI SDXL:", e)
        return False


def pollinations_image(prompt, path, size, seed):
    url = POLLINATIONS_IMG.format(urllib.parse.quote(prompt, safe=""),
                                  size[0], size[1], seed)
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                data = r.read()
            if len(data) > 10000:
                with open(path, "wb") as f:
                    f.write(data)
                return True
        except Exception as e:
            print("Картинка попытка", attempt + 1, ":", e)
    return False


def slide_image(text, path, size, idx):
    """Локальная запасная сцена: градиент + текст. Работает без интернета."""
    from PIL import Image, ImageDraw, ImageFont
    w, h = size
    base = [(25 + 37 * idx) % 256, (60 + 53 * idx) % 256, (110 + 71 * idx) % 256]
    top = tuple(min(c + 40, 255) for c in base)
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        color = tuple(int(top[i] * (1 - t) + base[i] * 0.35 * t) for i in range(3))
        d.line([(0, y), (w, y)], fill=color)
    font = None
    for fp in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]:
        if os.path.exists(fp):
            font = ImageFont.truetype(fp, max(28, w // 16))
            break
    if font is None:
        try:
            font = ImageFont.load_default(size=max(28, w // 16))
        except TypeError:
            font = ImageFont.load_default()
    lines = __import__("textwrap").wrap(text, width=max(16, w // 34)) or [text]
    lh = (font.getbbox("Аг")[3] + 14) if hasattr(font, "getbbox") else 40
    total = lh * len(lines)
    y = max(60, h // 2 - total // 2)
    for line in lines:
        bbox = d.textbbox((0, 0), line, font=font)
        x = (w - (bbox[2] - bbox[0])) // 2
        d.text((x + 3, y + 3), line, font=font, fill=(0, 0, 0))
        d.text((x, y), line, font=font, fill=(255, 255, 255))
        y += lh
    img.save(path, "JPEG", quality=88)
    return True


def get_image(scene_text, prompt, path, size, seed):
    if cf_image(prompt, path, size, seed):
        return "workers-ai-sdxl"
    if pollinations_image(prompt, path, size, seed):
        return "pollinations"
    slide_image(scene_text, path, size, seed)
    return "local-slide"


def tts(text, voice, path):
    import edge_tts
    async def run():
        com = edge_tts.Communicate(text, voice, rate="+8%")
        await com.save(path)
    asyncio.run(run())


VOICES = ["ru-RU-DmitryNeural", "ru-RU-SvetlanaNeural"]


def make_voice(ffmpeg, text, preferred, path):
    import time
    for voice in [preferred] + [v for v in VOICES if v != preferred]:
        for attempt in range(2):
            try:
                tts(text, voice, path)
                if audio_duration(path) > 0.3:
                    return voice
            except Exception as e:
                print("  TTS", voice, "попытка", attempt + 1, ":", str(e)[:120])
                time.sleep(2)
    try:
        from gtts import gTTS
        gTTS(text=text, lang="ru").save(path)
        if audio_duration(path) > 0.3:
            return "gTTS-ru"
    except Exception as e:
        print("  TTS gTTS:", str(e)[:120])
    r = subprocess.run([ffmpeg, "-y", "-f", "lavfi",
                        "-i", "anullsrc=r=44100:cl=mono", "-t", "6",
                        "-q:a", "9", path], capture_output=True)
    if r.returncode != 0:
        sys.exit("Не удалось создать даже тихую дорожку")
    return "silent"


def audio_duration(path):
    from mutagen.mp3 import MP3
    return MP3(path).info.length


def build_scene(ffmpeg, img, audio, dur, path, size):
    w, h = size
    vf = (
        "[0:v]scale={w}:{h},setsar=1,fps=30,"
        "zoompan=z='min(1.0+0.0009*on,1.20)':x='iw/2-(iw/zoom/2)'"
        ":y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps=30[v]"
    ).format(w=w, h=h)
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

    import datetime as dt
    out = args.out or os.path.join(
        ROOT, "output", "videos",
        dt.date.today().isoformat() + ".mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    work = args.workdir or out + ".work"
    os.makedirs(work, exist_ok=True)
    ffmpeg = find_ffmpeg()
    print("ffmpeg:", ffmpeg)

    print("Планирую сцены...")
    prompts = [p + STYLE for p in image_prompts(title, scenes, count)]

    files = []
    for i, (scene, prompt) in enumerate(zip(scenes, prompts)):
        print("Сцена", i + 1, "/", count)
        img = os.path.join(work, "img_%d.jpg" % i)
        audio = os.path.join(work, "voice_%d.mp3" % i)
        part = os.path.join(work, "scene_%d.mp4" % i)
        src = get_image(scene, prompt, img, size, seed=i + 1)
        print("  фон:", src)
        voice = make_voice(ffmpeg, scene, args.voice, audio)
        print("  голос:", voice)
        dur = audio_duration(audio) + 0.6
        build_scene(ffmpeg, img, audio, dur, part, size)
        files.append(part)

    concat(ffmpeg, files, out)
    shutil.rmtree(work, ignore_errors=True)
    mb = os.path.getsize(out) / 1e6
    print("OK:", out, "(%.1f MB)" % mb)


if __name__ == "__main__":
    main()
