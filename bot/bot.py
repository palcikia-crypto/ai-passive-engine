"""
Бот-презентация "Контент-машина": /start, /partner, /subscribe (оплата Stars),
/deploy, рефералка. Работает на GitHub Actions по крону: long-polling ~3.5 мин.
Токен: секрет TG_BOT_TOKEN. Конфиг: brain/topics.yaml (config.partner).
"""

import json
import os
import time
import urllib.request

import yaml

try:
    from bot import ideas
except ImportError:
    import ideas

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
API = "https://api.telegram.org/bot{token}/{method}"
POLL_SECONDS = 25
RUN_SECONDS = 200
SUB_DAYS = 30

SCHEMES = [
    {"title": "Схема №1 — Контент-канал на автопилоте",
     "steps": ["Запускаешь контент-машину (уже готова) — посты и Shorts пишутся сами",
               "Заходишь в 3–5 чатов по своей теме и делишься постами",
               "С 1-го дня растёт аудитория, со 2-й недели — реклама и партнёрки",
               "Вложения: 0 ₽. Время: 30 минут в день"]},
    {"title": "Схема №2 — Боты на заказ",
     "steps": ["Берёшь нашего бота как витрину и пример работ",
               "В чатах фрилансеров ищешь «нужен телеграм-бот» — отвечаешь первым",
               "Отдаёшь готовую связку (канал + бот + контент) за 3000–15000 ₽",
               "Первый заказ реально взять в день старта"]},
    {"title": "Схема №3 — Партнёрка 30% с продаж",
     "steps": ["Получаешь ссылку /partner в этом боте",
               "Кидаешь её тем, кто хочет такой же канал: друзья, чаты, комменты",
               "Каждая подписка по твоей ссылке — твои 30%",
               "10 подписчиков = уже ощутимый доход без вложений"]},
    {"title": "Схема №4 — Гайды и шаблоны",
     "steps": ["Собираешь из наших постов гайд «Контент-машина за вечер»",
               "Оформляешь как PDF или закрытый канал",
               "Продаёшь за 199–499 ₽ через Telegram Stars прямо в боте",
               "Тематика уже прогрета нашими постами — конверсия выше"]},
    {"title": "Схема №5 — Машина под ключ",
     "steps": ["Оформляешь подписку ⭐ и получаешь /deploy",
               "Собираешь копию машины под свой канал за 1 вечер",
               "Даёшь рекламу локальным бизнесам: «ваш канал на автопилоте»",
               "Чек 5000–20000 ₽ за настройку + абонплата за ведение"]},
]


BRAND_NAME = "PROFIT ENGINE"
BRAND_BOT_NAME = "PROFIT ENGINE — Контент-машина"
BRAND_BOT_DESC = ("Канал на автопилоте: посты, Shorts и схемы заработка каждый день. "
                  "Бесплатные гайды, партнёрка 30%, подписка в Stars.")
BRAND_COMMANDS = [
    {"command": "start", "description": "Презентация контент-машины"},
    {"command": "guides", "description": "Бесплатные гайды по заработку"},
    {"command": "schemes", "description": "Схема дня — заработок"},
    {"command": "partner", "description": "Партнёрская программа 30%"},
    {"command": "subscribe", "description": "Оплатить подписку Stars"},
    {"command": "deploy", "description": "Собрать машину себе (для подписчиков)"},
    {"command": "idea", "description": "ИИ-генератор: концепция канала"},
    {"command": "connect", "description": "Подключить свой бот и канал"},
    {"command": "quiz", "description": "Квиз: личный план старта"},
    {"command": "promo", "description": "Готовое промо для форумов"},
]



def load_cfg():
    with open(os.path.join(ROOT, "brain", "topics.yaml"), encoding="utf-8") as f:
        cfg = yaml.safe_load(f).get("config", {})
    return cfg.get("partner") or {}, cfg.get("buttons") or [], cfg.get("watermark") or ""


def load_json(name, default):
    path = os.path.join(DATA, name)
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def save_json(name, data):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def subscribers():
    return load_json("subscribers.json", {})


def is_subscribed(user_id):
    rec = subscribers().get(str(user_id)) or {}
    return rec.get("paid_until", 0) > time.time()


def add_subscriber(user_id, username, stars, charge_id):
    subs = subscribers()
    base = max(int(subs.get(str(user_id), {}).get("paid_until", 0)), time.time())
    subs[str(user_id)] = {
        "username": username or "",
        "stars": stars,
        "charge_id": charge_id,
        "paid_at": int(time.time()),
        "paid_until": int(base + SUB_DAYS * 86400),
    }
    save_json("subscribers.json", subs)


