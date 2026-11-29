# Этап -1: выбор актуальной версии

Дата проверки: 2026-11-30. Проверялась только папка `E:\vibecoded\tg2ds-source-tasted`.
Соседние папки (`dsh-acl-recovery`, `Fly-Neurons-watching`) не относятся к проекту и не трогались.

## Метод

Названия папок и числа в них (`1.25.17`) не считались доказательством версии.
Сравнение шло по содержимому: SHA256 файлов, число строк, список функций/классов,
набор полей конфига, наличие темы и ресурсов, история git. GitHub-репозиторий
клонирован заново в `E:\vibecoded\tg2ds-work\repo`, папка `tg2ds-main` как источник не использовалась.

## Таблица кандидатов

| Кандидат | `tg2ds.py` | Строк | Классы / функции верхнего уровня | `.git` | Последний коммит | Версия в коде | README | requirements | Тема / ресурсы |
|---|---|---|---|---|---|---|---|---|---|
| `tg2ds-main` | 24 995 Б, SHA256 `F7FEBA4C…` | 627 | `Statistics`, `MoonlightGUI`, `BotController`, `main`, `safe_int`, `ensure_dir` | нет | — | нет | 15 607 Б | 45 Б | `moonlight_theme.json`, `LICENSE` |
| `tg2ds-dontknow` | 25 622 Б, SHA256 `D206DC14…` | 627 | те же | нет | — | нет | 0 Б (пустой) | 34 Б (без pyinstaller) | `moonlight_theme.json`, `ico.ico`, `tg2ds.spec` |
| `tg2ds-dontknow2` | исходника нет, только `tg2ds.exe` 25 087 483 Б | — | — | нет | — | — | нет | нет | `moonlight_theme.json` |
| `tg2ds-dontknow3` | исходника нет, только `tg2ds.exe` 25 087 483 Б | — | — | нет | — | — | нет | нет | `moonlight_theme.json` |
| `tg2ds-dontknow4` | 25 622 Б, SHA256 `D206DC14…` | 627 | те же | есть | `d5cf51e` 2025-12-01 21:40 «Update README.md» | нет | 15 607 Б | 50 Б | `moonlight_theme.json`, `ico.ico`, `LICENSE`, `tg2ds.spec` |
| `tg2ds-dontknow-5` | 25 622 Б, SHA256 `D206DC14…` | 627 | те же | есть | `d5cf51e` (тот же) | нет | 15 607 Б | 50 Б | те же |
| `tg2ds_sourcecode_1.25.17-dontknow` | 21 549 Б, SHA256 `646138D1…` | 606 | `Statistics`, `MoonlightGUI` (метод `setup_ui`), `BotController`, `main` | нет | — | нет | 0 Б (пустой) | 45 Б | нет темы, есть `ico.ico`, `tg2ds.spec` |
| `tg2discord_CanistraSaraya_bot-dontknow` | исходника нет, `tg2discord.exe` 17 956 983 Б | — | — | нет | — | нет | нет | нет | нет |

Версия в коде не указана ни в одной копии: строк `__version__`, `VERSION`, `v1.2.3` нет.
Число `1.25.17` в имени папки содержимым не подтверждается. Подтверждения «вложенной папки»
внутри `tg2ds_sourcecode_1.25.17-dontknow` нет: только каталоги `.idea`, `.venv`,
`build` (артефакты PyInstaller от 2025-11-07) и `dist/tg2ds.exe` 25 083 052 Б. Второго
исходника там нет.

## Сравнение основного `.py`

Значимых версий кода всего две; остальные копии — их дубликаты.

- Текущая: 25 622 Б (LF-эквивалент 24 995 Б), 627 строк.
- Старая: 21 549 Б, 606 строк (`tg2ds_sourcecode_1.25.17-dontknow`).

`git diff` старой против текущей: 403 добавления, 382 удаления. Изменения по существу —
в старой версии отсутствует всё перечисленное (то есть это более ранний срез, а не форк):

| Возможность | Текущая | Старая |
|---|---|---|
| Ретраи и backoff (`download_retries`, `send_retries`, `retry_backoff_seconds`) | есть | нет |
| `mark_failed_as_processed` | есть | нет |
| Таймауты (`download_timeout_seconds`, `discord_timeout_seconds`, `ClientTimeout`) | есть | нет |
| Загрузка темы из `moonlight_theme.json` (`load_theme`, `DEFAULT_THEME`) | есть | нет (цвета зашиты) |
| `safe_int`, `ensure_dir` | есть | нет |
| `traceback`, логирование в файл (`_log_local`) | есть | нет |
| Сохранение прогресса (`progress.json`) | расширено | частично |
| Обработка `FloodWait` | нет | нет |
| `sys._MEIPASS` (frozen-пути) | нет | нет |

Уникальных изменений, которые были бы в старой версии и отсутствовали в текущей,
не найдено: вся разница — в сторону текущей. План слияния не нужен, мержить нечего.

## Определение CanistraSaraya_bot

Другая программа, не tg2ds:

