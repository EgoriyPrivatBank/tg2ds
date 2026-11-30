"""Modal login dialog: phone, confirmation code and 2FA password."""

import customtkinter as ctk

from .widgets import Caption, PrimaryButton, ui_font

TITLES = {
    "phone": "Шаг 1: номер телефона",
    "code": "Шаг 2: код подтверждения",
    "password": "Шаг 3: пароль 2FA",
}


class LoginDialog(ctk.CTkToplevel):
    def __init__(self, master, theme, request):
        super().__init__(master)
        self.theme = theme
        self.request = request
        self.future = request.future

        self.title("Вход в Telegram")
        self.configure(fg_color=theme["bg"])
        self.resizable(False, False)
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        frame = ctk.CTkFrame(self, fg_color=theme["bg_secondary"],
                             corner_radius=theme["panel_radius"],
                             border_width=theme["border_width"],
                             border_color=theme["border"])
        frame.pack(fill="both", expand=True, padx=theme["padding"], pady=theme["padding"])

        ctk.CTkLabel(frame, text=TITLES.get(request.kind, "Вход в Telegram"),
                     font=ui_font(theme, "body", "bold"), text_color=theme["text"],
                     anchor="w").pack(fill="x", padx=theme["padding"],
                                      pady=(theme["padding"], 4))
        Caption(frame, theme, request.prompt).pack(fill="x", padx=theme["padding"])

        self.entry = ctk.CTkEntry(frame, width=320, font=ui_font(theme, "body"),
                                  fg_color=theme["input_bg"], border_color=theme["border"],
                                  text_color=theme["text"],
                                  placeholder_text_color=theme["text_dim"])
        if request.kind == "password":
            self.entry.configure(show="•")
        self.entry.pack(fill="x", padx=theme["padding"], pady=theme["spacing"])
        self.entry.focus_set()

        self.error = ctk.CTkLabel(frame, text="", font=ui_font(theme, "small"),
                                  text_color=theme["error"], anchor="w")
        self.error.pack(fill="x", padx=theme["padding"])

        buttons = ctk.CTkFrame(frame, fg_color="transparent")
        buttons.pack(fill="x", padx=theme["padding"], pady=(theme["spacing"], theme["padding"]))
        PrimaryButton(buttons, theme, "Отмена", self._cancel, kind="secondary",
                      width=120).pack(side="right", padx=4)
        PrimaryButton(buttons, theme, "Продолжить", self._submit, width=140).pack(side="right")

        self.bind("<Return>", lambda _event: self._submit())
        self.bind("<Escape>", lambda _event: self._cancel())
        self.after(50, self._center)

    def _center(self):
        try:
            self.update_idletasks()
            parent = self.master
            x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 3
            self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
            self.grab_set()
        except Exception:
            pass

    def _submit(self):
        value = self.entry.get().strip()
        if not value:
            self.error.configure(text="Поле не может быть пустым")
            return
        if not self.future.done():
            self.future.set_result(value)
        self.destroy()

    def _cancel(self):
        if not self.future.done():
            self.future.set_result(None)
        self.destroy()
