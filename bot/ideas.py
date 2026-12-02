"""ИИ-генератор идей канала и безопасное подключение своего бота.

/idea  — концепция канала: название, ниша, описание, первые темы, схема
         заработка, стиль + логотип-картинка. Полностью локально, без API.
/connect — пользователь присылает токен своего бота и id канала; токен
         проверяется через getMe/getChat и НИКОГДА не сохраняется.
"""

import hashlib
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "video", "fonts", "DejaVuSans-Bold.ttf")

IDEA_LABEL = "\U0001f9e0 ИИ-генератор идей канала"
CONNECT_LABEL = "\U0001f50c Подключить свой канал"

CONNECT_HELP = (
    "\U0001f50c <b>Подключить свою контент-машину</b>\n\n"
    "Пришли одним сообщением:\n"
    "<code>ТОКЕН_БОТА ID_КАНАЛА</code>\n\n"
    "\u2022 Токен — у @BotFather (Format: 123456:AA...)\n"
    "\u2022 ID канала — отрицательное число вида <code>-100xxxxxxxxxx</code> "
    "(добавь своего бота админом в канал и узнай id через @userinfobot или /mybot)\n\n"
    "\U0001f512 Токен только <b>проверяется</b> и не сохраняется — в системе "
    "останется лишь имя бота и id канала.\n"
    "Дальше я скажу, как запустить машину под свой канал за 15 минут."
)

CONNECT_OK = (
    "\u2705 <b>Бот @{bot} проверен и принят!</b>\n\n"
    "Теперь собери свою машину:\n"
    "1\ufe0f\u20e3 Сделай fork репозитория контент-машины (ссылка в /deploy)\n"
    "2\ufe0f\u20e3 Settings \u2192 Secrets and variables \u2192 Actions:\n"
    "     \u2022 TG_BOT_TOKEN \u2014 твой токен\n"
    "     \u2022 TG_CHAT_ID \u2014 id канала\n"
    "3\ufe0f\u20e3 Включи Actions \u2014 и в канале пойдут посты, постеры и Shorts с озвучкой\n\n"
    "\U0001f4b0 Готово: канал на автопилоте + партнёрка 30% в этом боте."
)

CONNECT_BAD = (
    "\u274c Токен не принят: <code>{err}</code>\n\n"
    "Проверь: токен из @BotFather, целиком, одним сообщением:\n"
    "<code>ТОКЕН ID_КАНАЛА</code>"
)

MYBOT_EMPTY = (
    "\U0001f50d Подключённых ботов нет.\n\n"
    "Пришли: <code>ТОКЕН_БОТА ID_КАНАЛА</code> (см. /connect)"
)

LOGO_CAPTION = "\U0001f3a8 Логотип для старта \u2014 сгенерирован под твою концепцию"

NICHES = [
    {"key": "ИИ и нейросети", "topics": ["Нейросеть, которая заменяет целого сотрудника",
                                          "5 задач, которые ИИ делает за секунды",
                                          "Как обходиться без дизайнера и монтажёра",
                                          "Промпт, который экономит час в день",
                                          "Что ИИ уже делает лучше человека"]},
    {"key": "пассивный доход", "topics": ["3 актива, которые работают без тебя",
                                            "Сколько нужно вложений для автопилота",
                                            "Ошибка, из-за которой пассивный доход не растёт",
                                            "Цифры: первый пассивный доход за 30 дней",
                                            "Куда идут деньги умных людей в 2026"]},
    {"key": "автоматизация и боты", "topics": ["Бот, который продаёт пока ты спишь",
                                                "3 процесса в бизнесе, которые надо автоматизировать вчера",
                                                "Связка: бот + канал + автопостинг",
                                                "Сколько зарабатывает автоматизированный канал",
                                                "Чек-лист: ваш бизнес автоматизирован?"]},
    {"key": "Telegram-каналы", "topics": ["Почему одни каналы растут, а другие умирают",
                                           "Сколько стоит канал с 1000 живых подписчиков",
                                           "Контент-план, который не выгорает",
                                           "Оформление канала за 10 минут",
                                           "Как монетизировать канал с 500 подписчиков"]},
    {"key": "заработок в интернете", "topics": ["Схема первого заработка без вложений",
                                                 "5 способов заработать сегодня",
                                                 "Почему фриланс — не выход, а связка",
                                                 "Старт без денег: что реально работает",
                                                 "Дневник: от нуля до первой выплаты"]},
    {"key": "продажи и маркетинг", "topics": ["Воронка, которая продаёт сама",
                                               "Один текст, который удваивает конверсию",
                                               "Где брать клиентов бесплатно",
                                               "Продажи в личке: скрипт на 3 сообщения",
                                               "Почему реклама не работает, а система — да"]},
]

