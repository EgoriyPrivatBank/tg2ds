# TG → Discord Media Forwarder (Moonlight)

Пересылает медиа (фото, видео, документы) из Telegram-канала в Discord через вебхук.
Десктопное приложение под Windows с окном в тёмной теме Moonlight и режимом без GUI.

## Что нужно

- Windows 10/11 (сборка `.exe` только под Windows) или Python 3.9+ на любой ОС.
- `api_id` и `api_hash` из [my.telegram.org](https://my.telegram.org) → API development tools.
- Вебхук Discord: настройки канала → Интеграции → Вебхуки → скопировать URL.
- Доступ к каналу: ваш аккаунт должен быть подписан на канал (в том числе на приватный
  по инвайт-ссылке).

## Установка

```powershell
git clone https://github.com/EgoriyPrivatBank/tg2ds.git
cd tg2ds
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

`requirements.txt` — только то, что нужно для запуска. Для тестов, линта и сборки:

```powershell
.venv\Scripts\pip install -r requirements-dev.txt
```

## Настройка

При первом запуске рядом с приложением создаётся `config.json` — копия
`config.example.json`. Заполните его и запустите снова.

```json
{
  "telegram": {
    "api_id": 0,
    "api_hash": "ВАШ_API_HASH_ИЗ_MY_TELEGRAM_ORG",
    "channel_url": "ВСТАВЬТЕ_СВОЙ_КАНАЛ_ИЛИ_ПРИГЛАСИТЕЛЬНУЮ_ССЫЛКУ"
  },
  "discord": {
    "webhook_url": "ВСТАВЬТЕ_СВОЙ_WEBHOOK_URL"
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

Значения `0`, `ВАШ_…` и `ВСТАВЬТЕ_…` — заглушки: замените их своими
(`api_id` — число из my.telegram.org, остальное — ваши строки). Пример заполненного
файла намеренно не содержит ни реального канала, ни реального вебхука.

| Поле | Тип | По умолчанию | Смысл |
|---|---|---|---|
| `telegram.api_id` | целое > 0 | — | из my.telegram.org, без кавычек |
| `telegram.api_hash` | строка | — | из my.telegram.org |
| `telegram.channel_url` | строка | — | `https://t.me/name`, `@name` или инвайт-ссылка |
| `discord.webhook_url` | строка `https://` | — | полный URL вебхука |
| `max_file_size_mb` | целое ≥ 1 | 10 | большие файлы пропускаются и не помечаются обработанными |
| `check_interval_seconds` | целое ≥ 1 | 60 | период heartbeat в режиме слежения |
| `download_timeout_seconds` | целое ≥ 1 | 30 | таймаут одной попытки скачивания |
| `discord_timeout_seconds` | целое ≥ 1 | 30 | таймаут одной попытки отправки |
| `download_retries` | целое ≥ 1 | 2 | попыток скачивания |
| `send_retries` | целое ≥ 1 | 2 | попыток отправки |
| `retry_backoff_seconds` | целое ≥ 0 | 2 | пауза между попытками, растёт линейно |
| `mark_failed_as_processed` | bool | true | `true` — при ошибке сообщение больше не повторяется; `false` — повтор при следующем запуске |

Строковые числа (`"max_file_size_mb": "10"`) принимаются, нечисловые значения
заменяются значениями по умолчанию с предупреждением в логе. Файл в кодировке UTF-8,
BOM допускается.

## Запуск

```powershell
.venv\Scripts\python main.py               # с окном
.venv\Scripts\python main.py -nogui        # только консоль (сервер, планировщик)
.venv\Scripts\python main.py --config D:\bots\config.json
.venv\Scripts\python main.py --version
```

Первый вход в Telegram интерактивный: в терминале приложение спросит телефон, код
из Telegram и, если задан, пароль двухфакторной аутентификации. Поэтому сборка
консольная — в `--windowed` варианте ввести код негде. После входа рядом с приложением
появляется `session_name.session`, повторный вход не требуется.

Остановка: кнопка «Стоп» в окне или `Ctrl+C` в консоли. Перезапуск: кнопка
«Перезапустить» — предыдущий цикл сначала завершается, второй не стартует.

## Файлы рядом с приложением

| Файл | Назначение |
|---|---|
| `config.json` | настройки, не коммитится |
| `session_name.session` | сессия Telegram, не коммитится и не переносится на другой ПК |
| `progress.json` | ID обработанных сообщений |
| `temp_media/` | временные файлы, очищается при старте |
| `moonlight_theme.json` | цвета интерфейса, создаётся при первом запуске |

В собранном `.exe` эти файлы лежат рядом с `.exe`, а не в каталоге запуска.
Встроенная тема читается из ресурсов сборки, пользовательская копия — рядом с `.exe`.

## Интерфейс и темы

Окно состоит из пяти экранов: **Главная** (статус, Старт/Стоп, канал, счётчики, текущий
файл, время последней проверки), **Лог** (уровни INFO/WARNING/ERROR, фильтр, очистка,
копирование), **Настройки** (все поля `config.json`, подсказки, скрытые `api_hash` и
`webhook_url`, сохранение), **Внешний вид** (список тем, перезагрузка, папка тем) и
**О программе** (версия, ссылка на репозиторий).

Первый вход в Telegram выполняется диалогом: телефон → код → пароль 2FA. Консоль не нужна.

### Темы

Темы лежат в папке `themes/` **рядом с программой** (рядом с `.exe`), в обычном JSON.
Правьте файл в блокноте и нажмите «Внешний вид → Перезагрузить тему» — перезапуск
не нужен. Выбранная тема сохраняется в `config.json` как `"ui": {"theme": "light"}`.

| Тема | Файл |
|---|---|
| тёмная (по умолчанию) | `themes/moonlight.json` |
| светлая | `themes/light.json` |
| контрастная | `themes/contrast.json` |

Старые десять ключей `moonlight_theme.json` (`bg`, `bg_secondary`, `accent`, `highlight`,
`text`, `text_dim`, `success`, `warning`, `error`, `panel_radius`) работают как раньше.
Полная таблица всех ключей — в [themes/README.md](themes/README.md).

Если папки `themes/` нет, программа создаёт её и кладёт три темы сама; встроенная тема
остаётся запасной, если файл не читается.

| Главная | Лог |
|---|---|
| ![Главная](docs/screenshots/moonlight-dashboard.png) | ![Лог](docs/screenshots/moonlight-logs.png) |

| Настройки | Внешний вид |
|---|---|
| ![Настройки](docs/screenshots/moonlight-settings.png) | ![Внешний вид](docs/screenshots/light-appearance.png) |

| Контрастная тема |
|---|
| ![Контраст](docs/screenshots/contrast-dashboard.png) |

## Тесты и линт

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\ruff.exe check .
```

Тесты не ходят в сеть: Telegram-сообщения, HTTP-сессия и GUI подменяются заглушками.

## Сборка `.exe` (Windows)

```powershell
.venv\Scripts\pyinstaller --onefile --windowed --name tg2ds --icon app.ico --collect-all customtkinter --add-data "config.example.json;." main.py
Get-FileHash dist\tg2ds.exe -Algorithm SHA256
```

- `--onefile` — один файл; разделитель в `--add-data` на Windows — `;`.
- Не добавляйте `--windowed`: вход в Telegram требует ввода в терминале.
- `config.json` и `*.session` в сборку не попадают.
- Антивирус или SmartScreen могут предупреждать о неподписанном файле — это ожидаемо
  для PyInstaller.

## Релиз

1. Обновите `docs/CHANGELOG.md`, поставьте тег `vX.Y.Z` (semver).
2. Соберите `.exe` (см. выше) и посчитайте SHA256.
3. Создайте релиз:

```powershell
gh release create v1.0.0 dist\tg2ds.exe dist\tg2ds.exe.sha256 --notes-file docs/CHANGELOG.md
```

В релиз кладутся `tg2ds.exe`, `tg2ds.exe.sha256`, список изменений и короткая
инструкция: скачать, переименовать `config.example.json` в `config.json`, заполнить
`api_id`, `api_hash`, `channel_url`, `webhook_url`, запустить.

## Ограничения

- Пересылаются фото, видео и документы с `image/*`, `video/*`,
  `application/octet-stream`. Голосовые (`audio/ogg`), стикеры и аудио не пересылаются.
- Discord ограничивает размер вложения (обычно 10 МБ без буста): держите
  `max_file_size_mb` не больше лимита вашего сервера.
- При каждом запуске история канала перечитывается с начала; уже обработанные
  сообщения отсеиваются по `progress.json`. `progress.json` не обрезается.
- `mark_failed_as_processed: true` (по умолчанию) означает «одна попытка на сообщение»:
  после ошибки сообщение не повторяется. Поставьте `false`, если нужны повторы.

## Безопасность

- `config.json` и `*.session` не коммитятся — они в `.gitignore`.
- `api_hash` и `webhook_url` — секреты. В логах они маскируются.
- Если ключи попали в чужой доступ, перевыпустите их в my.telegram.org и создайте
  новый вебхук.

## Лицензия

MIT, см. [LICENSE](LICENSE).

---

## English summary

Telegram → Discord media forwarder with a Moonlight-themed Tk GUI and a `-nogui` mode.
Modular Python app (`core/` + `gui/`); needs `telethon`, `aiohttp` and `customtkinter`.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

Fill in `config.json` (created from `config.example.json` on first run): `api_id`,
`api_hash`, `channel_url`, `webhook_url`. The first Telegram login is interactive, so the
Windows build is a console `.exe` (see the build section above). Tests: `pytest -q`.
License: MIT.
