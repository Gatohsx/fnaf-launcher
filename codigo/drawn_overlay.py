from __future__ import annotations

import tkinter as tk
from pathlib import Path

from PIL import Image, ImageTk

import i18n
import trainer_overlay as ov


class DrawnOverlay:
    def __init__(self, root, screen, zoom_file: Path, on_close=None):
        self.root, self.screen, self.zoom_file, self.on_close = root, screen, zoom_file, on_close
        self.hwnd = None
        self.open = self._shown = self._closed = False
        self.offset = [0, 0]
        self._drag, self._moved = None, False
        self.message = self.notice = ""
        self._notice_job = None
        self.hover = None
        self.hits: list = []
        self.scale, self.zoom = 1.0, self._load_zoom()
        self._drawn = None

        win = self.win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        view = self.view = tk.Label(win, bd=0, highlightthickness=0, bg="#000000", cursor="hand2")
        view.pack()
        view.bind("<ButtonPress-1>", self._press)
        view.bind("<B1-Motion>", self._motion)
        view.bind("<ButtonRelease-1>", self._release)
        view.bind("<Button-3>", self._right)
        view.bind("<MouseWheel>", self._wheel)
        view.bind("<Motion>", self._hover)
        view.bind("<Leave>", lambda _e: self._set_hover(None))

    def _start(self) -> None:
        self._redraw()
        self.win.update_idletasks()
        self._own = ov.U.GetAncestor(self.win.winfo_id(), 2)
        style = ov.U.GetWindowLongPtrW(self._own, ov.GWL_EXSTYLE)
        ov.U.SetWindowLongPtrW(self._own, ov.GWL_EXSTYLE, style | ov.WS_EX_NOACTIVATE | ov.WS_EX_TOOLWINDOW)

    def _state(self) -> dict:
        raise NotImplementedError

    def _redraw(self) -> None:
        if self._closed:
            return
        state = self._state()
        key = (self.open, self.scale, repr(state) if self.open else (self.hover, self.notice), i18n.language())
        if key == self._drawn:
            return
        self._drawn = key
        if self.open:
            image, self.hits = self.screen.render(state)
        else:
            image, self.hits = self.screen.pill(state), []
        if self.scale != 1.0:
            image = image.resize((round(image.width * self.scale), round(image.height * self.scale)), Image.LANCZOS)
        self._photo = ImageTk.PhotoImage(image, master=self.win)
        self.view.configure(image=self._photo)

    def say(self, text: str) -> None:
        self.message = str(text)
        self._redraw()

    def show_notice(self, text: str, ms: int = 6000) -> None:
        if self._notice_job:
            self.root.after_cancel(self._notice_job)
        self.notice = text
        self._notice_job = self.root.after(ms, self.hide_notice)
        self._redraw()

    def hide_notice(self) -> None:
        self._notice_job = None
        self.notice = ""
        self._redraw()

    def _load_zoom(self) -> float:
        try:
            return max(0.7, min(1.6, float(self.zoom_file.read_text(encoding="utf-8"))))
        except (OSError, ValueError):
            return 1.0

    def change_zoom(self, delta: float) -> None:
        self.zoom = round(max(0.7, min(1.6, self.zoom + delta)), 2)
        try:
            self.zoom_file.parent.mkdir(parents=True, exist_ok=True)
            self.zoom_file.write_text(str(self.zoom), encoding="utf-8")
        except OSError:
            pass
        self._fit()
        self._redraw()
        self._place()

    def _fit(self) -> None:
        if not self.hwnd:
            return
        left, top, right, bottom = ov.window_rect(self.hwnd)
        width, height = self.screen.SIZE
        fit = min(0.40 * (right - left) / width, 0.55 * (bottom - top) / height)
        self.scale = round(min(1.6, max(0.55, fit) * self.zoom), 2)

    def _set_panel(self, open_: bool) -> None:
        self.open, self.hover = open_, None
        if open_:
            self._fit()
            self._opened()
        self._redraw()
        self._place()

    def _opened(self) -> None:
        pass

    def act(self, action: tuple) -> None:
        raise NotImplementedError

    def right_click(self, action: tuple) -> None:
        pass

    def wheel(self, action: tuple | None, step: int) -> None:
        pass

    def _at(self, e):
        return self.screen.hit(self.hits, e.x / self.scale, e.y / self.scale) if self.open else None

    def _set_hover(self, action) -> None:
        if action != self.hover:
            self.hover = action
            self._redraw()

    def _hover(self, e) -> None:
        self._set_hover(self._at(e) if self.open else ("pill",))

    def _press(self, e) -> None:
        self._drag, self._moved = (e.x_root, e.y_root, *self.offset), False

    def _motion(self, e) -> None:
        if not self._drag:
            return
        x, y, ox, oy = self._drag
        if abs(e.x_root - x) + abs(e.y_root - y) > 6:
            self._moved = True
        if self._moved:
            self.offset = [ox + e.x_root - x, oy + e.y_root - y]
            self._place()

    def _release(self, e) -> None:
        drag, self._drag = self._drag, None
        if not drag or self._moved:
            return
        if not self.open:
            self._set_panel(True)
            return
        action = self._at(e)
        if not action:
            return
        if action[0] == "close":
            self.close()
            return
        if action[0] == "min":
            self._set_panel(False)
            return
        if action[0] == "zoom":
            self.change_zoom(action[1])
        else:
            self.act(action)
        self._redraw()

    def _right(self, e) -> None:
        action = self._at(e)
        if action:
            self.right_click(action)
            self._redraw()

    def _wheel(self, e) -> None:
        self.wheel(self._at(e), 1 if e.delta > 0 else -1)
        self._redraw()

    def _place(self) -> None:
        if not self.hwnd:
            return
        self.win.update_idletasks()
        x, y = ov.compute_position(ov.window_rect(self.hwnd), tuple(self.offset))
        ov.U.SetWindowPos(self._own, ov.HWND_TOPMOST, x, y, 0, 0, ov.SWP_NOSIZE | ov.SWP_NOACTIVATE)

    def _follow(self, pid: int | None) -> None:
        if pid and (not self.hwnd or not ov.U.IsWindowVisible(self.hwnd)):
            self.hwnd = ov.game_window(pid)
        front = ov.U.GetForegroundWindow()
        in_game = bool(self.hwnd) and front == self.hwnd and not ov.U.IsIconic(self.hwnd)
        if self.hwnd and (in_game or front == self._own):
            if not self._shown:
                self._fit()
                self._redraw()
                self.win.deiconify()
                self.win.attributes("-topmost", True)
                self._shown = True
            self._place()
        elif self._shown:
            self.win.withdraw()
            self._shown = False

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        if self.on_close:
            self.on_close()
