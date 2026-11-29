# Карта проекта tg2ds

Построена graphify (AST-проход) по состоянию ветки `chore/cleanup-and-release`,
коммит-база `main` (`d5cf51e`). Сырые артефакты: `graphify-out/graph.json`,
`graphify-out/graph.html`, `graphify-out/GRAPH_REPORT.md` (каталог не коммитится).

- 54 узла, 88 связей, 7 сообществ
- 93 % связей извлечены из кода, 7 % — выведены
- Циклов импорта нет
- Покрытие: только код (`tg2ds.py`) и JSON-конфиги; `README.md` в граф не входил
  (семантический проход намеренно пропущен — документация описана вручную ниже)

## Что это

Один модуль `tg2ds.py` (627 строк) — настольное приложение Windows: читает
Telegram-канал и пересылает медиа в Discord через webhook. Всё приложение
в одном файле, внешних пакетов проекта нет.

## Точка входа и потоки данных

```
python tg2ds.py            python tg2ds.py -nogui
        |                            |
        v                            v
     main()  ------------------>  BotController()
        |                            |
   tk.Tk() + MoonlightGUI            |
        |                            |
        +----> bot.start_bot() <-----+
                    |
                    v  (поток threading.Thread + новый asyncio loop)
              run_bot()
                    |
      +-------------+--------------+
      |                            |
client.start()               iter_messages(channel, reverse=True)
      |                            |
get_entity(channel_url)      process_message(msg) -> download_media -> temp_media/
      |                            |
events.NewMessage  -------------> send_to_discord() -> aiohttp POST webhook
                                   |
                              delete_temp_file()
                                   |
                              progress.json  (atomic write)
```

## Классы и их роли

| Элемент | Строки | Роль |
|---|---|---|
| `safe_int`, `ensure_dir` | 28–36 | приведение к int, создание каталога |
| `DEFAULT_CONFIG` | 41–60 | шаблон конфига: `telegram`, `discord`, `settings` |
| `DEFAULT_THEME` | 62–73 | цвета Moonlight по умолчанию |
| `Statistics` | 78–93 | счётчики: sent, suitable, skipped_size/error/duplicate |
| `MoonlightGUI` | 98–241 | всё окно Tk: заголовок, статус, кнопки, лог, статистика |
| `BotController` | 246–590 | конфиг, прогресс, клиент Telethon, цикл пересылки, потоки |
| `main()` | 595–624 | разбор `-nogui`, старт GUI или консольного режима |
| `DummyGUI` (внутри `main`) | 603–609 | заглушка интерфейса для `-nogui` |

Ключевые методы `BotController`: `load_config`, `load_progress` / `save_progress`,
`download_media`, `send_to_discord`, `process_message`, `run_bot`,
`start_bot` / `stop_bot` / `restart_bot`.

## Потоки выполнения

- **Главный поток** — Tk: `root.mainloop()`, обработка нажатий кнопок.
- **Рабочий поток** — создаётся в `start_bot`, свой event loop (`asyncio.new_event_loop`),
  внутри `run_bot`: подключение, сканирование истории, обработчик новых сообщений,
  цикл ожидания `check_interval_seconds`.
- GUI обновляется вызовами методов `MoonlightGUI` **напрямую из рабочего потока**
  (см. `analysis.md`, риск high).

## Файлы на диске

| Файл | Направление | Примечание |
|---|---|---|
| `config.json` | чтение (+создание шаблона) | путь относительно текущего каталога процесса |
| `moonlight_theme.json` | чтение (+создание) | путь относительно текущего каталога |
| `progress.json` | чтение/запись | список ID, запись через `.tmp` + `os.replace` |
| `progress.json.corrupt.<ts>` | запись | резервная копия повреждённого прогресса |
| `session_name.session` | чтение/запись | создаётся Telethon |
| `temp_media/` | запись/удаление | каталог создаётся в `BotController.__init__` |

## Внешние зависимости

| Пакет | Где используется | Комментарий |
|---|---|---|
| `telethon` | `TelegramClient`, `events`, `MessageMediaPhoto/Document` | основной клиент Telegram |
| `aiohttp` | `ClientSession`, `FormData` | отправка файла в webhook |
| `Pillow` | `from PIL import Image, ImageTk` | **не используется** (мёртвый импорт) |
| `aiofiles` | — | в коде отсутствует, но есть в `requirements.txt` |
| `tkinter` | всё окно | стандартная библиотека |
| `pyinstaller` | — | сборка, но лежит в runtime `requirements.txt` |

## Ядро графа (god nodes)

| Узел | Связей | Почему важно |
|---|---|---|
| `BotController` | 16 | центр: конфиг, сеть, прогресс, потоки |
| `main()` | 14 | связывает GUI-режим и CLI-режим |
| `MoonlightGUI` | 10 | все обновления интерфейса |
| `Statistics` | 4 | данные для панели статистики |
| `safe_int()` / `ensure_dir()` | 3 / 3 | хелперы, используемые в конфиге и на старте |

`BotController` — главный мост между сообществами (betweenness 0.36): любое
изменение в нём задевает конфиг, сеть, прогресс и жизненный цикл потоков.

## Сообщества (модули по смыслу)

| Сообщество | Состав | Роль |
|---|---|---|
| Пересылка медиа (бот) | `BotController`, `download_media`, `send_to_discord`, `process_message`, `run_bot`, `handler`, `save_progress`, `delete_temp_file` | основной цикл |
| Интерфейс Moonlight | `MoonlightGUI`, `build_ui`, `load_theme`, `update_*`, `log`, `enable_controls` | окно и его обновления |
| Жизненный цикл бота | `start_bot`, `stop_bot`, `restart_bot`, `run_loop` | потоки и остановка |
| Конфиг и статистика | `load_config`, `Statistics`, `to_dict` | входные данные |
| Режим без GUI (CLI) | `main`, `DummyGUI`, `argparse`, `tkinter`, `time` | запуск без окна |
| Импорты и точка входа | модуль `tg2ds.py` и внешние пакеты | шапка файла |
| Файловые хелперы | `ensure_dir`, `os` | мелкие утилиты |

## Ограничения карты

- Семантический проход по документации не выполнялся: `README.md` описан вручную.
- 20 связей ведут на внешние узлы (`aiohttp`, `telethon`, stdlib) — это ожидаемые
  ссылки на библиотеки, а не обрывки графа.
- Узлы `.pyc`-сборок и скомпилированных exe в граф не входят.
