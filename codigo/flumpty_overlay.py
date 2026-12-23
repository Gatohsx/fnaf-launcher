from __future__ import annotations

import json
import os
from pathlib import Path

import flumpty
import flumpty_art
import flumpty_screen
import memscan as m
from candy2_overlay import KEY_CODES, backup_save, exe_path, load_keys, pressed
from drawn_overlay import DrawnOverlay

FOLDER = Path(os.environ.get("APPDATA", ".")) / "FnafLauncher"
ZOOM, KEYS_FILE = FOLDER / "flumpty_tamano.txt", FOLDER / "flumpty_teclas.json"
ACTIONS = (("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("power", "Energía llena"),
           ("infinite", "Energía infinita"), ("freeze", "Congelar a todos"), ("god", "No me matan"),
           ("away", "Alejar a todos"), ("die", "Morir"))
TOGGLES = {"infinite": "power", "god": "god"}


def backup_flumpty() -> None:
    backup_save(flumpty.SAVE, FOLDER / "copias_flumpty", "savedata_onaf1", "copias_flumpty")


class FlumptyOverlay(DrawnOverlay):
    name = "One Night at Flumpty's"

    def __init__(self, root, on_close=None):
        super().__init__(root, flumpty_screen, ZOOM, on_close)
        self.pid = self.game = self.exe = None
        self.cheats = flumpty.Cheats()
        self.keys, self.waiting, self.section = load_keys(KEYS_FILE, ACTIONS), None, "main"
        self._down: set = set()
        self._unlocked = flumpty.unlocked()
        self._start()
        self.root.after(300, self._tick)

    def _state(self) -> dict:
        night = bool(self.game and self.game.in_night())
        hour = status = fraction = None
        if night:
            hour = self.game.get("NT")
            power = self.game.get("dpower")
            hour = int(hour) if hour is not None else None
            status = f"{hour} AM" if hour is not None else ""
            if power is not None:
                fraction = max(0.0, min(1.0, power / flumpty.FULL_POWER))
                status += f"   {max(0, round(power * 100 / flumpty.FULL_POWER))} %"
        where = {}
        if night:
            try:
                where = flumpty.places(self.game)
            except (OSError, TypeError, ValueError):
                where = {}
        on = {"infinite": self.cheats.power, "god": self.cheats.god, "freeze": self.cheats.freeze}
        return {"hover": self.hover, "message": self.message, "section": self.section, "waiting": self.waiting,
                "keys": dict(self.keys), "bindable": ACTIONS, "actions": ACTIONS, "on": on, "hours": flumpty.HOURS,
                "hour": hour, "power": fraction, "where": where, "status": status or "", "still": sorted(self.cheats.still),
                "freeze": self.cheats.freeze, "debug": self.cheats.debug, "unlocked": self._unlocked,
                "characters": [(k, n, kill) for k, n, _d, kill, _h in flumpty.CHARACTERS]}

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "section":
            self.section, self.waiting, self.message = args[0], None, ""
            if self.section == "game":
                self._unlocked = flumpty.unlocked()
        elif kind == "bind":
            self.waiting = args[0]
            self._down = {name for name, code in KEY_CODES.items() if pressed(code)}
        elif kind == "do":
            self.run(args[0])
        elif kind == "hour":
            self._game_call(flumpty.go_hour, args[0])
        elif kind == "clock":
            order = [h for h, _l in flumpty.HOURS]
            now = self.game.get("NT") if self.game else None
            if now is not None and int(now) in order:
                self._game_call(flumpty.go_hour, order[max(0, min(len(order) - 1, order.index(int(now)) + args[0]))])
            elif not self.game:
                self.say(f"Abre {self.name}.")
        elif kind == "still":
            self.cheats.still ^= {args[0]}
        elif kind == "still_all":
            self.cheats.toggle_all()
        elif kind == "away":
            self._game_call(flumpty.send_away, args[0])
        elif kind == "scare":
            self._game_call(flumpty.scare, args[0])
        elif kind == "debug":
            self.cheats.debug = not self.cheats.debug
        elif kind == "unlock":
            self.unlock()

    def right_click(self, action: tuple) -> None:
        if action[0] == "bind":
            self.keys.pop(action[1], None)
            self.waiting = None
            self._save_keys()

    def run(self, key: str) -> None:
        if key in TOGGLES:
            setattr(self.cheats, TOGGLES[key], not getattr(self.cheats, TOGGLES[key]))
        elif key == "freeze":
            self.cheats.toggle_all()
        elif key == "hour":
            self._game_call(lambda g: (self._backup_if_last(g), flumpty.next_hour(g)))
        elif key == "win":
            self._game_call(lambda g: (g.need_night(), self._backup(), flumpty.win_night(g)))
        elif key == "power":
            self._game_call(flumpty.full_power)
        elif key == "away":
            self._game_call(flumpty.send_away, None)
        elif key == "die":
            self._game_call(flumpty.scare, 1)

    def _backup(self) -> None:
        backup_flumpty()

    def _backup_if_last(self, game) -> None:
        game.need_night()
        if game.get("NT") == 5:
            self._backup()

    def unlock(self) -> None:
        try:
            self._backup()
            flumpty.unlock_all()
        except OSError as e:
            self.say(e)
            return
        if self.game:
            for name in ("UnlockedHard", "UnlockedStar"):
                self.game.set(name, 1)
        self._unlocked = flumpty.unlocked()
        self.say("Desbloqueado. Si el menú sigue gris, sal al título y vuelve a entrar.")

    def _game_call(self, call, *args) -> None:
        if not self.game:
            self.say(f"Abre {self.name}.")
            return
        try:
            call(self.game, *args)
            self.message = ""
        except (flumpty.NoNight, OSError) as e:
            self.say(e)

    def _save_keys(self) -> None:
        try:
            path = getattr(self, "keys_file", KEYS_FILE)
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
        if self.game and m.find_pid(flumpty.PROCESS) == self.pid:
            return
        self.pid = self.game = self.hwnd = None
        pid = m.find_pid(flumpty.PROCESS)
        path = exe_path(pid) if pid else None
        if path and (path.parent / "data.win").is_file():
            self.pid, self.exe = pid, path
            self.game = flumpty.Game(m.Proc(pid), path.parent / "data.win")
            flumpty_art.GAME_DIR = path.parent
            flumpty_screen.clear_cache()
            self.game._refresh_later()

    def _tick(self, count: int = 0) -> None:
        if self._closed:
            return
        try:
            if count % 25 == 0:
                self._attach()
            self._follow(self.pid)
            self.read_keys(self._shown)
            if self.game:
                self.cheats.step(self.game)
            if count % 4 == 0:
                self._redraw()
        except Exception as e:
            self.message = f"Error: {e}"
        self.root.after(30, self._tick, count + 1)
