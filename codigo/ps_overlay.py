from __future__ import annotations

import time
import tkinter as tk

from PIL import Image, ImageTk

import ailevels
import i18n
from i18n import tr
import memscan as m
import pizzeria as ps
import ps_art
import ps_night
import ps_rescue
import ps_screen
import sonidos
import steam_detect
import trainer_overlay as ov
from modbase import modules



class PsOverlay:
    def __init__(self, root, on_close=None):
        self.root, self.on_close = root, on_close
        self.game: ps.Game | None = None
        self.pid = self.hwnd = None
        self.shield = ps.SaveShield()
        self.keep = False
        self.tweak = None
        self._tweak_since = None
        self.night: ps_night.Night | None = None
        self.setup = ps_night.Setup()
        self.tabs = ("noche", "radar", "historia", "extras")
        self.tab, self.page = self.tabs[0], ""
        self.pick_night, self.pick_who = self.setup.current()
        self.radar_rows = None
        self.rescue: ps_rescue.Rescue | None = None
        self.office: ps_rescue.Office | None = None
        self.pick_day, self.picture = 1, 0
        self.meter = None
        self.cat = "animas"
        self.message = ""
        self.confirm = None
        self._backed_up = False
        self.open = self._shown = self._closed = False
        self.offset = [0, 0]
        self._drag, self._moved, self._tick_n = None, False, 0
        self.art: dict | None = None
        self.hover = None
        self.hits: list = []
        self.scale = 0.7
        self._drawn = None

        w = self.win = tk.Toplevel(root)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        self.view = tk.Label(w, bd=0, highlightthickness=0, bg="#090d1c", cursor="hand2")
        self.view.pack()
        self.view.bind("<ButtonPress-1>", self._press)
        self.view.bind("<B1-Motion>", self._motion)
        self.view.bind("<ButtonRelease-1>", self._release)
        self.view.bind("<Motion>", self._hover)
        self.view.bind("<Leave>", lambda _e: self._set_hover(None))
        self._redraw()
        w.update_idletasks()
        self._style()
        self.root.after(300, self._tick)

    def _state(self) -> dict:
        night = self.night
        return {"tabs": self.tabs, "tab": self.tab, "page": self.page, "night": self.pick_night,
                "who": set(self.pick_who), "keep": self.keep, "msg": self.message, "hover": self.hover,
                "confirm": self.confirm[0] if self.confirm else None, "radar": self.radar_rows,
                "toggles": {k: bool(night) and getattr(night, k) for k, _ in ps_screen.TOGGLES},
                "rescue": {k: bool(self.rescue) and getattr(self.rescue, k) for k, _ in ps_screen.RESCUE_TOGGLES},
                "office": {k: bool(self.office) and getattr(self.office, k) for k, _ in ps_screen.OFFICE_TOGGLES},
                "day": self.pick_day, "meter": self.meter, "picture": self.picture, "cat": self.cat}

    def _redraw(self) -> None:
        if self._closed:
            return
        if not self.open:
            key = ("pill", self.hover is not None)
            if key == self._drawn:
                return
            image, self.hits = ps_screen.pill(self.hover is not None), []
        else:
            if self.page == "galeria":
                self._load_picture()
            state = self._state()
            key = (repr(state), self.scale, len(self.art or ()), i18n.language())
            if key == self._drawn:
                return
            image, self.hits = ps_screen.render(state, self.art or {})
            image = image.resize((round(image.width * self.scale), round(image.height * self.scale)), Image.LANCZOS)
        self._drawn = key
        self._photo = ImageTk.PhotoImage(image, master=self.win)
        self.view.configure(image=self._photo)

    def _fit(self) -> None:
        if not self.hwnd:
            return
        _left, top, _right, bottom = ov.window_rect(self.hwnd)
        self.scale = round(max(0.5, min(0.85, 0.46 * (bottom - top) / ps_screen.SIZE[1])), 2)

    def _set_panel(self, open_: bool) -> None:
        self.open = open_
        self.hover = None
        if open_:
            if self.art is None or len(self.art) < len(ps_art.HANDLES):
                self.art = ps_art.load(self._exe())
            self._fit()
        self._redraw()
        self._place()

    def _at(self, e):
        return ps_screen.hit(self.hits, e.x / self.scale, e.y / self.scale) if self.open else None

    def _set_hover(self, action) -> None:
        if action != self.hover:
            self.hover = action
            self._redraw()

    def _hover(self, e) -> None:
        self._set_hover(self._at(e) if self.open else ("pill",))

    def _press(self, e):
        self._drag, self._moved = (e.x_root, e.y_root, *self.offset), False

    def _motion(self, e):
        x, y, ox, oy = self._drag
        if abs(e.x_root - x) + abs(e.y_root - y) > 4:
            self._moved = True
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

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "close":
            self.close()
            return
        if kind == "min":
            self._set_panel(False)
            return
        if kind == "tab":
            self.tab, self.page = args[0], ""
        elif kind == "page":
            self.page = args[0]
        elif kind == "back":
            self.page = ""
        elif kind == "night":
            self.pick_night = args[0]
        elif kind == "who":
            self.pick_who = self.pick_who ^ {args[0]}
        elif kind == "start":
            self.start_night()
        elif kind == "keep_night":
            self.keep_night()
        elif kind == "toggle":
            self.toggle_night(args[0])
        elif kind == "scare":
            self.night_do(lambda n: n.scare(args[0]), f"{tr('Susto')}: {ps_night.NAMES[args[0]]}")
        elif kind == "finish":
            self.finish_night()
        elif kind == "keep":
            self.toggle_keep()
        elif kind == "sounds":
            self.open_sounds()
        elif kind == "money":
            self.add_money(args[0])
        elif kind == "play":
            self.play(*args)
        elif kind == "travel":
            self.travel(*args)
        elif kind == "rescue_who":
            self.pick_day = next(day for day, number in ps_rescue.WHO.items() if number == args[0])
        elif kind == "rescue":
            self.start_rescue()
        elif kind == "switch":
            self.switch(*args)
        elif kind == "upgrades":
            self.upgrades()
        elif kind == "picture":
            self.picture = (self.picture + args[0]) % len(ps_art.GALLERY[self.cat])
        elif kind == "cat":
            self.cat, self.picture = args[0], 0
        elif kind == "lawsuit":
            self.lawsuit(args[0])
        elif kind == "clear_lawsuits":
            self.clear_lawsuits()
        self._redraw()

    def _sure(self, what: str) -> bool:
        if self.confirm and self.confirm[0] == what and time.monotonic() < self.confirm[1]:
            self.confirm = None
            return True
        self.confirm = (what, time.monotonic() + 4)
        return False

    def start_night(self) -> None:
        night, who = self.pick_night, set(self.pick_who)

        def action():
            if self.shield.pending:
                raise ailevels.AiError("Termina primero la escena que abriste.")
            if self.game.screen() not in ps.SAFE:
                raise ailevels.AiError("Empieza desde el título, la tienda, el blueprint o la noche.")
            if not self._backed_up:
                ps_night.backup()
                self._backed_up = True
            self.setup.arm(night, who)
            try:
                self.game.goto(ps.NIGHT)
            except ailevels.AiError:
                self.setup.restore()
                raise
            self.night._night = None
        self._do(action, f"Entrando a la noche {night}…")

    def _load_picture(self) -> None:
        items = ps_art.GALLERY[self.cat]
        number = items[self.picture % len(items)][1]
        if self.art is None:
            self.art = {}
        if f"g{number}" not in self.art:
            image = ps_art.picture(self._exe(), number)
            if image is not None:
                self.art[f"g{number}"] = image

    def lawsuit(self, severity: int) -> None:
        def action():
            if not self.shield.pending and self.game.screen() not in ps.SAFE:
                raise ailevels.AiError("Empieza desde el título, la tienda, el blueprint o la noche.")
            self.shield.arm(ps_rescue.LEGAL_SCREEN)
            ps_rescue.prepare_lawsuit(severity)
            self.game.goto(ps_rescue.LEGAL_SCREEN)
        self._do(action, "Abriendo la demanda…")

    def clear_lawsuits(self) -> None:
        if not self._sure("clear_lawsuits"):
            return
        try:
            ps_night.backup()
            ps_rescue.clear_lawsuits()
        except (ailevels.AiError, OSError) as e:
            self.say(str(e))
        else:
            self.say("Ya no tienes demandas pendientes.")

    def start_rescue(self) -> None:
        day = self.pick_day

        def action():
            if not self.shield.pending and self.game.screen() not in ps.SAFE:
                raise ailevels.AiError("Empieza desde el título, la tienda, el blueprint o la noche.")
            self.shield.arm(ps_rescue.SALVAGE_SCREEN)
            ps_rescue.prepare_rescue(day)
            self.game.goto(ps_rescue.SALVAGE_SCREEN)
        self._do(action, "Abriendo el rescate…")

    def switch(self, group: str, key: str) -> None:
        target = self.rescue if group == "rescue" else self.office
        if not target:
            self.say("Abre Pizzeria Simulator.")
            return
        on = not getattr(target, key)
        if on and group == "office":
            try:
                ps_night.backup()
            except OSError as e:
                self.say(str(e))
                return
        setattr(target, key, on)
        try:
            target.step()
        except (ailevels.AiError, OSError):
            pass
        where = "Se aplica en el rescate." if group == "rescue" else "Se aplica en el blueprint."
        self.say(where if on else "Desactivado.")

    def upgrades(self) -> None:
        if not self._sure("upgrades"):
            return
        try:
            ps_night.backup()
            ps_rescue.buy_upgrades()
        except (ailevels.AiError, OSError) as e:
            self.say(str(e))
        else:
            self.say("Mejoras puestas. Se notan en la próxima noche.")

    def keep_night(self) -> None:
        if not self._sure("keep_night"):
            return
        try:
            ps_night.backup()
            self.setup.keep_night(self.pick_night)
        except (ailevels.AiError, OSError) as e:
            self.say(str(e))
        else:
            self.say(f"Tu partida quedó en la noche {self.pick_night}. Se nota al cambiar de pantalla.")

    def night_do(self, action, done: str) -> None:
        if not self.night:
            self.say("Abre Pizzeria Simulator.")
            return
        try:
            if not self.night.active():
                raise ailevels.AiError("Solo funciona dentro de una noche.")
            if not self._backed_up:
                ps_night.backup()
                self._backed_up = True
            action(self.night)
        except (ailevels.AiError, OSError) as e:
            self.say(str(e))
        else:
            self.say(done)

    def toggle_night(self, key: str) -> None:
        on = not (self.night and getattr(self.night, key))

        def action(night):
            if key == "frozen":
                night.set_frozen(on)
            else:
                setattr(night, key, on)
            night.step()
        self.night_do(action, "Activado." if on else "Desactivado.")

    def finish_night(self) -> None:
        if self._sure("finish"):
            self.night_do(lambda n: n.finish(), "Terminando la noche…")

    def _night_tick(self) -> None:
        try:
            if self.setup.pending:
                if self.setup.step(self.game.screen()):
                    self.say("Noche lista. Tu partida quedó como estaba.")
            else:
                self.night.step()
            if self.open and self.tab == "radar" and self._shown and self._tick_n % 3 == 0:
                if not self.night.active():
                    self.radar_rows = None
                else:
                    numbers = {name: number for number, name in ps_night.NAMES.items()}
                    self.radar_rows = [(numbers[name], name, where, self.night.describe(where))
                                       for name, where in self.night.radar()]
        except (ailevels.AiError, OSError):
            pass

    def _extra_tick(self) -> None:
        meter = None
        try:
            self.office.step()
            self.rescue.step()
            if self.open and self.page == "rescate" and self.rescue.active():
                meter = self.rescue.meter()
        except (ailevels.AiError, OSError):
            pass
        self.meter = meter

    def say(self, text: str) -> None:
        self.message = tr(text)
        self._redraw()

    def toggle_keep(self) -> None:
        self.keep = not self.keep
        if self.keep:
            self.shield.drop()
        self.say("Las escenas guardan de verdad." if self.keep else "Al volver, tu partida queda como estaba.")

    def _do(self, action, done: str) -> None:
        if not self.game:
            self.say("Abre Pizzeria Simulator.")
            return
        try:
            result = action()
        except (ailevels.AiError, OSError) as e:
            self.say(str(e))
        else:
            self.say(tr(done).format(result) if "{}" not in done else done.format(result))

    def _exe(self):
        folder = steam_detect.detect_game(ps.APP_ID).game_dir
        exe = folder / ps.PROCESS if folder else None
        return exe if exe and exe.is_file() else None

    def open_sounds(self) -> None:
        exe = self._exe()
        if not exe:
            self.say("No encuentro Pizzeria Simulator en Steam.")
            return
        try:
            sonidos.open_window(self.root, exe, "Pizzeria Simulator")
        except RuntimeError as e:
            self.say(str(e))

    def add_money(self, amount: int) -> None:
        self._do(lambda: self.game.add_money(amount), "Ahora tienes ${}")

    def play(self, screen: int, name: str, tweak=None) -> None:
        def action():
            if not self.keep:
                if not self.shield.pending and self.game.screen() not in ps.SAFE:
                    raise ailevels.AiError("Empieza desde el título, la tienda, el blueprint o la noche.")
                self.shield.arm(screen)
            self.game.goto(screen)
            self.tweak = (screen, tweak, time.monotonic() + 15) if tweak else None
            self._tweak_since = None
        self._do(action, f"{tr('Abriendo')}: {tr(name)}")

    def travel(self, screen: int, name: str) -> None:
        self._do(lambda: self.game.goto(screen), f"{tr('Vamos a')}: {tr(name)}")

    def _apply_tweak(self, current: int) -> None:
        screen, change, expires = self.tweak
        now = time.monotonic()
        if now > expires:
            self.tweak = None
        elif current == screen:
            self._tweak_since = self._tweak_since or now
            if now - self._tweak_since >= 1:
                self.game.tweak(*change)
                self.tweak = None

    def _restore_after_scene(self, current: int) -> None:
        if not self.shield.step(current):
            return
        self.game.clear_bonus()
        if current != ps.NIGHT:
            self.game.goto(current)
        self.say("Partida restaurada.")

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if self.night:
                self.night.set_frozen(False)
        except (ailevels.AiError, OSError):
            pass
        try:
            self.shield.restore()
            self.setup.restore()
        except OSError:
            pass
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
        pid = m.find_pid(ps.PROCESS)
        mods = modules(pid) if pid else None
        if not mods:
            return
        try:
            proc = m.Proc(pid)
        except Exception as e:
            self.say(str(e))
            return
        self.pid, self.game = pid, ps.Game(proc, mods[0][1])
        self.night, self._backed_up = ps_night.Night(self.game), False
        self.rescue, self.office = ps_rescue.Rescue(self.game), ps_rescue.Office(self.game)
        self.pick_night, self.pick_who = self.setup.current()

    def _detach(self) -> None:
        if self.game:
            self.game.proc.close()
        self.game = self.pid = self.hwnd = self.night = self.rescue = self.office = None
        self.meter = None

    def _tick(self) -> None:
        if self._closed:
            return
        self._tick_n += 1
        try:
            if self.game and not self.game.alive():
                self._detach()
                if self.shield.restore() | self.setup.restore():
                    self.say("Partida restaurada.")
            if not self.game and self._tick_n % 10 == 1:
                self._attach()
                if not self.game and self.setup.pending:
                    self.setup.restore()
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
            if self.confirm and time.monotonic() >= self.confirm[1]:
                self.confirm = None
            if self.night:
                self._night_tick()
                self._extra_tick()
            self._redraw()
            if self.game and (self.tweak or self.shield.pending):
                current = self.game.screen()
                if self.tweak:
                    self._apply_tweak(current)
                if self.shield.pending:
                    self._restore_after_scene(current)
        except ailevels.AiError:
            pass
        except Exception as e:
            self.say(f"Error: {e}")
        self.root.after(200, self._tick)
