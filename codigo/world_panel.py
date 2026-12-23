from __future__ import annotations

import time
import tkinter as tk

from PIL import Image, ImageTk

import ailevels
import i18n
import memscan as m
import sonidos
import trainer_overlay as ov
import world as w
import world_art
import world_maps
import world_screen
import world_walls
from config import UserConfig
from i18n import tr
from modbase import modules


class WorldPanel:
    def __init__(self, root, on_close=None):
        self.root, self.on_close = root, on_close
        self.game: w.Game | None = None
        self.noclip: w.Noclip | None = None
        self._walls: dict[int, world_walls.Walls] = {}
        self.battle: w.Battle | None = None
        self.pid = self.hwnd = None
        self.tab, self.fights, self.level, self.picked = "equipo", "boss", None, None
        self.current = None
        self.slot = 1
        self.message, self.confirm = "", None
        self.open = self._shown = self._closed = False
        self.offset = [0, 0]
        self._drag, self._moved, self._tick_n = None, False, 0
        self.art: dict | None = None
        self.zones: dict = {}
        self.scroll, self._swipe = 0, None
        self.hover, self.hits, self.scale, self._drawn = None, [], 0.7, None

        win = self.win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        self.view = tk.Label(win, bd=0, highlightthickness=0, bg="#1e0a5a", cursor="hand2")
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

    def _state(self) -> dict:
        return {"tab": self.tab, "fights": self.fights, "level": self.level, "slot": self.slot, "picked": self.picked, "current": self.current, "msg": self.message,
                "hover": self.hover, "confirm": self.confirm[0] if self.confirm else None,
                "noclip": bool(self.noclip and self.noclip.running), "zones": self.zones, "scroll": self.scroll,
                "toggles": {key: bool(self.battle) and getattr(self.battle, key) for key, _ in world_screen.TOGGLES}}

    def _redraw(self) -> None:
        if self._closed:
            return
        if not self.open:
            key = ("pill", self.hover is not None)
        else:
            state = self._state()
            key = (repr({**state, "zones": len(self.zones)}), self.scale, len(self.art or ()), i18n.language())
        if key == self._drawn:
            return
        if not self.open:
            image, self.hits = world_screen.pill(self.hover is not None), []
        else:
            image, self.hits = world_screen.render(state, self.art or {})
            image = image.resize((round(image.width * self.scale), round(image.height * self.scale)), Image.LANCZOS)
        self._drawn = key
        self._photo = ImageTk.PhotoImage(image, master=self.win)
        self.view.configure(image=self._photo)

    def _fit(self) -> None:
        if self.hwnd:
            _left, top, _right, bottom = ov.window_rect(self.hwnd)
            self.scale = round(max(0.55, min(0.95, 0.55 * (bottom - top) / world_screen.H)), 2)

    def _set_panel(self, open_: bool) -> None:
        self.open, self.hover = open_, None
        if open_:
            if self.art is None or len(self.art) < len(world_art.HANDLES):
                self.art = world_art.load(self._exe())
            self._fit()
        self._redraw()
        self._place()

    def _at(self, e):
        return world_screen.hit(self.hits, e.x / self.scale, e.y / self.scale) if self.open else None

    def _set_hover(self, action) -> None:
        if action != self.hover:
            self.hover = action
            self._redraw()

    def scroll_by(self, amount: int) -> None:
        if not self.open:
            return
        scroll = max(0, min(self.scroll + amount, world_screen.max_scroll(self.tab)))
        if scroll != self.scroll:
            self.scroll, self.hover = scroll, None
            self._redraw()

    def _press(self, e):
        self._drag, self._moved = (e.x_root, e.y_root, *self.offset), False
        inside = self.open and world_screen.max_scroll(self.tab) and e.y / self.scale >= world_screen.VIEWPORT[0]
        self._swipe = (e.y_root, self.scroll, e.x / self.scale >= world_screen.W - 30) if inside else None

    def _motion(self, e):
        x, y, ox, oy = self._drag
        if abs(e.x_root - x) + abs(e.y_root - y) > 4:
            self._moved = True
            if self._swipe:
                start, scroll, on_bar = self._swipe
                moved = (e.y_root - start) / self.scale
                top, bottom = world_screen.VIEWPORT
                moved = moved * world_screen.ZONES_HEIGHT / (bottom - top) if on_bar else -moved
                self.scroll_by(round(scroll + moved) - self.scroll)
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

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "close":
            self.close()
            return
        if kind == "min":
            self._set_panel(False)
            return
        self._follow_slot()
        if kind == "slot":
            self.pick_slot(args[0])
        elif kind == "tab":
            self.tab, self.message, self.scroll = args[0], "", 0
            if self.tab == "zonas" and not self.zones:
                self.zones = world_maps.load(self._exe())
        elif kind == "fights":
            self.fights = args[0]
        elif kind == "level":
            self.level = args[0]
            if self.picked:
                self.one(self.picked)
            else:
                self.say("Ahora toca una carita, o «Poner a todos».")
        elif kind == "face":
            self.picked = args[0]
            if self.level:
                self.one(self.picked)
            else:
                self._read_current()
                self.say("Ahora toca un nivel.")
        elif kind == "all":
            self.everyone()
        elif kind == "gear":
            self.gear()
        elif kind == "money":
            self.money(args[0])
        elif kind == "trophies":
            self._save(w.give_trophies, "Trofeos puestos. Se ven al volver al título.")
        elif kind == "fight":
            fight_kind, number, name = args
            self._do(lambda: self.game.force_fight(fight_kind, number), f"{tr('Pelea contra')} {name}")
        elif kind == "toggle":
            self.toggle(args[0])
        elif kind == "spot":
            name, x, y = w.SPOTS[args[0]]
            self._do(lambda: self.game.teleport(x, y), f"{tr('Vamos a')}: {tr(name)}")
        elif kind == "zone":
            name, x, y, area = world_maps.ZONES[args[0]]
            self._do(lambda: self.travel(x, y, area), f"{tr('Vamos a')}: {name}")
        elif kind == "back":
            self._do(lambda: self.game.leave_hidden(), tr("Volviendo al mapa grande."))
        elif kind == "hidden":
            self.hidden(args[0])
        elif kind == "travel":
            self._do(lambda: self.game.goto(args[0]), f"{tr('Vamos a')}: {tr(args[1])}")
        elif kind == "noclip":
            self.toggle_noclip()
        elif kind == "sounds":
            self.open_sounds()
        self._redraw()

    def _save(self, action, done: str) -> None:
        if self.game and not getattr(self, "_slot_seen", True) and self._in_code():
            self.say("Primero vuelve al mapa grande para saber qué partida está abierta.")
            return
        try:
            action()
        except (ailevels.AiError, OSError) as e:
            self.say(str(e))
        else:
            self.say(done)

    def _do(self, action, done: str) -> None:
        if not self.game:
            self.say("Abre FNaF World.")
            return
        try:
            action()
        except (ailevels.AiError, OSError) as e:
            self.say(str(e))
        else:
            self.say(done)

    def _game_slot(self) -> int | None:
        if not self.game:
            return None
        try:
            return self.game.file_slot()
        except (ailevels.AiError, OSError):
            return None

    def _in_code(self) -> bool:
        try:
            return self.game.screen() in w.CODE_SCREENS
        except Exception:
            return False

    def _follow_slot(self) -> None:
        number = self._game_slot()
        self._slot_seen = getattr(self, "_slot_seen", False) or bool(number)
        if number and number != self.slot:
            self.slot = number
            self._read_current()

    def pick_slot(self, number: int) -> None:
        current = self._game_slot()
        if current and current != number:
            self.say(f"{tr('El juego está en la partida')} {current}")
            return
        self.slot = number
        self._read_current()

    def _read_current(self) -> None:
        try:
            self.current = w.character_level(self.picked, self.slot) if self.picked else None
        except OSError:
            self.current = None

    def _live(self, number: int | None) -> None:
        if self.game:
            try:
                self.game.show_levels(self.level, number)
            except ailevels.AiError:
                pass

    def one(self, number: int) -> None:
        def action():
            w.set_character(number, self.level, self.slot)
            self._live(number)
        self._save(action, "Nivel puesto.")
        self._read_current()

    def everyone(self) -> None:
        if not self.level:
            self.say("Elige un nivel primero.")
            return

        def action():
            w.set_party(self.level, self.slot)
            self._live(None)
        self._save(action, "Los 48 a ese nivel.")
        self._read_current()

    def gear(self) -> None:
        if not (self.confirm and self.confirm[0] == "gear" and time.monotonic() < self.confirm[1]):
            self.confirm = ("gear", time.monotonic() + 4)
            return
        self.confirm = None
        self._save(lambda: w.give_gear(self.slot), "Todos los chips y bytes. Míralos en sus menús.")

    def money(self, amount: int) -> None:
        def action():
            total = w.add_tokens(amount, self.slot)
            if self.game:
                self.game.show_tokens(total)
        self._save(action, "Fichas añadidas.")

    def toggle(self, key: str) -> None:
        if not self.battle:
            self.say("Abre FNaF World.")
            return
        on = not getattr(self.battle, key)
        setattr(self.battle, key, on)
        self.say("Activado." if on else "Desactivado.")

    def toggle_noclip(self) -> None:
        if not self.game:
            self.say("Abre FNaF World.")
            return
        if self.noclip and self.noclip.running:
            moved = self._stop_noclip()
            self.say("Estabas en una pared: te saqué al hueco más cercano." if moved else "Desactivado.")
        else:
            self.noclip = w.Noclip(self.game)
            self.noclip.start()
            self.say("Activado.")

    def _screen_walls(self, screen: int):
        if screen not in self._walls:
            exe = self._exe()
            if not exe:
                return None
            self._walls[screen] = world_walls.Walls(world_walls.solid_rects(exe, screen))
        return self._walls[screen]

    def hidden(self, index: int) -> None:
        name, screen, go, *_rest = world_maps.HIDDEN[index]
        self._do(lambda: self.game.enter_hidden(screen, go), f"{tr('Vamos a')}: {name}")

    def travel(self, x: int, y: int, area: int) -> None:
        try:
            walls = self._screen_walls(w.MAP_SCREEN)
            x, y = (walls and walls.escape(x, y)) or (x, y)
        except Exception:
            pass
        self.game.enter_zone(x, y, area)

    def _stop_noclip(self) -> bool:
        if not self.noclip:
            return False
        running = self.noclip.running
        self.noclip.stop()
        self.noclip = None
        if not running or not self.game:
            return False
        try:
            walls = self._screen_walls(self.game.screen())
            return bool(walls) and self.game.unstick(walls)
        except Exception:
            return False

    def _exe(self):
        return UserConfig().get_valid(w.APP_ID)

    def open_sounds(self) -> None:
        exe = self._exe()
        if not exe:
            self.say("Primero pulsa Localizar juego en la tarjeta de FNaF World.")
            return
        try:
            sonidos.open_window(self.root, exe, "FNaF World")
        except RuntimeError as e:
            self.say(str(e))

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._detach()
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

    def _attach(self) -> None:
        pid = m.find_pid(w.PROCESS)
        mods = modules(pid) if pid else None
        if not mods:
            return
        try:
            proc = m.Proc(pid)
        except Exception as e:
            self.say(str(e))
            return
        self.pid, self.game = pid, w.Game(proc, mods[0][1], pid)
        self.battle = w.Battle(self.game)
        self._slot_seen = False

    def _detach(self) -> None:
        self._stop_noclip()
        if self.game:
            self.game.proc.close()
        self.game = self.pid = self.hwnd = self.battle = None

    def _tick(self) -> None:
        if self._closed:
            return
        self._tick_n += 1
        try:
            if self.game and not self.game.alive():
                self._detach()
            if not self.game and self._tick_n % 10 == 1:
                self._attach()
            if self.game and (not self.hwnd or not ov.U.IsWindowVisible(self.hwnd)):
                self.hwnd = ov.game_window(self.pid)
            fg = ov.U.GetForegroundWindow()
            in_game = bool(self.hwnd) and fg == self.hwnd and not ov.U.IsIconic(self.hwnd)
            if self.hwnd and (in_game or fg == self._own):
                self._place()
                if not self._shown:
                    self._fit()
                    self._redraw()
                    self.win.deiconify()
                    self.win.attributes("-topmost", True)
                    self._place()
                    self._shown = True
            elif self._shown:
                self.win.withdraw()
                self._shown = False
            if self.battle:
                try:
                    self.battle.step()
                except ailevels.AiError:
                    pass
            if self.open and self._tick_n % 5 == 0:
                self._follow_slot()
            if self.confirm and time.monotonic() >= self.confirm[1]:
                self.confirm = None
            self._redraw()
        except Exception as e:
            self.say(f"Error: {e}")
        self.root.after(200, self._tick)
