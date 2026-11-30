"""Theme files: defaults, validation, loading from ``themes/`` and the built-in set."""

import json
import os
import re

from .paths import app_path, ensure_dir, themes_dir

# The first ten keys are the legacy moonlight_theme.json contract and must keep working.
DEFAULT_THEME = {
    "bg": "#0f1020",
    "bg_secondary": "#17172b",
    "accent": "#1f1730",
    "highlight": "#f472b6",
    "text": "#e6e6f0",
    "text_dim": "#9aa0b2",
    "success": "#2dd4bf",
    "warning": "#f59e0b",
    "error": "#ef4444",
    "panel_radius": 10,
    # fonts
    "font_family": "Segoe UI",
    "font_size": 13,
    "font_size_title": 22,
    "font_size_small": 11,
    # sizes
    "window_width": 1100,
    "window_height": 720,
    "spacing": 8,
    "padding": 16,
    "button_radius": 10,
    "border_width": 1,
    # colors
    "border": "#2a2b45",
    "button_bg": "#2a2440",
    "button_hover": "#3a3157",
    "input_bg": "#1c1b2e",
    "scrollbar": "#3a3157",
    "log_info": "#e6e6f0",
    "log_warning": "#f59e0b",
    "log_error": "#ef4444",
    # layout
    "sidebar_position": "left",
    "compact_mode": False,
    "show_icons": True,
    # misc
    "app_title": "tg2ds",
    "opacity": 0.0,
}

COLOR_KEYS = {
    "bg", "bg_secondary", "accent", "highlight", "text", "text_dim", "success",
    "warning", "error", "border", "button_bg", "button_hover", "input_bg",
    "scrollbar", "log_info", "log_warning", "log_error",
}

# key -> (minimum, maximum)
NUMBER_KEYS = {
    "panel_radius": (0, 40),
    "button_radius": (0, 40),
    "border_width": (0, 8),
    "font_size": (8, 32),
    "font_size_title": (12, 64),
    "font_size_small": (7, 24),
    "window_width": (700, 4000),
    "window_height": (500, 3000),
    "spacing": (2, 48),
    "padding": (4, 64),
    "opacity": (0.0, 0.95),
}

BOOL_KEYS = {"compact_mode", "show_icons"}

ENUM_KEYS = {"sidebar_position": ("left", "top")}

STRING_KEYS = {"font_family", "app_title"}

_HEX_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

THEME_SPEC = {
    **{key: "color" for key in COLOR_KEYS},
    **{key: "number" for key in NUMBER_KEYS},
    **{key: "bool" for key in BOOL_KEYS},
    **{key: "enum" for key in ENUM_KEYS},
    **{key: "string" for key in STRING_KEYS},
}


def is_color(value) -> bool:
    return isinstance(value, str) and bool(_HEX_COLOR.match(value.strip()))


