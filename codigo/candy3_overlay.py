from __future__ import annotations

from pathlib import Path

import candy3
import candy3_screen
import ailevels
import ps_art
from candy2_overlay import FOLDER, Candy2Overlay, backup_save, exe_path, load_keys

ZOOM, KEYS_FILE = FOLDER / "candy3_tamano.txt", FOLDER / "candy3_teclas.json"
ACTIONS = (("hour", "Pasar 1 hora"), ("win", "6 AM"), ("stop", "Parar el reloj"),
           ("freeze", "Congelar"), ("restart", "Repetir la noche"), ("menu", "Ir al menú"))


CARDS = {"rat": 803, "cat": 2514, "puppet": 1554}
ART = 823


MINI = {"m_fish": 43, "m_garden": 1082, "m_adv": 1046, "m_f1": 183, "m_f2": 261, "m_f3": 2485, "m_t5": 2672,
        "m_l1": 2795, "m_l2": 2885, "m_l3": 2872, "m_l4": 3003, "m_l5": 3004}


def load_art(exe: Path | None = None) -> bool:
    images = ps_art.load(exe, FOLDER / "candy3_art", {"menu": ART, **CARDS, **MINI})
    candy3_screen.set_art(images)
    return images.get("menu") is not None


def backup() -> None:
    backup_save(name="fivecandys3", copies="copias_candy3")


class Candy3Overlay(Candy2Overlay):
    logic, screen_module, zoom_file, actions, name = candy3, candy3_screen, ZOOM, ACTIONS, "Candy's 3"

    def __init__(self, root, on_close=None):
        self.art = load_art()
        self._fresh()
        super().__init__(root, on_close)

    def _fresh(self) -> None:
        self.section, self.levels, self.mods = "main", [0, 0, 0], [False, False, False]
        self.exe = self.sound = self.sound_names = None
        self.sound_top, self.sound_sel, self.sound_chain, self.volume = 0, None, False, 70

    def _attach(self) -> None:
        super()._attach()
        if not self.art and self.pid:
            self.art = load_art(exe_path(self.pid))

    def _load_keys(self) -> dict:
        return load_keys(KEYS_FILE, ACTIONS)

    def _keys_path(self):
        return KEYS_FILE

    def _state(self) -> dict:
        return {"hover": self.hover, "message": self.message, "keys_page": self.keys_page, "waiting": self.waiting,
                "keys": dict(self.keys), "actions": ACTIONS, "stop_clock": self.cheats.stop_clock,
                "freeze": self.cheats.freeze, "art": getattr(self, "art", False),
                "nights": [(n, str(n) if n < 7 else "Shadow") for n in candy3.NIGHTS],
                "section": self.section, "levels": list(self.levels), "mods": list(self.mods),
                "screens": list(candy3.SCREENS), "minigames": candy3.MINIGAMES, "story": candy3.STORY, "sounds": self.sound_names, "sound_top": self.sound_top,
                "sound_sel": self.sound_sel, "sound_chain": self.sound_chain, "volume": self.volume,
                "live": self._live()}

    def _live(self):
        try:
            game = getattr(self, "game", None)
            return candy3.places(game) if game and game.in_night() else None
        except (ailevels.AiError, OSError):
            return None

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "night":
            self._game_call(candy3.go_night, args[0], tuple(self.mods))
        elif kind == "level":
            self.levels[args[0]] = max(0, min(candy3.MAX_AI, self.levels[args[0]] + args[1]))
        elif kind == "preset":
            self.levels = [args[0]] * 3
        elif kind == "mod":
            self.mods[args[0]] = not self.mods[args[0]]
        elif kind == "custom":
            self._game_call(candy3.go_custom, list(self.levels), tuple(self.mods))
        elif kind == "apply":
            self._game_call(lambda game: (candy3.set_levels(game, self.levels), None))
        elif kind == "screen":
            self._game_call(candy3.go_screen, args[0])
        else:
            super().act(action)

    def wheel(self, action: tuple | None, step: int) -> None:
        if action and action[0] == "level":
            self.act(("level", action[1], 5 * step))
        else:
            super().wheel(action, step)

    def _backup(self) -> None:
        backup()

    def run(self, key: str) -> None:
        if key == "stop":
            self.cheats.stop_clock = not self.cheats.stop_clock
        elif key == "freeze":
            self.cheats.freeze = not self.cheats.freeze
        elif key == "hour":
            self._game_call(candy3.next_hour)
        elif key == "win":
            self._game_call(lambda game: (candy3._need_night(game), backup(), candy3.win_night(game)))
        elif key == "restart":
            self._game_call(candy3.restart)
        elif key == "menu":
            self._game_call(candy3.go_menu)
