"""Генерация поста через бесплатный Cloudflare Workers AI.

Использование:
    python brain/generate.py            # обычный запуск (нужны секреты)
    python brain/generate.py --dry-run  # тест без API: печатает каркас поста
"""

import argparse
import datetime as dt
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOPICS_PATH = os.path.join(ROOT, "brain", "topics.yaml")
STATE_PATH = os.path.join(ROOT, "brain", "state.json")
OUT_DIR = os.path.join(ROOT, "output")

MODELS = [
    "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
    "@cf/meta/llama-3.1-8b-instruct-fast",
    "@cf/meta/llama-3.2-3b-instruct",
]
API = "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/{}"
POLLINATIONS = "https://text.pollinations.ai/openai"

SYSTEM_BASE = (
    "\u0422\u044b \u0430\u0432\u0442\u043e\u0440 \u0434\u0435\u043b\u043e\u0432\u043e\u0433\u043e Telegram-\u043a\u0430\u043d\u0430\u043b\u0430 \u043f\u0440\u043e \u0418\u0418, \u0430\u0432\u0442\u043e\u043c\u0430\u0442\u0438\u0437\u0430\u0446\u0438\u044e \u0438 \u043f\u0430\u0441\u0441\u0438\u0432\u043d\u044b\u0439 \u0434\u043e\u0445\u043e\u0434. "
    "\u041f\u0438\u0448\u0438 \u043f\u043e-\u0440\u0443\u0441\u0441\u043a\u0438, \u0441\u043e\u043b\u0438\u0434\u043d\u043e \u0438 \u043f\u043e \u0434\u0435\u043b\u0443, \u043a\u0430\u043a \u044d\u043a\u0441\u043f\u0435\u0440\u0442: \u0431\u0435\u0437 \u0432\u043e\u0434\u044b, \u043a\u043b\u0438\u043a\u0431\u0435\u0439\u0442\u0430 \u0438 \u0432\u043e\u0441\u0442\u043e\u0440\u0436\u0435\u043d\u043d\u044b\u0445 \u0432\u043e\u0441\u043a\u043b\u0438\u0446\u0430\u043d\u0438\u0439. "
    "\u041e\u0431\u044a\u0451\u043c 700-1100 \u0441\u0438\u043c\u0432\u043e\u043b\u043e\u0432. "
    "\u041d\u0435 \u0432\u044b\u0434\u0443\u043c\u044b\u0432\u0430\u0439 \u0444\u0430\u043a\u0442\u044b, \u0446\u0438\u0444\u0440\u044b \u0438 \u043d\u0430\u0437\u0432\u0430\u043d\u0438\u044f \u0438\u043d\u0441\u0442\u0440\u0443\u043c\u0435\u043d\u0442\u043e\u0432, \u0432 \u043a\u043e\u0442\u043e\u0440\u044b\u0445 \u043d\u0435 \u0443\u0432\u0435\u0440\u0435\u043d. "
    "\u0412\u0435\u0440\u043d\u0438 \u0422\u041e\u041b\u042c\u041a\u041e \u0442\u0435\u043a\u0441\u0442 \u043f\u043e\u0441\u0442\u0430 \u0431\u0435\u0437 markdown-\u0437\u0430\u0433\u043e\u043b\u043e\u0432\u043a\u043e\u0432 \u0438 \u043a\u0430\u0432\u044b\u0447\u0435\u043a \u0432\u043e\u043a\u0440\u0443\u0433 \u043d\u0435\u0433\u043e."
)

