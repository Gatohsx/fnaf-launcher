from __future__ import annotations

import time
from pathlib import Path

import ailevels
import fnaf1
import fnaf1_screen
import ps_art
from i18n import tr
from candy2_overlay import FOLDER, Candy2Overlay, exe_path, load_keys

ZOOM, KEYS_FILE = FOLDER / "fnaf1_tamano.txt", FOLDER / "fnaf1_teclas.json"
ACTIONS = (("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("stop", "Parar el reloj"), ("freeze", "Congelar"),
           ("energy", "Energía infinita"), ("restart", "Repetir la noche"), ("menu", "Ir al menú"))
MESSAGE_SECONDS = 8
ART = {"map": 165, **fnaf1_screen.FACES}


def load_art(exe: Path | None = None) -> bool:
    images = ps_art.load(exe, FOLDER / "fnaf1_art", ART)
    fnaf1_screen.set_art(images)
    return images.get("map") is not None


class Fnaf1Overlay(Candy2Overlay):
    logic, screen_module, zoom_file, actions, name = fnaf1, fnaf1_screen, ZOOM, ACTIONS, "Five Nights at Freddy's"

    def __init__(self, root, on_close=None):
        self.art = load_art()
        self.section, self.levels = "main", [0] * 4
        self.pick = None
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
                return {"hour": fnaf1.hour(self.game) or 12, "night": fnaf1.night(self.game),
                        "power": fnaf1.power(self.game), "usage": max(0, min(5, self.game.counter(fnaf1.USAGE)))}
        except (ailevels.AiError, OSError):
            pass
        return None

    def _state(self) -> dict:
        if self.message and time.monotonic() - self._said > MESSAGE_SECONDS:
            self.message = ""
        radar = self._radar()
        if radar is None:
            self.pick = None
        return {"pick": self.pick, "route": fnaf1.ROUTES.get(self.pick, ()), "hover": self.hover, "message": self.message, "keys_page": self.keys_page, "waiting": self.waiting,
                "keys": dict(self.keys), "actions": ACTIONS, "stop_clock": self.cheats.stop_clock,
                "freeze": self.cheats.freeze, "energy": self.cheats.energy, "status": self._status(),
                "nights": [(n, str(n) if n < 7 else "C") for n in fnaf1.NIGHTS],
                "section": self.section, "levels": list(self.levels), "radar": radar,
                "secret_screens": fnaf1.SECRET_SCREENS, "photo": self.cheats.photo,
                "demo": self.cheats.demo, "lives_mode": self.cheats.lives_mode, "lives": self.cheats.lives,
                "safe": self.cheats.safe, "saved": self.cheats.saved}

    def _radar(self):
        try:
            return fnaf1.places(self.game) if self.game and self.game.in_night() else None
        except (ailevels.AiError, OSError):
            return None

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "night":
            if args[0] == 7:
                self.act(("section", "custom"))
            else:
                self._game_call(fnaf1.go_night, args[0])
        elif kind == "pick":
            self.pick = None if self.pick == args[0] else args[0]
        elif kind == "send":
            who, self.pick = self.pick, None
            if who:
                self._send(who, args[0])
        elif kind == "level":
            self.levels[args[0]] = max(0, min(fnaf1.MAX_AI, self.levels[args[0]] + args[1]))
        elif kind == "preset":
            self.levels = [args[0]] * 4
        elif kind == "custom":
            self._custom_start()
        elif kind == "preset87":
            self.levels = [9, 8, 7, 1]
            self.say("1987 puesto. En el juego, Custom Night con eso y Play = susto escondido.")
        elif kind == "egg":
            if not self.game:
                self.say(f"Abre {self.name}.")
                return
            try:
                self.say(fnaf1.egg(self.game, args[0]))
            except (ailevels.AiError, OSError) as e:
                self.say(e)
        elif kind == "demo":
            self.cheats.set_demo(not self.cheats.demo)
            self.say("Modo DEMO encendido: vuelve al título. Hay copia del guardado." if self.cheats.demo else "Modo DEMO apagado.")
        elif kind == "lives":
            self.cheats.set_lives(not self.cheats.lives_mode)
            self.say("Modo vidas: tienes 5." if self.cheats.lives_mode else "Modo vidas apagado.")
        elif kind == "safe":
            self.cheats.safe = not self.cheats.safe
            self.say("Modo seguro: si un susto iba a cerrar el juego, te lleva al título." if self.cheats.safe else "Modo seguro apagado.")
        elif kind == "photo":
            self.cheats.photo = 0 if self.cheats.photo == args[0] else args[0]
        elif kind == "secret":
            self._game_call(fnaf1.go_secret, args[0])
        elif kind == "apply":
            self._game_call(lambda game: (fnaf1.set_levels(game, self.levels), None))
        elif kind == "section":
            self.section, self.message = args[0], ""
            if self.section == "custom" and self.game:
                try:
                    self.levels = fnaf1.levels(self.game)
                except (ailevels.AiError, OSError):
                    pass
        else:
            super().act(action)

    def _send(self, who: str, where: str) -> None:
        if not self.game:
            return
        try:
            fnaf1.send(self.game, who, where)
        except (ailevels.AiError, OSError) as e:
            self.say(e)
            return
        if where.startswith("puerta"):
            self.say(tr("{} va a tu puerta. ¡Ciérrala!").format(who))
        elif who == "Foxy" and where == "2A":
            self.say("¡Foxy viene corriendo! Cierra la puerta izquierda.")
        else:
            text = "{} va a la cámara {}." if self.cheats.freeze else "{} va a la cámara {}. Con «Congelar» se queda ahí."
            self.say(tr(text).format(who, where))

    def _custom_start(self) -> None:
        if not self.game:
            self.say(f"Abre {self.name}.")
            return
        levels = list(self.levels)
        try:
            fnaf1.go_night(self.game, 7, levels)
            self.message = ""
        except ailevels.AiError:
            try:
                fnaf1.go_night(self.game, 7)
            except (ailevels.AiError, OSError) as e:
                self.say(e)
                return
            self.cheats.pending, self.cheats._pending_since = levels, None
            self.say("Noche personalizada: la IA se pone a los 3 segundos de empezar.")
        except OSError as e:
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
        elif key == "energy":
            self.cheats.energy = not self.cheats.energy
        elif key == "hour":
            self._game_call(fnaf1.next_hour)
            self.cheats.rebase()
        elif key == "win":
            self._game_call(fnaf1.win_night)
            self.cheats.rebase()
            if not self.message:
                self.say("6 AM: el juego sube la noche guardada. Hay copia del guardado.")
        elif key == "restart":
            self._game_call(fnaf1.restart)
        elif key == "menu":
            self._game_call(fnaf1.go_menu)
