"""CustomTkinter widgets shared by the screens. All colours come from the theme."""

import tkinter as tk

import customtkinter as ctk


def ui_font(theme, kind="body", weight="normal"):
    sizes = {
        "body": theme["font_size"],
        "small": theme["font_size_small"],
        "title": theme["font_size_title"],
        "button": theme["font_size"],
        "mono": theme["font_size_small"] + 1,
    }
    family = "Consolas" if kind == "mono" else theme["font_family"]
    return ctk.CTkFont(family=family, size=sizes.get(kind, theme["font_size"]),
                       weight=weight)


class Card(ctk.CTkFrame):
    """Rounded panel with an optional border."""

    def __init__(self, master, theme, **kwargs):
        kwargs.setdefault("fg_color", theme["bg_secondary"])
        kwargs.setdefault("corner_radius", theme["panel_radius"])
        kwargs.setdefault("border_width", theme["border_width"])
        kwargs.setdefault("border_color", theme["border"])
        super().__init__(master, **kwargs)
        self.theme = theme


class SectionTitle(ctk.CTkLabel):
    def __init__(self, master, theme, text, kind="title"):
        super().__init__(master, text=text, font=ui_font(theme, kind, "bold"),
                         text_color=theme["text"], anchor="w")


class Caption(ctk.CTkLabel):
    def __init__(self, master, theme, text, **kwargs):
        kwargs.setdefault("font", ui_font(theme, "small"))
        kwargs.setdefault("text_color", theme["text_dim"])
        kwargs.setdefault("anchor", "w")
        super().__init__(master, text=text, **kwargs)


class PrimaryButton(ctk.CTkButton):
    def __init__(self, master, theme, text, command=None, kind="primary", **kwargs):
        palette = {
            "primary": (theme["highlight"], theme["button_hover"], "#111111"),
            "secondary": (theme["button_bg"], theme["button_hover"], theme["text"]),
            "danger": (theme["error"], theme["error"], "#ffffff"),
        }
        fg, hover, text_color = palette.get(kind, palette["secondary"])
        kwargs.setdefault("corner_radius", theme["button_radius"])
        kwargs.setdefault("height", 36)
        super().__init__(master, text=text, command=command, fg_color=fg, hover_color=hover,
                         text_color=text_color, text_color_disabled=theme["text_dim"],
                         font=ui_font(theme, "button", "bold"),
                         border_width=theme["border_width"], border_color=theme["border"],
                         **kwargs)


class StatTile(Card):
    """Counter card: caption + big number in an accent colour."""

    def __init__(self, master, theme, caption, value, color):
        super().__init__(master, theme, height=84)
        self.grid_propagate(False)
        self.columnconfigure(0, weight=1)
        Caption(self, theme, caption).grid(row=0, column=0, sticky="w",
                                           padx=theme["padding"], pady=(theme["spacing"], 0))
        self._value = ctk.CTkLabel(self, text=str(value), font=ui_font(theme, "title", "bold"),
                                   text_color=color, anchor="w")
        self._value.grid(row=1, column=0, sticky="w", padx=theme["padding"],
                         pady=(0, theme["spacing"]))

    def set_value(self, value):
        self._value.configure(text=str(value))


class StatusDot(tk.Canvas):
    """Small circle whose colour reflects the bot state."""

    def __init__(self, master, theme, color, size=14):
        super().__init__(master, width=size, height=size, highlightthickness=0,
                         bg=theme["bg_secondary"])
        self._size = size
        self._item = self.create_oval(2, 2, size - 2, size - 2, fill=color, outline=color)

    def set_color(self, color):
        self.itemconfigure(self._item, fill=color, outline=color)


class NavIcon(tk.Canvas):
    """Tiny vector icon drawn with canvas primitives (no external assets)."""

    def __init__(self, master, theme, kind, size=18, bg=None):
        background = bg or theme["bg"]
        super().__init__(master, width=size, height=size, highlightthickness=0, bg=background)
        color = theme["text_dim"]
        self._draw(kind, size, color)

    def _draw(self, kind, size, color):
        s = size
        if kind == "home":
            self.create_polygon(2, s * 0.45, s / 2, 2, s - 2, s * 0.45, outline=color,
                                fill="", width=2)
            self.create_rectangle(s * 0.25, s * 0.45, s * 0.75, s - 2, outline=color, width=2)
        elif kind == "log":
            for index, y in enumerate((s * 0.25, s * 0.5, s * 0.75)):
                width = 2 if index < 2 else 1
                self.create_line(2, y, s - 2, y, fill=color, width=width)
        elif kind == "settings":
            self.create_line(2, s * 0.3, s - 2, s * 0.3, fill=color, width=2)
            self.create_line(2, s * 0.7, s - 2, s * 0.7, fill=color, width=2)
            self.create_oval(s * 0.2, s * 0.18, s * 0.42, s * 0.42, outline=color, width=2)
            self.create_oval(s * 0.58, s * 0.58, s * 0.8, s * 0.82, outline=color, width=2)
        elif kind == "appearance":
            self.create_oval(2, 2, s - 2, s - 2, outline=color, width=2)
            self.create_arc(2, 2, s - 2, s - 2, start=90, extent=180, fill=color, outline=color)
        else:  # about
            self.create_oval(2, 2, s - 2, s - 2, outline=color, width=2)
            self.create_line(s / 2, s * 0.45, s / 2, s * 0.72, fill=color, width=2)
            self.create_line(s / 2, s * 0.3, s / 2, s * 0.34, fill=color, width=2)
