# TG → Discord Media Forwarder (Moonlight)

Лёгкий и надёжный форвардер медиа из Telegram в Discord с удобным GUI в стиле **Moonlight** (тёмная тема с розово-фиолетовыми акцентами). Этот README объясняет, как установить, настроить и запустить проект, какие бывают ошибки и как их лечить, а также как менять тему и управлять ботом.

---

## Содержание

* Что делает проект
* Быстрый старт
* Структура файлов
* Пример `config.json` и объяснение полей
* Как изменить тему (Moonlight)
* Команды / управление ботом
* Частые ошибки и способы их решения
* Советы по безопасности и .gitignore
* Возможные улучшения / баги и ограничения
* Лицензия и вклад

---

# Что делает проект

* Складывает медиа (фото, видео, документы) из указанного Telegram-канала и пересылает их в Discord через вебхук.
* GUI в тёмной теме (Moonlight) показывает лог, текущий обрабатываемый файл и статистику.
* Обрабатывает историю канала + следит за новыми сообщениями.
* Защищён от подвисаний: таймауты, retries, атомарная запись прогресса, удаление временных файлов.

---

# Быстрый старт

1. Клонируйте репозиторий:

```bash
git clone https://github.com/yourname/tg2ds-moonlight.git
cd tg2ds-moonlight
```

2. Установите зависимости:

```bash
pip install telethon aiohttp pillow
```

3. Запустите впервые — скрипт создаст шаблон `config.json` и `moonlight_theme.json` (если их нет):

```bash
python tg2ds.py
```

Заполните `config.json` реальными значениями (см. ниже).

4. Запуск:

* С GUI:

```bash
python tg2ds.py
```

* Без GUI (в терминале/на сервере):

```bash
python tg2ds.py -nogui
```

---

# Структура файлов (важные)

* `tg2ds.py` — основной скрипт.
* `config.json` — настройки (telegram, discord, параметры).
* `progress.json` — прогресс (список обработанных сообщений). Генерируется автоматически.
* `temp_media/` — временные файлы при скачивании.
* `moonlight_theme.json` — цвета и параметры темы (можно редактировать).
* `README.md` — этот файл.

---

# Пример `config.json` и объяснение полей

```json
{
  "telegram": {
    "api_id": 1234567,
    "api_hash": "abcdef0123456789abcdef0123456789",
    "channel_url": "https://t.me/your_channel"
  },
  "discord": {
    "webhook_url": "https://discord.com/api/webhooks/..."
  },
  "settings": {
    "max_file_size_mb": 10,
    "check_interval_seconds": 60,
    "download_timeout_seconds": 30,
    "discord_timeout_seconds": 30,
    "download_retries": 2,
    "send_retries": 2,
    "retry_backoff_seconds": 2,
    "mark_failed_as_processed": true
  }
}
```

**Ключевые моменты:**

