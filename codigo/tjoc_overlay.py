from __future__ import annotations

import sys
import time
import tkinter as tk
from pathlib import Path

import memscan as m
import tga
import tjoc
import tjoc_esp
import tjoc_screen
from candy2_overlay import FOLDER, Candy2Overlay, load_keys

ZOOM, KEYS_FILE = FOLDER / "tjoc_tamano.txt", FOLDER / "tjoc_teclas.json"
SWITCHES = (("safe", "Invencible"), ("freeze", "Congelar a todos"), ("light", "Luz infinita"), ("torch", "Linterna infinita"),
            ("cams", "Cámaras infinitas"), ("skip", "Saltar el chat"), ("esp", "Ver a través de las paredes"), ("talk", "Avisos del trainer"))
ORDERS = (("tip", "Dame un consejo"), ("hour", "Pasar 1 hora"), ("win", "Casi ganar"), ("fuse", "Dame un fusible"))
PANEL_KEY = "F6"
ACTIONS = (("panel", "Abrir el panel y soltar el ratón"),) + SWITCHES + ORDERS
DEV_ACTIONS = ACTIONS + (("room", "Ir a la parcela"), ("leave", "Salir de la parcela"), ("here", "Traer al elegido"), ("next", "Siguiente animación"), ("pc", "Traer el monitor aquí"))
SAID = {"safe": "Invencible: Foxy no llega, las magdalenas no muerden y la luz no se va.", "freeze": "Congelados: nadie cambia de sitio.",
        "light": "La luz ya no se acaba, así que no viene el del apagón.", "esp": "Ahora los ves a todos, aunque haya paredes. La flecha dice a qué lado está.",
        "talk": "Te avisaré con subtítulos de lo que pase en la noche.", "skip": "El chat se salta la próxima vez que empiece la noche."}
MESSAGE_SECONDS = 9
FRAME = 16
CALLS = {"tip": "tip", "hour": "next_hour", "win": "almost_win", "fuse": "fuse", "room": "go_room", "leave": "leave_room", "pc": "bring_pc", "erase": "erase_last",
         "clear": "erase_all", "walls": "wall", "drop": "drop", "drop_all": "drop_all"}


def art_folder() -> Path | None:
    here = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    path = here / "FNAF GAMES FILES" / "TJOC FILES" / "renders"
    return path if tga.dev() and path.is_dir() else None


