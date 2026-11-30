"""Live log: coloured levels, level filter, clear and copy."""

import datetime
import tkinter as tk

import customtkinter as ctk

from core.events import LogLine

from ..widgets import Card, PrimaryButton, SectionTitle, ui_font

FILTERS = ("Все", "INFO", "WARNING", "ERROR")


class LogScreen(ctk.CTkFrame):
    def __init__(self, master, app):
        theme = app.theme
        super().__init__(master, fg_color=theme["bg"])
        self.app = app
        self.theme = theme
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._lines = []          # [(level, text)]
        self._filter = "Все"

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=theme["padding"],
                    pady=(theme["padding"], theme["spacing"]))
        header.columnconfigure(1, weight=1)
        SectionTitle(header, theme, "Лог").grid(row=0, column=0, sticky="w")

        self.filter = ctk.CTkSegmentedButton(
            header, values=list(FILTERS), command=self._on_filter,
            font=ui_font(theme, "small"), fg_color=theme["button_bg"],
            selected_color=theme["highlight"], selected_hover_color=theme["button_hover"],
            unselected_color=theme["button_bg"], unselected_hover_color=theme["button_hover"],
            text_color=theme["text"])
        self.filter.grid(row=0, column=1, sticky="e", padx=theme["spacing"])
        self.filter.set("Все")

        actions = ctk.CTkFrame(header, fg_color="transparent")
        actions.grid(row=0, column=2, sticky="e")
        PrimaryButton(actions, theme, "Копировать", self._copy, kind="secondary",
                      width=110).pack(side="left", padx=4)
        PrimaryButton(actions, theme, "Очистить", self._clear, kind="secondary",
                      width=110).pack(side="left", padx=4)

        panel = Card(self, theme)
        panel.grid(row=1, column=0, sticky="nsew", padx=theme["padding"],
                   pady=(0, theme["padding"]))
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(0, weight=1)

        self.text = tk.Text(panel, wrap="word", relief="flat", borderwidth=0,
                            bg=theme["bg_secondary"], fg=theme["text"],
                            insertbackground=theme["text"],
                            font=("Consolas", theme["font_size_small"] + 1),
                            padx=theme["padding"], pady=theme["spacing"],
                            state="disabled")
        scrollbar = ctk.CTkScrollbar(panel, command=self.text.yview,
                                     button_color=theme["scrollbar"],
                                     button_hover_color=theme["button_hover"])
        self.text.configure(yscrollcommand=scrollbar.set)
        scrollbar.grid(row=0, column=1, sticky="ns", pady=theme["spacing"],
                       padx=(0, theme["spacing"]))
        self.text.grid(row=0, column=0, sticky="nsew", padx=(theme["spacing"], 0),
                       pady=theme["spacing"])

        self.text.tag_configure("INFO", foreground=theme["log_info"])
        self.text.tag_configure("WARNING", foreground=theme["log_warning"])
        self.text.tag_configure("ERROR", foreground=theme["log_error"])

        for level, text in self.app.log.history():
            self._lines.append((level, text))
        self._render()

    # ------------------------------------------------------------------ lines
    def _passes(self, level):
        return self._filter == "Все" or level == self._filter

    def _insert(self, level, text):
        stamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.text.configure(state="normal")
        self.text.insert("end", f"{stamp}  {level:<7}  {text}\n", level)
        self.text.see("end")
        self.text.configure(state="disabled")

    def _render(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")
        for level, text in self._lines:
            if self._passes(level):
                self._insert(level, text)

    def _on_filter(self, value):
        self._filter = value
        self._render()

    def _clear(self):
        self._lines.clear()
        self._render()

    def _copy(self):
        text = "\n".join(line for level, line in self._lines if self._passes(level))
        self.clipboard_clear()
        self.clipboard_append(text)
        self.app.show_toast("Лог скопирован в буфер обмена")

    def on_event(self, event):
        if isinstance(event, LogLine):
            self._lines.append((event.level, event.text))
            if self._passes(event.level):
                self._insert(event.level, event.text)