* `telegram.api_id` — **число**, без кавычек. Берётся на [https://my.telegram.org](https://my.telegram.org).
* `telegram.api_hash` — строка.
* `discord.webhook_url` — полный URL вебхука Discord.
* `max_file_size_mb` — файл больше этого размера будет пропущен.
* `download_timeout_seconds` / `discord_timeout_seconds` — таймауты для операций.
* `download_retries` / `send_retries` — сколько попыток повторить операцию.
* `mark_failed_as_processed` — если `true`, при ошибке скачивания/отправки сообщение помечается обработанным (чтобы бот не застревал на нём).

---

# Как изменить тему (Moonlight)

Тема хранится в файле `moonlight_theme.json`. Пример содержимого:

```json
{
  "bg": "#0f1020",
  "bg_secondary": "#17172b",
  "accent": "#1f1730",
  "highlight": "#f472b6",
  "text": "#e6e6f0",
  "text_dim": "#9aa0b2",
  "success": "#2dd4bf",
  "warning": "#f59e0b",
  "error": "#ef4444",
  "panel_radius": 10
}
```

* Изменяйте `highlight` для розово-фиолетового акцента.
* После правки темы перезапустите приложение (загрузка темы происходит при старте).

---

# Управление ботом / Команды

* GUI:

  * **? Старт** — запускает обработку (сканирование истории + слежение за новыми сообщениями).
  * **? Стоп** — останавливает бота (финиширует текущую операцию и выходит из цикла).
  * **?? Перезапустить** — перезапуск процесса.
* CLI:

  * `python tg2ds.py -nogui` — запуск без GUI (лог в консоли).
  * `Ctrl+C` — остановить процесс в терминале.

---

# Частые ошибки и способы их решения

### `json.decoder.JSONDecodeError` при загрузке `progress.json`

Причина: файл был повреждён (например, прерывание записи).
Решение: скрипт при следующем запуске автоматически переименует повреждённый файл в `progress.json.corrupt.TIMESTAMP` и продолжит с пустым прогрессом. Если нужно восстановить — откройте `.corrupt.*` в текстовом редакторе и попытайтесь поправить JSON (массив ID).

### `FileNotFoundError: config.json`

Скрипт создаёт шаблон при первом запуске. Заполните `config.json` и перезапустите.

### `ValueError: invalid literal for int() with base 10: 'YOUR_API_ID'`

`api_id` указан как строка или заглушка. Поменяйте на число (без кавычек).

### Белый фон / тема не применена

* Проверьте, что `moonlight_theme.json` присутствует и корректный JSON.
* Перезапустите GUI.
* Убедитесь, что при сборке GUI вызывается загрузка темы (обычно встроено в `MoonlightGUI`).

### Скачивание или отправка зависает

* Отрегулируйте `download_timeout_seconds` и `discord_timeout_seconds` в `config.json`.
* Проверьте сетевое соединение и доступность Discord webhook.
* Посмотрите лог (в GUI или консоли) — там будут таймауты/ошибки.

### Discord возвращает 401/403/404

* Проверьте `discord.webhook_url`. Убедитесь, что вебхук не удалён и имеет права.
* Для отправки в приватный канал убедитесь, что вебхук соответствует каналу, который вы хотите использовать.

### Большие файлы пропускаются

* Если файл превышает `max_file_size_mb`, он будет пропущен и учтён в статистике. Увеличьте лимит в конфиге, если нужно, но учтите, что большие файлы дольше скачиваются и отправляются.

---

# Советы по безопасности

* **Никогда** не коммитьте `config.json`, если он содержит реальные `api_hash` или `webhook_url`.
* Добавьте в `.gitignore`:

```
config.json
progress.json
temp_media/
session_name.session
```

* Webhook — секретный URL. Храните его безопасно.

---

# Возможные баги / ограничения

* Некоторые типы медиа (особые форматы, стрим-медиа) могут не скачиваться корректно — код фильтрует по `mime_type`.
* Если Telegram изменит API/формат, могут потребоваться обновления зависимостей/кода.
* GUI — простой и лёгкий; при желании можно добавить предпросмотр миниатюр, редактирование конфигурации в UI и пр.

---

# Как помочь / внести вклад

1. Форкните репозиторий.
2. Сделайте ветку: `feature/your-feature`.
3. Напишите тесты/описание изменений.
4. Откройте PR с описанием и скриншотами (если UI).

---

# Пример `.gitignore`

```
__pycache__/
*.pyc
config.json
progress.json
temp_media/
session_name.session
moonlight_theme.json    # опционально, если не хотите выкладывать тему
```

---

# Лицензия

Предлагаю MIT — свободно используйте и модифицируйте. (Добавьте `LICENSE` файл с текстом MIT, если выкладываете на GitHub.)

|------------------------------------------------------------|

# TG → Discord Media Forwarder (Moonlight)

A lightweight and reliable media forwarder from **Telegram ? Discord**, featuring a modern **Moonlight dark-theme GUI** with clean stats, logging, and real-time media tracking.
This README explains installation, configuration, usage, common errors, theme customization, and bot commands.

---

## Table of Contents

* Overview
* Quick Start
* Project Structure
* `config.json` example and field explanation
* Editing the Moonlight Theme
* Bot Controls & Commands
* Common Errors & Fixes
* Security Tips & .gitignore
* Known Issues & Limitations
* Contributing
* License

---

# Overview

This project automatically forwards media from a Telegram channel to a Discord server using a webhook.

Features:

* Forwards photos, videos, documents, GIFs, voice messages.
* GUI with real-time stats, logs, and current media preview.
* Processes full channel history + listens for new messages.
* Timeout protection, retries, safe progress saving.
* Dark Moonlight UI theme (fully customizable).

---

# Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/yourname/tg2ds-moonlight.git
cd tg2ds-moonlight
```

### 2. Install dependencies

```bash
pip install telethon aiohttp pillow
```

### 3. First launch (will generate `config.json` and `moonlight_theme.json`)

```bash
python tg2ds.py
```

Fill out the configuration file (see below).

### 4. Start the bot

* With GUI:

```bash
python tg2ds.py
```

* Without GUI (server/CLI mode):

```bash
python tg2ds.py -nogui
```

---

# Project Structure

* `tg2ds.py` — main script
* `config.json` — user configuration
* `progress.json` — auto-generated progress storage
* `temp_media/` — temporary media folder
* `moonlight_theme.json` — GUI color scheme
* `README.md` — documentation

---

# `config.json` example

```json
{
  "telegram": {
    "api_id": 1234567,
    "api_hash": "abcdef0123456789abcdef0123456789",
    "channel_url": "https://t.me/your_channel"
  },
  "discord": {
    "webhook_url": "https://discord.com/api/webhooks/..."
  },
  "settings": {
    "max_file_size_mb": 10,
    "check_interval_seconds": 60,
    "download_timeout_seconds": 30,
    "discord_timeout_seconds": 30,
    "download_retries": 2,
    "send_retries": 2,
    "retry_backoff_seconds": 2,
    "mark_failed_as_processed": true
  }
}
```

### Important Notes:

* `api_id` **must be an integer**, not a string.
* `api_hash` must match your Telegram app.
* `webhook_url` must be a valid Discord webhook.
* `max_file_size_mb` controls media size forwarding limit.
* `mark_failed_as_processed: true` prevents the bot from getting stuck on corrupted media.

---

# Editing the Moonlight Theme

The UI theme is stored in `moonlight_theme.json`. Example:

```json
{
  "bg": "#0f1020",
  "bg_secondary": "#17172b",
  "accent": "#1f1730",
  "highlight": "#f472b6",
  "text": "#e6e6f0",
  "text_dim": "#9aa0b2",
  "success": "#2dd4bf",
  "warning": "#f59e0b",
  "error": "#ef4444",
  "panel_radius": 10
}
```

To change the style:

1. Edit the JSON.
2. Restart the GUI.

You can customize any color (accent, highlight, main background, etc.).

---

# Bot Controls & Commands

### GUI buttons

* **? Start** — begin processing (history + new messages)
* **? Stop** — gracefully stops the bot
* **?? Restart** — restarts the process

### CLI

Run without GUI:

```bash
python tg2ds.py -nogui
```

Stop in terminal:

```
Ctrl + C
```

---

# Common Errors & Fixes

### **? JSONDecodeError in `progress.json`**

Cause: progress file was corrupted (e.g., sudden power loss).
Fix: the script automatically renames it to `progress.json.corrupt.TIMESTAMP` and starts fresh.

### **? `FileNotFoundError: config.json`**

The script generates a default config on first run.
Fill it out and relaunch.

### **? `ValueError: invalid literal for int() with base 10: 'YOUR_API_ID'`**

`api_id` is still a string.
Use a number:

```json
"api_id": 123456
```

### **? White GUI theme**

* Missing or broken `moonlight_theme.json`
* Theme failed to load
* Bad JSON syntax in theme file

### **? Discord 401/403/404**

* Webhook removed
* Wrong channel
* No permission to send media

### **? Large files not forwarded**

Increase:

```json
"max_file_size_mb": 50
```

But note that large files take more time to download and upload.

---

# Security Tips

Do **NOT** commit sensitive files to GitHub:

Add this to `.gitignore`:

```
config.json
progress.json
temp_media/
session_name.session
```

Sensitive data:

* Telegram API hash
* Discord webhook URL
* Session files

---

# Known Issues & Limitations

* Some Telegram media types (streaming video, paid content, premium stickers) cannot be forwarded.
* Bad JSON themes may break GUI loading.
* Telegram API rate limits occasionally delay downloads.
* Very large channels may require higher timeouts.

---

# Contributing

1. Fork the repo.
2. Create a feature branch:

   ```
   git checkout -b feature/your-feature
   ```
3. Make changes and add tests if necessary.
4. Open a Pull Request.

Screenshots of GUI improvements are appreciated!

---

# License

Recommended: **MIT License** — free to use and modify.
(Place the `LICENSE` file in the root directory.)

