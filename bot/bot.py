"""
Бот-презентация "Контент-машина": /start, /partner, /subscribe + партнёрка.
Работает на GitHub Actions по крону: long-polling ~3.5 минуты за запуск.
Токен: секрет TG_BOT_TOKEN. Конфиг: brain/topics.yaml (config.partner).
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.telegram.org/bot{token}/{method}"
POLL_SECONDS = 25
RUN_SECONDS = 200


def load_partner():
    with open(os.path.join(ROOT, "brain", "topics.yaml"), encoding="utf-8") as f:
        cfg = yaml.safe_load(f).get("config", {})
    return cfg.get("partner") or {}, cfg.get("buttons") or [], cfg.get("watermark") or ""


def api(token, method, **params):
    data = json.dumps(params).encode("utf-8")
    req = urllib.request.Request(
        API.format(token=token, method=method),
        data=data,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=35) as r:
        return json.loads(r.read().decode("utf-8"))


def kb(rows):
    return json.dumps({"inline_keyboard": [
        [{"text": b["text"], "url": b["url"]} if b.get("url")
         else {"text": b["text"], "callback_data": b["callback"]} for b in row]
        for row in rows
    ]})


def handle_update(update, token, send):
    partner, buttons, _wm = load_partner()
    bot_user = partner.get("bot_username") or "placeholder_bot"
    price = partner.get("sub_price") or "149 ₽/мес"
    period = partner.get("sub_period") or "30 дней"
    share = partner.get("partner_share") or "30%"
    channel = partner.get("channel_url") or "https://t.me/placeholder_link"

    msg = update.get("message") or {}
    cb = update.get("callback_query") or {}
    chat_id = msg.get("chat", {}).get("id") or (cb.get("message") or {}).get("chat", {}).get("id")
    if not chat_id:
        return
    text = (msg.get("text") or "").strip()
    data = cb.get("data") or ""

    try:
        if cb:
            api(token, "answerCallbackQuery", callback_query_id=cb.get("id"))
    except Exception:
        pass

    if data == "partner" or text.startswith("/partner"):
        body = (
            "🤝 <b>Партнёрская программа</b>\n\n"
            "Продвигай Контент-машину и получай <b>" + share + "</b> с каждой "
            "проданной подписки.\n\n"
            "• Твоя ссылка: <code>https://t.me/" + bot_user + "?start=partner</code>\n"
            "• Каждый, кто зайдёт по ней и оформит подписку — твой клиент\n"
            "• Выплаты по договорённости\n\n"
            "Подписка стоит " + price + " — продать её легко: просто покажи канал."
        )
        markup = kb([[{"text": "⭐ Оформить подписку — " + price, "callback": "subscribe"}],
                     [{"text": "📢 Открыть канал", "url": channel}]])
        send(chat_id, body, markup)
        return

    if data == "subscribe" or text.startswith("/subscribe"):
        body = (
            "⭐ <b>Подписка на Контент-машину</b>\n\n"
            "Что входит:\n"
            "• Посты и Shorts-видео на автопилоте — каждый день\n"
            "• Свой премиум-дизайн: постеры, нейро-фоны, субтитры\n"
            "• Кнопки-ссылки и партнёрские ссылки под каждым постом\n"
            "• Готовая связка: канал + бот + контент\n\n"
            "💰 Цена: <b>" + price + "</b> (" + period + ")\n\n"
            "Хочешь бесплатно? Стань партнёром и получай " + share + " с продаж."
        )
        markup = kb([[{"text": "🤝 Стать партнёром", "callback": "partner"}],
                     [{"text": "📢 Открыть канал", "url": channel}]])
        send(chat_id, body, markup)
        return

    start_payload = ""
    if text.startswith("/start"):
        start_payload = text.split(" ", 1)[1] if " " in text else ""
    if start_payload == "partner":
        handle_update({"message": {"chat": {"id": chat_id}, "text": "/partner"}}, token, send)
        return

    body = (
        "🤖 <b>Контент-машина</b> — канал, который работает сам.\n\n"
        "Каждый день: новый пост и вертикальное видео с русской озвучкой, "
        "премиум-дизайном и кнопками — всё генерируется автоматически.\n\n"
        "Внутри:\n"
        "• ⚡ Темы: ИИ, автоматизация, пассивный доход\n"
        "• 🎬 Shorts с голосом, субтитрами и постер-интро\n"
        "• 💰 Монетизация: подписка + партнёрка\n\n"
        "Выбирай:"
    )
    markup = kb([
        [{"text": "📢 Открыть канал", "url": channel}],
        [{"text": "⭐ Подписка — " + price, "callback": "subscribe"},
         {"text": "🤝 Партнёрка", "callback": "partner"}],
    ])
    send(chat_id, body, markup)


def main():
    token = os.environ.get("TG_BOT_TOKEN")
    if not token:
        print("Нет TG_BOT_TOKEN — выхожу")
        return

    def send(chat_id, text, markup=None):
        params = {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                  "disable_web_page_preview": True}
        if markup:
            params["reply_markup"] = markup
        api(token, "sendMessage", **params)
        print("-> отправлено", chat_id)

    me = api(token, "getMe")
    print("Бот:", me.get("result", {}).get("username"))

    offset = 0
    deadline = time.time() + RUN_SECONDS
    while time.time() < deadline:
        try:
            r = api(token, "getUpdates", offset=offset, timeout=POLL_SECONDS - 5,
                    allowed_updates=["message", "callback_query"])
        except Exception as e:
            print("getUpdates:", str(e)[:120])
            time.sleep(3)
            continue
        for u in r.get("result", []):
            offset = u["update_id"] + 1
            try:
                handle_update(u, token, send)
            except Exception as e:
                print("update:", str(e)[:160])


if __name__ == "__main__":
    main()