def add_referral(user_id, username, payload):
    refs = load_json("referrals.json", [])
    uid = str(user_id)
    if any(r.get("user_id") == uid for r in refs):
        return
    refs.append({"user_id": uid, "username": username or "",
                 "from": payload, "at": int(time.time())})
    save_json("referrals.json", refs)


def api(token, method, **params):
    req = urllib.request.Request(
        API.format(token=token, method=method),
        data=json.dumps(params).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=35) as r:
        return json.loads(r.read().decode("utf-8"))


def api_photo(token, chat_id, path, caption=""):
    """sendPhoto multipart — для картинок (логотип идеи)."""
    import uuid
    b = "----pb" + uuid.uuid4().hex
    with open(path, "rb") as f:
        raw = f.read()
    body = b""
    for name, val in (("chat_id", str(chat_id)), ("caption", caption),
                      ("parse_mode", "HTML")):
        body += ("--" + b + "\r\nContent-Disposition: form-data; name=\"" + name
                 + "\"\r\n\r\n" + val + "\r\n").encode("utf-8")
    body += ("--" + b + "\r\nContent-Disposition: form-data; name=\"photo\"; "
             "filename=\"logo.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n").encode("utf-8")
    body += raw + ("\r\n--" + b + "--\r\n").encode("utf-8")
    req = urllib.request.Request(
        API.format(token=token, method="sendPhoto"), data=body,
        headers={"Content-Type": "multipart/form-data; boundary=" + b})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def kb(rows):
    return json.dumps({"inline_keyboard": [
        [{"text": b["text"], "url": b["url"]} if b.get("url")
         else {"text": b["text"], "callback_data": b["callback"]} for b in row]
        for row in rows
    ]}, ensure_ascii=False)


def deploy_text():
    return (
        "🛠 <b>Такая же машина — для твоего канала</b>\n\n"
        "3 шага, всё бесплатно:\n"
        "1️⃣ Сделай fork репозитория контент-машины\n"
        "2️⃣ В настройках добавь секреты: токен бота и id канала\n"
        "3️⃣ Включи Actions — посты, постеры и Shorts с озвучкой пойдут сами\n\n"
        "Бота-презентацию с партнёркой и приёмом оплаты ты уже видишь — "
        "он работает на бесплатном GitHub Actions.\n\n"
        "Скажи «хочу» — и пришлю пошаговую инструкцию с ссылками."
    )


