"""Settings form: every config.json field, hints, masked secrets, save."""

import customtkinter as ctk

from ..widgets import Caption, Card, PrimaryButton, SectionTitle, ui_font

NUMBER_FIELDS = [
    ("max_file_size_mb", "Максимальный размер файла, МБ", "больше лимита — файл пропускается"),
    ("check_interval_seconds", "Период проверки, с", "как часто писать «слежу за каналом»"),
    ("download_timeout_seconds", "Таймаут скачивания, с", "на одну попытку"),
    ("discord_timeout_seconds", "Таймаут отправки, с", "на одну попытку"),
    ("download_retries", "Попыток скачивания", "минимум 1"),
    ("send_retries", "Попыток отправки", "минимум 1"),
    ("retry_backoff_seconds", "Пауза между попытками, с", "0 — без паузы"),
]


class SettingsScreen(ctk.CTkFrame):
    def __init__(self, master, app):
        theme = app.theme
        super().__init__(master, fg_color=theme["bg"])
        self.app = app
        self.theme = theme
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._entries = {}
        self._secret_entries = {}
        self._hidden = {}

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=theme["padding"],
                    pady=(theme["padding"], theme["spacing"]))
        header.columnconfigure(0, weight=1)
        SectionTitle(header, theme, "Настройки").grid(row=0, column=0, sticky="w")
        PrimaryButton(header, theme, "Сохранить", self._save, width=140).grid(row=0, column=1)

        body = ctk.CTkScrollableFrame(self, fg_color=theme["bg"],
                                      scrollbar_button_color=theme["scrollbar"],
                                      scrollbar_button_hover_color=theme["button_hover"])
        body.grid(row=1, column=0, sticky="nsew", padx=theme["padding"],
                  pady=(0, theme["padding"]))
        body.columnconfigure(0, weight=1)

        cfg = app.config
        telegram = cfg.get("telegram") or {}
        discord = cfg.get("discord") or {}
        settings = cfg.get("settings") or {}

        self._section(body, "Telegram", 0)
        self._row(body, 1, "api_id", "Число из my.telegram.org, без кавычек",
                  str(telegram.get("api_id") or ""))
        self._row(body, 2, "api_hash", "Строка из my.telegram.org; скрыта по умолчанию",
                  str(telegram.get("api_hash") or ""), secret=True)
        self._row(body, 3, "channel_url", "Ссылка на канал, @имя или пригласительная ссылка",
                  str(telegram.get("channel_url") or ""))

        self._section(body, "Discord", 4)
        self._row(body, 5, "webhook_url", "Полный URL вебхука; скрыт по умолчанию",
                  str(discord.get("webhook_url") or ""), secret=True)

        self._section(body, "Поведение", 6)
        row = 7
        for key, label, hint in NUMBER_FIELDS:
            self._row(body, row, key, f"{label} — {hint}", str(settings.get(key, "")))
            row += 1

        flag = Card(body, theme)
        flag.grid(row=row, column=0, sticky="ew", pady=theme["spacing"])
        flag.columnconfigure(0, weight=1)
        Caption(flag, theme, "mark_failed_as_processed — помечать неудачные сообщения "
                             "обработанными (одна попытка на сообщение)").grid(
            row=0, column=0, sticky="w", padx=theme["padding"], pady=(theme["spacing"], 0))
        self.flag = ctk.CTkCheckBox(
            flag, text="Помечать как обработанные", font=ui_font(theme, "small"),
            text_color=theme["text"], fg_color=theme["highlight"],
            hover_color=theme["button_hover"], border_color=theme["border"],
            checkmark_color="#111111")
        self.flag.grid(row=1, column=0, sticky="w", padx=theme["padding"],
                       pady=(0, theme["spacing"]))
        if settings.get("mark_failed_as_processed", True):
            self.flag.select()

        self.result = ctk.CTkLabel(self, text="", anchor="w",
                                   font=ui_font(theme, "small"),
                                   text_color=theme["text_dim"])
        self.result.grid(row=2, column=0, sticky="ew", padx=theme["padding"],
                         pady=(0, theme["spacing"]))

    # ------------------------------------------------------------------ layout
    def _section(self, parent, title, row):
        card = Card(parent, self.theme, height=44)
        card.grid(row=row, column=0, sticky="ew", pady=(self.theme["spacing"], 2))
        ctk.CTkLabel(card, text=title, font=ui_font(self.theme, "body", "bold"),
                     text_color=self.theme["highlight"], anchor="w").pack(
            fill="x", padx=self.theme["padding"], pady=6)

    def _row(self, parent, row, key, hint, value, secret=False):
        theme = self.theme
        card = Card(parent, theme)
        card.grid(row=row, column=0, sticky="ew", pady=4)
        card.columnconfigure(0, weight=1)
        ctk.CTkLabel(card, text=key, font=ui_font(theme, "small", "bold"),
                     text_color=theme["text"], anchor="w").grid(
            row=0, column=0, sticky="w", padx=theme["padding"], pady=(theme["spacing"], 0))
        Caption(card, theme, hint).grid(row=1, column=0, sticky="w", padx=theme["padding"])

        entry = ctk.CTkEntry(card, font=ui_font(theme, "body"),
                             fg_color=theme["input_bg"], border_color=theme["border"],
                             text_color=theme["text"],
                             placeholder_text_color=theme["text_dim"])
        entry.insert(0, value)
        if secret:
            entry.configure(show="•")
        entry.grid(row=2, column=0, sticky="ew", padx=(theme["padding"], 4),
                   pady=(2, theme["spacing"]))
        self._entries[key] = entry

        if secret:
            self._hidden[key] = True
            toggle = PrimaryButton(card, theme, "показать", kind="secondary", width=100,
                                   height=28,
                                   command=lambda k=key: self._toggle(k))
            toggle.grid(row=2, column=1, padx=(0, theme["padding"]),
                        pady=(2, theme["spacing"]))
            self._secret_entries[key] = entry
        return entry

    def _toggle(self, key):
        entry = self._secret_entries[key]
        self._hidden[key] = not self._hidden[key]
        entry.configure(show="•" if self._hidden[key] else "")

    # -------------------------------------------------------------------- save
    def collect(self):
        fields = {key: entry.get() for key, entry in self._entries.items()}
        fields["mark_failed_as_processed"] = bool(self.flag.get())
        return fields

    def _save(self):
        problems = self.app.save_settings(self.collect())
        if problems:
            self.result.configure(text="\n".join(problems), text_color=self.theme["error"])
        else:
            self.result.configure(text="Сохранено", text_color=self.theme["success"])
