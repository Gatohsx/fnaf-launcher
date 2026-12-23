from __future__ import annotations

import os
import random
import shutil
import struct
import time
from pathlib import Path

import ailevels
import candy

PROCESS = "FiveNightsatFreddys.exe"
APP_ID = 319510
RH_OFF = 0xAC9B4
SCREENS = 17
TITLE, WHAT_DAY, NIGHT_SCREEN, GAME_OVER_SCREEN, CUSTOM_SCREEN = 1, 2, 3, 4, 12
MENU = TITLE
HANDLES = (3, 4, 5, 6, 2, 1, 7, 8, 13, 10, 9, 12, 11, 14, 15, 16, 0)
START_FROM = (TITLE, CUSTOM_SCREEN, NIGHT_SCREEN, GAME_OVER_SCREEN)

NIGHT, POWER, HOUR, MINUTE, USAGE = 11, 104, 123, 124, 108
POWER_FULL, LAST_HOUR, MINUTE_MAX = 999, 6, 90
ACTIVITY = (("Bonnie", 112), ("Chica", 121), ("Foxy", 127), ("Freddy", 138))
CUSTOM = {"Bonnie": 142, "Chica": 143, "Foxy": 144, "Freddy": 141}
MAX_AI = 20
NIGHTS = range(1, 8)
FOX = 128
CAMS = {"1A": 75, "1B": 76, "1C": 95, "2A": 77, "2B": 81, "3": 82, "4A": 85, "4B": 86, "5": 89, "6": 91, "7": 94}
DOORS = {"izquierda": 114, "derecha": 115}
CHARACTERS = ("Bonnie", "Chica", "Freddy", "Foxy")
BODIES = {"Bonnie": 111, "Chica": 120, "Freddy": 139}
NEAR = 28
FOXY_AT = {0: "1C", 1: "1C", 2: "1C", 3: "1C", 4: "2A"}
FOXY_AT_CAM = {"1C": 0, "2A": 4}


ROUTES = {"Bonnie": ("1A", "1B", "5", "2A", "2B", "3", "puerta izquierda"),
          "Chica": ("1A", "1B", "7", "6", "4A", "4B", "puerta derecha"),
          "Freddy": ("1A", "1B", "7", "6", "4A", "4B"),
          "Foxy": ("1C", "2A")}
NUDGE = {("Chica", "7"): (1, 1), ("Chica", "4A"): (1, 0), ("Chica", "4B"): (1, 0)}
STATIC, POSE = 1, 3


class Game(candy.Game):
    RH_OFF, SCREENS, HANDLES, NIGHTS = RH_OFF, SCREENS, HANDLES, (NIGHT_SCREEN,)


def _need_night(game) -> None:
    if not game.in_night():
        raise ailevels.AiError("Solo funciona con una noche en marcha.")


REF_CAM, REF_REST_X = "1A", 983


def scroll_of(cams: dict) -> int:
    ref = cams.get(REF_CAM)
    return ref[0] - REF_REST_X if ref else 0


def places(game) -> dict:
    lst = game._list()
    cams = {n: p for n, oi in CAMS.items() if (p := game.xy(oi, lst))}
    scroll = scroll_of(cams)
    cams = {n: (x - scroll, y) for n, (x, y) in cams.items()}
    doors = {n: (p[0] - scroll, p[1]) for n, oi in DOORS.items() if (p := game.xy(oi, lst))}
    who = {}
    for name, oi in BODIES.items():
        p = game.xy(oi, lst)
        if p:
            p = (p[0] - scroll, p[1])
        found = None
        if p:
            near = min(((abs(p[0] - cx) + abs(p[1] - cy), n) for n, (cx, cy) in cams.items()), default=None)
            if near and near[0] <= NEAR * 2:
                found = near[1]
            else:
                door = min(((abs(p[0] - cx) + abs(p[1] - cy), n) for n, (cx, cy) in doors.items()), default=None)
                found = f"puerta {door[1]}" if door and door[0] <= NEAR * 3 else None
        who[name] = found
    try:
        step = game.counter(FOX)
    except ailevels.AiError:
        step = 0
    who["Foxy"] = FOXY_AT.get(step, "puerta izquierda") if step >= 0 else None
    return {"cams": cams, "who": who, "fox": step}


