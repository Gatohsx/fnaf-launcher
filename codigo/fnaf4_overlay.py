from __future__ import annotations

import time
from pathlib import Path

import ailevels
import fnaf4
import fnaf4_screen
import memscan
import ps_art
from candy2_overlay import FOLDER, Candy2Overlay, exe_path, load_keys

ZOOM, KEYS_FILE = FOLDER / "fnaf4_tamano.txt", FOLDER / "fnaf4_teclas.json"
ACTIONS = (("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("stop", "Parar el reloj"), ("freeze", "Congelar a las pesadillas"),
           ("safe", "Reintentar al morir"), ("restart", "Repetir la noche"), ("menu", "Ir al título"))
MESSAGE_SECONDS = 8
ART = {"title": 627, "bonnie": 906, "chica": 919, "foxy": 921, "fredbear": 922, "freddy": 924}


def load_art(exe: Path | None = None) -> bool:
    images = ps_art.load(exe, FOLDER / "fnaf4_art", ART)
    fnaf4_screen.set_art(images)
    return images.get("bonnie") is not None


class Fnaf4Overlay(Candy2Overlay):
    logic, screen_module, zoom_file, actions, name = fnaf4, fnaf4_screen, ZOOM, ACTIONS, "Five Nights at Freddy's 4"

    def __init__(self, root, on_close=None):
        self.art = load_art()
        self.section, self.levels = "main", [0] * len(fnaf4.ANIMATRONICS)
        self.exe = self.sound = self.sound_names = None
        self._said = 0.0
        self._halloween, self._halloween_at = False, 0.0
        super().__init__(root, on_close)

    def say(self, text) -> None:
        self._said = time.monotonic()
        super().say(text)

    def _attach(self) -> None:
        super()._attach()
        if not self.art and self.pid:
            self.art = load_art(exe_path(self.pid))

    def _load_keys(self) -> dict:
        return load_keys(KEYS_FILE, ACTIONS)

    def _keys_path(self):
        return KEYS_FILE

    def _status(self):
        if not self.game:
            return None
        try:
            if self.game.in_night():
                return {"hour": fnaf4.hour(self.game), "night": fnaf4.night(self.game), "levels": fnaf4.levels(self.game)}
        except (ailevels.AiError, OSError):
            pass
        return None

    def _switches(self):
        try:
            return fnaf4.switches(self.game) if self.game and self.game.in_night() else {}
        except (ailevels.AiError, OSError):
            return {}

    def _cheat_mode(self) -> bool:
        try:
            return bool(self.game and self.game.counter(fnaf4.CHEAT_MODE))
        except (ailevels.AiError, OSError):
            return False

    def _halloween_open(self) -> bool:
        now = time.monotonic()
        if now - self._halloween_at > 2:
            self._halloween_at = now
            try:
                self._halloween = bool(memscan.find_pid(fnaf4.HALLOWEEN)) and not self.game
            except OSError:
                self._halloween = False
        return self._halloween

    def _state(self) -> dict:
        if self.message and time.monotonic() - self._said > MESSAGE_SECONDS:
            self.message = ""
        return {"hover": self.hover, "message": self.message, "keys_page": self.keys_page, "waiting": self.waiting,
                "keys": dict(self.keys), "actions": ACTIONS, "stop_clock": self.cheats.stop_clock, "freeze": self.cheats.freeze,
                "safe": self.cheats.safe, "status": self._status(), "halloween": self._halloween_open(), "section": self.section, "levels": list(self.levels),
                "nights": [(n, str(n) if n < 7 else "N" if n == 7 else "20") for n in fnaf4.NIGHTS],
                "secret_screens": fnaf4.SECRET_SCREENS, "hold": self.cheats.hold is not None, "switches": self._switches(),
                "switch_list": [(key, label) for key, _oi, label, _note in fnaf4.SWITCHES], "cheats": self._cheat_mode()}

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "night":
            self._game_call(fnaf4.go_night, self.cheats, args[0])
        elif kind == "level":
            self.levels[args[0]] = max(0, min(fnaf4.MAX_AI, self.levels[args[0]] + args[1]))
        elif kind == "preset":
            self.levels = [args[0]] * len(self.levels)
        elif kind == "levels":
            self.levels = list(args[0])
        elif kind == "apply":
            self._apply()
        elif kind == "switch":
            self._switch(args[0])
        elif kind == "egg":
            if not self.game:
                self.say(f"Abre {self.name}.")
                return
            try:
                self.say(fnaf4.egg(self.game, args[0]))
            except (ailevels.AiError, OSError) as e:
                self.say(e)
        elif kind == "unlock":
            self._unlock_save()
        elif kind == "screen":
            self._game_call(fnaf4.go_secret, args[0])
        elif kind == "section":
            self.section, self.message = args[0], ""
            if self.section == "ai" and self.game:
                try:
                    self.levels = fnaf4.levels(self.game)
                except (ailevels.AiError, OSError):
                    pass
        else:
            super().act(action)

    def _switch(self, key: str) -> None:
        if not self.game:
            self.say(f"Abre {self.name}.")
            return
        try:
            on = fnaf4.switch(self.game, key)
        except (ailevels.AiError, OSError) as e:
            self.say(e)
            return
        note = next(n for k, _oi, _label, n in fnaf4.SWITCHES if k == key)
        if on:
            self.say(note)
        else:
            self.say("Apagado.")

    def _unlock_save(self) -> None:
        try:
            copy = fnaf4.unlock_all()
        except OSError as e:
            self.say(f"No pude escribir el guardado: {e}")
            return
        if self.game:
            try:
                if self.game.screen() in (fnaf4.TITLE, fnaf4.EXTRAS):
                    fnaf4.go_menu(self.game)
            except (ailevels.AiError, OSError):
                pass
        self.say("Todo desbloqueado en el guardado. Hay copia del anterior. Cierra y abre el juego para verlo." if copy
                 else "Todo desbloqueado en el guardado. Cierra y abre el juego para verlo.")

    def _apply(self) -> None:
        if not self.game:
            self.say(f"Abre {self.name}.")
            return
        if self.cheats.hold is not None and self.cheats.hold == self.levels:
            self.cheats.hold = None
            self.say("IA suelta: el juego vuelve a llevarla.")
            return
        try:
            fnaf4.set_levels(self.game, self.levels)
        except (ailevels.AiError, OSError) as e:
            self.say(e)
            return
        self.cheats.hold = list(self.levels)
        self.say("IA puesta y mantenida en esta noche. Otro clic la suelta.")

    def wheel(self, action: tuple | None, step: int) -> None:
        if action and action[0] == "level":
            self.act(("level", action[1], 2 * step))

    def unlock(self) -> None:
        self._unlock_save()

    def run(self, key: str) -> None:
        if key == "stop":
            self.cheats.stop_clock = not self.cheats.stop_clock
            if self.cheats.stop_clock:
                self.say("Reloj parado. A las 5 AM se queda en las 4: el juego pasa de noche en el mismo cuadro.")
        elif key == "freeze":
            self.cheats.freeze = not self.cheats.freeze
        elif key == "safe":
            self.cheats.safe = not self.cheats.safe
            if self.cheats.safe:
                self.say("Reintentar al morir: si te alcanzan, empieza la misma noche otra vez.")
            else:
                self.say("Reintentar al morir apagado.")
        elif key == "hour":
            self._game_call(fnaf4.next_hour)
            self.cheats.rebase()
        elif key == "win":
            self._game_call(fnaf4.win_night)
            self.cheats.rebase()
            if not self.message:
                self.say("6 AM: el juego sube la noche guardada. Hay copia del guardado.")
        elif key == "restart":
            self._game_call(fnaf4.restart, self.cheats)
        elif key == "menu":
            self._game_call(fnaf4.go_menu)
