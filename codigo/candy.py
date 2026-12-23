from __future__ import annotations

import ctypes
import os
import shutil
import struct
import time
from pathlib import Path

import ailevels
import config

PROCESS = "FiveNightsAtCandys.exe"
APP_ID = 900070253
RH_OFF = 0xA7B74
SCREENS = 15
NIGHT_SCREEN = 6
TITLE_SCREEN, NEXT_NIGHT_SCREEN, CUSTOM_SCREEN, GAME_OVER_SCREEN = 1, 4, 8, 10
POWER, POWER_FULL = 65, 3600
CLOCK, HOUR_VALUE, LAST_HOUR = 87, 1, 6
ACTIVITIES = (90, 92, 93, 94, 95, 96, 102)
MAX_ACTIVITY = 20
CUSTOM = dict(zip(ACTIVITIES, (89, 110, 111, 112, 113, 114, 115)))
CHARACTERS = tuple(zip(("Candy", "Cindy", "Chester", "Penguin", "Old Candy", "Rat", "Blank"), ACTIVITIES))
WHO_SCARES, DEATH_SCREEN = 127, 9
RARE = 134
SCARES = (("Susto robótico", 0), ("Susto clásico", 1))
HANDLES = (1, 2, 12, 6, 3, 8, 0, 4, 5, 10, 7, 0, 11, 9, 0, 13, 14)
NIGHT_NUMBER, SEVEN_TWENTY = 10, 123
DREAM_INTRO, ENDING, INTRO_AD = 14, 12, 3
STORY = (("Sueños (tras cada noche)", tuple((str(n), DREAM_INTRO, n, 0) for n in range(1, 7))),
         ("Finales", (("Noche 5", ENDING, 5, 0), ("Noche 6", ENDING, 6, 0), ("Personalizada", ENDING, 7, 0),
                      ("7/20", ENDING, 7, 1))),
         ("Principio", (("Anuncio de trabajo", INTRO_AD, None, 0),)))
SAVE_NAME = "fivecandys"
UNLOCKED = {"level": "5", "beatgame": "3"}


ANIMS = (("Candy", 88), ("Cindy", 97), ("Chester", 98), ("Penguin", 99), ("Old Candy", 100), ("Rat", 101))
CAMS = {n: 67 + n for n in range(1, 13)}
X_OFF, Y_OFF = 0x4C, 0x54
NEAR = 30


class Game:

    SCREENS, HANDLES, NIGHTS = SCREENS, HANDLES, (NIGHT_SCREEN,)
    RH_OFF = RH_OFF
    ANIMS, CAMS, NEAR = ANIMS, CAMS, NEAR

    def __init__(self, proc, base: int):
        self.proc, self.base = proc, base

    def alive(self) -> bool:
        return self.proc.read(self.base, 2) == b"MZ"

    def _state(self) -> tuple[int, int]:
        rh = ailevels._u32(self.proc, self.base + self.RH_OFF)
        app = ailevels._u32(self.proc, rh + ailevels.APP_OFF) if rh else None
        if not app:
            raise ailevels.AiError("El juego todavía está cargando.")
        return rh, app

    def screen(self) -> int:
        value = ailevels._u32(self.proc, self._state()[1] + ailevels.SCREEN_OFF)
        if value is None or value >= self.SCREENS:
            raise ailevels.AiError("No reconozco la pantalla del juego.")
        return value

    def in_night(self) -> bool:
        return self.screen() in self.NIGHTS

    def _list(self) -> int:
        lst = ailevels._u32(self.proc, self._state()[0] + ailevels.LIST_OFF)
        if not lst:
            raise ailevels.AiError("El juego todavía está cargando.")
        return lst

    def counter(self, oi: int) -> int:
        return ailevels._counter_of(self.proc, self._list(), oi)[1]

    def set_counter(self, oi: int, value: int) -> None:
        address, _old = ailevels._counter_of(self.proc, self._list(), oi)
        if not self.proc.write(address, struct.pack("<i", ~value)):
            raise ailevels.AiError("No se pudo escribir en el juego.")

    def _value_address(self, oi: int, index: int) -> int:
        lst = self._list()
        slot = ailevels._by_oi(self.proc, lst, oi)[0]
        array = ailevels._values(self.proc, slot, lst) if slot is not None else None
        if not array:
            raise ailevels.AiError("No encuentro ese objeto en la pantalla.")
        return array + 16 * index + 8

    def xy(self, oi: int, lst: int | None = None) -> tuple[int, int] | None:
        lst = lst or self._list()
        ptr = ailevels._by_oi(self.proc, lst, oi)[1]
        raw = self.proc.read(ptr + X_OFF, 12) if ptr else None
        if not raw or len(raw) < 12:
            return None
        x, _mid, y = struct.unpack("<3i", raw)
        return x, y

    def radar(self) -> dict:
        lst = self._list()
        cams = {n: p for n, oi in self.CAMS.items() if (p := self.xy(oi, lst))}
        who = {}
        for name, oi in self.ANIMS:
            p = self.xy(oi, lst)
            near = min(((abs(p[0] - cx) + abs(p[1] - cy), n) for n, (cx, cy) in cams.items()), default=None) if p else None
            who[name] = near[1] if near and near[0] <= self.NEAR * 2 else None
        return {"cams": cams, "who": who}

    def value(self, oi: int, index: int) -> int:
        raw = self.proc.read(self._value_address(oi, index), 4)
        if not raw:
            raise ailevels.AiError("No pude leer del juego.")
        return struct.unpack("<i", raw)[0]

    def set_value(self, oi: int, index: int, value: int) -> None:
        if not self.proc.write(self._value_address(oi, index), struct.pack("<i", value)):
            raise ailevels.AiError("No se pudo escribir en el juego.")

    def goto(self, screen: int) -> None:
        rh, app = self._state()
        if ailevels._u32(self.proc, rh + ailevels.QUIT_OFF) != 0:
            raise ailevels.AiError("El juego está cambiando de pantalla; prueba otra vez.")
        table = ailevels._u32(self.proc, app + ailevels.HANDLES_OFF)
        if not table or self.proc.read(table, 2 * len(self.HANDLES)) != struct.pack(f"<{len(self.HANDLES)}H", *self.HANDLES):
            raise ailevels.AiError("Esta versión del juego es distinta; no salto a ciegas.")
        ok = self.proc.write(rh + ailevels.QUIT_PARAM, struct.pack("<i", self.HANDLES.index(screen)))
        if not ok or not self.proc.write(rh + ailevels.QUIT_OFF, struct.pack("<i", ailevels.GOTO_SCREEN)):
            raise ailevels.AiError("No se pudo escribir en el juego.")