def send(game, who: str, where: str) -> None:
    _need_night(game)
    if where not in ROUTES.get(who, ()):
        raise ailevels.AiError("Ese animatrónico no pasa por ahí.")
    if game.counter(POWER) <= 0:
        raise ailevels.AiError("Sin luz ya no se mueve nadie.")
    if who == "Foxy":
        if game.counter(FOX) >= 4:
            raise ailevels.AiError("Foxy ya está corriendo: espera a que vuelva.")
        game.set_counter(FOX, FOXY_AT_CAM[where])
        return
    lst = game._list()
    door = where.removeprefix("puerta ")
    body = ailevels._by_oi(game.proc, lst, BODIES[who])[1]
    if not body or not game.xy(CAMS.get(where) or DOORS[door], lst):
        raise ailevels.AiError("No encuentro ese objeto en la pantalla.")
    if who != "Freddy":
        game.set_value(BODIES[who], STATIC, 10)
        game.set_value(BODIES[who], POSE, random.randint(1, 2))
        time.sleep(0.04)
    x, y = game.xy(CAMS.get(where) or DOORS[door], lst)
    dx, dy = NUDGE.get((who, where), (0, 0))
    if not (game.proc.write(body + candy.X_OFF, struct.pack("<i", x + dx))
            and game.proc.write(body + candy.Y_OFF, struct.pack("<i", y + dy))):
        raise ailevels.AiError("No se pudo escribir en el juego.")


def hour(game) -> int:
    _need_night(game)
    value = game.counter(HOUR)
    return 0 if value >= 12 else value


def power(game) -> int:
    _need_night(game)
    return max(0, game.counter(POWER)) // 10


def night(game) -> int:
    return game.counter(NIGHT)


def next_hour(game) -> int:
    _need_night(game)
    new = min(LAST_HOUR, hour(game) + 1)
    game.set_counter(HOUR, new)
    game.set_counter(MINUTE, 1)
    return new


def win_night(game) -> None:
    _need_night(game)
    backup()
    game.set_counter(HOUR, LAST_HOUR)


def full_power(game) -> None:
    _need_night(game)
    game.set_counter(POWER, POWER_FULL)


def go_night(game, night: int, levels=None) -> None:
    if night not in NIGHTS:
        raise ailevels.AiError("Esa noche no existe.")
    if game.screen() not in START_FROM:
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    if levels is not None:
        try:
            for (name, _oi), level in zip(ACTIVITY, levels):
                game.set_counter(CUSTOM[name], max(0, min(MAX_AI, int(level))))
        except ailevels.AiError:
            raise ailevels.AiError("Para elegir la IA entra primero a una noche.") from None
    game.set_counter(NIGHT, night)
    game.goto(WHAT_DAY)


SECRET_SCREENS = (("Anuncio de trabajo", 10), ("Fin de la demo", 16), ("Final de las 5 noches", 9),
                  ("Susto de Freddy", 5), ("Título raro", 14), ("Susto escondido (cierra el juego)", 15),
                  ("Pantalla Custom Night", 12))


def go_secret(game, screen: int) -> None:
    if screen not in [s for _label, s in SECRET_SCREENS]:
        raise ailevels.AiError("Esa pantalla no está en la lista.")
    if game.screen() not in START_FROM:
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    if screen == 9:
        backup()
    game.goto(screen)


GOLDEN, HALLUC, PHOTO, MONTH, DAY, DEMO = 146, 145, 134, 149, 150, 31
PENDING_DELAY = 3.0
SCARE_EXIT = 15
LIVES, LIVES_START, GAMEOVER = 15, 5, 8
TITLE_OBJECTS = {"sixth": 16, "custom": 18, "star3": 33}


def egg(game, key: str) -> str:
    if key in ("unlock6", "star3", "demo"):
        if game.screen() != TITLE:
            raise ailevels.AiError("Esto va en el título: vuelve al menú.")
        if key == "unlock6":
            game.set_value(TITLE_OBJECTS["sixth"], 0, 1)
            game.set_value(TITLE_OBJECTS["custom"], 0, 1)
            return "Salieron la 6.ª noche y la Custom Night (solo en esta vista del título: si pierdes o vuelves al menú, píntalas otra vez)."
        if key == "star3":
            game.set_value(TITLE_OBJECTS["star3"], 0, 1)
            return "Puesta la estrella del 20/20."
        backup()
        game.set_counter(DEMO, 1)
        return "Modo demo: solo 2 noches. Hay copia del guardado."
    _need_night(game)
    if key == "golden":
        game.set_value(GOLDEN, 0, 2)
        return "Golden Freddy aparece al bajar la tablet. ¡Súbela o se cierra el juego!"
    if key == "golden_poster":
        game.set_value(GOLDEN, 0, 1)
        return "Cartel en la cámara 2B: míralo y él te sigue."
    if key == "halluc":
        game.set_value(HALLUC, 0, 1)
        return "Alucinación en marcha (unos segundos)."
    if key == "blackout":
        game.set_counter(POWER, 0)
        return "Sin energía: Freddy viene con su música."
    if key == "foxrun":
        game.set_counter(FOX, 4)
        return "Foxy corre por el pasillo izquierdo: cierra la puerta."
    if key == "halloween":
        game.set_counter(MONTH, 10)
        game.set_counter(DAY, 31)
        return "Fecha puesta en 31 de octubre: baja y sube la tablet para ver las calabazas."
    raise ailevels.AiError("Ese secreto no existe.")


