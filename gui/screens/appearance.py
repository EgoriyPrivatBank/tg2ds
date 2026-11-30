"""Appearance: theme list with previews, hot reload, open themes folder."""

import customtkinter as ctk

from core.theme import contrast_ratio

from ..widgets import Caption, Card, PrimaryButton, SectionTitle, ui_font

PREVIEW_KEYS = ("bg", "bg_secondary", "accent", "highlight")


class AppearanceScreen(ctk.CTkFrame):
    def __init__(self, master, app):
        theme = app.theme
        super().__init__(master, fg_color=theme["bg"])
        self.app = app
        self.theme = theme
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=theme["padding"],
                    pady=(theme["padding"], theme["spacing"]))
        header.columnconfigure(0, weight=1)
        SectionTitle(header, theme, "Внешний вид").grid(row=0, column=0, sticky="w")
        PrimaryButton(header, theme, "Перезагрузить тему", app.reload_current_theme,
                      kind="secondary", width=180).grid(row=0, column=1, padx=4)
        PrimaryButton(header, theme, "Открыть папку тем", app.open_themes_folder,
                      kind="secondary", width=180).grid(row=0, column=2)

        Caption(self, theme, f"Папка тем: {app.themes_dir}").grid(
            row=1, column=0, sticky="w", padx=theme["padding"])

        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.grid(row=2, column=0, sticky="new", padx=theme["padding"], pady=theme["spacing"])
        for index in range(3):
            grid.columnconfigure(index, weight=1, uniform="themes")

        for index, name in enumerate(app.theme_store.names()):
            preview, warnings = app.theme_store.load(name)
            self._card(grid, name, preview, warnings, row=index // 3, column=index % 3)

    def _card(self, parent, name, preview, warnings, row, column):
        theme = self.theme
        card = Card(parent, theme)
        card.grid(row=row, column=column, sticky="nsew", padx=theme["spacing"] // 2,
                  pady=theme["spacing"] // 2)
        card.columnconfigure(0, weight=1)

        current = name == self.app.theme_name
        title = f"{name}  ✓" if current else name
        ctk.CTkLabel(card, text=title, font=ui_font(theme, "body", "bold"),
                     text_color=theme["highlight"] if current else theme["text"],
                     anchor="w").grid(row=0, column=0, sticky="w", padx=theme["padding"],
                                      pady=(theme["spacing"], 4))

        swatches = ctk.CTkFrame(card, fg_color="transparent")
        swatches.grid(row=1, column=0, sticky="w", padx=theme["padding"])
        for index, key in enumerate(PREVIEW_KEYS):
            ctk.CTkLabel(swatches, text="", width=36, height=22, corner_radius=4,
                         fg_color=preview[key]).grid(row=0, column=index, padx=(0, 6))

        ratio = contrast_ratio(preview["text"], preview["bg"])
        ctk.CTkLabel(card, text=f"контраст текста: {ratio}:1",
                     font=ui_font(theme, "small"), text_color=theme["text_dim"],
                     anchor="w").grid(row=2, column=0, sticky="w", padx=theme["padding"],
                                      pady=(4, 0))
        if warnings:
            ctk.CTkLabel(card, text=f"предупреждений: {len(warnings)}",
                         font=ui_font(theme, "small"), text_color=theme["warning"],
                         anchor="w").grid(row=3, column=0, sticky="w", padx=theme["padding"])

        PrimaryButton(card, theme, "Применить", kind="primary" if not current else "secondary",
                      command=lambda n=name: self.app.select_theme(n)).grid(
            row=4, column=0, sticky="ew", padx=theme["padding"],
            pady=(theme["spacing"], theme["spacing"]))
