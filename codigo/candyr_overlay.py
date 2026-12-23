from __future__ import annotations

import time
from pathlib import Path

import ailevels
from i18n import tr
import candyr
import candyr_screen
import ps_art
from candy2_overlay import FOLDER, Candy2Overlay, exe_path, load_keys

ZOOM, KEYS_FILE = FOLDER / "candyr_tamano.txt", FOLDER / "candyr_teclas.json"
ACTIONS = (("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("stop", "Parar el reloj"), ("freeze", "Congelar"),
           ("energy", "Energía infinita"), ("mouse", "Ratón libre"), ("restart", "Repetir la noche"),
           ("menu", "Ir al menú"))
MESSAGE_SECONDS = 8
CARDS = {"candy": 609, "cindy": 682, "old": 726, "wanted": 16, "map": 238}
ART = 9


def load_art(exe: Path | None = None) -> bool:
    images = ps_art.load(exe, FOLDER / "candyr_art", {"menu": ART, **CARDS})
    candyr_screen.set_art(images)
    return images.get("menu") is not None


class CandyROverlay(Candy2Overlay):
    logic, screen_module, zoom_file, actions, name = candyr, candyr_screen, ZOOM, ACTIONS, "Candy's Remastered"

    def __init__(self, root, on_close=None):
        self.art = load_art()
        self.section, self.levels = "main", [0] * 7
        self.exe = self.sound = self.sound_names = None
        self._said = 0.0
        super().__init__(root, on_close)

    def say(self, text) -> None:
        self._said = time.monotonic()
        super().say(text)

    def close(self) -> None:
        self.cheats.free_mouse = False
        if self.game:
            try:
                self.cheats.step(self.game)
            except (ailevels.AiError, OSError):
                pass
        super().close()

    def _attach(self) -> None:
        super()._attach()
        if not self.art and self.pid:
            self.art = load_art(exe_path(self.pid))

    def _load_keys(self) -> dict:
        return load_keys(KEYS_FILE, ACTIONS)

    def _keys_path(self):
        return KEYS_FILE

    def _state(self) -> dict:
        status = ""
        if self.game:
            try:
                if self.game.in_night():
                    status = f"{candyr.hour(self.game) or 12} AM   {candyr.power(self.game)} %"
                    cat = candyr.origami_camera(self.game)
                    if cat:
                        status += f"   {tr('Gato')}: {tr('cám.')} {cat}"
            except (ailevels.AiError, OSError):
                pass
        if self.message and time.monotonic() - self._said > MESSAGE_SECONDS:
            self.message = ""
        return {"hover": self.hover, "message": self.message, "keys_page": self.keys_page, "waiting": self.waiting,
                "keys": dict(self.keys), "actions": ACTIONS, "stop_clock": self.cheats.stop_clock,
                "freeze": self.cheats.freeze, "energy": self.cheats.energy, "mouse": self.cheats.free_mouse, "status": status,
                "nights": [(n, str(n) if n < 7 else "Personalizada" if n == 7 else "Shadow") for n in candyr.NIGHTS],
                "section": self.section, "levels": list(self.levels), "radar": self._radar()}

    def _radar(self):
        try:
            return candyr.places(self.game) if self.game and self.game.in_night() else None
        except (ailevels.AiError, OSError):
            return None

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "night":
            if args[0] == candyr.CUSTOM:
                self.act(("section", "custom"))
            else:
                self._game_call(candyr.go_night, args[0])
        elif kind == "level":
            self.levels[args[0]] = max(0, min(candyr.MAX_AI, self.levels[args[0]] + args[1]))
        elif kind == "preset":
            self.levels = [args[0]] * 7
        elif kind == "custom":
            self._game_call(candyr.go_custom, list(self.levels))
        elif kind == "apply":
            self._game_call(lambda game: (candyr.set_levels(game, self.levels), None))
        elif kind == "section":
            self.section, self.message = args[0], ""
            if self.section == "custom" and self.game:
                try:
                    self.levels = candyr.levels(self.game)
                except (ailevels.AiError, OSError):
                    pass
        else:
            super().act(action)

    def wheel(self, action: tuple | None, step: int) -> None:
        if action and action[0] == "level":
            self.act(("level", action[1], 5 * step))

    def unlock(self) -> None:
        if not self.game:
            self.say(f"Abre {self.name}.")
            return
        self._game_call(candyr.unlock_all)
        if not self.message:
            self.say("Desbloqueando… el juego guarda en la pantalla de las 6 AM; luego pulsa «Ir al menú».")

    def run(self, key: str) -> None:
        if key == "stop":
            self.cheats.stop_clock = not self.cheats.stop_clock
        elif key == "freeze":
            self.cheats.freeze = not self.cheats.freeze
        elif key == "energy":
            self.cheats.energy = not self.cheats.energy
        elif key == "mouse":
            self.cheats.free_mouse = not self.cheats.free_mouse
        elif key == "hour":
            self._game_call(candyr.next_hour)
            self.cheats.rebase()
        elif key == "win":
            self._game_call(candyr.win_night)
            self.cheats.rebase()
            if not self.message:
                self.say("6 AM: si ya habías pasado esa noche, el juego puede bajar tu progreso. Hay copia.")
        elif key == "restart":
            self._game_call(candyr.restart)
        elif key == "menu":
            self._game_call(candyr.go_menu)
