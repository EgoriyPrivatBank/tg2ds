"""config.json: defaults, validation, normalization and atomic saving.

The file format is unchanged; the only addition is the optional ``ui`` section.
"""

import copy
import json
import os
import shutil
from dataclasses import dataclass, field

from .paths import app_path, resource_path

DEFAULT_CONFIG = {
    "telegram": {
        "api_id": 0,
        "api_hash": "ВАШ_API_HASH_ИЗ_MY_TELEGRAM_ORG",
        "channel_url": "ВСТАВЬТЕ_СВОЙ_КАНАЛ_ИЛИ_ПРИГЛАСИТЕЛЬНУЮ_ССЫЛКУ",
    },
    "discord": {"webhook_url": "ВСТАВЬТЕ_СВОЙ_WEBHOOK_URL"},
    "settings": {
        "max_file_size_mb": 10,
        "check_interval_seconds": 60,
        "download_timeout_seconds": 30,
        "discord_timeout_seconds": 30,
        "download_retries": 2,
        "send_retries": 2,
        "retry_backoff_seconds": 2,
        "mark_failed_as_processed": True,
    },
}

DEFAULT_UI = {
    "theme": "moonlight",
    "window": {"width": 1100, "height": 720, "x": None, "y": None, "maximized": False},
}

# settings key -> (default, minimum)
SETTINGS_SPEC = {
    "max_file_size_mb": (10, 1),
    "check_interval_seconds": (60, 1),
    "download_timeout_seconds": (30, 1),
    "discord_timeout_seconds": (30, 1),
    "download_retries": (2, 1),
    "send_retries": (2, 1),
    "retry_backoff_seconds": (2, 0),
}

TRUE_STRINGS = ("1", "true", "yes", "on", "да")
FALSE_STRINGS = ("0", "false", "no", "off", "нет")


class ConfigError(Exception):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


@dataclass
class LoadResult:
    config: dict
    problems: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    created: bool = False

    @property
    def valid(self) -> bool:
        return not self.problems


def default_config_path() -> str:
    return app_path("config.json")


def safe_int(value, default=None):
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except Exception:
        return default


def mask_secret(text, *secrets):
    text = str(text)
    for secret in secrets:
        if secret and len(str(secret)) > 6:
            text = text.replace(str(secret), str(secret)[:4] + "****")
    return text


def coerce_bool(value, default=True):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in TRUE_STRINGS:
            return True
        if text in FALSE_STRINGS:
            return False
    return default


def normalize_settings(raw, warn=None):
    settings = {}
    for key, (default, minimum) in SETTINGS_SPEC.items():
        number = safe_int(raw.get(key, default))
        if number is None or number < minimum:
            if key in raw and warn:
                warn(f"settings.{key}={raw[key]!r} is not a number >= {minimum}, using {default}")
            number = default
        settings[key] = number
    settings["mark_failed_as_processed"] = coerce_bool(
        raw.get("mark_failed_as_processed", True))
    return settings


def validate_config(cfg):
    problems = []
    telegram = cfg.get("telegram")
    discord = cfg.get("discord")
    if not isinstance(telegram, dict):
        problems.append("missing section 'telegram'")
    if not isinstance(discord, dict):
        problems.append("missing section 'discord'")
    if isinstance(telegram, dict):
        api_id = safe_int(telegram.get("api_id"))
        if api_id is None or api_id <= 0:
            problems.append("telegram.api_id must be a positive integer "
                            f"(number, no quotes), got {telegram.get('api_id')!r}")
        api_hash = telegram.get("api_hash")
        if not isinstance(api_hash, str) or len(api_hash.strip()) < 8:
            problems.append("telegram.api_hash must be a non-empty string from my.telegram.org")
        channel = telegram.get("channel_url")
        if not isinstance(channel, str) or not channel.strip():
            problems.append("telegram.channel_url must be a channel username or link")
    if isinstance(discord, dict):
        webhook = discord.get("webhook_url")
        if not isinstance(webhook, str) or not webhook.strip().startswith("https://"):
            problems.append("discord.webhook_url must be a full https:// webhook URL")
    return problems


