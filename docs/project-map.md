# Карта проекта tg2ds

Построена graphify (AST) по ветке `feature/new-gui` от `main` (`21316e0`, v1.0.0).
Сырые артефакты: `graphify-out/graph.json`, `graph.html`, `GRAPH_REPORT.md` (каталог
в `.gitignore`). Пересборка: см. раздел «Как обновить карту».

- 160 узлов, 313 связей, 7 сообществ
- Циклов импорта нет
- Покрытие: 6 файлов кода (`tg2ds.py`, `tests/*.py`, `*.json`, `pyproject.toml`);
  документация описана вручную

## Что это

Один модуль `tg2ds.py` (906 строк) — приложение Windows: читает Telegram-канал и
пересылает медиа в Discord через webhook. GUI — `tkinter`.

## Границы: логика / GUI

Сейчас всё в одном файле, но зоны уже разделены по смыслу. Именно по этой границе
будет разрезан проект на `core/` и `gui/`.

| Зона | Что входит | Строки |
|---|---|---|
| Конфиг и пути | `app_dir`, `resource_path`, `app_path`, `DEFAULT_CONFIG`, `SETTINGS_SPEC`, `normalize_settings`, `validate_config`, `ConfigError`, `mask_secret` | 29–183 |
| Модель | `Statistics` | 184–202 |
| **GUI** | `MoonlightGUI` и его `_apply_*`, `_pump` | 204–375 |
| **Логика** | `BotController`: клиент Telethon, скачивание, отправка, прогресс, потоки | 377–858 |
| Точка входа | `main`, `DummyGUI`, argparse | 860–906 |

Точки соприкосновения (их и надо заменить на интерфейс/очередь):

1. `BotController.gui` — ссылка на объект GUI; вызовы `update_status`, `update_stats`,
   `update_current_media`, `log`, `enable_controls` (через очередь, безопасно для потоков).
2. Кнопки GUI → `bot.start_bot` / `stop_bot` / `restart_bot` напрямую.
3. Тема: `MoonlightGUI.load_theme` читает JSON сам, логика о теме не знает.

## Поток данных

```
config.json -> BotController.load_config -> client (Telethon)
                                            |
                    iter_messages + NewMessage handler
                                            |
                              process_message -> download_media -> temp_media/
                                            |
                              send_to_discord (aiohttp POST webhook)
                                            |
                          progress.json (atomic) + события в GUI
```

## Классы и роли

| Элемент | Роль |
|---|---|
| `MoonlightGUI` | окно: заголовок, статус, 3 кнопки, «Текущее медиа», лог, статистика; очередь `_queue` + `_pump` |
| `BotController` | конфиг, прогресс, клиент Telegram, цикл пересылки, потоки, закрытие loop |
| `Statistics` | счётчики sent / suitable / skipped_size / skipped_error / skipped_duplicate |
| `ConfigError` | ошибки конфига для показа пользователю |

## Сообщества графа

| Сообщество | Состав | Роль |
|---|---|---|
| GUI Moonlight | `MoonlightGUI`, `build_ui`, `_apply_*`, `_pump` | интерфейс |
| Конфиг и прогресс | `BotController`, `load_config`, `normalize_settings`, `Statistics` | входные данные |
| Пути и точка входа | `app_dir`, `app_path`, `main`, `DummyGUI` | запуск |
| Тесты конфигурации | `test_*` в `tests/test_config.py` | проверка конфига |
| Тестовые заглушки | `FakeMessage`, `FakePhoto`, `FakeDocument`, `FakeResponse` | сеть/Telegram без сети |
| Заглушка GUI | `FakeGUI` | проверка событий |
| Заглушка HTTP | `FakeSession`, `FakeResponse` | проверка отправки |

## Ядро графа (god nodes)

| Узел | Связей |
|---|---|
| `BotController` | 38 |
| `MoonlightGUI` | 16 |
| `make_controller()` | 15 |
| `main()` | 15 |
| `write_config()` | 10 |
| `FakeMessage` | 10 |

`BotController` — единственный мост между конфигом, сетью, прогрессом и GUI: любая
правка в нём задевает все зоны. Поэтому при переписывании GUI логика переносится
без изменений, а связь идёт только через события.

## Внешние зависимости

| Пакет | Где | Комментарий |
|---|---|---|
| `telethon` | клиент, события, типы медиа | основной клиент |
| `aiohttp` | `ClientSession`, `FormData` | отправка файла |
| `tkinter` | всё окно | стандартная библиотека |
| `pytest`, `ruff`, `pyinstaller` | dev/build | в `requirements-dev.txt` |

## Как обновить карту

```powershell
# из корня репозитория
graphify update .
graphify export html
```

`docs/project-map.md` обновляется вручную по `graphify-out/GRAPH_REPORT.md`.
