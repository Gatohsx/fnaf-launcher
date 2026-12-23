from __future__ import annotations

import ctypes
import json
import os
import shutil
import time
from ctypes import wintypes
from pathlib import Path

import ailevels
import ps_art
import candy2
import candy2_screen
import memscan as m
import sonidos
import trainer_overlay as ov
from drawn_overlay import DrawnOverlay
from modbase import modules

ERRORS = (ailevels.AiError, OSError)

FOLDER = Path(os.environ.get("APPDATA", ".")) / "FnafLauncher"
ZOOM, KEYS_FILE = FOLDER / "candy2_tamano.txt", FOLDER / "candy2_teclas.json"
KEY_CODES = {**{f"F{n}": 0x6F + n for n in (5, 6, 7, 9, 10, 11, 12)}, **{f"Num {n}": 0x60 + n for n in range(10)}}
ACTIONS = (("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("die", "Morir"), ("stop", "Parar el reloj"),
           ("restart", "Repetir la noche"), ("menu", "Ir al menú"), ("freeze", "Congelar"))


def pressed(code: int) -> bool:
    return bool(ov.U.GetAsyncKeyState(code) & 0x8001)


def load_keys(path: Path = KEYS_FILE, actions=ACTIONS) -> dict:
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        return {a: k for a, k in saved.items() if a in dict(actions) and k in KEY_CODES}
    except (OSError, ValueError, AttributeError):
        return {}


def backup_save(save: Path | None = None, folder: Path | None = None, name: str = "fivecandys2",
                copies: str = "copias_candy2") -> None:
    save = save or FOLDER.parent / "MMFApplications" / name
    if save.is_file():
        target = (folder or FOLDER / copies) / time.strftime(name + "_%Y-%m-%d_%H-%M-%S")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(save, target)


def exe_path(pid: int) -> Path | None:
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    try:
        text, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        ok = kernel.QueryFullProcessImageNameW(wintypes.HANDLE(handle), 0, text, ctypes.byref(size))
        return Path(text.value) if ok else None
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))


def load_art(exe: Path | None = None) -> bool:
    images = ps_art.load(exe, FOLDER / "candy2_art", candy2_screen.PICTURES)
    candy2_screen.set_art(images)
    return bool(images)