def normalize_ui(raw):
    raw = raw if isinstance(raw, dict) else {}
    window = raw.get("window") if isinstance(raw.get("window"), dict) else {}
    theme = raw.get("theme")
    ui = {
        "theme": theme if isinstance(theme, str) and theme.strip() else DEFAULT_UI["theme"],
        "window": {
            "width": safe_int(window.get("width"), DEFAULT_UI["window"]["width"]),
            "height": safe_int(window.get("height"), DEFAULT_UI["window"]["height"]),
            "x": safe_int(window.get("x"), None),
            "y": safe_int(window.get("y"), None),
            "maximized": coerce_bool(window.get("maximized"), False),
        },
    }
    return ui


def normalize(cfg, warn=None):
    """Return a normalized copy: api_id as int, settings coerced, ui filled in."""
    cfg = copy.deepcopy(cfg)
    cfg["telegram"] = dict(cfg.get("telegram") or {})
    cfg["telegram"]["api_id"] = safe_int(cfg["telegram"].get("api_id"))
    cfg["settings"] = normalize_settings(cfg.get("settings") or {}, warn)
    cfg["ui"] = normalize_ui(cfg.get("ui"))
    return cfg


def load(path=None):
    """Read config.json. Missing file is created from the example template."""
    path = path or default_config_path()
    warnings = []
    if not os.path.exists(path):
        example = resource_path("config.example.json")
        if os.path.exists(example):
            shutil.copyfile(example, path)
        else:
            write_atomic(path, DEFAULT_CONFIG)
        return LoadResult(config=normalize(DEFAULT_CONFIG), created=True)

    try:
        with open(path, encoding="utf-8-sig") as handle:
            raw = json.load(handle)
    except (OSError, ValueError) as e:
        return LoadResult(config=normalize(DEFAULT_CONFIG),
                          problems=[f"не удалось прочитать {path}: {e}"])
    if not isinstance(raw, dict):
        return LoadResult(config=normalize(DEFAULT_CONFIG),
                          problems=[f"{path}: ожидался JSON-объект верхнего уровня"])

    cfg = normalize(raw, warn=warnings.append)
    return LoadResult(config=cfg, problems=validate_config(raw), warnings=warnings)


def write_atomic(path, data):
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise


def read_raw(path):
    """Raw file content, preserving unknown keys for the settings form."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def update_settings(path, fields):
    """Merge form fields into config.json, keeping unknown keys and ``ui``.

    Returns the list of problems; empty list means the file was written.
    """
    raw = read_raw(path)
    telegram = raw.get("telegram") if isinstance(raw.get("telegram"), dict) else {}
    discord = raw.get("discord") if isinstance(raw.get("discord"), dict) else {}
    settings = raw.get("settings") if isinstance(raw.get("settings"), dict) else {}

    telegram["api_id"] = safe_int(fields.get("api_id"))
    telegram["api_hash"] = str(fields.get("api_hash", "")).strip()
    telegram["channel_url"] = str(fields.get("channel_url", "")).strip()
    discord["webhook_url"] = str(fields.get("webhook_url", "")).strip()
    for key in SETTINGS_SPEC:
        settings[key] = safe_int(fields.get(key))
    settings["mark_failed_as_processed"] = coerce_bool(
        fields.get("mark_failed_as_processed"), True)

    raw["telegram"] = telegram
    raw["discord"] = discord
    raw["settings"] = settings

    problems = validate_config(raw)
    missing = []
    for key, (_, minimum) in SETTINGS_SPEC.items():
        value = settings.get(key)
        if value is None or value < minimum:
            missing.append(f"settings.{key} must be a number >= {minimum}")
    problems.extend(missing)
    if problems:
        return problems

    raw["settings"] = normalize_settings(settings)
    write_atomic(path, raw)
    return []


def save_ui(path, theme=None, window=None):
    """Persist the selected theme and window geometry without touching other keys."""
    raw = read_raw(path)
    ui = normalize_ui(raw.get("ui"))
    if theme:
        ui["theme"] = theme
    if window:
        ui["window"].update(window)
    raw["ui"] = ui
    write_atomic(path, raw)
    return ui