def restart(game) -> None:
    _need_night(game)
    game.goto(WHAT_DAY)


def go_menu(game) -> None:
    game.goto(TITLE)


def levels(game) -> list[int]:
    _need_night(game)
    return [game.counter(oi) for _name, oi in ACTIVITY]


def set_levels(game, values) -> None:
    _need_night(game)
    for (_name, oi), level in zip(ACTIVITY, values):
        game.set_counter(oi, max(0, min(MAX_AI, int(level))))


def save_path() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "MMFApplications" / "freddy"


def backup(path: Path | None = None, folder: Path | None = None) -> Path | None:
    path = path or save_path()
    if not path.is_file():
        return None
    folder = folder or path.parent.parent / "FnafLauncher" / "copias_fnaf1"
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / f"freddy_{time.strftime('%Y-%m-%d_%H-%M-%S')}"
    shutil.copy2(path, copy)
    return copy


class Cheats:

    def __init__(self):
        self.energy = self.freeze = self.stop_clock = False
        self.held: dict[int, int] = {}
        self.photo = 0
        self.demo = False
        self.lives_mode = False
        self.lives = LIVES_START
        self.pending = None
        self._pending_since = None
        self.safe = False
        self.saved = 0
        self._clock = None
        self._last_screen = None

    def set_demo(self, on: bool) -> None:
        if on and not self.demo:
            backup()
        self.demo = on

    def set_lives(self, on: bool) -> None:
        self.lives_mode, self.lives = on, LIVES_START

    def _always(self, game) -> None:
        screen = game.screen()
        entered = screen != self._last_screen
        self._last_screen = screen
        if self.safe and screen == SCARE_EXIT:
            game.goto(TITLE)
            self.saved += 1
            self._last_screen = TITLE
            return
        if self.demo:
            try:
                game.set_counter(DEMO, 1)
            except ailevels.AiError:
                pass
        if not self.lives_mode:
            return
        if entered and screen == GAMEOVER:
            self.lives = max(0, self.lives - 1)
        if entered and screen == NIGHT_SCREEN and self.lives == 0:
            self.lives = LIVES_START
        if screen == TITLE:
            try:
                game.set_counter(LIVES, self.lives)
            except ailevels.AiError:
                pass

    def rebase(self) -> None:
        self._clock = None

    def step(self, game) -> None:
        try:
            self._always(game)
        except ailevels.AiError:
            pass
        if not game.in_night():
            self.held.clear()
            self._clock = None
            return
        if self.pending is not None:
            now = time.monotonic()
            if self._pending_since is None:
                self._pending_since = now
            elif now - self._pending_since >= PENDING_DELAY:
                levels, self.pending, self._pending_since = self.pending, None, None
                try:
                    set_levels(game, levels)
                except ailevels.AiError:
                    pass
        if self.photo:
            try:
                game.set_counter(PHOTO, self.photo)
            except ailevels.AiError:
                pass
        for job in (self._power, self._freeze, self._time):
            try:
                job(game)
            except ailevels.AiError:
                pass

    def _power(self, game) -> None:
        if self.energy and 0 < game.counter(POWER) < POWER_FULL:
            game.set_counter(POWER, POWER_FULL)

    def _freeze(self, game) -> None:
        if self.freeze:
            for _name, oi in ACTIVITY:
                level = game.counter(oi)
                if level > 0:
                    self.held[oi] = self.held.get(oi, 0) + level
                    game.set_counter(oi, 0)
        elif self.held:
            for oi, level in self.held.items():
                game.set_counter(oi, min(MAX_AI, game.counter(oi) + level))
            self.held.clear()

    def _time(self, game) -> None:
        if not self.stop_clock:
            self._clock = None
            return
        if self._clock is None:
            self._clock = (game.counter(HOUR), game.counter(MINUTE))
        game.set_counter(HOUR, self._clock[0])
        game.set_counter(MINUTE, min(self._clock[1], MINUTE_MAX - 1))
