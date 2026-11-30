# Карта проекта tg2ds

Построена graphify (AST) по ветке `chore/readme-and-release`, база — `main` (`8e73742`,
v2.0.0 с новым GUI).
Сырые артефакты: `graphify-out/graph.json`, `graph.html`, `GRAPH_REPORT.md`
(каталог в `.gitignore`).

- 398 узлов, 1052 связи, 12 сообществ, циклов импорта нет
- Покрытие: 34 файла кода (`core/`, `gui/`, `tests/`, `tools/`, `main.py`)

## Что это

Модульное приложение Windows: `core/` пересылает медиа из Telegram в Discord,
`gui/` рисует интерфейс на CustomTkinter, темы лежат в `themes/`.

## Граница логики и GUI

| Слой | Модули | Правило |
|---|---|---|
| Логика | `core/bot.py`, `core/bridge.py`, `core/auth.py` | не импортирует `tkinter`, `customtkinter`, `gui`, `PIL` (проверяется тестом) |
| Данные | `core/config.py`, `core/theme.py`, `core/paths.py`, `core/statistics.py` | чистые функции, без потоков |
| Связь | `core/events.py`, `core/logbus.py` | `EventBus` на `queue.Queue`: единственный канал core → gui |
| Интерфейс | `gui/app.py`, `gui/screens/*`, `gui/widgets.py`, `gui/login_dialog.py` | знает про core, core про него — нет |
| Точка входа | `main.py` | собирает контекст, выбирает GUI или `-nogui` |

## Потоки выполнения

```
main.py
 ├─ config.load(config.json) + ThemeStore.ensure_defaults()   (главный поток)
 ├─ BotBridge ── поток "tg2ds-bot" ── свой asyncio loop ── BotController.run()
 │                                                        │
 │        events (queue)  ◄──────────────────────────────┘
 └─ Application (Tk, главный поток) ── after(100) ── _pump() ── screens.on_event()
                                                  ▲
                              LoginDialog ◄──────┘  (AuthRequest → future → AuthPrompter)
```

- GUI никогда не блокируется: `start/stop/restart` только ставят флаг и создают поток.
- Вход в Telegram: `AuthRequest` с `Future`, диалог возвращает телефон/код/пароль.
- Ошибки идут в `LogBus` (кольцевой буфер + событие), трейсбек — только в stderr.

## Модули

| Файл | Роль | Ключевые элементы |
|---|---|---|
| `core/paths.py` | пути | `app_dir`, `app_path`, `resource_path`, `themes_dir` |
| `core/config.py` | конфиг | `DEFAULT_CONFIG`, `SETTINGS_SPEC`, `load`, `update_settings`, `save_ui`, `normalize`, `validate_config` |
| `core/theme.py` | темы | `DEFAULT_THEME` (33 ключа), `ThemeStore`, `merge_theme`, `contrast_ratio`, 3 встроенные темы |
| `core/events.py` | шина | `EventBus`, события `StatusChanged`, `StatsUpdated`, `LogLine`, `CurrentMedia`, `LastCheck`, `AuthRequest`, `Stopped` |
| `core/logbus.py` | журнал | `LogBus` (INFO/WARNING/ERROR + история) |
| `core/statistics.py` | счётчики | `Statistics` |
| `core/auth.py` | вход | `AuthPrompter` (GUI), `StdinPrompter` (консоль), `AuthCancelled` |
| `core/bot.py` | пересылка | `BotController`: скачивание, отправка, прогресс, FloodWait, 429, размер |
| `core/bridge.py` | поток | `BotBridge`: start/stop/restart/shutdown, event loop |
| `gui/app.py` | окно | `Application`, `AppContext`: навигация, темы, `_pump`, геометрия |
| `gui/widgets.py` | стиль | `Card`, `SectionTitle`, `Caption`, `PrimaryButton`, `StatTile`, `StatusDot`, `NavIcon`, `ui_font` |
| `gui/screens/dashboard.py` | Главная | статус, кнопки, 6 плиток, текущий файл, последняя проверка |
| `gui/screens/logs.py` | Лог | уровни, фильтр, очистка, копирование |
| `gui/screens/settings.py` | Настройки | все поля конфига, подсказки, маскирование, сохранение |
| `gui/screens/appearance.py` | Внешний вид | карточки тем, контраст, горячая перезагрузка, папка тем |
| `gui/screens/about.py` | О программе | версия, ссылка, лицензия |
| `gui/login_dialog.py` | Вход | телефон, код, 2FA через `Future` |

## Внешние зависимости

| Пакет | Где | Комментарий |
|---|---|---|
| `telethon` | `core/bot.py`, `core/auth.py` | клиент, события, типы медиа |
| `aiohttp` | `core/bot.py` | отправка файла в webhook |
| `customtkinter` | `gui/*` | окно, скругления, состояния кнопок |
| `pytest`, `ruff`, `Pillow`, `pyinstaller` | dev | тесты, линт, скриншоты, сборка |

## Ядро графа (god nodes)

| Узел | Связей |
|---|---|
| `Application` | 39 |
| `BotController` | 33 |
| `load()` | 24 |
| `ui_font()` | 24 |
| `PrimaryButton` | 22 |
| `Card` | 21 |
| `EventBus`, `ThemeStore` | 20 |
| `BotBridge` | 15 |

Точные числа — в `graphify-out/GRAPH_REPORT.md`; `Application` и `BotController` остаются
двумя центрами: любое изменение в `BotController` задевает данные и сеть, в
`Application` — все экраны.

## Как обновить карту

```powershell
graphify update .
graphify export html
```

`docs/project-map.md` обновляется вручную по `graphify-out/GRAPH_REPORT.md`.
