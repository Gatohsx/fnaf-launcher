from __future__ import annotations

import time
from pathlib import Path

import ailevels
import fnaf2
import fnaf2_screen
import ps_art
from candy2_overlay import FOLDER, Candy2Overlay, exe_path, load_keys

ZOOM, KEYS_FILE = FOLDER / "fnaf2_tamano.txt", FOLDER / "fnaf2_teclas.json"
ACTIONS = (("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("stop", "Parar el reloj"), ("freeze", "Congelar"),
           ("flashlight", "Linterna infinita"), ("music", "Caja de música infinita"), ("restart", "Repetir la noche"),
           ("menu", "Ir al menú"))
MESSAGE_SECONDS = 8
ART = {"map": 3, "toy freddy": 353, "toy bonnie": 347, "toy chica": 577, "mangle": 578, "balloon boy": 345,
       "old freddy": 552, "old bonnie": 340, "old chica": 339, "old foxy": 342, "golden freddy": 579}


def load_art(exe: Path | None = None) -> bool:
    images = ps_art.load(exe, FOLDER / "fnaf2_art", ART)
    fnaf2_screen.set_art(images)
    return images.get("map") is not None


class Fnaf2Overlay(Candy2Overlay):
    logic, screen_module, zoom_file, actions, name = fnaf2, fnaf2_screen, ZOOM, ACTIONS, "Five Nights at Freddy's 2"

    def __init__(self, root, on_close=None):
        self.art = load_art()
        self.section, self.levels = "main", [0] * len(fnaf2.ANIMATRONICS)
        self.exe = self.sound = self.sound_names = None
        self._said = 0.0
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
                hour = fnaf2.hour(self.game)
                return {"hour": hour, "night": fnaf2.night(self.game), "battery": fnaf2.battery(self.game),
                        "music": fnaf2.music(self.game)}
        except (ailevels.AiError, OSError):
            pass
        return None

    def _state(self) -> dict:
        if self.message and time.monotonic() - self._said > MESSAGE_SECONDS:
            self.message = ""
        return {"hover": self.hover, "message": self.message, "keys_page": self.keys_page, "waiting": self.waiting,
                "keys": dict(self.keys), "actions": ACTIONS, "stop_clock": self.cheats.stop_clock,
                "freeze": self.cheats.freeze, "flashlight": self.cheats.flashlight, "music": self.cheats.music,
                "status": self._status(), "nights": [(n, str(n) if n < 7 else "C") for n in fnaf2.NIGHTS],
                "section": self.section, "levels": list(self.levels), "radar": self._radar(),
                "secret_screens": fnaf2.SECRET_SCREENS, "minigames": fnaf2.MINIGAMES, "challenges": fnaf2.CHALLENGES,
                "hold": self.cheats.hold is not None, "safe": self.cheats.safe, "rare": self.cheats.rare, "rare_list": fnaf2.RARE, "saved": self.cheats.saved}

    def _radar(self):
        try:
            return fnaf2.places(self.game) if self.game and self.game.in_night() else None
        except (ailevels.AiError, OSError):
            return None

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "night":
            if args[0] == 7:
                self.act(("section", "custom"))
            else:
                self._game_call(fnaf2.go_night, args[0])
        elif kind == "level":
            self.levels[args[0]] = max(0, min(fnaf2.MAX_AI, self.levels[args[0]] + args[1]))
        elif kind == "preset":
            self.levels = [args[0]] * len(self.levels)
        elif kind == "challenge":
            self.levels = fnaf2.challenge_levels(args[0])
            self.say(f"Reto «{fnaf2.CHALLENGES[args[0]][0]}» cargado: pulsa Empezar la Custom Night.")
        elif kind == "custom":
            self._custom_start()
        elif kind == "egg":
            if not self.game:
                self.say(f"Abre {self.name}.")
                return
            try:
                self.say(fnaf2.egg(self.game, args[0]))
            except (ailevels.AiError, OSError) as e:
                self.say(e)
        elif kind == "rare":
            self.cheats.rare = None if self.cheats.rare == args[0] else args[0]
            self.say("Dado raro fijado: se nota al volver a la oficina o al mirar las cámaras." if self.cheats.rare else "Dado raro suelto otra vez.")
        elif kind == "safe":
            self.cheats.safe = not self.cheats.safe
            self.say("Modo seguro: si un susto iba a cerrar el juego, te lleva al título." if self.cheats.safe else "Modo seguro apagado.")
        elif kind == "secret":
            self._game_call(fnaf2.go_secret, args[0])
        elif kind == "apply":
            self._apply()
        elif kind == "section":
            self.section, self.message = args[0], ""
            if self.section == "custom" and self.game:
                try:
                    self.levels = fnaf2.levels(self.game)
                except (ailevels.AiError, OSError):
                    pass
        else:
            super().act(action)

    def _apply(self) -> None:
        if not self.game:
            self.say(f"Abre {self.name}.")
            return
        if self.cheats.hold is not None and self.cheats.hold == self.levels:
            self.cheats.hold = None
            self.say("IA suelta: el juego vuelve a llevarla.")
            return
        try:
            fnaf2.set_levels(self.game, self.levels)
        except (ailevels.AiError, OSError) as e:
            self.say(e)
            return
        self.cheats.hold = list(self.levels)
        self.say("IA puesta y mantenida en esta noche. Otro clic la suelta.")

    def _custom_start(self) -> None:
        if not self.game:
            self.say(f"Abre {self.name}.")
            return
        try:
            fnaf2.start_custom(self.game, self.cheats, self.levels)
            self.say("Custom Night: pongo los niveles y empiezo en un momento.")
        except (ailevels.AiError, OSError) as e:
            self.say(e)

    def wheel(self, action: tuple | None, step: int) -> None:
        if action and action[0] == "level":
            self.act(("level", action[1], 5 * step))

    def unlock(self) -> None:
        self.say("En este juego no hay nada que desbloquear.")

    def run(self, key: str) -> None:
        if key == "stop":
            self.cheats.stop_clock = not self.cheats.stop_clock
        elif key == "freeze":
            self.cheats.freeze = not self.cheats.freeze
        elif key == "flashlight":
            self.cheats.flashlight = not self.cheats.flashlight
        elif key == "music":
            self.cheats.music = not self.cheats.music
        elif key == "hour":
            self._game_call(fnaf2.next_hour)
            self.cheats.rebase()
        elif key == "win":
            self._game_call(fnaf2.win_night)
            self.cheats.rebase()
            if not self.message:
                self.say("6 AM: el juego sube la noche guardada. Hay copia del guardado.")
        elif key == "restart":
            self._game_call(fnaf2.restart)
        elif key == "menu":
            self._game_call(fnaf2.go_menu)