NAME_A = ["PROFIT", "NEON", "TITAN", "APEX", "VECTOR", "SMART", "TURBO", "ORBIT",
          "PRIME", "ALPHA", "LOGIC", "PULSE", "NOVA", "STEALTH", "GOLD", "HYPER"]
NAME_B = ["ENGINE", "FLOW", "MIND", "WAVE", "COIN", "BOT", "DESK", "LAB",
          "MACHINE", "SYSTEM", "STUDIO", "HUB", "PILOT", "CAPITAL", "CODE", "GEAR"]

PALETTE_NAMES = ["золото на графите", "неон-фуксия", "лазурный + мята", "королевский фиолет",
                 "огненный градиент", "кибер-бирюза", "стальной минимал", "винный + золотой"]

SCHEDULES = ["2 поста в день + 1 Short", "пост утром + видео вечером",
             "3 поста в день, видео через день", "ежедневно: пост + Short + опрос"]

MONET = [
    "подписка Stars + партнёрка 30%",
    "реклама + свои гайды через Stars",
    "партнёрские программы + платный чат",
    "продажа шаблонов/схем + донаты",
]


def looks_like_token(text):
    """Похоже на 'ТОКЕН ID': токен формата 123456:AA... длиной 30+, без команд."""
    if not text or text.startswith("/"):
        return False
    parts = text.split()
    if len(parts) > 2:
        return False
    tok = parts[0]
    return len(tok) >= 30 and ":" in tok and tok.replace(":", "").isalnum()


def idea_concept(seed):
    rnd = random.Random(int(hashlib.md5(str(seed).encode()).hexdigest(), 16))
    niche = rnd.choice(NICHES)
    name = rnd.choice(NAME_A) + " " + rnd.choice(NAME_B)
    handle = "@" + name.replace(" ", "").lower() + "_bot"
    topics = rnd.sample(niche["topics"], 5)
    pal = rnd.choice(PALETTE_NAMES)
    sched = rnd.choice(SCHEDULES)
    mon = rnd.choice(MONET)
    text = (
        "\U0001f9e0 <b>Концепция канала \u2116" + str(rnd.randrange(100, 999)) + "</b>\n\n"
        "\U0001f3af <b>Ниша:</b> " + niche["key"] + "\n"
        "\U0001f4cd <b>Название:</b> " + name + " (" + handle + ")\n\n"
        "\U0001f4dd <b>Описание канала:</b>\n"
        "\u00ab" + niche["key"].capitalize() + " без воды: схемы, цифры и автоматизация. "
        "Новый пост каждый день \u2014 на автопилоте.\u00bb\n\n"
        "\U0001f4cb <b>Первые 5 тем:</b>\n"
        + "\n".join(str(i + 1) + "\ufe0f\u20e3 " + t for i, t in enumerate(topics)) + "\n\n"
        "\U0001f5a5 <b>Стиль:</b> тёмный премиум, " + pal
        + ", крупный заголовок, 3D-графика\n"
        "\U0001f4c5 <b>Ритм:</b> " + sched + "\n"
        "\U0001f4b0 <b>Монетизация:</b> " + mon + "\n\n"
        "\U0001f680 Хочешь такую машину под это \u2014 жми кнопку ниже."
    )
    return {"name": name, "niche": niche["key"], "text": text}


def _vgrad(size, top, bot):
    w, h = size
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)],
               fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))
    return img


