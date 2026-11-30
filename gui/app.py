"""Application window: navigation, theme application, event pump, geometry."""

import datetime
import os
import platform
import threading
import tkinter.messagebox as messagebox
from dataclasses import dataclass, field

import customtkinter as ctk

from core import config as configmod
from core.events import AuthRequest, CurrentMedia, LastCheck, StatsUpdated, StatusChanged, Stopped
from core.paths import resource_path, themes_dir

from .login_dialog import LoginDialog
from .screens.about import AboutScreen
from .screens.appearance import AppearanceScreen
from .screens.dashboard import DashboardScreen
from .screens.logs import LogScreen
from .screens.settings import SettingsScreen
from .widgets import NavIcon, ui_font

NAV = [
    ("dashboard", "Главная", "home"),
    ("logs", "Лог", "log"),
    ("settings", "Настройки", "settings"),
    ("appearance", "Внешний вид", "appearance"),
    ("about", "О программе", "about"),
]

STATE_TO_DOT = {"stopped": "text_dim", "connecting": "warning",
                "running": "success", "error": "error"}


@dataclass
class AppContext:
    config_path: str
    config: dict
    theme_store: object
    theme_name: str
    theme: dict
    bus: object
    log: object
    bridge: object
    prompter: object
    version: str = "2.0.0"
    problems: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