class Candy2Overlay(DrawnOverlay):
    logic, screen_module, zoom_file, actions, name = candy2, candy2_screen, ZOOM, ACTIONS, "Candy's 2"
    section, exe, sound, sound_names = "main", None, None, None
    sound_top, sound_sel, sound_chain, volume = 0, None, False, 70

    def __init__(self, root, on_close=None):
        if self.screen_module is candy2_screen:
            self.art2 = load_art()
        super().__init__(root, self.screen_module, self.zoom_file, on_close)
        self.pid = self.game = None
        self.cheats = self.logic.Cheats()
        self.keys, self.waiting, self.keys_page = self._load_keys(), None, False
        self._down: set = set()
        self._start()
        self.root.after(300, self._tick)

    def _load_keys(self) -> dict:
        return load_keys()

    def _keys_path(self) -> Path:
        return KEYS_FILE

    def _state(self) -> dict:
        return {"hover": self.hover, "message": self.message, "keys_page": self.keys_page, "waiting": self.waiting,
                "keys": dict(self.keys), "bindable": ACTIONS, "actions": ACTIONS, "stop_clock": self.cheats.stop_clock, "freeze": self.cheats.freeze,
                "nights": [(n, str(n) if n < 7 else candy2.NIGHTS[n]) for n in candy2.NIGHTS],
                "minigames": list(candy2.MINIGAMES), "section": self.section, "story": candy2.STORY,
                "sounds": self.sound_names, "sound_top": self.sound_top, "sound_sel": self.sound_sel,
                "sound_chain": self.sound_chain, "volume": self.volume, "online": bool(self.game), "radar": self._radar()}

    def _radar(self):
        if not self.game:
            return None
        try:
            return candy2.places(self.game) if self.game.in_night() else None
        except ERRORS:
            return None

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "page":
            self.keys_page, self.waiting = not self.keys_page, None
        elif kind == "bind":
            self.waiting = args[0]
            self._down = {name for name, code in KEY_CODES.items() if pressed(code)}
        elif kind == "do":
            self.run(args[0])
        elif kind == "night":
            self._game_call(self.logic.go_night, args[0])
        elif kind == "minigame":
            self._game_call(candy2.go_minigame, args[0])
        elif kind == "section":
            self.section, self.message = args[0], ""
            if self.section == "sounds":
                self.load_sounds()
        elif kind == "story":
            self.story(*args)
        elif kind == "unlock":
            self.unlock()
        elif kind == "sound":
            self.play_sound(args[0])
        elif kind == "scroll":
            self.scroll_sounds(args[0])
        elif kind == "stop_sound":
            if self.sound:
                self.sound.stop()
        elif kind == "chain":
            self.sound_chain = not self.sound_chain
        elif kind == "volume":
            self.volume = max(0, min(100, self.volume + args[0]))
            if self.sound:
                self.sound.set_volume(self.volume)

    def wheel(self, action: tuple | None, step: int) -> None:
        if self.open and self.section == "sounds":
            self.scroll_sounds(-3 * step)

    def _backup(self) -> None:
        backup_save()

    def story(self, screen: int, night: int | None) -> None:
        if not self.game:
            self.say(f"Abre {self.name}.")
            return
        try:
            self._backup()
        except OSError:
            self.say("No pude guardar una copia de la partida, así que no salto.")
            return
        self._game_call(self.logic.go_story, screen, night)

    def unlock(self) -> None:
        try:
            self.logic.unlock_all()
        except OSError as e:
            self.say(e)
            return
        if self.game:
            try:
                if self.game.screen() == self.logic.MENU:
                    self.logic.go_menu(self.game)
            except (ailevels.AiError, OSError):
                pass
        self.say("Desbloqueado. Sal al menú principal (o reabre el juego) para verlo.")

    def load_sounds(self) -> None:
        if self.sound:
            return
        if not self.exe:
            self.say(f"Abre {self.name}.")
            return
        try:
            library = sonidos.Library(self.exe)
        except (RuntimeError, OSError) as e:
            self.say(e)
            return
        self.sound = sonidos.Audio(library)
        self.sound.set_volume(self.volume)
        self.sound_names = [library.label(i) for i in range(len(library.names))]
        self._watch_sound()

    def play_sound(self, index: int) -> None:
        if not self.sound:
            return
        rows = self.screen_module.SOUND_ROWS
        self.sound_sel = index
        if not self.sound_top <= index < self.sound_top + rows:
            self.sound_top = max(0, index - rows // 2)
        try:
            self.sound.play(index)
        except RuntimeError as e:
            self.say(e)

    def scroll_sounds(self, rows: int) -> None:
        top = max(0, len(self.sound_names or []) - self.screen_module.SOUND_ROWS)
        self.sound_top = max(0, min(top, self.sound_top + rows))

    def _watch_sound(self) -> None:
        if self._closed:
            return
        index = self.sound.finished()
        if index is not None and self.sound_chain and index + 1 < len(self.sound.library.names):
            self.play_sound(index + 1)
            self._redraw()
        self.root.after(250, self._watch_sound)

    def close(self) -> None:
        if self.sound:
            self.sound.stop()
        super().close()

    def right_click(self, action: tuple) -> None:
        if action[0] == "bind":
            self.keys.pop(action[1], None)
            self.waiting = None
            self._save_keys()

    def run(self, key: str) -> None:
        if key == "stop":
            self.cheats.stop_clock = not self.cheats.stop_clock
        elif key == "freeze":
            self.cheats.freeze = not self.cheats.freeze
        elif key == "hour":
            self._game_call(candy2.next_hour)
        elif key == "win":
            self._game_call(lambda game: (candy2._need_night(game), backup_save(), candy2.win_night(game)))
        elif key == "die":
            self._game_call(candy2.die)
        elif key == "menu":
            self._game_call(candy2.go_menu)
        elif key == "restart":
            self._game_call(lambda game: (candy2._need_night(game),
                                          candy2.go_night(game, game.counter(candy2.NIGHT))))

    def _game_call(self, call, *args) -> None:
        if not self.game:
            self.say(f"Abre {self.name}.")
            return
        try:
            call(self.game, *args)
            self.message = ""
        except (ailevels.AiError, OSError) as e:
            self.say(e)

    def _save_keys(self) -> None:
        try:
            path = self._keys_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(self.keys), encoding="utf-8")
        except OSError as e:
            self.say(e)

    def read_keys(self, listening: bool) -> None:
        down = {name for name, code in KEY_CODES.items() if pressed(code)}
        new, self._down = down - self._down, down
        if not listening or not new:
            return
        name = sorted(new)[0]
        if self.waiting:
            self.keys = {a: k for a, k in self.keys.items() if k != name}
            self.keys[self.waiting] = name
            self.waiting = None
            self._save_keys()
            return
        for action, key in self.keys.items():
            if key == name:
                self.run(action)

    def _attach(self) -> None:
        if self.game and self.game.alive():
            return
        self.pid = self.game = self.hwnd = None
        pid = m.find_pid(self.logic.PROCESS)
        mods = modules(pid) if pid else None
        if mods:
            self.pid, self.game = pid, self.logic.Game(m.Proc(pid), mods[0][1])
            self.exe = self.exe or exe_path(pid)
            if self.screen_module is candy2_screen and not getattr(self, "art2", False):
                self.art2 = load_art(self.exe)

    def _tick(self, count: int = 0) -> None:
        if self._closed:
            return
        try:
            if count % 12 == 0:
                self._attach()
            self._follow(self.pid)
            self.read_keys(self._shown)
            if self.game:
                try:
                    self.cheats.step(self.game)
                except ailevels.AiError:
                    pass
            self._redraw()
        except Exception as e:
            self.message = f"Error: {e}"
        self.root.after(80, self._tick, count + 1)