STYLES = [
    {"name": "\u0440\u0430\u0437\u0431\u043e\u0440-\u0446\u0438\u0444\u0440\u044b",
     "hint": "\u0424\u043e\u0440\u043c\u0430\u0442: \u0440\u0430\u0437\u0431\u043e\u0440 \u0441 2-3 \u043e\u0446\u0435\u043d\u043e\u0447\u043d\u044b\u043c\u0438 \u0446\u0438\u0444\u0440\u0430\u043c\u0438/\u0444\u0430\u043a\u0442\u0430\u043c\u0438 \u043f\u043e \u0442\u0435\u043c\u0435: \u0442\u0435\u0437\u0438\u0441 \u2192 \u0446\u0438\u0444\u0440\u044b \u2192 \u043f\u0440\u0430\u043a\u0442\u0438\u0447\u0435\u0441\u043a\u0438\u0439 \u0432\u044b\u0432\u043e\u0434."},
    {"name": "\u0447\u0435\u043a-\u043b\u0438\u0441\u0442",
     "hint": "\u0424\u043e\u0440\u043c\u0430\u0442: \u043f\u0440\u0430\u043a\u0442\u0438\u0447\u0435\u0441\u043a\u0438\u0439 \u0447\u0435\u043a-\u043b\u0438\u0441\u0442 \u0438\u0437 4 \u043f\u0443\u043d\u043a\u0442\u043e\u0432, \u043a\u0430\u0436\u0434\u044b\u0439 \u2014 \u043a\u043e\u043d\u043a\u0440\u0435\u0442\u043d\u043e\u0435 \u0434\u0435\u0439\u0441\u0442\u0432\u0438\u0435, \u0432 \u043a\u043e\u043d\u0446\u0435 \u2014 \u0432\u044b\u0432\u043e\u0434."},
    {"name": "\u043f\u0440\u043e\u0431\u043b\u0435\u043c\u0430-\u0440\u0435\u0448\u0435\u043d\u0438\u0435",
     "hint": "\u0424\u043e\u0440\u043c\u0430\u0442: \u0441\u043d\u0430\u0447\u0430\u043b\u0430 \u0431\u043e\u043b\u044c/\u043f\u0440\u043e\u0431\u043b\u0435\u043c\u0430 \u043e\u0434\u043d\u0438\u043c \u043f\u0440\u0435\u0434\u043b\u043e\u0436\u0435\u043d\u0438\u0435\u043c, \u0437\u0430\u0442\u0435\u043c 3 \u0440\u0435\u0448\u0435\u043d\u0438\u044f, \u0437\u0430\u0442\u0435\u043c \u0432\u044b\u0432\u043e\u0434."},
    {"name": "\u043c\u0438\u0444-\u043f\u0440\u0430\u0432\u0434\u0430",
     "hint": "\u0424\u043e\u0440\u043c\u0430\u0442: \u0434\u0432\u0435 \u043f\u0430\u0440\u044b \u00ab\u041c\u0438\u0444: \u2026 / \u041f\u0440\u0430\u0432\u0434\u0430: \u2026\u00bb \u043f\u043e \u0442\u0435\u043c\u0435, \u0437\u0430\u0442\u0435\u043c \u0432\u044b\u0432\u043e\u0434."},
    {"name": "\u0438\u043d\u0441\u0442\u0440\u0443\u043a\u0446\u0438\u044f",
     "hint": "\u0424\u043e\u0440\u043c\u0430\u0442: \u043f\u043e\u0448\u0430\u0433\u043e\u0432\u0430\u044f \u043c\u0438\u043d\u0438-\u0438\u043d\u0441\u0442\u0440\u0443\u043a\u0446\u0438\u044f \u0438\u0437 3-4 \u0448\u0430\u0433\u043e\u0432, \u0443 \u043a\u0430\u0436\u0434\u043e\u0433\u043e \u0448\u0430\u0433\u0430 \u2014 \u0440\u0435\u0437\u0443\u043b\u044c\u0442\u0430\u0442."},
    {"name": "\u043a\u0435\u0439\u0441",
     "hint": "\u0424\u043e\u0440\u043c\u0430\u0442: \u043a\u043e\u0440\u043e\u0442\u043a\u0438\u0439 \u043a\u0435\u0439\u0441: \u0441\u0438\u0442\u0443\u0430\u0446\u0438\u044f \u2192 \u0434\u0435\u0439\u0441\u0442\u0432\u0438\u044f \u2192 \u0440\u0435\u0437\u0443\u043b\u044c\u0442\u0430\u0442. \u0411\u0435\u0437 \u0432\u044b\u0434\u0443\u043c\u0430\u043d\u043d\u044b\u0445 \u0438\u043c\u0451\u043d."},
]

BULLET_SETS = [
    "\u25aa\ufe0f \ud83d\udca1 \u2699\ufe0f \ud83d\udcc8",
    "\ud83d\udd25 \u2705 \ud83d\ude80 \ud83d\udcb0",
    "\ud83d\udccd \u26a1 \ud83e\udde9 \ud83c\udfaf",
    "\ud83d\udc8e \ud83d\udd11 \ud83d\udcca \ud83d\udee0",
]


def build_system(style_hint, bullets):
    return (SYSTEM_BASE
            + " " + style_hint + " "
            + "\u041f\u0435\u0440\u0432\u043e\u0435 \u043f\u0440\u0435\u0434\u043b\u043e\u0436\u0435\u043d\u0438\u0435 \u2014 \u043c\u043e\u0449\u043d\u044b\u0439 \u0445\u0443\u043a: \u043a\u043e\u043d\u043a\u0440\u0435\u0442\u0438\u043a\u0430, \u0438\u043d\u0442\u0440\u0438\u0433\u0430 \u0438\u043b\u0438 \u043d\u0435\u043e\u0447\u0435\u0432\u0438\u0434\u043d\u044b\u0439 \u0444\u0430\u043a\u0442. "
            + "\u0410\u0431\u0437\u0430\u0446\u044b \u043c\u043e\u0436\u043d\u043e \u043d\u0430\u0447\u0438\u043d\u0430\u0442\u044c \u0441 \u044d\u0442\u0438\u0445 \u044d\u043c\u043e\u0434\u0437\u0438: " + bullets + ". "
            + "\u0412 \u043a\u043e\u043d\u0446\u0435 \u2014 \u043f\u0440\u0430\u043a\u0442\u0438\u0447\u0435\u0441\u043a\u0438\u0439 \u0432\u044b\u0432\u043e\u0434 \u0438 2-3 \u0445\u044d\u0448\u0442\u0435\u0433\u0430.")



