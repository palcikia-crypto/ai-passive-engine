"""Публикация поста с картинкой-постером в Telegram (sendPhoto + кнопки)."""

import html
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POST_PATH = os.path.join(ROOT, "output", "post.md")
POSTER_PATH = os.path.join(ROOT, "output", "poster.jpg")
API = "https://api.telegram.org/bot{}/sendPhoto"
BOUNDARY = "----vibeform7d9a2c"


def _cfg():
    try:
        import yaml
        with open(os.path.join(ROOT, "brain", "topics.yaml"), encoding="utf-8") as f:
            return (yaml.safe_load(f) or {}).get("config") or {}
    except Exception:
        return {}


def _keyboard(cfg):
    buttons = cfg.get("buttons") or []
    rows = [[{"text": b.get("text", "Подробнее"), "url": b.get("url")}
             for b in buttons if b.get("url")]]
    if rows and rows[0]:
        return json.dumps({"inline_keyboard": rows})
    return None


def _caption(cfg):
    with open(POST_PATH, encoding="utf-8") as f:
        raw = f.read().strip()
    lines = raw.split("\n", 1)
    title = lines[0].lstrip("# ").strip()
    body = lines[1].strip() if len(lines) > 1 else ""
    if len(body) > 700:
        body = body[:700].rsplit(" ", 1)[0].rstrip(",.;:—") + "…"
    cta = (cfg.get("cta") or "").strip()
    out = "<b>" + html.escape(title) + "</b>\n\n" + html.escape(body)
    if cta:
        out += "\n\n<b>" + html.escape(cta) + "</b> 👇"
    return out


def main():
    token = os.environ.get("TG_BOT_TOKEN")
    chat_id = os.environ.get("TG_CHAT_ID")
    if not token or not chat_id:
        sys.exit("Нет секретов TG_BOT_TOKEN / TG_CHAT_ID")
    if not os.path.exists(POSTER_PATH):
        sys.exit("Нет output/poster.jpg — сначала запусти studio/make_poster.py")
    if not os.path.exists(POST_PATH):
        sys.exit("Нет output/post.md")

    cfg = _cfg()
    fields = {"chat_id": chat_id, "caption": _caption(cfg), "parse_mode": "HTML"}
    kb = _keyboard(cfg)
    if kb:
        fields["reply_markup"] = kb

    body = b""
    for k, v in fields.items():
        body += ("--" + BOUNDARY + "\r\nContent-Disposition: form-data; name=\"" +
                 k + "\"\r\n\r\n" + v + "\r\n").encode()
    body += ("--" + BOUNDARY + "\r\nContent-Disposition: form-data; name=\"photo\"; "
             "filename=\"poster.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n").encode()
    with open(POSTER_PATH, "rb") as f:
        body += f.read()
    body += ("\r\n--" + BOUNDARY + "--\r\n").encode()

    res = None
    for attempt in range(1, 4):
        req = urllib.request.Request(
            API.format(token), data=body,
            headers={"Content-Type": "multipart/form-data; boundary=" + BOUNDARY},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                res = json.loads(r.read().decode())
            break
        except Exception as e:
            print("попытка", attempt, "— сеть:", str(e)[:120])
            time.sleep(5 * attempt)
    if res is None:
        sys.exit("Telegram недоступен после 3 попыток")
    if not res.get("ok"):
        sys.exit("Telegram error: " + json.dumps(res)[:300])
    print("OK: пост с постером отправлен в", chat_id)


if __name__ == "__main__":
    main()
