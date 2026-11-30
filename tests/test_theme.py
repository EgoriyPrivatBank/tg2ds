"""Theme system: defaults, validation, loading, hot-reload source and contrast."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import theme as thememod


def _read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()

LEGACY_KEYS = ["bg", "bg_secondary", "accent", "highlight", "text", "text_dim",
               "success", "warning", "error", "panel_radius"]


def write_theme(tmp_path, data, name="moonlight"):
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def test_default_theme_has_legacy_and_new_keys():
    for key in LEGACY_KEYS:
        assert key in thememod.DEFAULT_THEME, key
    assert thememod.DEFAULT_THEME["font_family"] == "Segoe UI"
    assert thememod.DEFAULT_THEME["sidebar_position"] == "left"


def test_old_theme_file_works_unchanged(tmp_path):
    legacy = {key: thememod.DEFAULT_THEME[key] for key in LEGACY_KEYS}
    legacy["bg"] = "#101010"
    store = thememod.ThemeStore(directory=str(tmp_path))
    write_theme(tmp_path, legacy)
    theme, warnings = store.load("moonlight")
    assert theme["bg"] == "#101010"
    assert theme["font_size"] == thememod.DEFAULT_THEME["font_size"]
    assert warnings == []


def test_missing_keys_use_defaults(tmp_path):
    store = thememod.ThemeStore(directory=str(tmp_path))
    write_theme(tmp_path, {"bg": "#222222", "font_size": 15})
    theme, warnings = store.load("moonlight")
    assert theme["bg"] == "#222222"
    assert theme["font_size"] == 15
    assert theme["button_radius"] == thememod.DEFAULT_THEME["button_radius"]
    assert warnings == []


def test_bad_colour_falls_back_with_warning(tmp_path):
    store = thememod.ThemeStore(directory=str(tmp_path))
    write_theme(tmp_path, {"bg": "чёрный"})
    theme, warnings = store.load("moonlight")
    assert theme["bg"] == thememod.DEFAULT_THEME["bg"]
    assert any("bg" in w and "цвет" in w for w in warnings)


def test_out_of_range_number_falls_back(tmp_path):
    store = thememod.ThemeStore(directory=str(tmp_path))
    write_theme(tmp_path, {"window_width": 10, "font_size": "большой"})
    theme, warnings = store.load("moonlight")
    assert theme["window_width"] == thememod.DEFAULT_THEME["window_width"]
    assert theme["font_size"] == thememod.DEFAULT_THEME["font_size"]
    assert len(warnings) == 2


def test_broken_json_falls_back(tmp_path):
    store = thememod.ThemeStore(directory=str(tmp_path))
    (tmp_path / "moonlight.json").write_text("{oops", encoding="utf-8")
    theme, warnings = store.load("moonlight")
    assert theme["bg"] == thememod.DEFAULT_THEME["bg"]
    assert any("используется встроенная" in w for w in warnings)


def test_unknown_key_warns_and_is_ignored(tmp_path):
    store = thememod.ThemeStore(directory=str(tmp_path))
    write_theme(tmp_path, {"glow": "#ffffff", "bg": "#123456"})
    theme, warnings = store.load("moonlight")
    assert "glow" not in theme
    assert theme["bg"] == "#123456"
    assert any("glow" in w for w in warnings)


def test_bad_enum_and_bool(tmp_path):
    store = thememod.ThemeStore(directory=str(tmp_path))
    write_theme(tmp_path, {"sidebar_position": "bottom", "compact_mode": "yes"})
    theme, warnings = store.load("moonlight")
    assert theme["sidebar_position"] == "left"
    assert theme["compact_mode"] is False
    assert len(warnings) == 2


def test_missing_theme_uses_builtin(tmp_path):
    store = thememod.ThemeStore(directory=str(tmp_path))
    theme, warnings = store.load("nope")
    assert theme["bg"] == thememod.DEFAULT_THEME["bg"]
    assert any("не найдена" in w for w in warnings)


def test_ensure_defaults_creates_three_themes(tmp_path):
    store = thememod.ThemeStore(directory=str(tmp_path))
    created = store.ensure_defaults()
    assert sorted(created) == ["contrast", "light", "moonlight"]
    for name in ("moonlight", "light", "contrast"):
        assert os.path.exists(store.path(name))
        data = json.loads(_read(store.path(name)))
        theme = thememod.merge_theme(data)
        assert theme["bg"]


def test_light_theme_differs_from_moonlight():
    assert thememod.LIGHT_THEME["bg"] != thememod.DEFAULT_THEME["bg"]
    assert thememod.CONTRAST_THEME["sidebar_position"] == "top"


def test_contrast_is_readable():
    for name, theme in thememod.BUILTIN_THEMES.items():
        ratio = thememod.contrast_ratio(theme["text"], theme["bg"])
        assert ratio >= 4.5, f"{name}: {ratio}"
        ratio_card = thememod.contrast_ratio(theme["text"], theme["bg_secondary"])
        assert ratio_card >= 4.5, f"{name} card: {ratio_card}"


def test_contrast_ratio_math():
    assert thememod.contrast_ratio("#000000", "#ffffff") == 21.0
    assert thememod.contrast_ratio("#ffffff", "#ffffff") == 1.0


def test_theme_names_lists_builtins(tmp_path):
    store = thememod.ThemeStore(directory=str(tmp_path))
    names = store.names()
    assert {"moonlight", "light", "contrast"} <= set(names)


def test_legacy_moonlight_theme_file_is_used(tmp_path, monkeypatch):
    legacy_path = tmp_path / "moonlight_theme.json"
    legacy_path.write_text(json.dumps({"bg": "#0a0b10"}), encoding="utf-8")
    monkeypatch.setattr(thememod, "app_path", lambda name: str(legacy_path))
    store = thememod.ThemeStore(directory=str(tmp_path / "themes"))
    theme, warnings = store.load("moonlight")
    assert theme["bg"] == "#0a0b10"
    assert warnings == []