- исполняемый файл называется `tg2discord.exe` (17.9 МБ, 2025-05-06), а не `tg2ds.exe`;
- поля конфига другие: `tg_api_id`, `tg_api_hash`, `tg_channel`, `discord_token`,
  `discord_channel_id` — то есть Discord **бот с токеном**, а не webhook;
- прогресс хранится в `state.json` (`{"last_id": 6780}`), а не в `progress.json`;
- канал другой: `https://t.me/Beskonechnoe_leto18h`;
- исходников нет, в строковых константах exe нет ни `moonlight_theme`, ни `max_file_size_mb`,
  ни `Telethon`, ни `discord_token` (PyInstaller-сборка сжата, но набор конфига и состояние
  уже несовместимы). Вывод: форк/другая утилита под другого бота.

**Исключён из выбора базы.**

## Сравнение с GitHub

Клон `https://github.com/EgoriyPrivatBank/tg2ds` (ветка `main`, HEAD `d5cf51e`).

- `tg2ds.py` в GitHub SHA256 `D206DC14…` — **байт-в-байт** совпадает с `tg2ds-dontknow`,
  `tg2ds-dontknow-5`, `tg2ds-dontknow4`.
- `tg2ds-main` содержит тот же текст с LF-переносами (только EOL, разницы в коде нет).
- `README.md`, `moonlight_theme.json`, `LICENSE` совпадают по SHA256 во всех этих копиях.
- История: 5 коммитов, 2025-11-28…2025-12-01, автор `EgoriyPrivatBank`.
- В репозитории нет `.gitignore`; `config.json` закоммичен с заглушками.
- В копиях `dontknow-5` и `dontknow4` рабочее дерево отличается от HEAD только локальными
  правками `config.json` (подставлены реальные значения) и неотслеживаемыми `build/`, `dist/`.

Вывод: локальные копии не содержат кода новее GitHub; GitHub и есть текущая версия.

## Выбранная база

**База = содержимое `tg2ds.py` из GitHub `main` (SHA256 `D206DC14…`), 627 строк.**
Практически копируется из `tg2ds-work/repo` — это свежий клон, а не папка `tg2ds-main`.

Причина: совпадает с самой функциональной локальной версией, является единственной
версией с историей git и не требует слияния. Старая `1.25.17`-копия проигрывает по всем
возможностям, `dontknow2/3` — только скомпилированные сборки той же базы (exe от 2025-12-16
собран тем же `tg2ds.spec`), `CanistraSaraya_bot` — другая программа.

## Безопасность: где лежат секреты

Значения маскированы. Файлы с реальными данными (не копировать в репозиторий):

| Файл | Что внутри |
|---|---|
| `tg2ds-dontknow\config.json` | реальные `api_id` (`2142****`) и `api_hash` (`ea4d****`) |
| `tg2ds-dontknow-5\config.json` | реальные `api_id`, `api_hash` |
| `tg2ds-dontknow4\config.json` | реальные `api_id`, `api_hash` |
| `tg2ds-dontknow2\config.json` | реальный `api_hash` + реальный Discord webhook (`https://discord.com/api/webhooks/1436****`) |
| `tg2ds-dontknow3\config.json` | то же |
| `tg2ds_sourcecode_1.25.17-dontknow\config.json` | реальный `api_hash` + реальный webhook |
| `tg2discord_CanistraSaraya_bot-dontknow\config.json` | реальный `api_hash` + Discord bot token (`MTMx****`) |
| `tg2ds-dontknow\session_name.session` | Telegram-сессия |
| `tg2ds-dontknow-5\session_name.session`, `.session-journal` | Telegram-сессия |
| `tg2ds-dontknow4\session_name.session`, `.session-journal` | Telegram-сессия |
| `tg2ds-dontknow2\session_name.session`, `.session-journal` | Telegram-сессия |
| `tg2ds-dontknow3\session_name.session`, `.session-journal` | Telegram-сессия |
| `tg2ds_sourcecode_1.25.17-dontknow\session_name.session` | Telegram-сессия |
| `tg2discord_CanistraSaraya_bot-dontknow\tg_session.session` | Telegram-сессия |
| `tg2ds-dontknow\bot2.log` | лог работы, проверить на утечки при переносе |

**Секреты в истории git (блокер для публикации):** коммит `96410d5` («Просто добавил файлы»)
содержит реальные `api_id` `2142****` и `api_hash` `ea4d****`. Коммит `1a27709` заменил их
на заглушки, но в истории они остались. Пока история не переписана и ключи не перевыпущены,
открывать репозиторий нельзя.

## Что предлагается перенести

- Переносить нечего: база уже равна GitHub `main`.
- Из `tg2ds-dontknow` можно взять только `.gitignore`-заготовку отсутствующую в репозитории
  (она есть в `dontknow-5`/`dontknow4` как неотслеживаемый файл) — но по условиям задачи
  `.gitignore` всё равно пишется заново и расширяется.
- Всё остальное — только правки по этапам 2-3 (баги, тесты, упаковка).
