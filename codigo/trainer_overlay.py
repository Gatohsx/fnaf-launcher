from __future__ import annotations

import ctypes
import json
import os
import random
import ctypes.wintypes as wt
import sys
import time
import tkinter as tk
from pathlib import Path
from typing import Optional

import i18n
from PIL import Image, ImageTk

import ailevels
import ucn_screen
import sonidos
import memscan as m
import trainer as tr
from roster import MAIN

LINEUP = Path(os.environ.get("APPDATA", ".")) / "FnafLauncher" / "ucn_alineacion.json"
ZOOM = LINEUP.with_name("ucn_tamano.txt")

VK_F1, VK_F2, VK_F4 = 0x70, 0x72, 0x73
GWL_EXSTYLE = -20
WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW = 0x08000000, 0x00000080
HWND_TOPMOST = ctypes.c_void_p(-1)
SWP_NOSIZE, SWP_NOACTIVATE = 0x1, 0x10

BG, FG, ACCENT, OK_C, BAD_C = "#101218", "#e6e8ee", "#6d4aff", "#2e9e5b", "#e0644a"
CARD, HOVER, MUTED = "#1c1f29", "#2a2e3d", "#8a91a6"

def deedee_text(added) -> str:
    if not added:
        return "Dee Dee no puso a nadie"
    return "\n".join(f"Dee Dee sacó a {who}" if level is None else
                     f"Dee Dee puso a {MAIN[who - 1].split(' (')[0]} ({level})" for who, level in added)


def next_section(current: Optional[str], clicked: str) -> Optional[str]:
    return None if current == clicked else clicked


def compute_position(rect: tuple[int, int, int, int], offset: tuple[int, int]) -> tuple[int, int]:
    left, top, _right, _bottom = rect
    return left + 8 + offset[0], top + 8 + offset[1]


def _api():
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.GetForegroundWindow.restype = ctypes.c_void_p
    u.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.DWORD)]
    u.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.RECT)]
    u.IsWindowVisible.argtypes = [ctypes.c_void_p]
    u.IsIconic.argtypes = [ctypes.c_void_p]
    u.GetAncestor.argtypes = [ctypes.c_void_p, wt.UINT]
    u.GetAncestor.restype = ctypes.c_void_p
    u.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                               ctypes.c_int, wt.UINT]
    u.GetAsyncKeyState.argtypes = [ctypes.c_int]
    return u


U = _api() if sys.platform == "win32" else None
ENUM_CB = ctypes.WINFUNCTYPE(wt.BOOL, ctypes.c_void_p, ctypes.c_void_p)


MIN_AGE = 25.0


def _age(pid: int) -> float:
    try:
        import time
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = ctypes.c_void_p
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return 1e9
        c, e, kt, ut = (wt.FILETIME() for _ in range(4))
        ok = k.GetProcessTimes(ctypes.c_void_p(h), ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut))
        k.CloseHandle(ctypes.c_void_p(h))
        if not ok:
            return 1e9
        t = ((c.dwHighDateTime << 32) | c.dwLowDateTime) / 1e7 - 11644473600
        return time.time() - t
    except Exception:
        return 1e9


def game_window(pid: int) -> Optional[int]:
    best: list[tuple[int, int]] = []

    def cb(hwnd, _lp):
        p = wt.DWORD(0)
        U.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and U.IsWindowVisible(hwnd):
            r = wt.RECT()
            U.GetWindowRect(hwnd, ctypes.byref(r))
            best.append(((r.right - r.left) * (r.bottom - r.top), hwnd))
        return True

    U.EnumWindows(ENUM_CB(cb), None)
    return max(best)[1] if best else None


def window_rect(hwnd: int) -> tuple[int, int, int, int]:
    r = wt.RECT()
    U.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