class Cheats:

    def __init__(self):
        self.energy = self.freeze = self.secrets = False
        self.held: dict[int, int] = {}

    def step(self, game) -> None:
        if not game.in_night():
            self.held.clear()
            return
        if self.energy and 0 < game.counter(POWER) < POWER_FULL:
            game.set_counter(POWER, POWER_FULL)
        if self.freeze:
            for oi in ACTIVITIES:
                level = game.counter(oi)
                if level > 0:
                    self.held[oi] = self.held.get(oi, 0) + level
                    game.set_counter(oi, 0)
        elif self.held:
            for oi, level in self.held.items():
                game.set_counter(oi, min(MAX_ACTIVITY, game.counter(oi) + level))
            self.held.clear()
        if self.secrets:
            game.set_value(RARE, 0, 0)

    @staticmethod
    def _need_night(game) -> None:
        if not game.in_night():
            raise ailevels.AiError("Solo funciona con una noche en marcha.")

    def skip_night(self, game) -> None:
        self._need_night(game)
        game.set_value(CLOCK, HOUR_VALUE, LAST_HOUR)

    def next_hour(self, game) -> int:
        self._need_night(game)
        hour = min(LAST_HOUR, game.value(CLOCK, HOUR_VALUE) + 1)
        game.set_value(CLOCK, HOUR_VALUE, hour)
        return hour

    @staticmethod
    def _custom(game) -> bool:
        if game.in_night():
            return False
        if game.screen() != CUSTOM_SCREEN:
            raise ailevels.AiError("Entra a una noche o a Custom Night.")
        return True

    def level(self, game, oi: int) -> int:
        if self._custom(game):
            return min(MAX_ACTIVITY, game.counter(CUSTOM[oi]))
        return min(MAX_ACTIVITY, self.held.get(oi, 0) if self.freeze else game.counter(oi))

    def set_level(self, game, oi: int, level: int) -> int:
        custom = self._custom(game)
        level = max(0, min(MAX_ACTIVITY, level))
        if custom:
            game.set_counter(CUSTOM[oi], level)
        elif self.freeze:
            self.held[oi] = level
            game.set_counter(oi, 0)
        else:
            game.set_counter(oi, level)
        return level

    def restart_night(self, game) -> None:
        self._need_night(game)
        game.goto(NEXT_NIGHT_SCREEN)

    def blackout(self, game) -> None:
        self._need_night(game)
        self.energy = False
        game.set_counter(POWER, 0)

    def jumpscare(self, game, who: int) -> None:
        self._need_night(game)
        game.set_counter(WHO_SCARES, who)
        game.goto(DEATH_SCREEN)


def go_story(game, screen: int, night: int | None, seven: int = 0) -> None:
    if (screen, night, seven) not in [(s, n, f) for _title, row in STORY for _label, s, n, f in row]:
        raise ailevels.AiError("Esa pantalla no está en la lista.")
    if night is not None:
        try:
            game.set_counter(NIGHT_NUMBER, night)
            if screen == ENDING and night == 7:
                game.set_counter(SEVEN_TWENTY, seven)
        except ailevels.AiError:
            raise ailevels.AiError("Vuelve al título o entra a una noche.") from None
    game.goto(screen)


def save_path() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "MMFApplications" / SAVE_NAME


def unlock_all(path: Path | None = None, backups: Path | None = None) -> Path:
    path = path or save_path()
    if not path.is_file():
        raise OSError("No encuentro el guardado (empieza una partida nueva una vez).")
    backups = backups or config.data_dir() / "candy_respaldo"
    backups.mkdir(parents=True, exist_ok=True)
    copy = backups / f"{SAVE_NAME}_{time.strftime('%d-%m_%H-%M-%S')}"
    shutil.copy2(path, copy)
    write = ctypes.windll.kernel32.WritePrivateProfileStringW
    for key, value in UNLOCKED.items():
        if not write(SAVE_NAME, key, value, str(path)):
            raise OSError("No pude escribir en el guardado.")
    return copy
