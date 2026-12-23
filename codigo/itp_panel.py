from __future__ import annotations

import time
import tkinter as tk

from PIL import Image, ImageStat, ImageTk

import itp
import itp_explorer as ex
import itp_screen
import itp_tools
import memscan as m
import trainer_overlay as ov
from config import data_dir
from i18n import tr


def photos_dir():
    return data_dir() / "itp_salas2"


def lift(image):
    mean = ImageStat.Stat(image.convert("L")).mean[0]
    if mean >= 50:
        return image
    gamma = max(0.45, 0.45 + mean / 100)
    return image.point([round(255 * (i / 255) ** gamma) for i in range(256)] * len(image.getbands()))


class ItpPanel:
    def __init__(self, root, on_close=None):
        self.root, self.on_close = root, on_close
        itp.write_language()
        self.pid = self.hwnd = None
        self.powers = {key: False for key, _ in itp.POWERS}
        self.state: dict | None = None
        self.achievements = False
        self.tab, self.message, self.scroll, self.limit = "trucos", "", 0, 0
        self.stack: list = []
        self.thumbs: dict = {}
        self.art: dict = {}
        self.open = self._shown = self._closed = False
        self.offset = [0, 0]
        self._drag, self._moved, self._swipe = None, False, None
        self._tick_n, self._wait = 0, 0
        self.hover, self.hits, self.scale, self._drawn = None, [], 0.7, None
        self._pending = False

        win = self.win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        self.view = tk.Label(win, bd=0, highlightthickness=0, bg="#261712", cursor="hand2")
        self.view.pack()
        self.view.bind("<ButtonPress-1>", self._press)
        self.view.bind("<B1-Motion>", self._motion)
        self.view.bind("<ButtonRelease-1>", self._release)
        self.view.bind("<Motion>", lambda e: self._set_hover(self._at(e) if self.open else ("pill",)))
        self.view.bind("<Leave>", lambda _e: self._set_hover(None))
        self.view.bind("<MouseWheel>", lambda e: self.scroll_by(-e.delta // 2))
        self._redraw()
        win.update_idletasks()
        self._style()
        self.root.after(300, self._tick)

    def _tools_page(self) -> dict:
        top = self.stack[-1] if self.stack else ("groups",)
        kind = top[0]
        if kind == "confirm":
            _k, label, action, warning = top
            return {"title": tr(label), "back": True, "note": f"{tr(warning)} {tr('Antes guardo una copia de tu partida.')}",
                    "items": [(tr("Sí, hacerlo"), ("danger", action), True), (tr("No, cancelar"), ("tool_back",), False)]}
        if kind == "all":
            step = top[1]
            question, yes = itp_tools.ALL_ACHIEVEMENTS_STEPS[step]
            items = [(tr("No, mejor no"), ("tool_back",), False), (tr(yes), ("step", step), True)]
            if step == 1:
                items.reverse()
            return {"title": f"{tr('Todos los logros')} ({step + 1}/{len(itp_tools.ALL_ACHIEVEMENTS_STEPS)})",
                    "back": True, "note": tr(question), "items": items}
        if kind == "list":
            _k, label, entries = top
            entries = itp_tools.dynamic(entries, self.state) if isinstance(entries, str) else entries
            items = [(tr(text), ("entry", text, target, warning), warning is not None) for text, target, warning in entries]
            return {"title": tr(label), "back": True, "items": items,
                    "note": "" if items else tr("La lista está vacía. Entra a la partida y vuelve a abrirla.")}
        items = [(tr(title.split("  ", 1)[-1]), ("group", i), title.startswith("⚠"))
                 for i, (title, _entries) in enumerate(itp_tools.GROUPS)]
        items.append((tr("Todos los logros"), ("all",), True))
        return {"title": tr("Herramientas de desarrollador"), "back": False, "items": items}

    def _room_thumbs(self) -> dict:
        state = self.state or {}
        out = {}
        for room in state.get("rooms", []):
            path = photos_dir() / itp_screen.photo_name(state.get("map", ""), room)
            try:
                stamp = path.stat().st_mtime
                if self.thumbs.get(path.name, (None,))[0] != stamp:
                    with Image.open(path) as image:
                        self.thumbs[path.name] = (stamp, lift(image.convert("RGB")).resize(itp_screen.THUMB, Image.LANCZOS).convert("RGBA"))
                out[room] = self.thumbs[path.name][1]
            except (OSError, ValueError):
                continue
        return out

    def _load_art(self) -> dict:
        folder = data_dir() / "itp_arte"
        for key in itp_screen.ART:
            if key in self.art:
                continue
            try:
                with Image.open(folder / f"{key}.png") as image:
                    self.art[key] = image.convert("RGBA")
            except (OSError, ValueError, SyntaxError):
                continue
        return dict(self.art)

    def _state(self) -> dict:
        state = self.state or {}
        view = {"tab": self.tab, "hover": self.hover, "msg": self.message, "scroll": self.scroll,
                "powers": self.powers, "battery": state.get("battery", -1), "achievements": self.achievements,
                "art": self._load_art()}
        if self.tab == "salas":
            view["rooms"], view["thumbs"] = state.get("rooms", []), self._room_thumbs()
        if self.tab == "tools":
            view["tools"] = self._tools_page()
        return view

    def _later(self) -> None:
        if not self._pending:
            self._pending = True
            self.root.after(15, self._redraw)

    def _redraw(self) -> None:
        self._pending = False
        if self._closed:
            return
        if not self.open:
            key = ("pill", self.hover is not None)
        else:
            state = self._state()
            plain = {**state, "thumbs": sorted((r, id(i)) for r, i in state.get("thumbs", {}).items()),
                     "art": sorted(state.get("art", {}))}
            key = (repr(plain), self.scale)
        if key == self._drawn:
            return
        self._drawn = key
        if not self.open:
            image, self.hits = itp_screen.pill(self.hover is not None), []
        else:
            image, self.hits, self.limit = itp_screen.render(state)
            self.scroll = min(self.scroll, self.limit)
            image = image.resize((round(image.width * self.scale), round(image.height * self.scale)), Image.BILINEAR, reducing_gap=2.0)
        self._photo = ImageTk.PhotoImage(image)
        self.view.configure(image=self._photo)

    def _fit(self) -> None:
        if self.hwnd:
            _left, top, _right, bottom = ov.window_rect(self.hwnd)
            self.scale = round(max(0.55, min(0.95, 0.55 * (bottom - top) / itp_screen.H)), 2)

    def _set_panel(self, open_: bool) -> None:
        self.open, self.hover = open_, None
        if open_:
            self._fit()
        self._redraw()
        self._place()

    def _at(self, e):
        for (x0, y0, x1, y1), action in reversed(self.hits):
            if self.open and x0 <= e.x / self.scale <= x1 and y0 <= e.y / self.scale <= y1:
                return action
        return None

    def _set_hover(self, action) -> None:
        if action != self.hover:
            self.hover = action
            self._later()

    def scroll_by(self, amount: int) -> None:
        scroll = max(0, min(self.scroll + amount, self.limit))
        if self.open and scroll != self.scroll:
            self.scroll, self.hover = scroll, None
            self._later()

    def _press(self, e):
        self._drag, self._moved = (e.x_root, e.y_root, *self.offset), False
        inside = self.open and self.limit and e.y / self.scale >= itp_screen.VIEWPORT[0]
        self._swipe = (e.y_root, self.scroll) if inside else None

    def _motion(self, e):
        x, y, ox, oy = self._drag
        if abs(e.x_root - x) + abs(e.y_root - y) > 4:
            self._moved = True
            if self._swipe:
                start, scroll = self._swipe
                self.scroll_by(round(scroll - (e.y_root - start) / self.scale) - self.scroll)
                return
            self.offset = [ox + e.x_root - x, oy + e.y_root - y]
            self._place()

    def _release(self, e):
        if self._moved:
            return
        if not self.open:
            self._set_panel(True)
            return
        action = self._at(e)
        if action:
            self.act(action)

    def say(self, text: str) -> None:
        self.message = tr(text)
        self._redraw()

    def _send(self, powers: dict, action: str = "", achievements: bool | None = None) -> bool:
        if not self.state:
            self.say("El juego no contesta. Si acabas de instalar, ciérralo y ábrelo otra vez.")
            return False
        try:
            itp.send(powers, action, achievements=achievements)
        except OSError as e:
            self.say(str(e))
            return False
        self._wait = 4
        return True

    def _open_page(self, page: tuple) -> None:
        self.stack.append(page)
        self.scroll = 0

    def _back(self) -> None:
        if self.stack:
            self.stack.pop()
        self.scroll = 0

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "close":
            self.close()
            return
        if kind == "min":
            self._set_panel(False)
            return
        if kind == "tab":
            self.tab, self.scroll, self.stack, self.message = args[0], 0, [], ""
        elif kind == "power":
            wanted = {**self.powers, args[0]: not self.powers[args[0]]}
            if self._send(wanted):
                self.powers = wanted
        elif kind == "achievements":
            if self._send(self.powers, achievements=not self.achievements):
                self.achievements = not self.achievements
        elif kind == "act":
            self._send(self.powers, args[0])
        elif kind == "room":
            self._send(self.powers, f"sala|{args[0]}")
        elif kind == "stars":
            self.tab, self.scroll = "tools", 0
            self.stack = [("confirm", tr("Conseguir las 3 estrellas"), "estrellas", tr(itp_tools.STARS))]
        elif kind == "explorer":
            try:
                ex.send("menu")
            except OSError as e:
                self.say(str(e))
        elif kind == "group":
            title, entries = itp_tools.GROUPS[args[0]]
            self._open_page(("list", title.split("  ", 1)[-1], entries))
        elif kind == "entry":
            text, target, warning = args
            if isinstance(target, list):
                self._open_page(("list", text, target))
            elif target.startswith("@"):
                self._open_page(("list", text, target))
            elif warning:
                self._open_page(("confirm", text, target, warning))
            else:
                self._send(self.powers, target)
        elif kind == "all":
            self._open_page(("all", 0))
        elif kind == "step":
            if args[0] + 1 < len(itp_tools.ALL_ACHIEVEMENTS_STEPS):
                self.stack[-1] = ("all", args[0] + 1)
                self.scroll = 0
            else:
                self._dangerous(itp_tools.ALL_ACHIEVEMENTS)
        elif kind == "danger":
            self._dangerous(args[0])
        elif kind == "tool_back":
            self._back()
        self._redraw()

    def _dangerous(self, action: str) -> None:
        try:
            itp.backup_save()
        except itp.ItpError as e:
            self.say(str(e))
            return
        self._send(self.powers, action)
        self._back()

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

    def _style(self) -> None:
        self._own = ov.U.GetAncestor(self.win.winfo_id(), 2)
        style = ov.U.GetWindowLongPtrW(self._own, ov.GWL_EXSTYLE)
        ov.U.SetWindowLongPtrW(self._own, ov.GWL_EXSTYLE, style | ov.WS_EX_NOACTIVATE | ov.WS_EX_TOOLWINDOW)

    def _place(self) -> None:
        if not self.hwnd:
            return
        self.win.update_idletasks()
        x, y = ov.compute_position(ov.window_rect(self.hwnd), tuple(self.offset))
        ov.U.SetWindowPos(self._own, ov.HWND_TOPMOST, x, y, 0, 0, ov.SWP_NOSIZE | ov.SWP_NOACTIVATE)

    def _refresh(self) -> None:
        if self._wait > 0:
            self._wait -= 1
            return
        state = self.state = itp.read_state()
        if state is None:
            self.message = tr("El juego no contesta. Si acabas de instalar, ciérralo y ábrelo otra vez.")
            return
        self.powers, self.achievements = state["powers"], state["achievements_on"]
        self.message = state["message"]

    def _tick(self) -> None:
        if self._closed:
            return
        self._tick_n += 1
        try:
            if self._tick_n % 5 == 1:
                self.pid = m.find_pid(itp.PROCESS)
                if not self.pid:
                    self.hwnd = None
                self._refresh()
            if self.pid and (not self.hwnd or not ov.U.IsWindowVisible(self.hwnd)):
                self.hwnd = ov.game_window(self.pid)
            fg = ov.U.GetForegroundWindow()
            if self.hwnd and ((fg == self.hwnd and not ov.U.IsIconic(self.hwnd)) or fg == self._own):
                self._place()
                if not self._shown:
                    self.win.deiconify()
                    self.win.attributes("-topmost", True)
                    self._place()
                    self._shown = True
            elif self._shown:
                self.win.withdraw()
                self._shown = False
            self._redraw()
        except Exception as e:
            self.message = f"Error: {e}"
        self.root.after(200, self._tick)