class GameOverlay:
    def __init__(self, root, on_close=None):
        self.root = root
        self.on_close = on_close
        self.trainer: Optional[tr.Trainer] = None
        self.hwnd: Optional[int] = None
        self.art = ucn_screen.load_portraits(sonidos.game_exe())
        self.error = ""
        self.message = ""
        self.notice = ""
        self.open = False
        self.section = "ia"
        self.levels: Optional[list[int]] = None
        self.in_night = False
        self.offset = [0, 0]
        self._drag = None
        self._moved = False
        self._prev_keys = [False, False, False]
        self._tick_n = 0
        self._closed = False
        self._shown = False
        self._lolbit = ailevels.LolbitGuard()
        self._minireenas = ailevels.MinireenasGuard()
        self._chica = ailevels.ChicaGuard()
        self._plushtrap = ailevels.PlushtrapGuard()
        self._points = ailevels.SecretPoints()
        self._debug = ailevels.DebugMode()
        self._deedee = ailevels.DeeDeeWatch()
        self._high = ailevels.HighLevels()
        self._temp = ailevels.Temperature()
        self._death_face = ailevels.GameOverFace()
        self._demo = ailevels.DemoMode()
        self.brush = ailevels.NIGHT_MAX
        self.brush_mode = False
        self.points_on = False
        self.energy_on = False
        self.demo_on = False
        self.debug_on = False
        self.degrees, self.temp_frozen = 60, False
        self._scare = None
        self.watch_only = True
        self._watching = None
        self._queue: list[int] = []
        self._reopen = False
        self.sound = None
        self.sound_names: Optional[list[str]] = None
        self.sound_top, self.sound_sel = 0, 0
        self.sound_chain, self.volume = False, 80
        self._notice_job = None
        self.hover = None
        self.hits: list = []
        self.scale = 1.0
        self.zoom = self._load_zoom()
        self._drawn = None

        w = self.win = tk.Toplevel(root)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        v = self.view = tk.Label(w, bd=0, highlightthickness=0, bg="#000000", cursor="hand2")
        v.pack()
        v.bind("<ButtonPress-1>", self._press)
        v.bind("<B1-Motion>", self._motion)
        v.bind("<ButtonRelease-1>", self._release)
        v.bind("<Button-3>", self._right)
        v.bind("<MouseWheel>", self._wheel)
        v.bind("<Motion>", self._hover)
        v.bind("<Leave>", lambda _e: self._set_hover(None))
        self._redraw()
        w.update_idletasks()
        self._style()
        self.root.after(300, self._tick)
        self.root.after(300, self._guard_lolbit)

    def _state(self) -> dict:
        status = "Noche en marcha" if self.in_night else "Selector de personajes" if self.levels is not None \
            else "Entra al selector o a una noche."
        card = self.hover[1] if self.hover and self.hover[0] == "card" else None
        name = None
        if card is not None:
            level = "-" if self.levels is None else self.levels[card]
            name = f"{card + 1}. {MAIN[card]}: {level}"
        return {"section": self.section, "hover": self.hover, "levels": None if self.levels is None
                else list(self.levels), "in_night": self.in_night, "status": status,
                "message": self.error or self.message, "notice": self.notice, "card_name": name,
                "brush": self.brush, "brush_mode": self.brush_mode, "energy": self.energy_on,
                "debug": self.debug_on, "demo": self.demo_on, "temp": self.degrees, "frozen": self.temp_frozen,
                "points": self.points_on, "watch": self.watch_only,
                "watching": bool(self._queue or self._watching),
                "playing": self._watching[0] if self._watching else None, "sounds": self.sound_names,
                "sound_top": self.sound_top, "sound_sel": self.sound_sel, "sound_chain": self.sound_chain,
                "volume": self.volume}

    def _redraw(self) -> None:
        if self._closed:
            return
        state = self._state()
        key = (self.open, self.scale, repr(state) if self.open else (self.hover, self.notice, self.energy_on),
               i18n.language())
        if key == self._drawn:
            return
        self._drawn = key
        if self.open:
            image, self.hits = ucn_screen.render(state)
        else:
            image, self.hits = ucn_screen.pill(state), []
        if self.scale != 1.0:
            image = image.resize((round(image.width * self.scale), round(image.height * self.scale)), Image.LANCZOS)
        self._photo = ImageTk.PhotoImage(image, master=self.win)
        self.view.configure(image=self._photo)

    def _load_zoom(self) -> float:
        try:
            return max(0.7, min(1.6, float(ZOOM.read_text(encoding="utf-8"))))
        except (OSError, ValueError):
            return 1.0

    def change_zoom(self, delta: float) -> None:
        self.zoom = round(max(0.7, min(1.6, self.zoom + delta)), 2)
        try:
            ZOOM.parent.mkdir(parents=True, exist_ok=True)
            ZOOM.write_text(str(self.zoom), encoding="utf-8")
        except OSError:
            pass
        self._fit()
        self._redraw()
        self._place()

    def _fit(self) -> None:
        if not self.hwnd:
            return
        left, top, right, bottom = window_rect(self.hwnd)
        fit = min(0.40 * (right - left) / ucn_screen.SIZE[0], 0.55 * (bottom - top) / ucn_screen.SIZE[1])
        self.scale = round(min(1.6, max(0.55, fit) * self.zoom), 2)

    def say(self, text: str) -> None:
        self.message, self.error = text, ""
        self._redraw()

    def fail(self, text: str) -> None:
        self.error = str(text)
        self._redraw()

    def _style(self) -> None:
        hwnd = U.GetAncestor(self.win.winfo_id(), 2)
        self._own = hwnd
        ex = U.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        U.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)

    def _set_panel(self, open_: bool) -> None:
        self.open = open_
        self.hover = None
        if open_:
            self._fit()
            if self.section == "ia":
                self.refresh_levels()
        self._redraw()
        self._place()

    def show_section(self, key: str) -> None:
        self.section, self.hover = key, None
        if key == "ia":
            self.refresh_levels()
        elif key == "extras":
            self.load_sounds()
        self._redraw()

    def _at(self, e):
        return ucn_screen.hit(self.hits, e.x / self.scale, e.y / self.scale) if self.open else None

    def _set_hover(self, action) -> None:
        if action != self.hover:
            self.hover = action
            self._redraw()

    def _hover(self, e) -> None:
        self._set_hover(self._at(e) if self.open else ("pill",))

    def _press(self, e):
        self._drag, self._moved = (e.x_root, e.y_root, *self.offset), False

    def _motion(self, e):
        if not self._drag:
            return
        x, y, ox, oy = self._drag
        if abs(e.x_root - x) + abs(e.y_root - y) > 6:
            self._moved = True
        if self._moved:
            self.offset = [ox + e.x_root - x, oy + e.y_root - y]
            self._place()

    def _release(self, e):
        drag, self._drag = self._drag, None
        if not drag or self._moved:
            return
        if not self.open:
            self._set_panel(True)
            return
        action = self._at(e)
        if action:
            self.act(action)

    def _right(self, e) -> None:
        action = self._at(e)
        if action and action[0] == "card":
            self.change_level(action[1], -1)

    def _wheel(self, e) -> None:
        action = self._at(e)
        step = 1 if e.delta > 0 else -1
        if action and action[0] == "card":
            self.change_level(action[1], 5 * step)
        elif self.open and self.section == "extras":
            self.scroll_sounds(-3 * step)

    def act(self, action: tuple) -> None:
        kind, *args = action
        simple = {"save": self.save_lineup, "load": self.load_lineup, "random": self.random_levels,
                  "skip": self.skip_night, "restart": self.restart_night, "selector": self.back_to_selector,
                  "freeze": self.toggle_freeze, "face_over": self.face_game_over, "watch_all": self.watch_all,
                  "stop_all": self.stop_watching, "stop_sound": self.stop_sound, "play": self.play_sound,
                  "world_all": self.summon_world}
        if kind == "close":
            self.close()
            return
        if kind == "min":
            self._set_panel(False)
            return
        if kind == "tab":
            self.show_section(args[0])
        elif kind in simple:
            simple[kind]()
        elif kind == "zoom":
            self.change_zoom(args[0])
        elif kind == "card":
            self.click_card(args[0])
        elif kind == "set":
            self.set_all(args[0])
        elif kind == "brush":
            self.change_brush(args[0])
        elif kind == "brush_all":
            self.set_all(self.brush)
        elif kind == "brush_mode":
            self.brush_mode = not self.brush_mode
        elif kind == "toggle":
            {"energy": self.toggle_energy, "debug": self.toggle_debug, "demo": self.toggle_demo}[args[0]]()
        elif kind == "temp":
            self.change_temperature(args[0])
        elif kind == "coins":
            self.add_coins(args[0])
        elif kind == "secret":
            self.summon_secret(args[0])
        elif kind == "points":
            self.points_on = not self.points_on
        elif kind == "office":
            self.summon_boss(args[0], lambda p: ailevels.set_office(p, args[0]))
        elif kind == "critter":
            self.summon_boss(args[0], lambda p: ailevels.summon_critter(p, args[0]))
        elif kind == "face":
            self.summon_boss(args[0], lambda p: ailevels.show_face(p, args[0]))
        elif kind == "scare":
            self.play_jumpscare(args[0])
        elif kind == "watch":
            self.watch_only = not self.watch_only
            if not self.watch_only:
                self.stop_watching()
        elif kind == "scene":
            self.play_scene(*args)
        elif kind == "sound":
            self.play_sound(args[0])
        elif kind == "scroll":
            self.scroll_sounds(args[0])
        elif kind == "chain":
            self.sound_chain = not self.sound_chain
        elif kind == "volume":
            self.volume = max(0, min(100, self.volume + args[0]))
            if self.sound:
                self.sound.set_volume(self.volume)
        self._redraw()

    def load_sounds(self) -> None:
        if self.sound:
            return
        try:
            library = sonidos.Library()
        except RuntimeError as e:
            self.fail(e)
            return
        self.sound = sonidos.Audio(library)
        self.sound.set_volume(self.volume)
        self.sound_names = [library.label(i) for i in range(len(library.names))]
        self._watch_sound()

    def play_sound(self, index: Optional[int] = None) -> None:
        if not self.sound:
            return
        index = self.sound_sel if index is None else index
        self.sound_sel = index
        if not self.sound_top <= index < self.sound_top + ucn_screen.SOUND_ROWS:
            self.sound_top = max(0, index - ucn_screen.SOUND_ROWS // 2)
        try:
            self.sound.play(index)
            self.say(f"Sonando: {self.sound.library.names[index]}")
        except RuntimeError as e:
            self.fail(e)

    def stop_sound(self) -> None:
        if self.sound:
            self.sound.stop()
            self.say("")

    def scroll_sounds(self, rows: int) -> None:
        top = max(0, len(self.sound_names or []) - ucn_screen.SOUND_ROWS)
        self.sound_top = max(0, min(top, self.sound_top + rows))
        self._redraw()

    def _watch_sound(self) -> None:
        if self._closed:
            return
        index = self.sound.finished()
        if index is not None and self.sound_chain and index + 1 < len(self.sound.library.names):
            self.play_sound(index + 1)
        self.root.after(250, self._watch_sound)

    def refresh_levels(self) -> None:
        try:
            if not self.trainer:
                raise ailevels.AiError("El trainer no está listo.")
            self.in_night = ailevels.in_night(self.trainer.proc)
            if self.in_night:
                self.levels = ailevels.read_night(self.trainer.proc)
            else:
                self.levels = self._high.shown(ailevels.read_levels(self.trainer.proc))
        except ailevels.AiError:
            self.levels, self.in_night = None, False

    def _write_levels(self, levels: dict[int, int]) -> bool:
        try:
            if self.in_night:
                ailevels.set_night(self.trainer.proc, levels)
            elif len(levels) == 1:
                ailevels.set_level(self.trainer.proc, *next(iter(levels.items())))
            else:
                ailevels.set_all(self.trainer.proc, next(iter(levels.values())))
        except ailevels.AiError as e:
            self.fail(e)
            return False
        self._high.remember(levels)
        for card, level in levels.items():
            self.levels[card - 1] = level
        return True

    def change_level(self, i: int, delta: int) -> None:
        self.refresh_levels()
        if self.levels is None:
            return
        self._put_level(i, self.levels[i] + delta)

    def _put_level(self, i: int, level: int) -> None:
        level = max(0, min(ailevels.NIGHT_MAX, level))
        if self._write_levels({i + 1: level}):
            note = " (al empezar la noche)" if level > ailevels.MAX_LEVEL and not self.in_night else ""
            self.say(f"{MAIN[i]}: {level}{note}")

    def click_card(self, i: int) -> None:
        if not self.brush_mode:
            self.change_level(i, 1)
            return
        self.refresh_levels()
        if self.levels is not None:
            self._put_level(i, self.brush)

    def change_brush(self, delta: int) -> None:
        self.brush = max(0, min(ailevels.NIGHT_MAX, self.brush + delta))

    def set_all(self, level: int) -> None:
        self.refresh_levels()
        if self.levels is not None:
            self._write_levels({card: level for card in range(1, ailevels.COUNT + 1)})

    def _put_all(self, levels: list[int]) -> bool:
        self.refresh_levels()
        if self.levels is None:
            self.fail("Entra al selector o a una noche.")
            return False
        return all(self._write_levels({card: level}) for card, level in enumerate(levels, 1))

    def random_levels(self) -> None:
        if self._put_all([random.randint(0, ailevels.MAX_LEVEL) for _ in range(ailevels.COUNT)]):
            self.say("Niveles al azar")

    def save_lineup(self) -> None:
        self.refresh_levels()
        if self.levels is None:
            self.fail("Entra al selector o a una noche.")
            return
        try:
            LINEUP.parent.mkdir(parents=True, exist_ok=True)
            LINEUP.write_text(json.dumps(self.levels), encoding="utf-8")
            self.say("Alineación guardada")
        except OSError as e:
            self.fail(e)

    def load_lineup(self) -> None:
        try:
            levels = [max(0, min(ailevels.NIGHT_MAX, int(v))) for v in json.loads(LINEUP.read_text(encoding="utf-8"))]
        except (OSError, ValueError, TypeError):
            levels = []
        if len(levels) != ailevels.COUNT:
            self.fail("Aún no has guardado ninguna alineación.")
        elif self._put_all(levels):
            self.say("Alineación cargada")

    def _ready(self) -> bool:
        if not self.trainer:
            self.fail("El trainer no está listo.")
            return False
        return True

    def _refresh_buttons(self) -> None:
        on = False
        if self.trainer:
            try:
                on = self.trainer.energy_on()
            except tr.TrainerError:
                on = False
        self.energy_on = on

    def toggle_energy(self) -> None:
        if not self._ready():
            return
        try:
            self.trainer.energy(not self.trainer.energy_on())
            self.error = ""
        except tr.TrainerError as e:
            self.error = str(e)
        self._refresh_buttons()
        self._redraw()

    def skip_night(self) -> None:
        if not self._ready():
            return
        try:
            self.trainer.skip_night()
            self.say("Saltando la noche...")
        except tr.TrainerError as e:
            self.fail(e)

    def restart_night(self) -> None:
        if not self._ready():
            return
        try:
            ailevels.restart_night(self.trainer.proc)
            self.say("Reiniciando la noche")
        except ailevels.AiError as e:
            self.fail(e)

    def back_to_selector(self) -> None:
        if not self._ready():
            return
        try:
            ailevels.to_selector(self.trainer.proc)
            self.say("Volviendo al selector")
        except ailevels.AiError as e:
            self.fail(e)

    def add_coins(self, amount: int = 100) -> None:
        if not self._ready():
            return
        try:
            self.say(f"Faz-Coins: {self.trainer.add_coins(amount)}")
        except tr.TrainerError as e:
            self.fail(e)

    def play_jumpscare(self, number: int) -> None:
        if not self._ready():
            return
        try:
            night = ailevels.in_night(self.trainer.proc)
            if night:
                ailevels.jumpscare(self.trainer.proc, number)
            else:
                ailevels.play_scene(self.trainer.proc, 2)
                self._scare = [number, 0, 0]
            self._watching = [number, "playing", 0] if self.watch_only else None
            self.say(f"Susto: {ailevels.JUMPSCARES[number]}")
            if self.watch_only:
                self._reopen = self._reopen or self.open
            self._set_panel(False)
            self.show_notice(f"Susto: {ailevels.JUMPSCARES[number]}", 6000)
        except ailevels.AiError as e:
            self.fail(e)

    def watch_all(self) -> None:
        if not self._ready():
            return
        self.watch_only = True
        self._queue = sorted(ailevels.JUMPSCARES, key=lambda n: ailevels.JUMPSCARES[n])
        self._next_scare()

    def _next_scare(self) -> None:
        if not self._queue:
            return
        number = self._queue.pop(0)
        self.play_jumpscare(number)
        if not self._watching:
            self._queue = []

    def stop_watching(self) -> None:
        self._queue = []
        self._redraw()

    def _restore_panel(self) -> None:
        if self._reopen and not self._queue:
            self._reopen = False
            self._set_panel(True)

    def _watch_scare(self) -> None:
        if not self._watching:
            return
        _number, phase, steps = self._watching
        self._watching[2] = steps + 1
        if steps > 250:
            self._watching, self._queue = None, []
            self._restore_panel()
            return
        screen = ailevels.screen_of(self.trainer.proc)
        if phase == "playing" and screen == ailevels.DEATH_SCREEN and not self._scare:
            ailevels.to_selector(self.trainer.proc)
            self._watching[1:] = ["leaving", 0]
        elif phase == "leaving" and screen == ailevels.SELECTOR and steps >= 8:
            self._watching = None
            self._next_scare()
            if not self._watching:
                self._restore_panel()

    def face_game_over(self) -> None:
        if not self._ready():
            return
        self._death_face.arm(time.monotonic())
        watch, self.watch_only = self.watch_only, False
        self.play_jumpscare(min(ailevels.JUMPSCARES))
        self.watch_only = watch

    def _pending_scare(self) -> None:
        if not self._scare:
            return
        number, ready, waited = self._scare
        try:
            ready = ready + 1 if ailevels.in_night(self.trainer.proc) else 0
            if ready == 1:
                ailevels.set_night(self.trainer.proc, {card: 0 for card in range(1, ailevels.COUNT + 1)})
            if ready >= 4:
                self._scare = None
                ailevels.jumpscare(self.trainer.proc, number)
                return
        except ailevels.AiError:
            ready = 0
        if self._scare:
            self._scare = None if waited > 170 else [number, ready, waited + 1]

    def toggle_demo(self) -> None:
        if not self._ready():
            return
        self.demo_on = not self.demo_on
        self._apply_demo()
        self.say("En el selector, pulsa GO con más de 2000 puntos" if self.demo_on else "Versión demo apagada")

    def _apply_demo(self) -> None:
        try:
            self._demo.step(self.trainer.proc, self.demo_on)
        except ailevels.AiError:
            pass

    def change_temperature(self, delta: int) -> None:
        if not self._ready():
            return
        try:
            base = self.degrees if self.temp_frozen else self._temp.read(self.trainer.proc)
            self.degrees = max(ailevels.TEMP_MIN, min(ailevels.TEMP_MAX, base + delta))
            self._temp.write(self.trainer.proc, self.degrees)
            self.say(f"Temperatura: {self.degrees}°")
        except ailevels.AiError as e:
            self.fail(e)

    def toggle_freeze(self) -> None:
        if not self._ready():
            return
        if not self.temp_frozen:
            try:
                self.degrees = self._temp.read(self.trainer.proc)
            except ailevels.AiError:
                pass
        self.temp_frozen = not self.temp_frozen
        self.say(f"Congelada en {self.degrees}°" if self.temp_frozen else "")

    def _keep_temperature(self) -> None:
        try:
            if self.temp_frozen:
                self._temp.write(self.trainer.proc, self.degrees)
            elif self.open and self.section == "noche":
                self.degrees = self._temp.read(self.trainer.proc)
        except ailevels.AiError:
            pass

    def show_notice(self, text: str, ms: int = 10000) -> None:
        if self._notice_job:
            self.root.after_cancel(self._notice_job)
        self.notice = text
        self._notice_job = self.root.after(ms, self.hide_notice)
        self._redraw()

    def hide_notice(self) -> None:
        self._notice_job = None
        self.notice = ""
        self._redraw()

    def _watch_deedee(self) -> None:
        try:
            added = self._deedee.step(self.trainer.proc)
        except ailevels.AiError:
            return
        if added is not None:
            self.show_notice(deedee_text(added))

    def toggle_debug(self) -> None:
        if not self._ready():
            return
        self.debug_on = not self.debug_on
        night = self._apply_debug()
        if self.debug_on:
            self.say("Debug encendido" if night else "Debug listo: se enciende al empezar la noche")
        else:
            self.say("Debug apagado")

    def _apply_debug(self) -> bool:
        try:
            return self._debug.step(self.trainer.proc, self.debug_on)
        except ailevels.AiError:
            return False

    def summon_secret(self, name: str) -> None:
        if name == "Lolbit":
            self.summon_lolbit()
        elif name == "Minireenas":
            self.summon_minireenas()
        elif name == "Dee Dee":
            self.summon_boss(name, ailevels.summon_deedee)
        elif name == "XOR":
            self.summon_boss(name, ailevels.summon_xor)
        else:
            self.summon_counter(name)

    def summon_lolbit(self) -> None:
        if not self._ready():
            return
        try:
            ailevels.summon_lolbit(self.trainer.proc)
            self._announce("Lolbit", "Lolbit en camino: escribe LO")
        except ailevels.AiError as e:
            self.fail(e)

    def _announce(self, name: str, text: str) -> None:
        if self.points_on:
            try:
                if self._points.award(self.trainer.proc, name) is not None:
                    text += f" · +{ailevels.SECRET_VALUE} puntos"
            except ailevels.AiError as e:
                text += f" · {e}"
        self.say(text)

    def _guard_lolbit(self) -> None:
        if self._closed:
            return
        try:
            if self.trainer and self._lolbit.step(self.trainer.proc):
                self.say("Lolbit fuera. Puedes invocarlo otra vez.")
            if self.trainer and self._minireenas.step(self.trainer.proc):
                self.say("Minireenas fuera. Puedes invocarlas otra vez.")
            if self.trainer and self._chica.step(self.trainer.proc):
                self.say("N. Chica fuera. Puedes invocarla otra vez.")
            if self.trainer and self._plushtrap.step(self.trainer.proc):
                self.say("Plushtrap huyó. Puedes invocarlo otra vez.")
            if self.trainer:
                self._points.step(self.trainer.proc)
                self._death_face.step(self.trainer.proc, time.monotonic())
        except Exception:
            pass
        self.root.after(15 if self.trainer else 500, self._guard_lolbit)

    def summon_minireenas(self) -> None:
        if not self._ready():
            return
        try:
            ailevels.summon_minireenas(self.trainer.proc)
            self._announce("Minireenas", "Minireenas en camino")
        except ailevels.AiError as e:
            self.fail(e)

    def summon_boss(self, name: str, action) -> None:
        if not self._ready():
            return
        try:
            action(self.trainer.proc)
            self.say(f"{name} en camino")
        except ailevels.AiError as e:
            self.fail(e)

    def summon_world(self) -> None:
        for name in ailevels.CRITTERS:
            self.summon_boss(name, lambda p, n=name: ailevels.summon_critter(p, n))

    def play_scene(self, screen: int, title: str) -> None:
        if not self._ready():
            return
        try:
            ailevels.play_scene(self.trainer.proc, screen)
            self.say(f"Abriendo: {title}")
            self._set_panel(False)
        except ailevels.AiError as e:
            self.fail(e)

    def summon_counter(self, name: str) -> None:
        if not self._ready():
            return
        try:
            ailevels.summon_counter(self.trainer.proc, name)
            hint = {"Bonnet": ": haz clic en su nariz",
                    "Shadow Bonnie": ": sube y baja el monitor"}.get(name, "")
            self._announce(name, f"{name} en camino{hint}")
        except ailevels.AiError as e:
            self.fail(e)

    def close(self) -> None:
        if self._closed:
            return
        if self.sound:
            self.sound.stop()
        self._closed = True
        if self.trainer:
            try:
                if self.trainer.alive():
                    if self.demo_on:
                        self.demo_on = False
                        self._apply_demo()
                    if self.debug_on:
                        self.debug_on = False
                        self._apply_debug()
                    self.trainer.energy(False)
                    self.trainer.uninstall()
            except tr.TrainerError:
                pass
            finally:
                self.trainer.close()
                self.trainer = None
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        if self.on_close:
            self.on_close()

    def _place(self) -> None:
        if not self.hwnd:
            return
        self.win.update_idletasks()
        x, y = compute_position(window_rect(self.hwnd), tuple(self.offset))
        U.SetWindowPos(self._own, HWND_TOPMOST, x, y, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)

    def _attach(self) -> None:
        pid = m.find_pid(m.DEFAULT_PROCESS)
        if not pid or _age(pid) < MIN_AGE:
            return
        if not self.art:
            from candy2_overlay import exe_path
            self.art = ucn_screen.load_portraits(exe_path(pid))
        try:
            t = tr.Trainer()
            t.install()
            self.trainer = t
            self.say("")
        except tr.TrainerError as e:
            self.fail(e)

    def _tick(self) -> None:
        if self._closed:
            return
        self._tick_n += 1
        try:
            if self.trainer and not self.trainer.alive():
                self.trainer.close()
                self.trainer, self.hwnd = None, None
                self.levels, self.in_night, self._watching, self._queue = None, False, None, []
            if not self.trainer and self._tick_n % 10 == 1:
                self._attach()
            if self.trainer:
                if not self.hwnd or not U.IsWindowVisible(self.hwnd):
                    self.hwnd = game_window(self.trainer.pid)
            fg = U.GetForegroundWindow()
            in_game = bool(self.hwnd) and fg == self.hwnd and not U.IsIconic(self.hwnd)
            if self.hwnd and (in_game or fg == self._own):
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
            if self.debug_on and self.trainer:
                self._apply_debug()
            if self.trainer:
                self._watch_deedee()
                self._keep_temperature()
                self._pending_scare()
                if self.demo_on:
                    self._apply_demo()
                try:
                    self._high.step(self.trainer.proc)
                except ailevels.AiError:
                    pass
                try:
                    self._watch_scare()
                except ailevels.AiError:
                    pass
            if in_game and self.trainer:
                self._hotkeys()
            if self._tick_n % 8 == 0:
                self._refresh_buttons()
                if self.open and self.trainer:
                    self.refresh_levels()
            self._redraw()
        except Exception as e:
            self.error = f"Error: {e}"
        self.root.after(120, self._tick)

    def _hotkeys(self) -> None:
        for i, (vk, action) in enumerate(((VK_F1, self.toggle_energy), (VK_F2, self.skip_night), (VK_F4, self.add_coins))):
            down = bool(U.GetAsyncKeyState(vk) & 0x8000)
            if down and not self._prev_keys[i]:
                action()
            self._prev_keys[i] = down