def hex_to_rgb(value):
    value = value.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def relative_luminance(color) -> float:
    def channel(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(fg, bg) -> float:
    """WCAG 2.1 contrast ratio; 1.0 means identical colours."""
    l1, l2 = relative_luminance(fg), relative_luminance(bg)
    lighter, darker = max(l1, l2), min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def _validate_value(key, value, expected, warn):
    default = DEFAULT_THEME[key]
    if expected == "color":
        if is_color(value):
            return value
        warn(f"тема: ключ '{key}' содержит неверный цвет {value!r}, используется {default}")
        return default
    if expected == "number":
        try:
            number = float(value)
        except (TypeError, ValueError):
            warn(f"тема: ключ '{key}' должен быть числом, получено {value!r}, используется {default}")
            return default
        low, high = NUMBER_KEYS[key]
        if not low <= number <= high:
            warn(f"тема: ключ '{key}'={value!r} вне диапазона {low}..{high}, используется {default}")
            return default
        return int(number) if isinstance(default, int) else round(number, 2)
    if expected == "bool":
        if isinstance(value, bool):
            return value
        warn(f"тема: ключ '{key}' должен быть true/false, получено {value!r}, используется {default}")
        return default
    if expected == "enum":
        allowed = ENUM_KEYS[key]
        if value in allowed:
            return value
        warn(f"тема: ключ '{key}' должен быть одним из {allowed}, получено {value!r}")
        return default
    if expected == "string":
        if isinstance(value, str) and value.strip():
            return value.strip()
        warn(f"тема: ключ '{key}' должен быть непустой строкой, получено {value!r}")
        return default
    return default


def merge_theme(raw, warn=None):
    """Overlay a user theme on the defaults; never raises on bad data."""
    warnings = warn or (lambda message: None)
    theme = dict(DEFAULT_THEME)
    if not isinstance(raw, dict):
        warnings("тема: ожидался JSON-объект, используется встроенная тема")
        return theme
    for key, value in raw.items():
        expected = THEME_SPEC.get(key)
        if expected is None:
            warnings(f"тема: неизвестный ключ '{key}' проигнорирован")
            continue
        theme[key] = _validate_value(key, value, expected, warnings)
    # keep the title sane even if the file is valid but odd
    if not theme["app_title"]:
        theme["app_title"] = DEFAULT_THEME["app_title"]
    return theme


LIGHT_THEME = {
    **DEFAULT_THEME,
    "bg": "#f2f3f8",
    "bg_secondary": "#ffffff",
    "accent": "#e6e8f2",
    "highlight": "#b0005c",
    "text": "#1b1c26",
    "text_dim": "#4f5468",
    "success": "#0b6b5f",
    "warning": "#8a4b00",
    "error": "#b00020",
    "border": "#d3d6e2",
    "button_bg": "#e6e8f2",
    "button_hover": "#d8dbe9",
    "input_bg": "#ffffff",
    "scrollbar": "#b9bdcc",
    "log_info": "#1b1c26",
    "log_warning": "#8a4b00",
    "log_error": "#b00020",
    "app_title": "tg2ds light",
}

CONTRAST_THEME = {
    **DEFAULT_THEME,
    "bg": "#000000",
    "bg_secondary": "#0b0b0b",
    "accent": "#1a1a1a",
    "highlight": "#ffd400",
    "text": "#ffffff",
    "text_dim": "#c9c9c9",
    "success": "#00ff8c",
    "warning": "#ffd400",
    "error": "#ff5c5c",
    "border": "#ffffff",
    "button_bg": "#1a1a1a",
    "button_hover": "#2e2e2e",
    "input_bg": "#000000",
    "scrollbar": "#ffffff",
    "log_info": "#ffffff",
    "log_warning": "#ffd400",
    "log_error": "#ff5c5c",
    "sidebar_position": "top",
    "border_width": 2,
    "app_title": "tg2ds contrast",
}

BUILTIN_THEMES = {
    "moonlight": DEFAULT_THEME,
    "light": LIGHT_THEME,
    "contrast": CONTRAST_THEME,
}

LEGACY_THEME_FILE = "moonlight_theme.json"


class ThemeStore:
    """Loads ``themes/<name>.json`` from next to the application."""

    def __init__(self, directory=None, warn=None):
        self.directory = directory or themes_dir()
        self._warn = warn or (lambda message: None)

    def ensure_defaults(self):
        ensure_dir(self.directory)
        created = []
        for name, theme in BUILTIN_THEMES.items():
            path = self.path(name)
            if not os.path.exists(path):
                write_theme(path, theme)
                created.append(name)
        return created

    def path(self, name):
        return os.path.join(self.directory, f"{name}.json")

    def names(self):
        found = []
        try:
            for entry in os.listdir(self.directory):
                if entry.lower().endswith(".json"):
                    found.append(os.path.splitext(entry)[0])
        except OSError:
            pass
        for name in BUILTIN_THEMES:
            if name not in found:
                found.append(name)
        return sorted(found)

    def load(self, name):
        """Return (theme, warnings). Never raises."""
        warnings = []
        collect = warnings.append
        name = name if isinstance(name, str) and name.strip() else "moonlight"
        path = self.path(name)

        if not os.path.exists(path):
            legacy = app_path(LEGACY_THEME_FILE)
            if name == "moonlight" and os.path.exists(legacy):
                path = legacy
            else:
                collect(f"тема '{name}' не найдена, используется встроенная moonlight")
                return dict(DEFAULT_THEME), warnings

        try:
            with open(path, encoding="utf-8-sig") as handle:
                raw = json.load(handle)
        except (OSError, ValueError) as e:
            collect(f"тема '{os.path.basename(path)}': {e}; используется встроенная")
            return dict(DEFAULT_THEME), warnings

        theme = merge_theme(raw, warn=collect)
        if theme["app_title"] == DEFAULT_THEME["app_title"] and name not in BUILTIN_THEMES:
            theme["app_title"] = name
        return theme, warnings


def write_theme(path, theme):
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(theme, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
