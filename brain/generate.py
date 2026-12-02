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

SYSTEM = (
    "Ты автор делового Telegram-канала про ИИ, автоматизацию и пассивный доход. "
    "Пиши по-русски, солидно и по делу, как эксперт: без воды, кликбейта и восторженных восклицаний. "
    "Первое предложение — мощный хук: конкретика, интрига или неочевидный факт. "
    "Оформление: первый абзац — цепляющий тезис, дальше 3-4 коротких абзаца, каждый можно начать "
    "с одного уместного эмодзи (▪️ 💡 ⚙️ 📈 и т.п.), в конце практический вывод и 2-3 хэштега. "
    "Объём 700-1100 символов. "
    "Не выдумывай факты, цифры и названия инструментов, в которых не уверен. "
    "Верни ТОЛЬКО текст поста без markdown-заголовков и кавычек вокруг него."
)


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


def pollinations(topic):
    body = json.dumps({
        "model": "openai",
        "messages": [
            {"role": "system", "content": SYSTEM},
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


def generate(topic):
    acc = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if acc and token:
        try:
            return workers_ai(acc, token, topic)
        except Exception as e:
            print("Workers AI недоступен:", e)
    return pollinations(topic)


def workers_ai(acc, token, topic):
    body = json.dumps({
        "messages": [
            {"role": "system", "content": SYSTEM},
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
    topic = topics[state["index"] % len(topics)]
    today = dt.date.today().isoformat()

    if args.dry_run:
        text = ("[DRY RUN] Пост на тему: " + topic +
                "\n\nЗдесь будет сгенерированный текст от Workers AI.")
    else:
        model, text = generate(topic)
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
