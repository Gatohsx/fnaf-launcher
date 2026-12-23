from __future__ import annotations

import ctypes
import os
import shutil
import struct
import time
from pathlib import Path

import ailevels
import candy

PROCESS = "Five Nights at Candy's 3.exe"
MENU, NIGHT_INTRO, LOADING, HOUSE, GAME_OVER, SIX_AM = 4, 5, 8, 9, 10, 11
NIGHT, E = 51, 4
HOUR_TICKS, LAST_HOUR = 7800, 6

GLOBALS_OFF, GLOBALS = 0x268, 16
G_LEVEL, G_NIGHT, G_MODE = 0, 4, 5
G_AI = (0, 1, 2)
G_CHALLENGES = (6, 7, 8)
CUSTOM, MAX_AI = 0, 20

SCREENS = (("Pesca", 12), ("Jardín de Cindy", 14), ("Aventura de Candy", 16), ("Menú Extra", 55))

THEATER_INTRO = 20
STORY = (("Sueños (antes de la noche)", tuple((str(n), 19 + 3 * n, n) for n in range(1, 6))),
         ("Dentro del sueño", tuple((str(n), 20 + 3 * n, n) for n in range(1, 6))),
         ("Teatro (tras la noche)", tuple((str(n), THEATER_INTRO, n) for n in range(1, 7))),
         ("Futuro", tuple((str(n), 45 + n, None) for n in range(1, 4))),
         ("Juegos de LoliPop", tuple((str(n), 61 + n, None) for n in range(1, 6)) + (("LoliPop", 59, None),)),
         ("Finales", tuple((str(n), 40 + n, None) for n in range(1, 4))),
         ("Pantallas raras (al morir)", (("?", 50, None), ("Rat", 51, None), ("Cat", 52, None), ("Puppet", 53, None))))

MINIGAMES = (
    ("m_fish", "Pesca con Candy", ("screen", 12), "Pescas con Candy en el muelle."),
    ("m_garden", "Jardín de Cindy", ("screen", 14), "Cindy caza topos en su jardín."),
    ("m_adv", "Aventura de Candy", ("screen", 16), "La más larga: hasta el perro jefe."),
    ("m_f1", "Futuro 1", ("story", 46, None), "8 bits: Mary entre los guardias."),
    ("m_f2", "Futuro 2", ("story", 47, None), "8 bits: segunda parte."),
    ("m_f3", "Futuro 3", ("story", 48, None), "8 bits: aquí se maneja a la Rata."),
    ("m_t5", "Teatro 5", ("story", 20, 5), "Escondite: Cat, Rat y el Titiritero."),
    ("m_l1", "LoliPop 1", ("story", 62, None), "Carreras de coches."),
    ("m_l2", "LoliPop 2", ("story", 63, None), "Corre y salta obstáculos."),
    ("m_l3", "LoliPop 3", ("story", 64, None), "Un bosque oscuro con un pato."),
    ("m_l4", "LoliPop 4", ("story", 65, None), "Tipo Space Invaders."),
    ("m_l5", "LoliPop 5", ("story", 66, None), "Una taza de té sobre una mesa."),
)

SAVE_NAME = "fivecandys3"
UNLOCKED = {"1st": "255", "lvl": "58103", "win": "512596", "bc1": "16", "bc2": "204", "bc3": "238", "bc4": "28104",
            "s01": "1001", "s02": "8277", "s03": "511", "m1c": "815", "m2c": "471", "m3c": "2522", "m1u": "90",
            "m2u": "48", "m3u": "2325", "m4u": "245", "m5u": "873", "gmm": "7624786", "ghu": "162145",
            "gaw": "76583491", "gne": "8353524", "hau": "28878352", "gue": "437997218"}
NIGHTS = range(1, 8)


DECIMAL = 2


A, B, C, D, E_, G, H, I, J, K, P = 0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 15
RAT, CAT, PUPPET = 66, 86, 87
HOLD = 600
ACTIVE = (D, E_, H, I, J, K)
RETREATING = 2