def make_logo_img(path, title, seed, size=640):
    rnd = random.Random(int(hashlib.md5(("logo" + str(seed)).encode()).hexdigest(), 16))
    pals = [
        ((16, 18, 30), (7, 8, 14), (232, 185, 74)),
        ((12, 10, 34), (5, 4, 16), (255, 84, 168)),
        ((10, 22, 46), (4, 9, 22), (86, 168, 255)),
        ((24, 14, 44), (10, 5, 20), (186, 140, 255)),
        ((34, 12, 12), (14, 5, 8), (255, 120, 60)),
        ((10, 26, 30), (4, 10, 14), (60, 240, 210)),
    ]
    top, bot, accent = pals[rnd.randrange(len(pals))]
    img = _vgrad((size, size), top, bot).convert("RGBA")

    ov = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.ellipse([size * 0.2, size * 0.1, size * 1.1, size * 0.9], fill=accent + (40,))
    img = Image.alpha_composite(img, ov.filter(ImageFilter.GaussianBlur(size // 8)))

    d = ImageDraw.Draw(img)
    m = size // 12
    d.rounded_rectangle([m, m, size - m, size - m], radius=size // 6,
                        outline=accent, width=max(6, size // 90))
    d.ellipse([size * 0.28, size * 0.22, size * 0.72, size * 0.66], outline=accent,
              width=max(4, size // 110))

    letters = "".join(w[0] for w in title.split()[:2]).upper()
    try:
        font = ImageFont.truetype(FONT_PATH, size // 4)
        small = ImageFont.truetype(FONT_PATH, size // 14)
    except Exception:
        font = ImageFont.load_default()
        small = font

    def ctext(cy, txt, f, fill):
        bbox = d.textbbox((0, 0), txt, font=f)
        d.text(((size - bbox[2] + bbox[0]) / 2 - bbox[0], cy), txt, font=f, fill=fill)

    ctext(int(size * 0.27), letters, font, accent)
    ctext(int(size * 0.62), title.upper()[:18], small, (240, 242, 250))

    for i in range(3):
        x = rnd.randrange(size)
        y = rnd.randrange(size)
        r = rnd.randrange(size // 40, size // 18)
        d.ellipse([x - r, y - r, x + r, y + r], fill=accent + (rnd.randrange(40, 90),))

    img.convert("RGB").save(path, "JPEG", quality=92)
    return path


if __name__ == "__main__":
    c = idea_concept("test")
    print(c["text"])
    make_logo_img("/tmp/idea_logo_test.jpg", c["name"], "test")
    print("logo OK")


# ---------------- Бесплатная схема + квиз + промо ----------------

GUIDE_LABEL = "\U0001f381 Схема заработка \u2014 бесплатно"
QUIZ_LABEL = "\U0001f680 Квиз: с чего начать"
PROMO_LABEL = "\U0001f4e3 Готовое промо для форумов"

REPO_URL = "https://github.com/palcikia-crypto/ai-passive-engine"

GUIDE_TEXT = (
    "\U0001f381 <b>СХЕМА \u21161: канал на автопилоте за один вечер</b>\n"
    "<b>Даёшь БЕСПЛАТНО — без подписки, просто делай по шагам.</b>\n"
    "<i>Вложения: 0 \u20bd. Проверено \u2014 по этой схеме работает канал, где ты сейчас читаешь посты.</i>\n\n"
    "<b>\u0427\u0442\u043e получишь:</b> Telegram-канал, который сам каждый день публикует\n"
    "посты с дизайном и видео с озвучкой. Ты только раз в день по 10 минут.\n\n"
    "<b>\u0428\u0410\u0413 1. Бот и канал (5 минут)</b>\n"
    "\u2022 Открой @BotFather \u2192 /newbot \u2192 придумай имя. Сохрани токен (1234:AA...)\n"
    "\u2022 Создай канал в Telegram, добавь бота админом с правом публикации\n\n"
    "<b>\u0428\u0410\u0413 2. Копия машины (5 минут)</b>\n"
    "\u2022 Открой репозиторий: " + REPO_URL + "\n"
    "\u2022 Нажми <b>Fork</b> (справа сверху) \u2014 машина теперь твоя\n\n"
    "<b>\u0428\u0410\u0413 3. Два ключа (5 минут)</b>\n"
    "\u2022 В своём fork: Settings \u2192 Secrets and variables \u2192 Actions \u2192 New repository secret\n"
    "\u2022 Создай секрет TG_BOT_TOKEN = твой токен из шага 1\n"
    "\u2022 Создай секрет TG_CHAT_ID = id канала (узнаешь у @userinfobot: перешли туда любое сообщение из канала)\n\n"
    "<b>\u0428\u0410\u0413 4. Запуск (1 минута)</b>\n"
    "\u2022 Вкладка Actions \u2192 включи (кнопка I understand)\n"
    "\u2022 Всё. Дальше машина сама: пост \u2013 2 раза в день, видео \u2013 каждый день\n\n"
    "<b>\u041f\u043e\u0447\u0435\u043c\u0443 \u044d\u0442\u043e \u0440\u0430\u0431\u043e\u0442\u0430\u0435\u0442:</b> это не теория. Прямо сейчас эта\n"
    "машина публикует посты в наш канал на бесплатных серверах GitHub. Ноль расходов.\n\n"
    "<b>\u0414\u0435\u043d\u044c\u0433\u0438:</b> с первого дня \u2014 партнёрка 30% (кнопка \U0001f91d в меню),\n"
    "со второй недели \u2014 подписка Stars и реклама в своём канале.\n\n"
    "\u2753 Не понял, с чего тебе лично начать \u2014 пройди квиз, соберу план под тебя."
)

QUIZ_Q1 = ("\U0001f914 <b>Квиз \u2014 1 из 2</b>\n\nУ тебя уже есть Telegram-канал?")
QUIZ_Q2 = ("\U0001f914 <b>Квиз \u2014 2 из 2</b>\n\nСколько времени в день готов уделять?")
QUIZ_BTN = {"yes": "\u2705 Есть канал", "no": "\u2754 Нет канала",
            "30": "\u23f0 30 минут", "2h": "\u23f0 1\u20132 часа"}

def quiz_result(a1, a2, partner_url, price):
    start = ("1\ufe0f\u20e3 Создай канал и бота (@BotFather \u2192 /newbot)\n"
             if a1 == "no" else
             "1\ufe0f\u20e3 Канал уже есть \u2014 отлично, машина подключится к нему\n")
    time_line = ("\u2022 Твой режим: 30 минут в день \u2014 только проверять, что машина публикует\n"
                 if a2 == "30" else
                 "\u2022 Твой режим: 1\u20132 часа \u2014 успеешь ещё вести партнёрку в чатах, это +30% с продаж\n")
    return (
        "\U0001f3af <b>Твой личный план старта</b>\n\n" + start
        + "2\ufe0f\u20e3 Fork машины: " + REPO_URL + "\n"
        + "3\ufe0f\u20e3 Секреты TG_BOT_TOKEN и TG_CHAT_ID (шаги в \U0001f381 схеме)\n"
        + time_line
        + "\n\U0001f4b0 Через день канал уже выглядит как наш: посты, постеры, Shorts.\n"
        + "Подписка \u043c\u0430\u0448\u0438\u043d\u044b \u2014 " + price + ", а по твоей партнёрке ты получаешь 30% с каждой продажи.\n\n"
        + "\U0001f517 Твоя ссылка: " + partner_url
        + " — отправь другу и получай 30% с его подписки.\n\n"
        + "\U0001f4a1 Первое действие прямо сейчас: открой схему ниже."
    )

PROMO_TEXT = (
    "\U0001f4e3 <b>Готовое промо \u2014 копируй и посты на форумах/в чатах</b>\n\n"
    "Вставь свою партнёрскую ссылку вместо {link} \u2014 и 30% с каждой подписки твои.\n\n"
    "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500 \u041d\u0410\u0427\u0410\u041b\u041e \u0422\u0415\u041a\u0421\u0422\u0410 \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\n"
    "\U0001f916 Канал, который работает сам: посты и видео с голосом\n"
    "публикуются каждый день без человека. Проверил лично \u2014\n"
    "машина крутится на бесплатных серверах GitHub.\n\n"
    "\u2705 Вложения: 0 \u20bd\n\u2705 Настройка: 15 минут по гайду\n"
    "\u2705 Партнёрка 30% с каждой подписки\n\n"
    "\U0001f446 Забрать схему и гайд бесплатно: {link}\n"
    "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500 \u041a\u041e\u041d\u0415\u0426 \u0422\u0415\u041a\u0421\u0422\u0410 \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\n\n"
    "\U0001f4a1 Куда постить: чаты по теме «заработок», «ИИ», «Telegram», форумы,\n"
    "комментарии под видео про пассивный доход. 2\u20133 поста в день = первые партнёры."
)
