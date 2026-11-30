"""Dev tool: render every screen in every theme and save PNGs to docs/screenshots/.

Run from the repository root with a desktop session:
    .venv\\Scripts\\python tools\\screenshots.py

Uses a throw-away config with placeholder values, so no real secrets are captured.
"""

import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import ImageGrab

import main as app_main
from core import config as configmod
from core.auth import AuthPrompter
from core.bridge import BotBridge
from gui.app import AppContext, Application

THEMES = ("moonlight", "light", "contrast")
SCREENS = ("dashboard", "logs", "settings", "appearance", "about")
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "docs", "screenshots")

PLACEHOLDER_CONFIG = {
    "telegram": {
        "api_id": 1234567,
        "api_hash": "0123456789abcdef0123456789abcdef",
        "channel_url": "https://t.me/example_channel",
    },
    "discord": {"webhook_url": "https://discord.com/api/webhooks/000/placeholder"},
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


def prepare_config():
    directory = tempfile.mkdtemp(prefix="tg2ds-shots-")
    path = os.path.join(directory, "config.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(PLACEHOLDER_CONFIG, handle, indent=2)
    return path


def pump(application, seconds=0.35):
    deadline = time.time() + seconds
    while time.time() < deadline:
        application.update_idletasks()
        application.update()
        time.sleep(0.02)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    config_path = prepare_config()
    result = configmod.load(config_path)
    ctx = app_main.build_context(config_path)
    prompter = AuthPrompter(ctx["bus"])
    bridge = BotBridge(ctx["bus"], ctx["log"], prompter, result.config)
    application = Application(AppContext(
        config_path=config_path,
        config=result.config,
        theme_store=ctx["theme_store"],
        theme_name=ctx["theme_name"],
        theme=ctx["theme"],
        bus=ctx["bus"],
        log=ctx["log"],
        bridge=bridge,
        prompter=prompter,
        version=app_main.__version__,
    ))
    application.attributes("-topmost", True)
    application.geometry("1180x760+80+60")
    pump(application, 0.8)

    saved = []
    for theme_name in THEMES:
        application.select_theme(theme_name)
        pump(application)
        for screen in SCREENS:
            application.show(screen)
            pump(application)
            application.update()
            x = application.winfo_rootx()
            y = application.winfo_rooty()
            width = application.winfo_width()
            height = application.winfo_height()
            image = ImageGrab.grab(bbox=(x, y, x + width, y + height),
                                   all_screens=True)
            name = f"{theme_name}-{screen}.png"
            path = os.path.join(OUT_DIR, name)
            image.save(path)
            saved.append(name)
            print("saved", name)

    bridge.shutdown()
    application.destroy()
    print(f"\n{len(saved)} screenshots in {OUT_DIR}")


if __name__ == "__main__":
    main()