def _hold_walker(game, oi: int) -> None:
    if game.value(oi, A) == 0:
        game.set_value(oi, G, HOLD)
        return
    for index in ACTIVE:
        game.set_value(oi, index, HOLD)
    if oi == PUPPET and game.value(oi, P) > 0:
        game.set_value(oi, P, HOLD)


def _hold_cat(game) -> None:
    if game.value(CAT, D) != RETREATING:
        game.set_value(CAT, C, HOLD)
    game.set_value(CAT, G, HOLD)


class Game(candy.Game):
    RH_OFF = 0xB39B4
    SCREENS = 88
    HANDLES = (70, 2, 58, 9, 50, 46, 11, 57, 54, 10, 5, 1, 0, 3, 55, 17, 4, 24, 8, 71, 61, 72, 59, 15, 60, 18, 22,
               56, 23, 75, 73, 74, 76, 16, 81, 19, 82, 13, 77, 83, 84, 26, 85, 6, 44, 12, 14, 78, 80, 7, 79, 25,
               41, 42, 86, 34, 51, 52, 53, 43, 45, 20, 48, 21, 38, 30, 62, 64, 63, 65, 66, 27, 29, 36, 67, 49, 68,
               33, 28, 31, 32, 35, 69, 37, 39, 40, 87, 47)
    NIGHTS = (HOUSE,)

    def _slot(self, address: int) -> tuple[int, int]:
        raw = self.proc.read(address - 8, 16)
        if not raw:
            raise ailevels.AiError("No pude leer del juego.")
        kind = struct.unpack_from("<I", raw)[0]
        return kind, int(struct.unpack_from("<d" if kind == DECIMAL else "<i", raw, 8)[0])

    def _put(self, address: int, value: int) -> None:
        kind = self._slot(address)[0]
        data = struct.pack("<d", value) if kind == DECIMAL else struct.pack("<i", value)
        if not self.proc.write(address, data):
            raise ailevels.AiError("No se pudo escribir en el juego.")

    def value(self, oi: int, index: int) -> int:
        return self._slot(self._value_address(oi, index))[1]

    def set_value(self, oi: int, index: int, value: int) -> None:
        self._put(self._value_address(oi, index), value)

    def _global_address(self, index: int) -> int:
        table = ailevels._u32(self.proc, self._state()[1] + GLOBALS_OFF)
        raw = self.proc.read(table, 16 * GLOBALS) if table else None
        if not raw or any(struct.unpack_from("<I", raw, 16 * i)[0] not in (0, DECIMAL) for i in range(GLOBALS)):
            raise ailevels.AiError("Esta versión del juego es distinta; no escribo a ciegas.")
        return table + 16 * index + 8

    def global_value(self, index: int) -> int:
        return self._slot(self._global_address(index))[1]

    def set_global(self, index: int, value: int) -> None:
        self._put(self._global_address(index), value)


SIDES = {1: "izquierda", 2: "centro", 3: "derecha"}
PHASES = {"Rat": {0: "escondido", 1: "asomado", 2: "pegado arriba", 5: "corriendo hacia ti", 6: "retirándose"},
          "Puppet": {0: "escondido", 1: "asomado", 2: "atacando", 5: "huyendo", 6: "retirándose"},
          "Cat": {0: "lejos", 60: "ya tiene la cinta"}}



def places(game) -> dict:
    out = {}
    for name, oi in (("Rat", RAT), ("Cat", CAT), ("Puppet", PUPPET)):
        try:
            a = game.value(oi, A)
            side = SIDES.get(game.value(oi, C)) if name != "Cat" and a in (1, 2, 5, 6) else None
        except ailevels.AiError:
            continue
        phase = "acercándose" if name == "Cat" and 0 < a < 60 else PHASES[name].get(a, f"fase {a}")
        out[name] = (phase, side, a != 0)
    return out


def _need_night(game) -> None:
    if not game.in_night():
        raise ailevels.AiError("Solo funciona con una noche en marcha.")


