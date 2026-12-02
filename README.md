# AI Passive Engine

Автоматизированный контент-конвейер на **бесплатных** сервисах: GitHub Actions (сервер), Cloudflare Workers AI (нейросети), Telegram (публикация). Работает сам, твой уход — пара часов в неделю.

## Что делает каждый день (в 09:00 UTC)

1. Берёт тему из `brain/topics.yaml` (по кругу, без повторов — курсор в `brain/state.json`)
2. Генерирует пост через бесплатный **Cloudflare Workers AI** (`llama-3.3-70b`)
3. Публикует в Telegram-канал
4. Коммитит состояние обратно в репо (архив постов в `output/`)

## Настройка за 10 минут

### 1. Секреты
Зайди в репо → **Settings → Secrets and variables → Actions → New repository secret** и добавь:

| Имя | Где взять |
|---|---|
| `CLOUDFLARE_ACCOUNT_ID` | как в репо `aegis-lab` (CF Hub) |
| `CLOUDFLARE_API_TOKEN` | как в репо `aegis-lab` (токен должен иметь право Workers AI Run) |
| `TG_BOT_TOKEN` | Telegram: напиши [@BotFather](https://t.me/BotFather) → `/newbot` |
| `TG_CHAT_ID` | `@имя_канала` (бот должен быть админом канала) или числовой id |

### 2. Первый запуск
Вкладка **Actions → Daily content pipeline → Run workflow**. В канале появится пост.

### 3. Тест без секретов
```bash
pip install pyyaml
python brain/generate.py --dry-run
```

## Пополнение тем
Просто дописывай строки в `brain/topics.yaml` — конвейер сам дойдёт до них по кругу.

## Монетизация
- **Партнёрские ссылки**: впиши ссылку в `config.footer` в `brain/topics.yaml` — она добавится в конец каждого поста
- Дальше: Telegram Stars, платный бот, цифровые товары (Gumroad)

## Видео-генератор (Shorts с русской озвучкой) 🎬

Workflow **Video generator** (Пн/Ср/Пт) автоматически:
1. Берёт свежий пост из `output/post.md`, режет на 4 сцены
2. Рисует фон для каждой сцены: Workers AI SDXL → Pollinations → локальная плашка (всегда сработает)
3. Озвучивает русским голосом: `ru-RU-DmitryNeural` → `ru-RU-SvetlanaNeural` → gTTS → тишина (всегда сработает)
4. Собирает вертикальное 1080×1920 (эффект Ken Burns) через ffmpeg
5. Отправляет видео в Telegram + кладёт в артефакты Actions и архив `output/videos/`

Настройки в `video/make_video.py`: `--voice` (любой ru-RU голос Microsoft), `--scenes` (число сцен), `--size 1080x1920` (вертикальный Shorts/Reels).

Локальный тест:
```bash
pip install -r video/requirements.txt
python brain/generate.py --dry-run   # или полный прогон для реального поста
python video/make_video.py --scenes 2 --size 540x960   # быстрый тест
```

## Топ-качество фонов: два рычага

### 1. Секреты Cloudflare (главный)
Добавь `CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_API_TOKEN` (право Workers AI: Edit) — и картинки начнёт рисовать SDXL, а промпты планировать Llama-70B. Стабильно и в тему.

### 2. Google Colab (параллельно)
Открой `colab/generate_media.ipynb` в [Colab](https://colab.research.google.com/) через **File → Open notebook → GitHub**, вставь GitHub-токен ([создать](https://github.com/settings/tokens/new?scopes=repo&description=colab-backgrounds)) → SDXL-turbo нарисует фоны на GPU и зальёт их в `assets/queue/` репо. Следующая сборка видео заберёт их автоматически.

## Настройки презентации (brain/topics.yaml → config)
- `footer` — партнёрская ссылка: в постах и в описании видео
- `watermark` — например `@my_channel`: подпись канала в углу каждого кадра
- `cta` — текст концевой заставки видео (по умолчанию уже включена)
- `buttons` — синие inline-кнопки под каждым постом и видео (ЗАМЕНИ ссылки!)
- `partner` — юзернейм бота, цена подписки, % партнёра, ссылка на канал (для бота)

## Свои постеры и дизайн (studio/make_poster.py)
Свой генератор постеров без внешних API: тёмный неон-градиент, золотые акценты,
заголовок на русском прямо на картинке, бейдж, мотив по теме (телефон с графиком,
монеты, серверы, код, замок, плей), CTA-пилюля и водяной знак. Постер становится
первой сценой видео (интро) и картинкой поста в Telegram.

Локальный тест:
```bash
python studio/make_poster.py --title "Пассивный доход на ИИ" --theme money --out /tmp/p.jpg
```

## Бот-презентация (bot/bot.py + .github/workflows/bot.yml)
Telegram-бот, который продаёт сам себя:
- `/start` — презентация с клавиатурой: Канал / Подписка / Партнёрка /
  «Хочу себе такое» / «Поделиться ботом»
- `/subscribe` — счёт на оплату **Telegram Stars** (валюта XTR, без платёжных
  провайдеров), после оплаты подписчик попадает в `data/subscribers.json`
- `/partner` — партнёрская программа (% из `config.partner`), персональная
  ссылка `?start=ref_<юзернейм>`, рефералы пишутся в `data/referrals.json`
- `/deploy` — инструкция «собери такую же машину» (открывается после оплаты)

Работает на GitHub Actions по крону каждые 5 минут (long-polling ~3.5 мин),
токен — секрет `TG_BOT_TOKEN`. Оплаты и рефералы автоматически коммитятся
обратно в репозиторий. Цена в звёздах — `config.partner.sub_stars`.

> ⚠️ Первый запуск по крону происходит в течение ~5–15 минут после пуша
> (GitHub откладывает scheduled-workflow).

## Дисклеймер
Доход не гарантирован. Первые недели — рост аудитории, монетизация обычно со 2–3 месяца.
