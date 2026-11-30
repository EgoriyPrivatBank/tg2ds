# Proposal

## Why

Новый GUI и система тем уже в `main` (PR #2, merge `8e73742`), но проект не готов к
релизу: README описывает старый интерфейс и старую точку входа, версия 2.0.0 нигде не
зафиксирована, а перед публикацией нужно ещё раз проверить репозиторий на секреты и
согласованность зависимостей.

## What Changes

- README переписывается с нуля под текущий код: новый GUI, темы, вход диалогом,
  таблица полей `config.json`, сборка, частые проблемы, безопасность, лицензия.
- `requirements.txt` приводится к проверенной версии GUI-библиотеки.
- `docs/project-map.md` обновляется под модульную структуру.
- Проводится финальный аудит: функции GUI (проверены скриптом), секреты, `.gitignore`,
  зависимости, соответствие LICENSE и README.
- Ветка `chore/readme-and-release` → PR; в `main` не мёрджится без решения владельца.
- Релиз (тег, `.exe`, GitHub Release) в этом change не выполняется: после PR нужен
  отдельный шаг.

## Capabilities

### New Capabilities

Нет: поведение приложения не меняется.

### Modified Capabilities

Нет: спеки `ui-shell`, `theme-system`, `settings-ui`, `telegram-login`,
`configuration`, `media-forwarding`, `packaging` остаются в силе.

Изменение — документация, зависимости и проверки, поэтому `.openspec.yaml` помечен
`skip_specs: true`.

## Impact

- Документация: `README.md` (полная пересборка), `docs/project-map.md`.
- Зависимости: `requirements.txt` (версия `customtkinter`).
- Код приложения не меняется; тесты (60) должны остаться зелёными.
- Репозиторий: ветка `chore/readme-and-release`, PR; тег и релиз — вне этого change.
