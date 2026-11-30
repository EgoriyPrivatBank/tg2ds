"""tg2ds entry point: builds the core context and starts the GUI or console mode."""

import argparse
import sys
import time

from core import config as configmod
from core.auth import AuthPrompter, StdinPrompter
from core.bridge import BotBridge
from core.events import EventBus, LogLine, StatusChanged
from core.logbus import LogBus
from core.theme import ThemeStore

__version__ = "2.0.0"


def _enable_hidpi():
    """Crisp text on Windows displays with scaling above 100%."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def build_context(config_path):
    """Load config, prepare theme store, buses and the bridge (no GUI yet)."""
    result = configmod.load(config_path)
    bus = EventBus()
    log = LogBus(bus)
    store = ThemeStore(warn=log.warning)
    store.ensure_defaults()

    theme_name = result.config["ui"]["theme"]
    theme, theme_warnings = store.load(theme_name)
    for warning in theme_warnings:
        log.warning(warning)
    for warning in result.warnings:
        log.warning(warning)
    for problem in result.problems:
        log.error(problem)

    return {
        "config_path": config_path,
        "config": result.config,
        "theme_store": store,
        "theme_name": theme_name,
        "theme": theme,
        "bus": bus,
        "log": log,
        "problems": result.problems,
        "warnings": theme_warnings,
    }


def run_console(ctx):
    prompter = StdinPrompter()
    bridge = BotBridge(ctx["bus"], ctx["log"], prompter, ctx["config"])
    bridge.start()
    print("tg2ds запущен без GUI. Ctrl+C — остановка.")
    try:
        while True:
            for event in ctx["bus"].drain():
                if isinstance(event, LogLine):
                    print(f"[{event.level}] {event.text}", flush=True)
                elif isinstance(event, StatusChanged):
                    print(f"[status] {event.state} {event.detail}".strip(), flush=True)
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nОстановка...")
    finally:
        bridge.shutdown()
    return 0


def run_gui(ctx):
    from gui.app import AppContext, Application

    prompter = AuthPrompter(ctx["bus"])
    bridge = BotBridge(ctx["bus"], ctx["log"], prompter, ctx["config"])
    application = Application(AppContext(
        config_path=ctx["config_path"],
        config=ctx["config"],
        theme_store=ctx["theme_store"],
        theme_name=ctx["theme_name"],
        theme=ctx["theme"],
        bus=ctx["bus"],
        log=ctx["log"],
        bridge=bridge,
        prompter=prompter,
        version=__version__,
        problems=ctx["problems"],
        warnings=ctx["warnings"],
    ))
    application.mainloop()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Telegram -> Discord media forwarder")
    parser.add_argument("-nogui", action="store_true", help="run without the GUI window")
    parser.add_argument("--config", default=None, help="path to config.json")
    parser.add_argument("--version", action="version", version=f"tg2ds {__version__}")
    args = parser.parse_args(argv)

    config_path = args.config or configmod.default_config_path()
    ctx = build_context(config_path)

    if args.nogui:
        return run_console(ctx)
    _enable_hidpi()
    return run_gui(ctx)


if __name__ == "__main__":
    sys.exit(main())
