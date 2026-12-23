from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

import ailevels
import candy3

PROCESS = "five-nights-at-candy-s-remastered.exe"
TITLE, LOADING, NIGHT_SCREEN, GAME_OVER, SIX_AM = 2, 7, 8, 10, 11
MENU = TITLE
CUSTOM_SCREEN = 5
START_FROM = (TITLE, CUSTOM_SCREEN, NIGHT_SCREEN, GAME_OVER)

OMEGA, CLOCK, BATTERY, CURSOR, ORIGAMI = 124, 132, 153, 136, 241
CHARACTERS = (("Candy", 125), ("Cindy", 126), ("Chester", 127), ("Penguin", 128), ("Blank", 129),
              ("Old Candy", 130), ("Rat", 131))
LEVEL = 0
A, B, C, D = 0, 1, 2, 3
LAST_HOUR = 6
MOVE, SPOT, ATTACK_H, ATTACK_I = 3, 1, 7, 8
HOLD = 600
FULL_POWER = 100

G_NIGHT, G_AI, G_BEAT, G_CAM13, G_FANCY = 0, tuple(range(1, 8)), 12, 13, 11
CUSTOM, SHADOW, MAX_AI = 7, 8, 20
NIGHTS = range(1, 9)


class Game(candy3.Game):
    RH_OFF = 0xAF09C
    SCREENS = 16
    HANDLES = (0, 1, 2, 3, 4, 5, 6, 7, 12, 8, 13, 10, 11, 14, 15, 9)
    NIGHTS = (NIGHT_SCREEN,)


BUTTONS = {n: 165 + n if n < 13 else 180 for n in range(1, 14)}
AT_DOOR = 100


def places(game) -> dict:
    lst = game._list()
    cams = {n: p for n, oi in BUTTONS.items() if (p := game.xy(oi, lst))}
    who = {}
    for name, oi in CHARACTERS:
        try:
            b = game.value(oi, B)
        except ailevels.AiError:
            continue
        who[name] = b if 1 <= b <= 13 else "puerta" if b == AT_DOOR else None
    return {"cams": cams, "who": who}


def _need_night(game) -> None:
    if not game.in_night():
        raise ailevels.AiError("Solo funciona con una noche en marcha.")


def hour(game) -> int:
    _need_night(game)
    return max(0, min(LAST_HOUR, game.value(CLOCK, C) - game.value(CLOCK, D)))


def next_hour(game) -> int:
    new = min(LAST_HOUR, hour(game) + 1)
    game.set_value(CLOCK, C, new + game.value(CLOCK, D))
    game.set_value(CLOCK, A, 0)
    return new


def win_night(game) -> None:
    _need_night(game)
    backup()
    game.set_value(CLOCK, C, LAST_HOUR + game.value(CLOCK, D))


def power(game) -> int:
    _need_night(game)
    return game.value(BATTERY, A)


def full_power(game) -> None:
    _need_night(game)
    game.set_value(BATTERY, A, FULL_POWER)


def _clamp(level: int) -> int:
    return max(0, min(MAX_AI, int(level)))


def go_night(game, night: int) -> None:
    if night not in NIGHTS:
        raise ailevels.AiError("Esa noche no existe.")
    if game.screen() not in START_FROM:
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    game.set_global(G_NIGHT, night)
    game.goto(LOADING)


def go_custom(game, levels) -> None:
    if not any(levels):
        raise ailevels.AiError("Sube algún nivel primero.")
    if game.screen() not in START_FROM:
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    game.set_global(G_NIGHT, CUSTOM)
    for index, level in zip(G_AI, levels):
        game.set_global(index, _clamp(level))
    game.goto(LOADING)


def set_levels(game, levels) -> None:
    _need_night(game)
    for index, (_name, oi), level in zip(G_AI, CHARACTERS, levels):
        game.set_global(index, _clamp(level))
        game.set_value(oi, LEVEL, _clamp(level))


def levels(game) -> list[int]:
    _need_night(game)
    return [game.value(oi, LEVEL) for _name, oi in CHARACTERS]


def restart(game) -> None:
    _need_night(game)
    game.goto(LOADING)


def save_path() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Five Nights at Candy's Remastered" / "game.save"


def backup(path: Path | None = None, folder: Path | None = None) -> Path | None:
    path = path or save_path()
    if not path.is_file():
        return None
    folder = folder or path.parent.parent / "FnafLauncher" / "copias_candyr"
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / f"game_{time.strftime('%Y-%m-%d_%H-%M-%S')}.save"
    shutil.copy2(path, copy)
    return copy


def go_menu(game) -> None:
    game.goto(TITLE)


def unlock_all(game) -> None:
    if game.screen() not in (TITLE, CUSTOM_SCREEN, GAME_OVER):
        raise ailevels.AiError("Hazlo desde el menú principal.")
    backup()
    game.set_global(G_BEAT, 3)
    game.set_global(G_CAM13, 1)
    game.set_global(G_NIGHT, 4)
    game.goto(SIX_AM)


def origami_camera(game) -> int | None:
    try:
        cam = game.value(ORIGAMI, A)
    except ailevels.AiError:
        return None
    return cam if 1 <= cam <= 13 else None


def set_mouse(game, free: bool) -> None:
    _need_night(game)
    game.set_value(CURSOR, A, 0 if free else game.global_value(G_FANCY))


class Cheats:

    def __init__(self):
        self.stop_clock = self.freeze = self.energy = False
        self.free_mouse = True
        self._ticks, self._freed = None, False

    def rebase(self) -> None:
        self._ticks = None

    def step(self, game) -> None:
        if not game.in_night():
            self._ticks, self._freed = None, False
            return
        for job in (self._mouse, self._power, self._freeze, self._clock):
            try:
                job(game)
            except ailevels.AiError:
                pass

    def _mouse(self, game) -> None:
        if self.free_mouse != self._freed:
            set_mouse(game, self.free_mouse)
            self._freed = self.free_mouse
        elif self.free_mouse and game.value(CURSOR, A) != 0:
            set_mouse(game, True)

    def _power(self, game) -> None:
        if self.energy:
            game.set_value(BATTERY, A, FULL_POWER)

    def _freeze(self, game) -> None:
        if self.freeze:
            for _name, oi in CHARACTERS:
                try:
                    self._hold(game, oi)
                except ailevels.AiError:
                    pass

    def _clock(self, game) -> None:
        if not self.stop_clock:
            self._ticks = None
            return
        if self._ticks is None:
            self._ticks = (game.value(CLOCK, A), game.value(CLOCK, C))
        game.set_value(CLOCK, A, self._ticks[0])
        game.set_value(CLOCK, C, self._ticks[1])

    @staticmethod
    def _hold(game, oi: int) -> None:
        if game.value(oi, LEVEL) <= 0:
            return
        if game.value(oi, MOVE) < HOLD:
            game.set_value(oi, MOVE, HOLD)
        for index in (ATTACK_H, ATTACK_I):
            if 0 < game.value(oi, index) < HOLD:
                game.set_value(oi, index, HOLD)
