from __future__ import annotations

import ctypes
import os
import shutil
import time
from pathlib import Path

import ailevels
import candy

PROCESS = "Five Nights at Candy's 2.exe"
MENU, NIGHT_INTRO, SHOP, HOUSE, MINIGAME_INTRO, GAME_OVER, EXTRA = 1, 3, 4, 5, 6, 9, 10
NIGHT, CLOCK, TICKS, HOUR, LAST_HOUR = 19, 55, 0, 1, 6
NIGHTS = {1: "Noche 1", 2: "Noche 2", 3: "Noche 3", 4: "Noche 4", 5: "Noche 5", 6: "Noche 6", 7: "5/20", 8: "2/20"}
MINIGAMES = range(1, 7)
A, B, C, D, K, N, O, P, Q = 0, 1, 2, 3, 10, 13, 14, 15, 16
OMEGA = 33
VENT = 170
TIMERS = {SHOP: ((48, D, 480), (49, D, 480), (50, D, 480), (51, C, 1800), (51, B, 600),
                 (52, C, 1200), (52, B, 85), (OMEGA, K, 120)),
          HOUSE: ((71, D, 480), (71, O, 1400), (71, N, 75),
                  (72, D, 480), (72, O, 1400), (72, N, 600), (OMEGA, K, 120))}
CAT, CAT_HOLD = 72, 30


CHAT_INTRO, JUMPSCARES, ENDING = 2, 12, 13
STORY = (("Llamada del principio", CHAT_INTRO, 1), ("Final 1", ENDING, 5), ("Final 2", ENDING, 6),
         ("Galería de sustos", JUMPSCARES, None), ("Menú Extra", EXTRA, None))

SAVE_NAME = "fivecandys2"
UNLOCKED = {"level": "5", "beat": "2", "beat520": "1", "beat220": "1"}


class Game(candy.Game):
    SCREENS = 14
    HANDLES = (2, 0, 12, 0, 4, 7, 0, 0, 1, 6, 9, 10, 8, 11, 3, 13, 5)
    NIGHTS = (SHOP, HOUSE)


RADAR_CAMS = {n: 31 + n for n in range(11, 17)}
WHO = (("Candy", 48), ("Cindy", 49), ("Blank", 50), ("Chester", 51), ("Rat", 71), ("Cat", 72))


def places(game) -> dict:
    lst = game._list()
    cams = {n: p for n, oi in RADAR_CAMS.items() if (p := game.xy(oi, lst))}
    who = {}
    for name, oi in WHO:
        try:
            a = game.value(oi, A)
        except ailevels.AiError:
            continue
        if name == "Chester":
            a *= 10 if a else 0
        who[name] = a // 10 if 110 <= a <= 160 else "ducto" if 170 <= a <= 199 else "oficina" if a == 200 else None
    return {"cams": cams, "who": who}


def _need_night(game) -> None:
    if not game.in_night():
        raise ailevels.AiError("Solo funciona con una noche en marcha.")


def _jump(game, night: int, screen: int) -> None:
    if game.screen() not in (MENU, EXTRA, SHOP, HOUSE):
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    game.set_counter(NIGHT, night)
    game.goto(screen)


def go_night(game, night: int) -> None:
    if night not in NIGHTS:
        raise ailevels.AiError("Esa noche no existe.")
    _jump(game, night, NIGHT_INTRO)


def go_minigame(game, night: int) -> None:
    if night not in MINIGAMES:
        raise ailevels.AiError("Esa noche no tiene minijuego.")
    _jump(game, night, MINIGAME_INTRO)


def go_story(game, screen: int, night: int | None = None) -> None:
    if (screen, night) not in [(number, n) for _title, number, n in STORY]:
        raise ailevels.AiError("Esa pantalla no está en la lista.")
    if night is not None:
        try:
            game.set_counter(NIGHT, night)
        except ailevels.AiError:
            raise ailevels.AiError("Vuelve al menú o entra a una noche.") from None
    game.goto(screen)


def save_path() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "MMFApplications" / SAVE_NAME


def unlock_all(path: Path | None = None, backups: Path | None = None) -> Path | None:
    path = path or save_path()
    copy = None
    if path.is_file():
        backups = backups or path.parent.parent / "FnafLauncher" / "copias_candy2"
        backups.mkdir(parents=True, exist_ok=True)
        copy = backups / f"{SAVE_NAME}_{time.strftime('%Y-%m-%d_%H-%M-%S')}"
        shutil.copy2(path, copy)
    path.parent.mkdir(parents=True, exist_ok=True)
    write = ctypes.windll.kernel32.WritePrivateProfileStringW
    for key, value in UNLOCKED.items():
        if not write(SAVE_NAME, key, value, str(path)):
            raise OSError("No pude escribir en el guardado.")
    return copy


def go_menu(game) -> None:
    game.goto(MENU)


def win_night(game) -> None:
    _need_night(game)
    game.set_value(CLOCK, HOUR, LAST_HOUR)


def next_hour(game) -> int:
    _need_night(game)
    hour = min(LAST_HOUR, game.value(CLOCK, HOUR) + 1)
    game.set_value(CLOCK, HOUR, hour)
    return hour


def die(game) -> None:
    _need_night(game)
    game.goto(GAME_OVER)


def _hold_run(game) -> None:
    try:
        if game.value(CAT, P) > 0:
            game.set_value(CAT, P, CAT_HOLD)
            game.set_value(CAT, Q, 0)
    except ailevels.AiError:
        pass


class Cheats:

    def __init__(self):
        self.stop_clock = self.freeze = False

    def step(self, game) -> None:
        if self.freeze and game.in_night():
            for oi, index, value in TIMERS[game.screen()]:
                try:
                    game.set_value(oi, index, value)
                    if index == D and game.value(oi, A) < VENT:
                        game.set_value(oi, B, 0)
                except ailevels.AiError:
                    pass
            if game.screen() == HOUSE:
                _hold_run(game)
        if self.stop_clock and game.in_night():
            game.set_value(CLOCK, TICKS, 0)