def load_yaml(path):
    try:
        import yaml
    except ImportError:
        sys.exit("Нет модуля pyyaml: pip install pyyaml")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {"index": 0}


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def pollinations(topic, system):
    body = json.dumps({
        "model": "openai",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": "Напиши пост на тему: " + topic},
        ],
    }).encode()
    req = urllib.request.Request(
        POLLINATIONS, data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode())
    text = ""
    if isinstance(data, dict):
        text = (data.get("choices", [{}])[0].get("message", {}).get("content")
                or data.get("text") or "")
    if not text.strip():
        raise RuntimeError("pollinations: empty response")
    return "pollinations/openai", text.strip()


def generate(topic, system):
    acc = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if acc and token:
        try:
            return workers_ai(acc, token, topic, system)
        except Exception as e:
            print("Workers AI недоступен:", e)
    return pollinations(topic, system)


def workers_ai(acc, token, topic, system):
    body = json.dumps({
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": "Напиши пост на тему: " + topic},
        ],
        "max_tokens": 800,
        "temperature": 0.7,
    }).encode()
    last_err = "unknown"
    for model in MODELS:
        req = urllib.request.Request(
            API.format(acc, model), data=body,
            headers={"Authorization": "Bearer " + token,
                     "Content-Type": "application/json"},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.loads(r.read().decode())
            text = data.get("result", {}).get("response", "").strip()
            if text:
                return model, text
            last_err = "empty response"
        except Exception as e:
            last_err = str(e)
    raise RuntimeError("Workers AI failed: " + last_err)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfg = load_yaml(TOPICS_PATH)
    topics = cfg.get("topics") or []
    if not topics:
        sys.exit("В topics.yaml нет тем")
    footer = (cfg.get("config") or {}).get("footer", "")

    state = load_state()
    idx = state["index"]
    topic = topics[idx % len(topics)]
    today = dt.date.today().isoformat()
    style = STYLES[idx % len(STYLES)]
    bullets = BULLET_SETS[(idx // len(STYLES)) % len(BULLET_SETS)]
    system = build_system(style["hint"], bullets)
    print("\u0441\u0442\u0438\u043b\u044c:", style["name"])

    if args.dry_run:
        text = ("[DRY RUN] Пост на тему: " + topic +
                "\n\nЗдесь будет сгенерированный текст от Workers AI.")
    else:
        model, text = generate(topic, system)
        print("model:", model)

    if footer and footer not in text:
        text = text.rstrip() + "\n\n" + footer

    partner = (cfg.get("config") or {}).get("partner") or {}
    bot_user = partner.get("bot_username") or ""
    channel = partner.get("channel_url") or ""
    endings = [
        "─" * 12 + "\n🔥 Схема дня и бесплатный гайд — в боте: @" + bot_user
        + "\n💰 Партнёрка 30% — заработок на своей машине\n➡️ " + channel,
        "─" * 12 + "\n✨ Забери бесплатный гайд «Контент-машина за вечер» — команда /guides в боте @"
        + bot_user + "\n🚀 Подпишись: " + channel,
        "─" * 12 + "\n💰 5 схем заработка без вложений — открой в боте @"
        + bot_user + "\n🎁 Гайд в подарок за подписку → " + channel,
        "─" * 12 + "\n⚡ Этот пост создан контент-машиной автоматически\n🤖 Хочешь такую же? Жми /start в @"
        + bot_user + "\n💰 Схема дня — бесплатно в боте",
    ]
    if bot_user and channel:
        import random as _r
        _r.seed(today)
        text = text.rstrip() + "\n\n" + _r.choice(endings)

    os.makedirs(OUT_DIR, exist_ok=True)
    post = "# " + topic + "\n\n" + text + "\n"
    with open(os.path.join(OUT_DIR, "post.md"), "w", encoding="utf-8") as f:
        f.write(post)
    provider = model.split("/")[0] if not args.dry_run else "dry-run"
    with open(os.path.join(OUT_DIR, "meta.txt"), "w", encoding="utf-8") as f:
        f.write("date: " + today + "\ntopic: " + topic + "\nprovider: " + provider + "\n")

    if not args.dry_run:
        state["index"] += 1
        state["last_run"] = today
        save_state(state)
    print("OK: output/post.md (" + topic + ")")


if __name__ == "__main__":
    main()
