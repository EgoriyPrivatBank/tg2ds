# Ход работ: новый GUI и система тем

Запись по этапам. Коммиты — в ветке `feature/new-gui`.

## Этап 0 — подготовка

- Ветка `feature/new-gui` от `main` (`21316e0`).
- Change `new-gui-and-themes`: proposal, tasks, audit, design, 4 спеки, эта карта работ.
- Прочитаны `tg2ds.py` (906 строк, v1.0.0, tkinter), `config.example.json`,
  `moonlight_theme.json`, `README.md`, `requirements.txt`. `config.json` в репозитории
  отсутствует — схема читалась по `config.example.json`.
- graphify: карта пересобрана, `docs/project-map.md` закоммичен (`ddb3642`, затем
  обновлён под новую структуру).

## Этап 1 — аудит

`audit.md`: tkinter, один экран, 11 зашитых групп значений, прямые вызовы
`bot.start/stop/restart`, блокировка UI до 15 с на перезапуске, тема читается один раз
из `sys._MEIPASS`, неверный цвет валит Tk, `panel_radius` не используется.

## Этап 2–4 — проект, архитектура, спеки

`design.md`: CustomTkinter (28–35 МБ против 80–120 МБ у PySide6), 5 экранов с
ASCII-эскизами, модульная структура, `EventBus`, вход диалогом, формат темы
(10 старых + 18 новых ключей), обратная совместимость `config.json` через секцию `ui`.
Спеки: `ui-shell`, `theme-system`, `settings-ui`, `telegram-login`.
Коммит `f9d320e`.

## Этап 6 — реализация

### core (`90f9bc1`)

- `core/paths.py`, `core/config.py`, `core/statistics.py`, `core/events.py`,
  `core/logbus.py`, `core/theme.py`, `core/auth.py`, `core/bot.py`, `core/bridge.py`.
- Логика пересылки перенесена без изменения поведения: ретраи, FloodWait, 429,
  пропуск по размеру, очистка `temp_media`, атомарный `progress.json`, маскирование.
- Связь GUI↔core: только `EventBus` + `BotBridge`. `core/` не импортирует
  `tkinter`/`customtkinter`/`gui` — проверяется тестом `test_core_has_no_gui_imports`.
- Вход в Telegram: `AuthPrompter` кладёт `AuthRequest` с `Future`, Telethon получает
  async-колбэки `phone`/`code_callback`/`password`. Для консоли — `StdinPrompter`.
- `tg2ds.py` удалён, точка входа — `main.py` (`--config`, `--version`, `-nogui`).

### GUI (`ecc4347`)

- `gui/app.py`: окно, боковое или верхнее меню, `_pump` раз в 100 мс, пересборка при
  смене темы, сохранение геометрии в `config.ui.window`, тост-уведомления.
- `gui/screens/*`: Главная, Лог, Настройки, Внешний вид, О программе.
- `gui/login_dialog.py`: шаги телефон → код → 2FA, пустое поле и «Отмена» возвращают
  отказ, будущее резолвится из GUI-потока.
- `gui/widgets.py`: `Card`, `PrimaryButton`, `StatTile`, `StatusDot`, `NavIcon`
  (векторные иконки на Canvas, без внешних файлов), единая типографика из темы.

### Темы и качество

- `themes/moonlight.json`, `light.json`, `contrast.json` (у контрастной меню сверху),
  `themes/README.md` с таблицей всех ключей.
- Папка `themes/` создаётся рядом с приложением; при отсутствии файлов пишутся три темы.
- Валидация: цвет по `#rgb`/`#rrggbb`, числа в диапазонах, `enum` для
  `sidebar_position`, неизвестные ключи игнорируются с предупреждением в журнал.
- Контраст всех трёх тем проверен тестом: ≥ 4.5:1 для `text/bg` и `text/bg_secondary`.
- `app.ico` сгенерирован `tools/make_icon.py` (Pillow, без внешних картинок).
- Геометрия окна сохраняется: проверено скриптом — после `close()` в `config.json`
  появился `ui.window` с координатами и размером.

## Этап 7 — проверка

| Проверка | Результат |
|---|---|
| `python -m py_compile` / `compileall core gui main.py tools` | exit 0 |
| `ruff check .` | All checks passed |
| `pytest -q` | 60 passed |
| GUI, 5 экранов × 3 темы | 15 скриншотов в `docs/screenshots/` (только заглушки) |
| Собранный `.exe` (`--windowed`, `--icon app.ico`) | окно открывается, рядом создаются `config.json` и `themes/` с тремя темами |
| Правка темы рядом с `.exe` | проверено: зелёная тема с меню сверху подхватилась без пересборки |

## Что не проверено

- Реальный вход в Telegram (нет ключей): диалог, код и 2FA покрыты тестами с
  подменённым клиентом, но живой вход не выполнялся.
- Реальная пересылка в Discord: отправка покрыта тестами с подменённым HTTP,
  живой webhook не вызывался.
- Поведение на масштабе Windows 125/150 % (скриншоты сняты при 100 %).

## Слияние в main (2026-11-30)

- PR #2 (`feature/new-gui` → `main`) смерджен владельцем: merge-коммит `8e73742`.
- Перед merge: `pytest` — 60 passed, `ruff check .` — All checks passed,
  GitHub `mergeStateStatus: CLEAN`.
- После merge на `main`: те же 60 тестов и линт зелёные, `themes/` и `app.ico` на месте.
- Ветка `feature/new-gui` НЕ удалялась.
- Тег и релиз НЕ создавались: последний релиз остаётся `v1.0.0` (старый GUI).
  Расхождение: `main` содержит код версии 2.0.0 без тега, а страница Releases
  по-прежнему отдаёт сборку 1.0.0.
