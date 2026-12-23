from __future__ import annotations

import os
from pathlib import Path

import flumpty2
import flumpty2_screen
import memscan as m
from candy2_overlay import KEY_CODES, backup_save, exe_path, load_keys, pressed
from drawn_overlay import DrawnOverlay
from flumpty_overlay import FlumptyOverlay

FOLDER = Path(os.environ.get("APPDATA", ".")) / "FnafLauncher"
ZOOM, KEYS_FILE = FOLDER / "flumpty2_tamano.txt", FOLDER / "flumpty2_teclas.json"
ACTIONS = (("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("battery", "Batería llena"),
           ("infinite", "Batería infinita"), ("freeze", "Congelar a todos"), ("god", "No me matan"),
           ("away", "Alejar a todos"), ("die", "Susto sorpresa"))
TOGGLES = {"infinite": "battery", "god": "god"}
SCARES = tuple(number for *_rest, number in flumpty2_screen.FACES)


class Flumpty2Overlay(FlumptyOverlay):

    name = "One Night at Flumpty's 2"
    keys_file = KEYS_FILE

    def __init__(self, root, on_close=None):
        DrawnOverlay.__init__(self, root, flumpty2_screen, ZOOM, on_close)
        self.pid = self.game = self.exe = None
        self.cheats = flumpty2.Cheats()
        self.keys, self.waiting, self.section = load_keys(KEYS_FILE, ACTIONS), None, "main"
        self._down: set = set()
        self._unlocked = flumpty2.unlocked()
        self._start()
        self.root.after(300, self._tick)

    def _state(self) -> dict:
        night = bool(self.game and self.game.in_night())
        hour = fraction = None
        status = ""
        where: dict = {}
        if night:
            try:
                ticks = self.game.get("nighttime")
                if ticks is not None:
                    hour = min(5, int(ticks // flumpty2.HOUR_TICKS))
                    status = f"{hour or 12} AM   {max(0, min(99, int(ticks * 100 // flumpty2.NIGHT_END)))} %"
                power = self.game.get("battery")
                fraction = None if power is None else max(0.0, min(1.0, power))
                where = flumpty2.places(self.game)
            except (OSError, TypeError, ValueError):
                where = {}
        on = {"infinite": self.cheats.battery, "god": self.cheats.god, "freeze": self.cheats.freeze}
        return {"hover": self.hover, "message": self.message, "section": self.section, "waiting": self.waiting,
                "keys": dict(self.keys), "bindable": ACTIONS, "actions": ACTIONS, "on": on, "hours": flumpty2.HOURS,
                "hour": hour, "battery": fraction, "where": where, "status": status, "still": sorted(self.cheats.still),
                "freeze": self.cheats.freeze, "unlocked": self._unlocked}

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "section":
            self.section, self.waiting, self.message = args[0], None, ""
            if self.section == "game":
                self._unlocked = flumpty2.unlocked()
        elif kind == "bind":
            self.waiting = args[0]
            self._down = {name for name, code in KEY_CODES.items() if pressed(code)}
        elif kind == "do":
            self.run(args[0])
        elif kind == "clock":
            now = self.game.get("nighttime") if self.game else None
            if now is None:
                self.say(f"Abre {self.name}." if not self.game else "Solo funciona con una noche en marcha.")
            else:
                self._game_call(flumpty2.go_hour, max(0, min(5, int(now // flumpty2.HOUR_TICKS) + args[0])))
        elif kind == "still":
            self.cheats.still ^= {args[0]}
        elif kind == "still_all":
            self.cheats.toggle_all()
        elif kind == "away":
            self._game_call(flumpty2.send_away, args[0] if args else None)
        elif kind == "scare":
            self._game_call(flumpty2.scare, args[0])
        elif kind == "unlock":
            self.unlock()

    def run(self, key: str) -> None:
        if key in TOGGLES:
            setattr(self.cheats, TOGGLES[key], not getattr(self.cheats, TOGGLES[key]))
        elif key == "freeze":
            self.cheats.toggle_all()
        elif key == "hour":
            self._game_call(lambda g: (self._backup_if_last(g), flumpty2.next_hour(g)))
        elif key == "win":
            self._game_call(lambda g: (g.need_night(), self._backup(), flumpty2.win_night(g)))
        elif key == "battery":
            self._game_call(flumpty2.full_battery)
        elif key == "away":
            self._game_call(flumpty2.send_away, None)
        elif key == "die":
            import random
            self._game_call(flumpty2.scare, random.choice(SCARES))

    def _backup(self) -> None:
        backup_save(flumpty2.SAVE, FOLDER / "copias_flumpty2", "savedata_onaf2", "copias_flumpty2")

    def _backup_if_last(self, game) -> None:
        game.need_night()
        if int((game.get("nighttime") or 0) // flumpty2.HOUR_TICKS) >= 5:
            self._backup()

    def unlock(self) -> None:
        try:
            self._backup()
            flumpty2.unlock_all()
        except OSError as e:
            self.say(e)
            return
        if self.game:
            for name in ("UnlockedHard", "UnlockedStar"):
                self.game.set(name, 1)
        self._unlocked = flumpty2.unlocked()
        self.say("Desbloqueado. Si el menú sigue gris, sal al título y vuelve a entrar.")

    def _attach(self) -> None:
        if self.game and m.find_pid(flumpty2.PROCESS) == self.pid:
            return
        self.pid = self.game = self.hwnd = None
        pid = m.find_pid(flumpty2.PROCESS)
        path = exe_path(pid) if pid else None
        if path and (path.parent / "data.win").is_file():
            self.pid, self.exe = pid, path
            self.game = flumpty2.Game(m.Proc(pid), path.parent / "data.win")
            flumpty2_screen.GAME_DIR = path.parent
            flumpty2_screen.clear_cache()
            self.game._refresh_later()