def handle_update(update, token, send):
    partner, buttons, _wm = load_cfg()
    bot_user = partner.get("bot_username") or "placeholder_bot"
    price = partner.get("sub_price") or "149 ₽/мес"
    period = partner.get("sub_period") or "30 дней"
    share = partner.get("partner_share") or "30%"
    channel = partner.get("channel_url") or "https://t.me/placeholder_link"
    stars = int(partner.get("sub_stars") or 100)

    if update.get("pre_checkout_query"):
        try:
            api(token, "answerPreCheckoutQuery",
                pre_checkout_query_id=update["pre_checkout_query"]["id"], ok=True)
        except Exception:
            pass
        return

    msg = update.get("message") or {}
    cb = update.get("callback_query") or {}
    chat_id = msg.get("chat", {}).get("id") or (cb.get("message") or {}).get("chat", {}).get("id")
    if not chat_id:
        return
    text = (msg.get("text") or "").strip()
    data = cb.get("data") or ""
    frm = msg.get("from") or cb.get("from") or {}
    username = frm.get("username") or ""

    if cb:
        try:
            api(token, "answerCallbackQuery", callback_query_id=cb.get("id"))
        except Exception:
            pass

    pay = msg.get("successful_payment")
    if pay:
        add_subscriber(chat_id, username, pay.get("total_amount", stars),
                       pay.get("telegram_payment_charge_id", ""))
        try:
            api(token, "sendMessage", chat_id=chat_id, parse_mode="HTML",
                text="✅ <b>Оплата получена</b> — подписка активна " + str(SUB_DAYS) + " дней.\n\n"
                     "Дальше открой /deploy — соберу тебе такую же контент-машину "
                     "под твой канал. Спасибо! ⭐")
        except Exception:
            pass
        return

    if data == "guide" or text.startswith("/guides"):
        send(chat_id, ideas.GUIDE_TEXT,
             kb([[{"text": "🚀 🤔 Квиз: мой план", "callback": "quiz"}],
                 [{"text": "💰 Схема дня", "callback": "scheme"},
                  {"text": "🤝 Партнёрка", "callback": "partner"}],
                 [{"text": "𝓢 Открыть канал", "url": channel}]]))
        return

    if data == "quiz" or text.startswith("/quiz"):
        send(chat_id, ideas.QUIZ_Q1,
             kb([[{"text": ideas.QUIZ_BTN["yes"], "callback": "qz_yes"},
                  {"text": ideas.QUIZ_BTN["no"], "callback": "qz_no"}]]))
        return

    if data.startswith("qz_") and "_" in data:
        parts = data.split("_")
        a1 = parts[1]
        if len(parts) < 3:
            send(chat_id, ideas.QUIZ_Q2,
                 kb([[{"text": ideas.QUIZ_BTN["30"], "callback": "qz_" + a1 + "_30"},
                      {"text": ideas.QUIZ_BTN["2h"], "callback": "qz_" + a1 + "_2h"}]]))
            return
        a2 = parts[2]
        ref = "https://t.me/" + bot_user + "?start=ref_" + (username or "partner")
        send(chat_id, ideas.quiz_result(a1, a2, ref, price),
             kb([[{"text": "🎁 Открыть схему", "callback": "guide"}],
                 [{"text": "📣 Промо для форумов", "callback": "promo"}]]))
        return

    if data == "promo" or text.startswith("/promo"):
        ref = "https://t.me/" + bot_user + "?start=ref_" + (username or "partner")
        send(chat_id, ideas.PROMO_TEXT.replace("{link}", ref),
             kb([[{"text": "🤝 Моя партнёрка", "callback": "partner"}]]))
        return

    if data == "scheme" or text.startswith("/schemes"):
        sc = SCHEMES[(int(time.time() // 86400)) % len(SCHEMES)]
        body = "💰 <b>" + sc["title"] + "</b>\n\n" + "\n".join(
            "• " + s for s in sc["steps"])
        body += ("\n\n🔥 Схема обновляется каждый день — подписка " + price
                 + " открывает все 5 и новые.")
        send(chat_id, body,
             kb([[{"text": "⭐ Открыть все схемы — " + price, "callback": "subscribe"}],
                 [{"text": "🤝 Партнёрка", "callback": "partner"}]]))
        return

    if data == "deploy" or text.startswith("/deploy"):
        if is_subscribed(chat_id):
            send(chat_id, deploy_text(),
                 kb([[{"text": "📢 Открыть канал", "url": channel}]]))
        else:
            send(chat_id,
                 "🛠 Инструкция открывается после подписки (" + price + ").\n"
                 "Подписка окупается с первого же партнёра: ты получаешь " + share
                 + " с каждой продажи.",
                 kb([[{"text": "⭐ Оплатить — " + price, "callback": "subscribe"}]]))
        return

    if data == "idea" or text.startswith("/idea"):
        seed = str(chat_id) + "|" + str(int(time.time() // 86400))
        c = ideas.idea_concept(seed)
        send(chat_id, c["text"],
             kb([[{"text": "\U0001f680 \u0421обрать такую машину", "callback": "deploy"}]]))
        try:
            logo = os.path.join(DATA, "idea_logo_%s.jpg" % chat_id)
            ideas.make_logo_img(logo, c["name"], seed)
            api_photo(token, chat_id, logo, ideas.LOGO_CAPTION)
        except Exception as e:
            print("idea logo:", str(e)[:100])
        return

    if data == "connect" or text.startswith("/connect"):
        send(chat_id, ideas.CONNECT_HELP)
        return

    if text.startswith("/mybot"):
        inst = load_json("instances.json", {}).get(str(chat_id))
        if inst:
            send(chat_id, "\U0001f50c <b>@" + inst.get("bot_username", "?") + "</b> \u2192 \u043aанал "
                 + (inst.get("chat_id") or "id \u043dе \u0443казан")
                 + "\n\U0001f512 \u0422окен \u043dе \u0441охранялся. /disconnect \u2014 \u0443брать.")
        else:
            send(chat_id, ideas.MYBOT_EMPTY)
        return

    if text.startswith("/disconnect"):
        inst = load_json("instances.json", {})
        if str(chat_id) in inst:
            del inst[str(chat_id)]
            save_json("instances.json", inst)
        send(chat_id, "\U0001f50c \u041eтключено.")
        return

    if not cb and ideas.looks_like_token(text):
        parts = text.split()
        tok, chat_ref = parts[0], (parts[1] if len(parts) > 1 else "")
        try:
            me = api(tok, "getMe").get("result") or {}
        except Exception as e:
            send(chat_id, ideas.CONNECT_BAD.format(err=str(e)[:60]))
            return
        if not me.get("username"):
            send(chat_id, ideas.CONNECT_BAD.format(err="Telegram не ответил"))
            return
        inst = load_json("instances.json", {})
        inst[str(chat_id)] = {"user_id": str(chat_id), "username": username,
                              "bot_username": me.get("username"), "bot_id": me.get("id"),
                              "chat_id": chat_ref, "at": int(time.time())}
        save_json("instances.json", inst)
        send(chat_id, ideas.CONNECT_OK.format(bot=me.get("username")))
        return

    if data == "partner" or text.startswith("/partner"):
        body = (
            "🤝 <b>Партнёрская программа</b>\n\n"
            "Продвигай Контент-машину и получай <b>" + share + "</b> с каждой "
            "проданной подписки.\n\n"
            "• Твоя ссылка: <code>https://t.me/" + bot_user + "?start=ref_"
            + (username or "partner") + "</code>\n"
            "• Каждый, кто зайдёт по ней и оформит подписку — твой клиент\n"
            "• Подписка стоит " + price + " — продать её легко: просто покажи канал\n"
            "• Твои рефералы фиксируются автоматически"
        )
        send(chat_id, body,
             kb([[{"text": "⭐ Оформить подписку — " + price, "callback": "subscribe"}],
                 [{"text": "📢 Открыть канал", "url": channel}]]))
        return

    if data == "subscribe" or text.startswith("/subscribe"):
        try:
            api(token, "sendInvoice",
                title="Подписка на Контент-машину",
                description="Посты + Shorts-видео на автопилоте, " + period,
                payload="sub_" + str(chat_id),
                currency="XTR",
                prices=[{"label": "Подписка " + period, "amount": stars}])
            send(chat_id, "⭐ Подписка: <b>" + price + "</b> (" + period + ").\n"
                 "Оплати звёздами в открывшемся счёте — доступ к /deploy сразу после оплаты.")
        except Exception as e:
            send(chat_id, "⭐ Подписка: <b>" + price + "</b> (" + period + ").\n"
                 "Оплата звёздами временно недоступна (" + str(e)[:60] + ") — напиши владельцу бота.")
        return

    payload = ""
    if text.startswith("/start"):
        payload = text.split(" ", 1)[1] if " " in text else ""
    if payload:
        add_referral(chat_id, username, payload)
        if payload.startswith("ref_"):
            pass
        elif payload == "partner":
            handle_update({"message": {"chat": {"id": chat_id}, "text": "/partner",
                                       "from": frm}}, token, send)
            return

    body = (
        "🤖 <b>Контент-машина</b> — канал, который работает сам.\n\n"
        "Каждый день: новый пост и вертикальное видео с русской озвучкой, "
        "премиум-дизайном и кнопками — всё генерируется автоматически.\n\n"
        "Внутри:\n"
        "• ⚡ ИИ, автоматизация, пассивный доход\n"
        "• 💰 Схема дня: как заработать уже сегодня\n"
        "• 🎬 Shorts с голосом, субтитрами и постер-интро\n"
        "• 💰 Монетизация: подписка " + price + " + партнёрка " + share + "\n\n"
        "Хочешь такую же для своего канала? Жми 🛠"
    )
    send(chat_id, body,
         kb([
             [{"text": "📢 Открыть канал", "url": channel}],
             [{"text": "⭐ Подписка — " + price, "callback": "subscribe"},
              {"text": "🤝 Партнёрка", "callback": "partner"}],
             [{"text": ideas.GUIDE_LABEL, "callback": "guide"},
              {"text": ideas.QUIZ_LABEL, "callback": "quiz"}],
             [{"text": ideas.PROMO_LABEL, "callback": "promo"}],
             [{"text": "💰 Схема дня — заработок", "callback": "scheme"}],
             [{"text": "🛠 Хочу себе такое", "callback": "deploy"}],
             [{"text": ideas.IDEA_LABEL, "callback": "idea"},
              {"text": ideas.CONNECT_LABEL, "callback": "connect"}],
             [{"text": "📣 Поделиться ботом",
               "url": "https://t.me/share/url?url=https://t.me/" + bot_user
                      + "&text=Контент-машина: канал на автопилоте"}]],
         ))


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

    for m, params in (("setMyName", {"name": BRAND_BOT_NAME}),
                      ("setMyDescription", {"description": BRAND_BOT_DESC}),
                      ("setMyCommands", {"commands": BRAND_COMMANDS})):
        try:
            api(token, m, **params)
        except Exception as e:
            print("branding:", m, str(e)[:80])

    me = api(token, "getMe")
    print("Бот:", me.get("result", {}).get("username"))

    offset = 0
    deadline = time.time() + RUN_SECONDS
    while time.time() < deadline:
        try:
            r = api(token, "getUpdates", offset=offset, timeout=POLL_SECONDS - 5,
                    allowed_updates=["message", "callback_query",
                                     "pre_checkout_query"])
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

# v4: бесплатная схема + квиз + промо
