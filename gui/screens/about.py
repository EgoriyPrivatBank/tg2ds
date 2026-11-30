"""About: version, repository link, license."""

import webbrowser

import customtkinter as ctk

from ..widgets import Caption, Card, PrimaryButton, SectionTitle, ui_font

REPO_URL = "https://github.com/EgoriyPrivatBank/tg2ds"


class AboutScreen(ctk.CTkFrame):
    def __init__(self, master, app):
        theme = app.theme
        super().__init__(master, fg_color=theme["bg"])
        self.app = app
        self.columnconfigure(0, weight=1)

        SectionTitle(self, theme, "О программе").grid(
            row=0, column=0, sticky="w", padx=theme["padding"],
            pady=(theme["padding"], theme["spacing"]))

        card = Card(self, theme)
        card.grid(row=1, column=0, sticky="ew", padx=theme["padding"], pady=theme["spacing"])
        card.columnconfigure(0, weight=1)

        ctk.CTkLabel(card, text=f"tg2ds {app.version}", font=ui_font(theme, "title", "bold"),
                     text_color=theme["highlight"], anchor="w").grid(
            row=0, column=0, sticky="w", padx=theme["padding"], pady=(theme["padding"], 4))
        Caption(card, theme, "Пересылка медиа из Telegram в Discord").grid(
            row=1, column=0, sticky="w", padx=theme["padding"])
        Caption(card, theme, f"Версия Python: {app.python_version}").grid(
            row=2, column=0, sticky="w", padx=theme["padding"])
        Caption(card, theme, "Лицензия MIT").grid(
            row=3, column=0, sticky="w", padx=theme["padding"])

        PrimaryButton(card, theme, REPO_URL, kind="secondary",
                      command=lambda: webbrowser.open(REPO_URL)).grid(
            row=4, column=0, sticky="w", padx=theme["padding"],
            pady=(theme["spacing"], theme["padding"]))
