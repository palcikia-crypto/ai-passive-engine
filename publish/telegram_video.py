"""Публикация видео в Telegram (sendVideo, лимит 50 MB)."""

import html
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.telegram.org/bot{}/sendMessage"
API_VIDEO = "https://api.telegram.org/bot{}/sendVideo"
BOUNDARY = "----vibeform7d9a2c"


def multipart(fields, file_field, file_path):
    body = b""
    for k, v in fields.items():
        body += ("--" + BOUNDARY + "\r\nContent-Disposition: form-data; name=\"" +
                 k + "\"\r\n\r\n" + v + "\r\n").encode()
    fname = os.path.basename(file_path)
    body += ("--" + BOUNDARY + "\r\nContent-Disposition: form-data; name=\"" +
             file_field + "\"; filename=\"" + fname + "\"\r\n"
             "Content-Type: video/mp4\r\n\r\n").encode()
    with open(file_path, "rb") as f:
        body += f.read()
    body += ("\r\n--" + BOUNDARY + "--\r\n").encode()
    return body


def main():
    token = os.environ.get("TG_BOT_TOKEN")
    chat_id = os.environ.get("TG_CHAT_ID")
    if not token or not chat_id:
        sys.exit("Нет секретов TG_BOT_TOKEN / TG_CHAT_ID")

    videos_dir = os.path.join(ROOT, "output", "videos")
    if not os.path.isdir(videos_dir):
        sys.exit("Нет папки output/videos")
    candidates = sorted(f for f in os.listdir(videos_dir) if f.endswith(".mp4"))
    if not candidates:
        sys.exit("Нет .mp4 файлов")
    video = os.path.join(videos_dir, candidates[-1])
    size_mb = os.path.getsize(video) / 1e6
    if size_mb > 49:
        sys.exit("Видео %.1f MB — больше лимита Telegram 50 MB" % size_mb)

    post = os.path.join(ROOT, "output", "post.md")
    caption = ""
    if os.path.exists(post):
        with open(post, encoding="utf-8") as f:
            caption = "<b>" + html.escape(f.readline().lstrip("# ").strip()) + "</b>"
    try:
        import yaml
        cfg_path = os.path.join(ROOT, "brain", "topics.yaml")
        cfg = (yaml.safe_load(open(cfg_path, encoding="utf-8")) or {}).get("config") or {}
        cta = (cfg.get("cta") or "").strip()
        if cta:
            caption += "\n\n" + html.escape(cta) + " \U0001F447"
        footer = (cfg.get("footer") or "").strip()
        if footer:
            caption += "\n\n" + html.escape(footer)
    except Exception:
        pass

    try:
        buttons = [b for b in (cfg.get("buttons") or []) if b.get("url")]
    except Exception:
        buttons = []
    fields = {"chat_id": chat_id, "caption": caption,
              "parse_mode": "HTML", "supports_streaming": "true"}
    if buttons:
        fields["reply_markup"] = json.dumps({"inline_keyboard": [
            [{"text": b.get("text", "Подробнее"), "url": b["url"]} for b in buttons]]})

    res = None
    for attempt in range(1, 4):
        body = multipart(fields, "video", video)
        req = urllib.request.Request(
            API_VIDEO.format(token), data=body,
            headers={"Content-Type": "multipart/form-data; boundary=" + BOUNDARY},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                res = json.loads(r.read().decode())
            break
        except Exception as e:
            print("попытка", attempt, "— сеть:", str(e)[:120])
            time.sleep(5 * attempt)
    if res is None:
        sys.exit("Telegram недоступен после 3 попыток")
    if not res.get("ok"):
        sys.exit("Telegram error: " + json.dumps(res)[:300])
    print("OK: видео отправлено в", chat_id)


if __name__ == "__main__":
    main()
