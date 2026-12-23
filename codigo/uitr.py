from __future__ import annotations

from tkinter import messagebox as _messagebox

import customtkinter as _ctk

from i18n import tr


def __getattr__(name):
    return getattr(_ctk, name)


def _translated(kwargs: dict) -> dict:
    for key in ("text", "placeholder_text"):
        if isinstance(kwargs.get(key), str):
            kwargs[key] = tr(kwargs[key])
    return kwargs


def _wrap(base):
    class Translated(base):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **_translated(kwargs))

        def configure(self, *args, **kwargs):
            return super().configure(*args, **_translated(kwargs))

    Translated.__name__ = base.__name__
    return Translated


CTkLabel = _wrap(_ctk.CTkLabel)
CTkButton = _wrap(_ctk.CTkButton)
CTkSwitch = _wrap(_ctk.CTkSwitch)
CTkEntry = _wrap(_ctk.CTkEntry)


class messagebox:
    @staticmethod
    def showinfo(title, message, **kw):
        return _messagebox.showinfo(tr(title), tr(message), **kw)

    @staticmethod
    def showerror(title, message, **kw):
        return _messagebox.showerror(tr(title), tr(message), **kw)

    @staticmethod
    def askyesno(title, message, **kw):
        return _messagebox.askyesno(tr(title), tr(message), **kw)
