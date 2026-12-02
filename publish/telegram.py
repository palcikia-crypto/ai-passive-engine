"""Публикация output/post.md в Telegram-канал.

Требует секреты: TG_BOT_TOKEN, TG_CHAT_ID (например @my_channel или -100...).
"""

import html
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POST_PATH = os.path.join(ROOT, "output", "post.md")
API = "https://api.telegram.org/bot{}/{}"
MAX_LEN = 4096


def _keyboard():
    try:
        import yaml
        path = os.path.join(ROOT, "brain", "topics.yaml")
        with open(path, encoding="utf-8") as f:
            cfg = (yaml.safe_load(f) or {}).get("config") or {}
        buttons = [b for b in (cfg.get("buttons") or []) if b.get("url")]
        if buttons:
            return json.dumps({"inline_keyboard": [
                [{"text": b.get("text", "Подробнее"), "url": b["url"]} for b in buttons]]})
    except Exception:
        pass
    return None


def send(token, chat_id, text, reply_markup=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    body = json.dumps(payload).encode()
    req = urllib.request.Request(
        API.format(token, "sendMessage"), data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def _cfg():
    try:
        import yaml
        path = os.path.join(ROOT, "brain", "topics.yaml")
        with open(path, encoding="utf-8") as f:
            return (yaml.safe_load(f) or {}).get("config") or {}
    except Exception:
        return {}


def _compose(title, body, cfg):
    DIV = "━━━━━━━━━━━━━━━"
    footer = (cfg.get("footer") or "").strip()
    if footer and body.rstrip().endswith(footer):
        body = body.rstrip()[: -len(footer)].rstrip()
    paras = [p.strip() for p in body.split("\n") if p.strip()]
    out = "<b>" + html.escape(title) + "</b>\n" + DIV + "\n\n"
    for i, p in enumerate(paras):
        t = html.escape(p)
        if i == 0:
            t = "<b>" + t + "</b>"
        out += t + "\n\n"
    out += DIV + "\n"
    cta = (cfg.get("cta") or "").strip()
    if cta:
        out += "<b>" + html.escape(cta) + "</b> \U0001F447\n"
    if footer:
        out += html.escape(footer)
    return out.strip()


def main():
    token = os.environ.get("TG_BOT_TOKEN")
    chat_id = os.environ.get("TG_CHAT_ID")
    if not token or not chat_id:
        sys.exit("Нет секретов TG_BOT_TOKEN / TG_CHAT_ID")
    if not os.path.exists(POST_PATH):
        sys.exit("Нет файла output/post.md — сначала запусти brain/generate.py")

    with open(POST_PATH, encoding="utf-8") as f:
        raw = f.read().strip()

    lines = raw.split("\n", 1)
    title = lines[0].lstrip("# ").strip()
    body = lines[1].strip() if len(lines) > 1 else ""
    text = _compose(title, body, _cfg())
    kb = _keyboard()

    for i in range(0, len(text), MAX_LEN):
        chunk = text[i:i + MAX_LEN]
        markup = kb if i + MAX_LEN >= len(text) else None
        try:
            send(token, chat_id, chunk, markup)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = int(e.headers.get("Retry-After", "10"))
                time.sleep(wait + 1)
                send(token, chat_id, chunk, markup)
            else:
                sys.exit("Telegram error HTTP " + str(e.code) + ": " + e.read().decode())
        print("OK: отправлено в", chat_id)


if __name__ == "__main__":
    main()
