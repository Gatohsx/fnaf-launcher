from __future__ import annotations

import os
from pathlib import Path

import flumpty3
import flumpty3_screen
import memscan as m
from candy2_overlay import KEY_CODES, backup_save, exe_path, load_keys, pressed
from drawn_overlay import DrawnOverlay
from flumpty_overlay import FlumptyOverlay

FOLDER = Path(os.environ.get("APPDATA", ".")) / "FnafLauncher"
ZOOM, KEYS_FILE = FOLDER / "flumpty3_tamano.txt", FOLDER / "flumpty3_teclas.json"
ACTIONS = (("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("warm", "Sin frío"),
           ("doors", "Puertas infinitas"), ("photos", "Fotos infinitas"), ("freeze", "Congelar a todos"),
           ("god", "No me matan"), ("die", "Susto sorpresa"))
TOGGLES = ("warm", "doors", "photos", "god")


class Flumpty3Overlay(FlumptyOverlay):

    name = "One Night at Flumpty's 3"
    keys_file = KEYS_FILE

    def __init__(self, root, on_close=None):
        DrawnOverlay.__init__(self, root, flumpty3_screen, ZOOM, on_close)
        self.pid = self.game = self.exe = None
        self.cheats = flumpty3.Cheats()
        self.keys, self.waiting, self.section = load_keys(KEYS_FILE, ACTIONS), None, "main"
        self._down: set = set()
        self._beaten = flumpty3.nights_beaten()
        self._start()
        self.root.after(300, self._tick)

    def _state(self) -> dict:
        night = bool(self.game and self.game.in_night())
        hour, status, photos = None, "", None
        if night:
            value = self.game.get("currHour")
            hour = int(value) if value is not None else None
            shots = self.game.get("snapshotNum")
            photos = int(shots) if shots is not None else None
            number = self.game.get("onNight")
            if number is not None:
                status = f"N{int(number)}"
        on = {key: getattr(self.cheats, key) for key in TOGGLES}
        on["freeze"] = self.cheats.freeze
        return {"hover": self.hover, "message": self.message, "section": self.section, "waiting": self.waiting,
                "keys": dict(self.keys), "bindable": ACTIONS, "actions": ACTIONS, "on": on, "hours": flumpty3.HOURS,
                "hour": hour, "photos": photos, "status": status, "still": sorted(self.cheats.still), "freeze": self.cheats.freeze,
                "radar": self._radar(), "beaten": self._beaten, "characters": [(k, n) for k, n, _t in flumpty3.CHARACTERS]}

    def _radar(self):
        try:
            return flumpty3.places(self.game) if self.game and self.game.in_night() else None
        except (OSError, ValueError):
            return None

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "section":
            self.section, self.waiting, self.message = args[0], None, ""
            self._beaten = flumpty3.nights_beaten()
        elif kind == "bind":
            self.waiting = args[0]
            self._down = {name for name, code in KEY_CODES.items() if pressed(code)}
        elif kind == "do":
            self.run(args[0])
        elif kind == "hour":
            self._game_call(flumpty3.go_hour, args[0])
        elif kind == "still":
            self.cheats.still ^= {args[0]}
        elif kind == "clock":
            self._game_call(lambda g: flumpty3.go_hour(g, max(0, min(5, int(g.get("currHour") or 0) + args[0]))))
        elif kind == "scare":
            self._game_call(flumpty3.scare, args[0])
        elif kind == "flash":
            self._game_call(flumpty3.golden_flash)
        elif kind == "still_all":
            self.cheats.toggle_all()

    def run(self, key: str) -> None:
        if key in TOGGLES:
            setattr(self.cheats, key, not getattr(self.cheats, key))
        elif key == "freeze":
            self.cheats.toggle_all()
        elif key == "hour":
            self._game_call(lambda g: (self._backup_if_last(g), flumpty3.next_hour(g)))
        elif key == "win":
            self._game_call(lambda g: (g.need_night(), self._backup(), flumpty3.win_night(g)))
        elif key == "die":
            self._game_call(flumpty3.die)

    def _backup(self) -> None:
        backup_save(flumpty3.SAVE, FOLDER / "copias_flumpty3", "savedata_onaf3", "copias_flumpty3")

    def _backup_if_last(self, game) -> None:
        game.need_night()
        if game.get("currHour") == 5:
            self._backup()

    def _game_call(self, call, *args) -> None:
        if not self.game:
            self.say(f"Abre {self.name}.")
            return
        try:
            call(self.game, *args)
            self.message = ""
        except (flumpty3.NoNight, OSError) as e:
            self.say(e)

    def _attach(self) -> None:
        if self.game and m.find_pid(flumpty3.PROCESS) == self.pid:
            return
        self.pid = self.game = self.hwnd = None
        pid = m.find_pid(flumpty3.PROCESS)
        path = exe_path(pid) if pid else None
        if path and path.is_file():
            self.pid, self.exe = pid, path
            self.game = flumpty3.Game(m.Proc(pid), path)
            flumpty3_screen.GAME_DIR = path.parent
            flumpty3_screen.clear_cache()