class TjocOverlay(Candy2Overlay):
    logic, screen_module, zoom_file, actions, name = tjoc, tjoc_screen, ZOOM, ACTIONS, "The Joy of Creation"

    def __init__(self, root, on_close=None):
        self._said, self.tab, self.top, self.typing, self.entry = 0.0, "bring", 0, False, None
        self.color = tjoc_screen.COLORS[1]
        self.powers = {k: k == "talk" for k, _l in SWITCHES}
        self.dev = tga.dev()
        self.actions = DEV_ACTIONS if self.dev else ACTIONS
        self.esp = tjoc_esp.Esp(root)
        tjoc_screen.load_art(art_folder())
        super().__init__(root, on_close)
        self._make_entry()
        self.root.after(FRAME, self._paint)

    def _paint(self) -> None:
        if self._closed:
            return
        game = self.game
        try:
            if self.powers["esp"] and self._shown and self.hwnd and game and game.targets:
                raw, items = game.eyes()
                self.esp.draw(self.hwnd, tjoc_esp.camera(raw), items)
            else:
                self.esp.hide()
        except Exception:
            self.esp.hide()
        self.root.after(FRAME, self._paint)

    def _make_entry(self) -> None:
        self.words = tk.StringVar(self.win)
        self.entry = tk.Entry(self.win, textvariable=self.words, bd=0, highlightthickness=0, bg="#060607", insertbackground="#ffffff", insertwidth=8)
        self.entry.bind("<Button-1>", self._focus)
        self.entry.bind("<Return>", self._enter)
        self.entry.bind("<Escape>", self._leave_entry)
        self.words.trace_add("write", lambda *_a: self._typed())
        self._place_entry()

    def _focus(self, _event=None) -> None:
        self.typing = True
        self.win.focus_force()
        self.entry.focus_force()
        self._redraw()

    def _leave_entry(self, _event=None) -> str:
        self.typing = False
        if self.hwnd:
            import trainer_overlay as ov
            ov.U.SetForegroundWindow(self.hwnd)
        self._redraw()
        return "break"

    def _typed(self) -> None:
        if self.game and self.words.get():
            self.game.typed(self.words.get())
        elif self.game and self.game.lines and not self.game.fresh:
            self.game.typed("")
        elif not self.game:
            self.say("Abre The Joy of Creation.")

    def _enter(self, _event=None) -> str:
        text = self.words.get()
        if self.game and text:
            self.game.do(self.game.end_line, text)
            self._quiet_clear()
        return "break"

    def _quiet_clear(self) -> None:
        game, self.game = self.game, None
        try:
            said = self.message
            self.words.set("")
            self.message = said
        finally:
            self.game = game

    def _place_entry(self) -> None:
        if not self.entry:
            return
        if self.open and self.section == "chat":
            x0, y0, x1, y1 = (round(v * self.scale) for v in tjoc_screen.ENTRY)
            self.entry.configure(font=("Consolas", -round(22 * self.scale), "bold"), fg=self.color)
            self.entry.place(x=x0, y=y0, width=x1 - x0, height=y1 - y0)
        else:
            self.entry.place_forget()
            if self.typing:
                self._leave_entry()

    def say(self, text) -> None:
        self._said = time.monotonic()
        super().say(text)

    def _load_keys(self) -> dict:
        return load_keys(KEYS_FILE, self.actions) if KEYS_FILE.is_file() else {"panel": PANEL_KEY}

    def _keys_path(self) -> Path:
        return KEYS_FILE

    def read_keys(self, listening: bool) -> None:
        super().read_keys(listening and not self.typing)

    def _attach(self) -> None:
        if self.game and self.game.alive():
            return
        if self.game:
            self.game.stop()
        self.pid = self.game = self.hwnd = None
        pid = m.find_pid(tjoc.PROCESS)
        if pid:
            self.pid, self.game = pid, tjoc.Game(pid)
            self.game.powers.update(self.powers)
            self.game.want_mouse = self.open

    def _set_panel(self, open_: bool) -> None:
        super()._set_panel(open_)
        if self.game:
            self.game.want_mouse = open_

    def _where(self) -> str:
        return "Entra en la oficina (CONTINUE)." if self.game else "Abre The Joy of Creation."

    def _redraw(self) -> None:
        super()._redraw()
        self._place_entry()

    def _state(self) -> dict:
        g = self.game
        if g and g.news:
            self.message, g.news, self._said = g.news, "", time.monotonic()
        if self.message and time.monotonic() - self._said > MESSAGE_SECONDS:
            self.message = ""
        dolls = list(g.dolls) if g else []
        sel = max(0, min(g.sel, len(dolls) - 1)) if dolls else -1
        doll = dolls[sel] if dolls else {}
        return {"hover": self.hover, "message": self.message, "section": self.section, "waiting": self.waiting, "keys": dict(self.keys), "actions": self.actions, "dev": self.dev,
                "online": bool(g), "busy": bool(g and g.busy), "status": g.status if g else None, "where": self._where(), "switches": SWITCHES, "orders": ORDERS,
                "powers": dict(self.powers), "in_room": bool(g and g.in_room), "tab": self.tab, "top": self.top, "color": self.color, "typing": self.typing,
                "dolls": [d["name"] for d in dolls], "sel": sel, "clips": list(tjoc.CLIPS.get(doll.get("bones"), ())), "clip": doll.get("clip", ""),
                "rate": doll.get("rate"), "lamp": g.level if g else 2, "walls": bool(g and g.walls)}

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "section":
            self.section, self.message, self.waiting, self.top = args[0], "", None, 0
        elif kind == "tab":
            self.tab, self.top = args[0], 0
        elif kind == "scroll":
            self._scroll(args[0])
        elif kind == "color":
            self.color = args[0]
            if self.game:
                self.game.do(self.game.tint, self.color)
        elif kind == "pick":
            if self.game and self.game.dolls:
                self.game.sel, self.top = (self.game.sel + args[0]) % len(self.game.dolls), 0
        elif kind in ("doll", "thing", "lamp", "move", "clip", "rate"):
            self._ask({"doll": "add_doll", "thing": "add_thing", "clip": "play"}.get(kind, kind), args[0])
        elif kind == "bind":
            super().act(action)
        elif kind == "do":
            self.run(args[0])

    def _ask(self, call: str, *args) -> None:
        if self.game:
            self.game.do(getattr(self.game, call), *args)
        else:
            self.say("Abre The Joy of Creation.")

    def _scroll(self, rows: int) -> None:
        g = self.game
        bones = g.dolls[g.sel]["bones"] if g and 0 <= g.sel < len(g.dolls) else ""
        lines = (len(tjoc.CLIPS.get(bones, ())) + 1) // 2
        self.top = max(0, min(max(0, lines - tjoc_screen.CLIP_ROWS), self.top + rows))

    def wheel(self, action: tuple | None, step: int) -> None:
        if self.section == "room" and self.tab == "clips":
            self._scroll(-step)

    def run(self, key: str) -> None:
        if key in self.powers:
            self.powers[key] = on = not self.powers[key]
            if self.game:
                self.game.powers[key] = on
            self.say(SAID.get(key, "") if on else "")
        elif key == "panel":
            self._set_panel(not self.open)
        elif key == "here":
            self._ask("move", "here")
        elif key == "next":
            self._ask("next_clip")
        elif key in CALLS:
            self._ask(CALLS[key])

    def close(self) -> None:
        if self.game and not self._closed:
            self.game.stop()
        if not self._closed:
            self.esp.close()
        super().close()
