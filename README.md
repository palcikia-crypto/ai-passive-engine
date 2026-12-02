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

## Этап 2 — медиа (Google Colab)
Открой `colab/generate_media.ipynb` в [Colab](https://colab.research.google.com/) через **File → Open notebook → GitHub**: генерация картинок-обложек на бесплатных GPU, сохранение в Google Drive.

## Дисклеймер
Доход не гарантирован. Первые недели — рост аудитории, монетизация обычно со 2–3 месяца.
