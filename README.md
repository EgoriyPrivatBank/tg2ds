# tg2ds — Telegram → Discord

[![Версия](https://img.shields.io/badge/version-2.0.0-blue)](docs/CHANGELOG.md)
[![Платформа](https://img.shields.io/badge/platform-Windows%2010%2F11-0078d4)](#быстрый-старт)
[![Лицензия](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Пересылает медиа из Telegram-канала в Discord через вебхук. Настольное приложение для
Windows с тёмным интерфейсом, живым журналом и темами, которые можно править в блокноте.

## Возможности

- Пересылка фото, видео и документов из указанного канала в Discord-вебхук.
- Отдельный поток для Telegram и Discord: окно не подвисает во время скачивания.
- Повторные попытки с растущей паузой, таймауты, ожидание `FloodWait` от Telegram,
  обработка `429 Too Many Requests` от Discord.
- Пропуск файлов больше заданного размера, счётчики: отправлено, пригодно, дубликаты,
  большой размер, ошибки.
- Прогресс в `progress.json`: уже пересланное не повторяется после перезапуска.
- Первый вход в Telegram — диалогом в окне: телефон → код → пароль 2FA, без консоли.
- Темы в JSON-файлах рядом с программой: смена и перезагрузка без перезапуска.
- Режим без интерфейса: `main.py -nogui` для сервера или планировщика.

## Скриншоты

| Главная | Лог |
|---|---|
| ![Главная](docs/screenshots/moonlight-dashboard.png) | ![Лог](docs/screenshots/moonlight-logs.png) |

| Настройки | Внешний вид |
|---|---|
| ![Настройки](docs/screenshots/moonlight-settings.png) | ![Внешний вид](docs/screenshots/light-appearance.png) |

| Контрастная тема | О программе |
|---|---|
| ![Контраст](docs/screenshots/contrast-dashboard.png) | ![О программе](docs/screenshots/moonlight-about.png) |

Все 15 снимков (5 экранов × 3 темы) — в [docs/screenshots](docs/screenshots).
В полях на снимках только заглушки.

## Быстрый старт

1. Скачайте `tg2ds.exe` из [Releases](https://github.com/EgoriyPrivatBank/tg2ds/releases)
   и положите в отдельную папку. Если в Releases только старая версия, соберите сами —
   см. [Сборка `.exe`](#сборка-exe).
2. Возьмите `api_id` и `api_hash`: [my.telegram.org](https://my.telegram.org) → API
   development tools → создать приложение. `api_id` — число, `api_hash` — строка.
3. Создайте вебхук в Discord: канал → «Настройки канала» → «Интеграции» → «Вебхуки» →
   «Новый вебхук» → скопируйте URL.
4. Запустите `tg2ds.exe`. Первый запуск создаёт рядом `config.json` (из
   `config.example.json`) и папку `themes/`. Заполните поля на экране **Настройки** и
   нажмите «Сохранить» — или отредактируйте `config.json` в блокноте.
5. Нажмите **Старт**. Войдите в Telegram: приложение спросит номер телефона, код из
   Telegram и пароль 2FA, если он включён. После входа рядом появится
   `session_name.session` — повторно входить не нужно.

Остановка — кнопка **Стоп**. Файлы `config.json` и `session_name.session` лежат рядом
с программой и не попадают в репозиторий.

## Поля `config.json`

Файл создаётся при первом запуске. Значения по умолчанию — из `core/config.py`.

| Поле | Тип | По умолчанию | Описание |
|---|---|---|---|
| `telegram.api_id` | целое > 0 | — | из my.telegram.org, без кавычек |
| `telegram.api_hash` | строка | — | из my.telegram.org |
| `telegram.channel_url` | строка | — | `https://t.me/name`, `@name` или пригласительная ссылка |
| `discord.webhook_url` | строка `https://` | — | полный URL вебхука Discord |
| `settings.max_file_size_mb` | целое ≥ 1 | `10` | файлы больше лимита пропускаются и не помечаются обработанными |
| `settings.check_interval_seconds` | целое ≥ 1 | `60` | период heartbeat в режиме слежения |
| `settings.download_timeout_seconds` | целое ≥ 1 | `30` | таймаут одной попытки скачивания |
| `settings.discord_timeout_seconds` | целое ≥ 1 | `30` | таймаут одной попытки отправки |
| `settings.download_retries` | целое ≥ 1 | `2` | попыток скачивания |
| `settings.send_retries` | целое ≥ 1 | `2` | попыток отправки |
| `settings.retry_backoff_seconds` | целое ≥ 0 | `2` | пауза между попытками, растёт линейно |
| `settings.mark_failed_as_processed` | true/false | `true` | `true` — одна попытка на сообщение; `false` — повтор при следующем запуске |
| `ui.theme` | строка | `moonlight` | имя темы из `themes/` (необязательно) |
| `ui.window` | объект | `1100×720` | размер и позиция окна, сохраняются автоматически (необязательно) |

Обязательные поля проверяются при старте и при сохранении: при ошибке показывается
сообщение с именем поля, файл не перезаписывается. Нечисловые `settings` заменяются
значениями по умолчанию с предупреждением в журнале. Файл в UTF-8, BOM допускается.

## Внешний вид и темы

Темы лежат в папке `themes/` **рядом с программой** (рядом с `.exe`) — это обычные
JSON-файлы. Папка и три темы создаются при первом запуске, если их нет.

| Тема | Файл |
|---|---|
| тёмная, по умолчанию | `themes/moonlight.json` |
| светлая | `themes/light.json` |
| контрастная (меню сверху) | `themes/contrast.json` |

Порядок:

1. Скопируйте `moonlight.json` в `mytheme.json`.
2. Поменяйте цвета, шрифты, размеры, положение меню.
3. Откройте экран **Внешний вид**, найдите `mytheme` и нажмите «Применить» —
   выбор сохранится в `config.json`.
4. После правки уже выбранной темы нажмите **«Перезагрузить тему»**: изменения
   применяются без перезапуска.
5. «Открыть папку тем» открывает `themes/` в проводнике.

Проверка терпимости к ошибкам: неверный цвет, неизвестный ключ или битый JSON не ломают
программу — используется значение по умолчанию, а в журнал пишется предупреждение с
именем ключа. Полная таблица всех 33 ключей — в [themes/README.md](themes/README.md).

## Запуск из исходников

Требуется Python 3.9+; проверено на Python 3.14.10 (Windows). Более старые версии
Python не проверялись.

```powershell
git clone https://github.com/EgoriyPrivatBank/tg2ds.git
cd tg2ds
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py                    # окно
.venv\Scripts\python main.py -nogui             # только консоль
.venv\Scripts\python main.py --config D:\path\to\config.json
.venv\Scripts\python main.py --version
```

Для тестов, линта и сборки:

```powershell
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
.venv\Scripts\ruff.exe check .
```

## Сборка `.exe`

```powershell
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\pyinstaller --noconfirm --onefile --windowed --name tg2ds --icon app.ico --collect-all customtkinter --add-data "config.example.json;." main.py
Get-FileHash dist\tg2ds.exe -Algorithm SHA256
```

- `--onefile` — один файл; разделитель в `--add-data` на Windows — `;`.
- `--collect-all customtkinter` добавляет тему и ресурсы библиотеки.
- `config.example.json` попадает внутрь как шаблон первого запуска; `config.json` и
  `*.session` в сборку не добавляются.
- `app.ico` пересобирается командой `.venv\Scripts\python tools\make_icon.py`.
- Антивирус или SmartScreen могут предупреждать о неподписанном файле — это ожидаемо
  для PyInstaller. SHA256 помогает убедиться, что файл не повреждён.

## Структура проекта

```
main.py                 точка входа: GUI или -nogui
core/                   логика без GUI
  bot.py                Telegram/Discord: скачивание, отправка, прогресс
  bridge.py             рабочий поток и event loop
  auth.py               вход: диалог в GUI или stdin
  config.py             чтение, валидация, сохранение config.json
  theme.py              темы, валидация, контраст
  events.py, logbus.py  шина событий и журнал
  paths.py, statistics.py
gui/                    CustomTkinter
  app.py                окно, навигация, события, геометрия
  screens/              Главная, Лог, Настройки, Внешний вид, О программе
  login_dialog.py       телефон, код, 2FA
  widgets.py            карточки, кнопки, иконки
themes/                 moonlight.json, light.json, contrast.json, README.md
tests/                  pytest: конфиг, темы, пересылка, вход, мост
tools/                  скриншоты и генерация app.ico
docs/                   карта проекта, changelog, скриншоты
```

## Частые проблемы

| Симптом | Причина и решение |
|---|---|
| SmartScreen: «Windows защитила ваш компьютер» | файл не подписан. «Подробнее» → «Выполнить в любом случае»; сверьте SHA256 с релизом |
| Антивирус удаляет `.exe` | ложное срабатывание на PyInstaller; добавьте папку в исключения или запустите из исходников |
| «Ошибка: telegram.api_hash» | `api_hash` скопирован не полностью или с кавычками; возьмите строку целиком из my.telegram.org |
| «FloodWait: ждём N с» | Telegram ограничил частоту: приложение ждёт и продолжает само, ничего делать не нужно |
| Файл не пересылается | он больше `max_file_size_mb` — увеличьте лимит в настройках, сообщение перешлётся при следующем запуске |
| Discord вернул 401/403/404 | вебхук удалён, указывает на другой канал или скопирован неверно — создайте новый |
| Discord вернул 413 | файл больше лимита сервера Discord; уменьшите `max_file_size_mb` |
| «Вход не выполнен» | диалог закрыт, пустой ввод или неверный код; нажмите «Старт» и попробуйте снова |
| Где файл сессии | `session_name.session` рядом с `.exe` (или `main.py`); удалите его, чтобы войти заново |
| Не видно новой темы | файл должен лежать в `themes/` рядом с программой; нажмите «Перезагрузить тему» |

## Безопасность

- `config.json` и `session_name.session` — секреты. Они в `.gitignore`; не выкладывайте
  их и не пересылайте.
- `api_hash` и `webhook_url` маскируются в журнале и в текстах ошибок.
- Файл сессии даёт полный доступ к аккаунту Telegram. При утечке: завершите сессии в
  Telegram («Настройки → Устройства»), перевыпустите `api_id`/`api_hash` в my.telegram.org
  и создайте новый вебхук в Discord.
- Публикуя скриншоты или логи, замазывайте `api_id`, `api_hash`, `webhook_url` и номер
  телефона.

## Что не проверено

Честный список того, что нельзя было проверить без реальных ключей:

- живой вход в Telegram (телефон, код, 2FA) — проверен только на подменённом клиенте;
- реальная отправка в Discord — проверены только ответы 200/204/429/500 и таймауты;
- скачивание медиа из настоящего канала, включая `FloodWait`;
- масштаб Windows 125 %/150 % (скриншоты сняты при 100 %);
- запуск `.exe` на машине без установленного Python.

## Лицензия

MIT — см. [LICENSE](LICENSE). Copyright (c) 2025 EgoriyPrivatBank.

## Отказ от ответственности

Проект предоставляется «как есть», без гарантий. Автор не отвечает за блокировки
аккаунтов, потерю данных или нарушение правил Telegram и Discord. Используйте только
каналы и аккаунты, на которые у вас есть права; соблюдайте условия использования обоих
сервисов.
