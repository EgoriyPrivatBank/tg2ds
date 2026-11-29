"""Tests for config loading, validation and path resolution (fixes H2, H3, H6, L6)."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tg2ds

VALID_CONFIG = {
    "telegram": {
        "api_id": 123456,
        "api_hash": "0123456789abcdef0123456789abcdef",
        "channel_url": "https://t.me/+AbCdEf",
    },
    "discord": {"webhook_url": "https://discord.com/api/webhooks/1/token"},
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


def write_config(tmp_path, data):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def test_valid_config_is_accepted(tmp_path):
    controller = tg2ds.BotController(write_config(tmp_path, VALID_CONFIG))
    assert controller.config["telegram"]["api_id"] == 123456
    assert controller.config["settings"]["max_file_size_mb"] == 10


def test_missing_config_creates_template(tmp_path):
    path = str(tmp_path / "config.json")
    with pytest.raises(SystemExit) as excinfo:
        tg2ds.BotController(path)
    assert excinfo.value.code == 0
    assert os.path.exists(path)
    with open(path, encoding="utf-8") as handle:
        created = json.loads(handle.read())
    assert "telegram" in created and "discord" in created


def test_string_api_id_is_rejected_with_message(tmp_path):
    config = json.loads(json.dumps(VALID_CONFIG))
    config["telegram"]["api_id"] = "YOUR_API_ID"
    with pytest.raises(tg2ds.ConfigError) as excinfo:
        tg2ds.BotController(write_config(tmp_path, config))
    assert any("telegram.api_id" in problem for problem in excinfo.value.problems)


def test_zero_api_id_is_rejected(tmp_path):
    config = json.loads(json.dumps(VALID_CONFIG))
    config["telegram"]["api_id"] = 0
    with pytest.raises(tg2ds.ConfigError) as excinfo:
        tg2ds.BotController(write_config(tmp_path, config))
    assert any("telegram.api_id" in problem for problem in excinfo.value.problems)


def test_empty_webhook_is_rejected(tmp_path):
    config = json.loads(json.dumps(VALID_CONFIG))
    config["discord"]["webhook_url"] = ""
    with pytest.raises(tg2ds.ConfigError) as excinfo:
        tg2ds.BotController(write_config(tmp_path, config))
    assert any("webhook_url" in problem for problem in excinfo.value.problems)


def test_broken_json_reports_config_error_without_traceback(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(tg2ds.ConfigError):
        tg2ds.BotController(str(path))


def test_string_settings_are_coerced(tmp_path):
    config = json.loads(json.dumps(VALID_CONFIG))
    config["settings"]["max_file_size_mb"] = "10"
    config["settings"]["download_retries"] = "3"
    controller = tg2ds.BotController(write_config(tmp_path, config))
    assert controller.config["settings"]["max_file_size_mb"] == 10
    assert controller.config["settings"]["download_retries"] == 3


def test_invalid_settings_fall_back_to_defaults(tmp_path):
    config = json.loads(json.dumps(VALID_CONFIG))
    config["settings"]["download_retries"] = "много"
    config["settings"]["max_file_size_mb"] = -5
    controller = tg2ds.BotController(write_config(tmp_path, config))
    assert controller.config["settings"]["download_retries"] == 2
    assert controller.config["settings"]["max_file_size_mb"] == 10


def test_missing_settings_are_filled_with_defaults(tmp_path):
    config = json.loads(json.dumps(VALID_CONFIG))
    config["settings"] = {"max_file_size_mb": 5}
    controller = tg2ds.BotController(write_config(tmp_path, config))
    assert controller.config["settings"]["max_file_size_mb"] == 5
    assert controller.config["settings"]["check_interval_seconds"] == 60
    assert controller.config["settings"]["mark_failed_as_processed"] is True


def test_mark_failed_as_processed_accepts_strings(tmp_path):
    config = json.loads(json.dumps(VALID_CONFIG))
    config["settings"]["mark_failed_as_processed"] = "false"
    controller = tg2ds.BotController(write_config(tmp_path, config))
    assert controller.config["settings"]["mark_failed_as_processed"] is False


def test_unknown_keys_are_ignored(tmp_path):
    config = json.loads(json.dumps(VALID_CONFIG))
    config["extra"] = {"anything": 1}
    config["settings"]["future_option"] = "x"
    controller = tg2ds.BotController(write_config(tmp_path, config))
    assert controller.config["settings"]["max_file_size_mb"] == 10


def test_app_dir_is_source_directory_without_frozen(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    assert tg2ds.app_dir() == os.path.dirname(os.path.abspath(tg2ds.__file__))
    assert tg2ds.app_path("config.json") == os.path.join(tg2ds.app_dir(), "config.json")


def test_frozen_paths_use_executable_dir_and_meipass(monkeypatch, tmp_path):
    exe_dir = tmp_path / "exe"
    meipass = tmp_path / "meipass"
    exe_dir.mkdir()
    meipass.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "tg2ds.exe"))
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)

    assert tg2ds.app_dir() == str(exe_dir)
    assert tg2ds.resource_path("moonlight_theme.json") == str(meipass / "moonlight_theme.json")
    assert tg2ds.app_path("config.json") == str(exe_dir / "config.json")


def test_mask_secret_hides_webhook():
    text = "error posting to https://discord.com/api/webhooks/123/supersecrettoken"
    masked = tg2ds.mask_secret(text, "https://discord.com/api/webhooks/123/supersecrettoken")
    assert "supersecrettoken" not in masked
    assert masked == "error posting to http****"
