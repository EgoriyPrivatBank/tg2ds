"""config.json: loading, validation, normalization and saving (no GUI, no network)."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import config as cfgmod


def _read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()

VALID = {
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


def write(tmp_path, data, name="config.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def test_valid_config_loads(tmp_path):
    result = cfgmod.load(write(tmp_path, VALID))
    assert result.valid
    assert result.created is False
    assert result.config["telegram"]["api_id"] == 123456


def test_missing_config_creates_template(tmp_path):
    path = str(tmp_path / "config.json")
    result = cfgmod.load(path)
    assert result.created is True
    assert os.path.exists(path)
    created = json.loads(_read(path))
    assert "telegram" in created and "discord" in created


def test_string_api_id_is_reported(tmp_path):
    data = json.loads(json.dumps(VALID))
    data["telegram"]["api_id"] = "YOUR_API_ID"
    result = cfgmod.load(write(tmp_path, data))
    assert any("telegram.api_id" in p for p in result.problems)


def test_zero_api_id_is_reported(tmp_path):
    data = json.loads(json.dumps(VALID))
    data["telegram"]["api_id"] = 0
    result = cfgmod.load(write(tmp_path, data))
    assert any("telegram.api_id" in p for p in result.problems)


def test_empty_webhook_is_reported(tmp_path):
    data = json.loads(json.dumps(VALID))
    data["discord"]["webhook_url"] = ""
    result = cfgmod.load(write(tmp_path, data))
    assert any("webhook_url" in p for p in result.problems)


def test_broken_json_does_not_raise(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    result = cfgmod.load(str(path))
    assert not result.valid
    assert "не удалось прочитать" in result.problems[0]


def test_settings_are_coerced_and_defaulted(tmp_path):
    data = json.loads(json.dumps(VALID))
    data["settings"] = {"max_file_size_mb": "10", "download_retries": "много"}
    result = cfgmod.load(write(tmp_path, data))
    assert result.config["settings"]["max_file_size_mb"] == 10
    assert result.config["settings"]["download_retries"] == 2
    assert result.config["settings"]["check_interval_seconds"] == 60
    assert result.warnings


def test_mark_failed_as_processed_accepts_strings(tmp_path):
    data = json.loads(json.dumps(VALID))
    data["settings"]["mark_failed_as_processed"] = "false"
    result = cfgmod.load(write(tmp_path, data))
    assert result.config["settings"]["mark_failed_as_processed"] is False


def test_ui_section_is_optional(tmp_path):
    result = cfgmod.load(write(tmp_path, VALID))
    assert result.config["ui"]["theme"] == "moonlight"
    assert result.config["ui"]["window"]["width"] == 1100


def test_ui_section_is_read(tmp_path):
    data = json.loads(json.dumps(VALID))
    data["ui"] = {"theme": "light", "window": {"width": 900, "height": 640}}
    result = cfgmod.load(write(tmp_path, data))
    assert result.config["ui"]["theme"] == "light"
    assert result.config["ui"]["window"]["width"] == 900
    assert result.config["ui"]["window"]["maximized"] is False


def test_unknown_keys_survive_save(tmp_path):
    data = json.loads(json.dumps(VALID))
    data["future"] = {"flag": 1}
    data["ui"] = {"theme": "contrast"}
    path = write(tmp_path, data)
    fields = dict(data["telegram"])
    fields.update(data["discord"])
    fields.update(data["settings"])
    fields["api_id"] = 777
    assert cfgmod.update_settings(path, fields) == []
    saved = json.loads(_read(path))
    assert saved["future"] == {"flag": 1}
    assert saved["ui"]["theme"] == "contrast"
    assert saved["telegram"]["api_id"] == 777


def test_update_settings_rejects_bad_values(tmp_path):
    path = write(tmp_path, VALID)
    fields = dict(VALID["telegram"])
    fields.update(VALID["discord"])
    fields.update(VALID["settings"])
    fields["webhook_url"] = ""
    problems = cfgmod.update_settings(path, fields)
    assert any("webhook_url" in p for p in problems)
    saved = json.loads(_read(path))
    assert saved["discord"]["webhook_url"].startswith("https://")


def test_update_settings_rejects_non_numeric_retries(tmp_path):
    path = write(tmp_path, VALID)
    fields = dict(VALID["telegram"])
    fields.update(VALID["discord"])
    fields.update(VALID["settings"])
    fields["send_retries"] = "много"
    problems = cfgmod.update_settings(path, fields)
    assert any("settings.send_retries" in p for p in problems)


def test_update_settings_is_atomic(tmp_path):
    path = write(tmp_path, VALID)
    fields = dict(VALID["telegram"])
    fields.update(VALID["discord"])
    fields.update(VALID["settings"])
    cfgmod.update_settings(path, fields)
    assert not os.path.exists(path + ".tmp")


def test_save_ui_keeps_other_keys(tmp_path):
    path = write(tmp_path, VALID)
    cfgmod.save_ui(path, theme="light", window={"width": 1000, "height": 700, "x": 10, "y": 20})
    saved = json.loads(_read(path))
    assert saved["ui"]["theme"] == "light"
    assert saved["ui"]["window"] == {"width": 1000, "height": 700, "x": 10, "y": 20,
                                     "maximized": False}
    assert saved["telegram"]["api_id"] == 123456


def test_mask_secret_hides_webhook():
    text = "error posting to https://discord.com/api/webhooks/123/supersecrettoken"
    masked = cfgmod.mask_secret(text, "https://discord.com/api/webhooks/123/supersecrettoken")
    assert "supersecrettoken" not in masked
    assert masked == "error posting to http****"


def test_safe_int_rejects_bools():
    assert cfgmod.safe_int(True) is None
    assert cfgmod.safe_int("12") == 12