def hour(game) -> int:
    _need_night(game)
    return min(LAST_HOUR, game.value(NIGHT, E) // HOUR_TICKS)


def next_hour(game) -> int:
    new = min(LAST_HOUR, hour(game) + 1)
    game.set_value(NIGHT, E, new * HOUR_TICKS + 1)
    return new


def win_night(game) -> None:
    _need_night(game)
    game.set_value(NIGHT, E, LAST_HOUR * HOUR_TICKS + 1)


def _start_night(game, night: int, challenges) -> None:
    if game.screen() not in (MENU, HOUSE, GAME_OVER):
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    game.set_global(G_MODE, 0)
    for index, on in zip(G_CHALLENGES, challenges):
        game.set_global(index, 1 if on else 0)
    game.set_global(G_NIGHT, night)


def go_night(game, night: int, challenges=(0, 0, 0)) -> None:
    if night not in NIGHTS:
        raise ailevels.AiError("Esa noche no existe.")
    _start_night(game, night, challenges)
    if night == 7:
        game.set_global(G_LEVEL, MAX_AI)
    game.goto(NIGHT_INTRO)


def _clamp(level: int) -> int:
    return max(0, min(MAX_AI, int(level)))


def go_custom(game, levels, challenges=(0, 0, 0)) -> None:
    if not any(levels):
        raise ailevels.AiError("Sube algún nivel primero.")
    _start_night(game, CUSTOM, challenges)
    for index, level in zip(G_AI, levels):
        game.set_global(index, _clamp(level))
    game.goto(NIGHT_INTRO)


def set_levels(game, levels) -> None:
    _need_night(game)
    for index, level in zip(G_AI, levels):
        game.set_global(index, _clamp(level))


def go_screen(game, screen: int) -> None:
    if screen not in [number for _name, number in SCREENS]:
        raise ailevels.AiError("Esa pantalla no está en la lista.")
    game.set_global(G_MODE, 0)
    game.goto(screen)


def go_story(game, screen: int, night: int | None = None) -> None:
    if (screen, night) not in [(number, n) for _title, row in STORY for _label, number, n in row]:
        raise ailevels.AiError("Esa pantalla no está en la lista.")
    game.set_global(G_MODE, 0)
    if night is not None:
        game.set_global(G_NIGHT, night)
    game.goto(screen)


def save_path() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "MMFApplications" / SAVE_NAME


def unlock_all(path: Path | None = None, backups: Path | None = None) -> Path:
    path = path or save_path()
    if not path.is_file():
        raise OSError("No encuentro el guardado (abre el juego una vez).")
    backups = backups or path.parent.parent / "FnafLauncher" / "copias_candy3"
    backups.mkdir(parents=True, exist_ok=True)
    copy = backups / f"{SAVE_NAME}_{time.strftime('%Y-%m-%d_%H-%M-%S')}"
    shutil.copy2(path, copy)
    write = ctypes.windll.kernel32.WritePrivateProfileStringW
    for key, value in UNLOCKED.items():
        if not write(SAVE_NAME, key, value, str(path)):
            raise OSError("No pude escribir en el guardado.")
    return copy


def restart(game) -> None:
    _need_night(game)
    night = game.global_value(G_NIGHT)
    challenges = [game.global_value(i) for i in G_CHALLENGES]
    if night == CUSTOM:
        go_custom(game, [game.global_value(i) for i in G_AI], challenges)
    else:
        go_night(game, night, challenges)


def go_menu(game) -> None:
    game.goto(MENU)


class Cheats:

    def __init__(self):
        self.stop_clock = self.freeze = False
        self._ticks = None

    def step(self, game) -> None:
        if self.freeze and game.in_night():
            for hold, args in ((_hold_walker, (game, RAT)), (_hold_walker, (game, PUPPET)), (_hold_cat, (game,))):
                try:
                    hold(*args)
                except ailevels.AiError:
                    pass
        if not (self.stop_clock and game.in_night()):
            self._ticks = None
            return
        if self._ticks is None:
            self._ticks = game.value(NIGHT, E)
        game.set_value(NIGHT, E, self._ticks)