class Application(ctk.CTk):
    def __init__(self, ctx: AppContext):
        ctk.set_appearance_mode("dark")
        super().__init__(fg_color=ctx.theme["bg"])
        self.ctx = ctx
        self.bus = ctx.bus
        self.log = ctx.log
        self.bridge = ctx.bridge
        self.config_path = ctx.config_path
        self.config = ctx.config
        self.theme_store = ctx.theme_store
        self.theme_name = ctx.theme_name
        self.theme = ctx.theme
        self.themes_dir = themes_dir()
        self.version = ctx.version
        self.python_version = platform.python_version()
        self.bot_state = {"status": "stopped", "detail": "", "channel": "", "media": "",
                      "stats": {}, "last_check": None}
        self.screens = {}
        self.nav_buttons = {}
        self.active = "dashboard"
        self._login_dialog = None
        self._toast = None

        self._apply_window()
        self._build()
        self.after(100, self._pump)
        self.protocol("WM_DELETE_WINDOW", self.close)
        if ctx.problems:
            self.after(300, self._show_config_problems)

    # ----------------------------------------------------------------- window
    def _apply_window(self):
        window = (self.config.get("ui") or {}).get("window") or {}
        width = window.get("width") or self.theme["window_width"]
        height = window.get("height") or self.theme["window_height"]
        self.minsize(900, 600)
        if window.get("x") is not None and window.get("y") is not None:
            self.geometry(f"{width}x{height}+{window['x']}+{window['y']}")
        else:
            self.geometry(f"{width}x{height}")
        try:
            if os.path.exists(resource_path("app.ico")):
                self.iconbitmap(resource_path("app.ico"))
        except Exception:
            pass
        self.title(f"{self.theme['app_title']} — Telegram → Discord")

    def _save_window(self):
        maximized = self.state("zoomed") if os.name == "nt" else False
        if maximized:
            return
        try:
            geometry = self.geometry()
            size, x, y = geometry.split("+")
            width, height = size.split("x")
            configmod.save_ui(self.config_path, window={
                "width": int(width), "height": int(height), "x": int(x), "y": int(y),
                "maximized": False})
        except Exception as e:
            self.log.warning(f"Не удалось сохранить размер окна: {e}")

    # ------------------------------------------------------------------- build
    def _build(self):
        for child in list(self.children.values()):
            child.destroy()
        self.screens.clear()
        self.nav_buttons.clear()

        theme = self.theme
        top = theme["sidebar_position"] == "top"
        self.configure(fg_color=theme["bg"])

        sidebar = ctk.CTkFrame(self, fg_color=theme["bg_secondary"],
                               corner_radius=0, border_width=0)
        container = ctk.CTkFrame(self, fg_color=theme["bg"], corner_radius=0)

        if top:
            sidebar.pack(side="top", fill="x")
            container.pack(side="top", fill="both", expand=True)
            sidebar.columnconfigure(len(NAV) + 1, weight=1)
        else:
            sidebar.pack(side="left", fill="y")
            sidebar.pack_propagate(False)
            sidebar.configure(width=210)
            container.pack(side="left", fill="both", expand=True)

        title = ctk.CTkLabel(sidebar, text=theme["app_title"],
                             font=ui_font(theme, "body", "bold"),
                             text_color=theme["highlight"], anchor="w")
        if top:
            title.grid(row=0, column=0, padx=theme["padding"], pady=theme["spacing"], sticky="w")
        else:
            title.pack(fill="x", padx=theme["padding"], pady=(theme["padding"], theme["spacing"]))

        for index, (key, label, icon) in enumerate(NAV):
            active = key == self.active
            button = self._nav_button(sidebar, label, icon, key, active)
            if top:
                button.grid(row=0, column=index + 1, padx=2, pady=theme["spacing"], sticky="w")
            else:
                button.pack(fill="x", padx=theme["spacing"], pady=2)
            self.nav_buttons[key] = button

        container.columnconfigure(0, weight=1)
        container.rowconfigure(0, weight=1)
        self.screens = {
            "dashboard": DashboardScreen(container, self),
            "logs": LogScreen(container, self),
            "settings": SettingsScreen(container, self),
            "appearance": AppearanceScreen(container, self),
            "about": AboutScreen(container, self),
        }
        for screen in self.screens.values():
            screen.grid(row=0, column=0, sticky="nsew")
        self.show(self.active)

    def _nav_button(self, parent, label, icon, key, active):
        theme = self.theme
        fg = theme["accent"] if active else "transparent"
        text_color = theme["highlight"] if active else theme["text"]
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        button = ctk.CTkButton(
            frame, text=("      " if theme["show_icons"] else "") + label,
            fg_color=fg, hover_color=theme["accent"], text_color=text_color,
            anchor="w", corner_radius=theme["button_radius"], height=36,
            font=ui_font(theme, "body", "bold" if active else "normal"),
            command=lambda k=key: self.show(k), border_width=0)
        if theme["show_icons"]:
            NavIcon(button, theme, icon, bg=theme["accent"] if active else theme["bg_secondary"]).place(x=6, y=9)
        button.pack(fill="x")
        return frame

    # ------------------------------------------------------------------ events
    def _pump(self):
        for event in self.bus.drain():
            self._apply_event(event)
            for screen in self.screens.values():
                handler = getattr(screen, "on_event", None)
                if handler is not None:
                    handler(event)
        self.after(100, self._pump)

    def _apply_event(self, event):
        if isinstance(event, StatusChanged):
            self.bot_state["status"] = event.state
            self.bot_state["detail"] = event.detail
            if event.state == "running" and event.detail:
                self.bot_state["channel"] = event.detail
        elif isinstance(event, StatsUpdated):
            self.bot_state["stats"] = dict(event.stats)
        elif isinstance(event, CurrentMedia):
            self.bot_state["media"] = event.text
        elif isinstance(event, LastCheck):
            self.bot_state["last_check"] = datetime.datetime.fromtimestamp(event.timestamp)
        elif isinstance(event, Stopped):
            self.bot_state["status"] = "stopped"
        elif isinstance(event, AuthRequest):
            self._open_login(event)

    def _open_login(self, event):
        if self._login_dialog is not None and self._login_dialog.winfo_exists():
            try:
                self._login_dialog.destroy()
            except Exception:
                pass
        self._login_dialog = LoginDialog(self, self.theme, event)
        self.lift()

    def show(self, key):
        self.active = key
        screen = self.screens.get(key)
        if screen is not None:
            screen.tkraise()
        for name, frame in self.nav_buttons.items():
            for child in frame.winfo_children():
                if isinstance(child, ctk.CTkButton):
                    active = name == key
                    child.configure(fg_color=self.theme["accent"] if active else "transparent",
                                    text_color=self.theme["highlight"] if active else self.theme["text"])

    # ----------------------------------------------------------------- actions
    def on_start(self):
        result = configmod.load(self.config_path)
        if result.problems:
            self._show_config_problems(result.problems)
            self.show("settings")
            return
        self.config = result.config
        self.bridge.apply_config(result.config)
        self.bot_state["status"] = "connecting"
        self.screens["dashboard"].refresh()
        self.bridge.start()

    def on_stop(self):
        self.bridge.stop()
        self.bot_state["status"] = "stopped"
        self.screens["dashboard"].refresh()

    def on_restart(self):
        # stop(wait=True) joins the worker thread; running it in the Tk thread would
        # freeze the window for up to 15 s, so the whole restart happens off-thread.
        if getattr(self, "_restarting", False):
            return
        self._restarting = True
        self.bot_state["status"] = "connecting"
        self.screens["dashboard"].refresh()

        def worker():
            try:
                self.bridge.restart()
            finally:
                self._restarting = False

        threading.Thread(target=worker, daemon=True, name="tg2ds-restart").start()

    def save_settings(self, fields):
        problems = configmod.update_settings(self.config_path, fields)
        if problems:
            return problems
        result = configmod.load(self.config_path)
        self.config = result.config
        self.bridge.apply_config(result.config)
        self.log.info("Настройки сохранены")
        self.screens["dashboard"].refresh()
        self.show_toast("Настройки сохранены")
        return []

    def select_theme(self, name):
        theme, warnings = self.theme_store.load(name)
        for warning in warnings:
            self.log.warning(warning)
        self.relabel(warnings)
        self.theme_name = name
        self.theme = theme
        configmod.save_ui(self.config_path, theme=name)
        self._rebuild_ui()
        self.log.info(f"Тема применена: {name}")

    def reload_current_theme(self):
        theme, warnings = self.theme_store.load(self.theme_name)
        for warning in warnings:
            self.log.warning(warning)
        self.theme = theme
        self._rebuild_ui()
        self.log.info(f"Тема перезагружена: {self.theme_name}"
                      + (f" (предупреждений: {len(warnings)})" if warnings else ""))

    def relabel(self, warnings):
        if warnings:
            self.show_toast(f"В теме {len(warnings)} предупреждений — смотри лог")

    def _rebuild_ui(self):
        self.configure(fg_color=self.theme["bg"])
        self.title(f"{self.theme['app_title']} — Telegram → Discord")
        self._build()

    def open_themes_folder(self):
        try:
            os.startfile(self.themes_dir)
        except Exception as e:
            self.log.error(f"Не удалось открыть папку тем: {e}")

    def show_toast(self, text):
        if self._toast is not None:
            try:
                self._toast.destroy()
            except Exception:
                pass
        toast = ctk.CTkLabel(self, text=text, font=ui_font(self.theme, "small"),
                             text_color=self.theme["text"], fg_color=self.theme["accent"],
                             corner_radius=self.theme["panel_radius"], anchor="w",
                             padx=self.theme["padding"], height=32)
        toast.place(relx=0.99, rely=0.98, anchor="se")
        self._toast = toast
        self.after(2600, lambda: toast.winfo_exists() and toast.destroy())

    def _show_config_problems(self, problems=None):
        problems = problems or self.ctx.problems
        if not problems:
            return
        messagebox.showwarning(
            "Проверь настройки",
            "В config.json есть проблемы:\n\n" + "\n".join(f"• {p}" for p in problems)
            + "\n\nОткрою экран настроек — заполните поля и сохраните.",
            parent=self)

    # ------------------------------------------------------------------- close
    def close(self):
        try:
            self._save_window()
            configmod.save_ui(self.config_path)
        except Exception:
            pass
        self.bridge.shutdown()
        self.destroy()
