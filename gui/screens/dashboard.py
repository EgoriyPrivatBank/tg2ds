"""Dashboard: status, start/stop, counters, current media, last check."""

import customtkinter as ctk

from ..widgets import Caption, Card, PrimaryButton, SectionTitle, StatTile, StatusDot, ui_font

STATE_LABELS = {
    "stopped": ("Остановлен", "text_dim"),
    "connecting": ("Подключение…", "warning"),
    "running": ("Работает", "success"),
    "error": ("Ошибка", "error"),
}

TILES = [
    ("sent", "Отправлено", "success"),
    ("suitable", "Пригодно", "highlight"),
    ("skipped_duplicate", "Дубликаты", "text_dim"),
    ("skipped_size", "Большой размер", "warning"),
    ("skipped_error", "Ошибки", "error"),
    ("skipped_total", "Пропущено", "text_dim"),
]


class DashboardScreen(ctk.CTkFrame):
    def __init__(self, master, app):
        theme = app.theme
        super().__init__(master, fg_color=theme["bg"])
        self.app = app
        self.theme = theme
        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)

        SectionTitle(self, theme, "Главная").grid(row=0, column=0, sticky="w",
                                                  padx=theme["padding"], pady=(theme["padding"], theme["spacing"]))

        status_card = Card(self, theme)
        status_card.grid(row=1, column=0, sticky="ew", padx=theme["padding"], pady=theme["spacing"])
        status_card.columnconfigure(1, weight=1)

        self.dot = StatusDot(status_card, theme, theme["text_dim"])
        self.dot.grid(row=0, column=0, padx=(theme["padding"], theme["spacing"]), pady=theme["spacing"])

        self.status_label = ctk.CTkLabel(status_card, text="Остановлен",
                                         font=ui_font(theme, "body", "bold"),
                                         text_color=theme["text_dim"], anchor="w")
        self.status_label.grid(row=0, column=1, sticky="w")

        self.channel_label = Caption(status_card, theme, "канал: —")
        self.channel_label.grid(row=1, column=1, sticky="w")

        self.check_label = Caption(status_card, theme, "последняя проверка: —")
        self.check_label.grid(row=2, column=1, sticky="w", pady=(0, theme["spacing"]))

        controls = ctk.CTkFrame(status_card, fg_color="transparent")
        controls.grid(row=0, column=2, rowspan=3, padx=theme["padding"], pady=theme["spacing"], sticky="e")
        self.btn_start = PrimaryButton(controls, theme, "Старт", app.on_start, width=110)
        self.btn_start.pack(side="left", padx=4)
        self.btn_stop = PrimaryButton(controls, theme, "Стоп", app.on_stop, kind="danger", width=110)
        self.btn_stop.pack(side="left", padx=4)
        self.btn_restart = PrimaryButton(controls, theme, "Перезапустить", app.on_restart,
                                         kind="secondary", width=150)
        self.btn_restart.pack(side="left", padx=4)

        tiles = ctk.CTkFrame(self, fg_color="transparent")
        tiles.grid(row=2, column=0, sticky="new", padx=theme["padding"])
        for index in range(len(TILES)):
            tiles.columnconfigure(index, weight=1, uniform="tiles")
        self.tiles = {}
        for index, (key, caption, color_key) in enumerate(TILES):
            tile = StatTile(tiles, theme, caption, 0, theme[color_key])
            tile.grid(row=0, column=index, sticky="ew", padx=theme["spacing"] // 2,
                      pady=theme["spacing"])
            self.tiles[key] = tile

        media_card = Card(self, theme)
        media_card.grid(row=3, column=0, sticky="ew", padx=theme["padding"], pady=theme["spacing"])
        Caption(media_card, theme, "Сейчас в работе").pack(anchor="w", padx=theme["padding"],
                                                          pady=(theme["spacing"], 0))
        self.media_label = ctk.CTkLabel(media_card, text="—", font=ui_font(theme, "body"),
                                        text_color=theme["highlight"], anchor="w")
        self.media_label.pack(anchor="w", padx=theme["padding"], pady=(0, theme["spacing"]))

        ctk.CTkFrame(self, fg_color="transparent").grid(row=4, column=0, sticky="nsew")
        self.refresh()

    # ------------------------------------------------------------------ state
    def refresh(self):
        state = self.app.bot_state
        label, color_key = STATE_LABELS.get(state["status"], STATE_LABELS["stopped"])
        if state["status"] == "error" and state.get("detail"):
            label = f"Ошибка: {state['detail']}"
        self.status_label.configure(text=label, text_color=self.theme[color_key])
        self.dot.set_color(self.theme[color_key])
        self.channel_label.configure(text=f"канал: {state.get('channel') or '—'}")
        stamp = state.get("last_check")
        self.check_label.configure(
            text="последняя проверка: " + (stamp.strftime("%H:%M:%S") if stamp else "—"))
        self.media_label.configure(text=state.get("media") or "—")
        stats = state.get("stats") or {}
        for key, tile in self.tiles.items():
            if key == "skipped_total":
                value = (stats.get("skipped_size", 0) + stats.get("skipped_error", 0)
                         + stats.get("skipped_duplicate", 0))
            else:
                value = stats.get(key, 0)
            tile.set_value(value)
        self._apply_controls(state["status"])

    def _apply_controls(self, status):
        running = status in ("running", "connecting")
        self.btn_start.configure(state="disabled" if running else "normal")
        self.btn_stop.configure(state="normal" if running else "disabled")
        self.btn_restart.configure(state="disabled" if status == "connecting" else "normal")

    def on_event(self, event):
        ctk.CTkFrame(self, fg_color="transparent").grid(row=4, column=0, sticky="nsew")
        self.refresh()
