from __future__ import annotations

import os
import re
import shutil
import time
from pathlib import Path

import ailevels
import candy

PROCESS = "FiveNightsatFreddys4.exe"
HALLOWEEN = "HalloweenEdition.exe"
APP_ID = 388090
RH_OFF = 0xB39D4
SCREENS = 19
HANDLES = (3, 4, 2, 5, 1, 6, 7, 9, 8, 10, 11, 0, 12, 13, 14, 15, 16, 0, 17, 18)
(INTRO, TITLE, WHAT_NIGHT, NIGHT_SCREEN, GAME_OVER, NIGHT_WIN, PLUSH_INTRO, PLUSH, GAME_OVER_2, LOCKBOX, EXTRAS, LOAD_EXTRAS,
 CUTSCENES, ENDING, TEST, NIGHTMARE_SCARE, DEMO_END, BB_INTRO, BB) = range(19)
MENU = TITLE
START_FROM = (TITLE, EXTRAS, NIGHT_SCREEN, GAME_OVER, GAME_OVER_2, NIGHT_WIN, WHAT_NIGHT, CUTSCENES, LOCKBOX)

NIGHT, HOUR, SHADOW, DEMO, CHEAT_MODE, SELECTION = 56, 137, 37, 38, 9, 21
LAST_HOUR = 6
NIGHTS = range(1, 9)
MAX_AI = 20
ANIMATRONICS = (("Nightmare Bonnie", 96), ("Nightmare Chica", 95), ("Nightmare Foxy", 86), ("Nightmare Freddy", 127),
                ("Nightmare Fredbear", 131))
ACTIVITY = ANIMATRONICS
SWITCHES = (("house_map", 41, "Mapa de la casa", "Truco de Extras: enseña dónde está cada uno."),
            ("fast", 42, "Noches rápidas", "Truco de Extras: la hora pasa cada 30 s."),
            ("indicator", 43, "Indicador de peligro", "Truco de Extras: avisa cuando te acechan en un pasillo."),
            ("blind", 44, "Modo ciego", "Reto: destellos negros que tapan la pantalla."),
            ("mad", 45, "Mad Freddy", "Reto: Freddy se vuelve loco."),
            ("foxy", 46, "Insta Foxy", "Reto: Foxy te espera en el armario."),
            ("nightmare", 47, "All Nightmare", "Reto: solo Nightmare Fredbear, al máximo."))
SWITCH_OI = {key: oi for key, oi, _label, _note in SWITCHES}
SECRET_SCREENS = ((CUTSCENES, "Los sueños (Cutscenes)", "Se juegan con W A S D y Espacio. Salen entre noches."),
                  (EXTRAS, "Extras", "Galería, trucos, retos y los minijuegos. Normalmente hay que pasar la noche 5."),
                  (DEMO_END, "Fin de la demo", "«To be continued in the full version…»; a los 5 s vuelve al título."),
                  (LOCKBOX, "La caja del final", "Aparece tras la noche 7; se abre con clics."),
                  (ENDING, "El final", "Lo que sale al acabar la noche 6."),
                  (PLUSH_INTRO, "Fun with Plushtrap", "El minijuego de Plushtrap (da 2 AM de ventaja)."),
                  (BB_INTRO, "Minijuego de BB", "Va con Ctrl como el de Plushtrap (da 1 AM de ventaja)."),
                  (NIGHTMARE_SCARE, "Susto de Nightmare", "Susto con distorsión que cierra a los 5 s."),
                  (TEST, "Aviso del principio", "La pantalla «test» que sale la primera vez."))
SAVE_KEYS = ("beat5", "beat6", "beat7", "beat8", "s1", "s2", "s3", "s4", "s5", "s6")


class Game(candy.Game):
    RH_OFF, SCREENS, HANDLES, NIGHTS = RH_OFF, SCREENS, HANDLES, (NIGHT_SCREEN,)


def _need_night(game) -> None:
    if not game.in_night():
        raise ailevels.AiError("Solo funciona con una noche en marcha.")


def hour(game) -> int:
    _need_night(game)
    return game.counter(HOUR)


def night(game) -> int:
    _need_night(game)
    return game.counter(NIGHT)


def next_hour(game) -> int:
    _need_night(game)
    now = game.counter(HOUR)
    new = 1 if now >= 12 else min(LAST_HOUR, now + 1)
    game.set_counter(HOUR, new)
    return new


def win_night(game) -> None:
    _need_night(game)
    backup()
    game.set_counter(HOUR, LAST_HOUR)


def levels(game) -> list[int]:
    _need_night(game)
    return [game.counter(oi) for _name, oi in ACTIVITY]


def set_levels(game, values) -> None:
    _need_night(game)
    for (_name, oi), level in zip(ACTIVITY, values):
        game.set_counter(oi, max(0, min(MAX_AI, int(level))))


def switch(game, key: str, on: bool | None = None) -> bool:
    _need_night(game)
    oi = SWITCH_OI[key]
    now = game.value(oi, 0) == 1
    new = (not now) if on is None else on
    game.set_value(oi, 0, 1 if new else 0)
    return new


def switches(game) -> dict:
    try:
        return {key: game.value(oi, 0) == 1 for key, oi in SWITCH_OI.items()}
    except (ailevels.AiError, OSError):
        return {key: False for key in SWITCH_OI}


def go_night(game, cheats, night_number: int) -> None:
    if night_number not in NIGHTS:
        raise ailevels.AiError("Esa noche no existe.")
    if game.screen() not in START_FROM:
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    cheats.pending_night, cheats._seen_what_night = night_number, False
    if game.screen() != WHAT_NIGHT:
        game.goto(WHAT_NIGHT)


def go_secret(game, screen: int) -> None:
    if screen not in [s for s, *_ in SECRET_SCREENS]:
        raise ailevels.AiError("Esa pantalla no está en la lista.")
    if game.screen() not in START_FROM:
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    game.goto(screen)


def egg(game, key: str) -> str:
    if key == "cheats":
        try:
            now = game.counter(CHEAT_MODE)
        except ailevels.AiError:
            raise ailevels.AiError("Los trucos del juego se cambian en la intro o dentro de una noche: entra a una noche.") from None
        game.set_counter(CHEAT_MODE, 0 if now else 1)
        return ("Trucos del juego apagados." if now else
                "Trucos del juego encendidos: en la noche, S + C + 4 salta a las 4 AM y S + C + 6 a las 6 AM.")
    if key == "demo":
        try:
            now = game.counter(DEMO)
            game.set_counter(DEMO, 0 if now else 1)
        except ailevels.AiError:
            raise ailevels.AiError("El modo demo se cambia en el título: vuelve al menú.") from None
        return "Modo demo apagado." if now else "Modo demo: el título pone DEMO y el juego acaba en la noche 3."
    raise ailevels.AiError("Ese secreto no existe.")


def restart(game, cheats) -> None:
    _need_night(game)
    cheats.pending_night, cheats._seen_what_night = cheats.last_night or game.counter(NIGHT), False
    game.goto(WHAT_NIGHT)


def go_menu(game) -> None:
    game.goto(TITLE)


def save_path() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "MMFApplications" / "fn4"


def backup(path: Path | None = None, folder: Path | None = None) -> Path | None:
    path = path or save_path()
    if not path.is_file():
        return None
    folder = folder or path.parent.parent / "FnafLauncher" / "copias_fnaf4"
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / f"fn4_{time.strftime('%Y-%m-%d_%H-%M-%S')}"
    shutil.copy2(path, copy)
    return copy


def read_save(path: Path | None = None) -> dict:
    path = path or save_path()
    out = {}
    if path.is_file():
        for line in path.read_bytes().decode("utf-8", errors="ignore").splitlines():
            key, sep, value = line.partition("=")
            if sep and not line.startswith("["):
                out[key.strip()] = value.strip()
    return out


def unlock_all(path: Path | None = None, folder: Path | None = None) -> Path | None:
    path = path or save_path()
    copy = backup(path, folder)
    text = path.read_bytes().decode("utf-8", errors="ignore") if path.is_file() else "[fn4]\n"
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines() or ["[fn4]"]
    for key in SAVE_KEYS:
        for i, line in enumerate(lines):
            if line.partition("=")[0].strip() == key:
                lines[i] = f"{key}=1"
                break
        else:
            lines.append(f"{key}=1")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((newline.join(lines) + newline).encode("utf-8"))
    return copy


def saved_night(path: Path | None = None) -> int:
    value = read_save(path).get("night", "")
    return int(value) if re.fullmatch(r"\d+", value) else 0


class Cheats:

    def __init__(self):
        self.freeze = self.stop_clock = False
        self.held: dict[int, int] = {}
        self.pending_night = None
        self.last_night = None
        self.hold = None
        self.safe = False
        self.saved = 0
        self._clock = None
        self._seen_what_night = False

    def rebase(self) -> None:
        self._clock = None

    def _always(self, game) -> None:
        screen = game.screen()
        if screen == WHAT_NIGHT and self.pending_night is not None:
            n = self.pending_night
            self._seen_what_night = True
            game.set_counter(SHADOW, 0 if n <= 6 else n - 6)
            if n <= 6:
                game.set_counter(NIGHT, n)
        elif screen == NIGHT_SCREEN and self.pending_night is not None:
            if self._seen_what_night:
                self.last_night, self.pending_night, self._seen_what_night = self.pending_night, None, False
        elif self.pending_night is not None and screen not in (TITLE, EXTRAS, GAME_OVER, GAME_OVER_2, NIGHT_WIN, CUTSCENES, LOCKBOX):
            self.pending_night, self._seen_what_night = None, False
        if self.safe and screen in (GAME_OVER, GAME_OVER_2) and self.last_night:
            self.pending_night, self._seen_what_night = self.last_night, False
            game.goto(WHAT_NIGHT)
            self.saved += 1

    def step(self, game) -> None:
        try:
            self._always(game)
        except ailevels.AiError:
            pass
        if not game.in_night():
            self.held.clear()
            self._clock = None
            return
        for job in (self._remember, self._hold, self._freeze, self._time):
            try:
                job(game)
            except ailevels.AiError:
                pass

    def _remember(self, game) -> None:
        shadow = game.counter(SHADOW)
        self.last_night = 6 + shadow if shadow else game.counter(NIGHT)

    def _hold(self, game) -> None:
        if self.hold is not None and not self.freeze:
            set_levels(game, self.hold)

    def _freeze(self, game) -> None:
        if self.freeze:
            for _name, oi in ACTIVITY:
                level = game.counter(oi)
                if level > 0:
                    self.held[oi] = level
                    game.set_counter(oi, 0)
        elif self.held:
            for oi, level in self.held.items():
                game.set_counter(oi, level)
            self.held.clear()

    def _time(self, game) -> None:
        if not self.stop_clock:
            self._clock = None
            return
        if self._clock is None:
            now = game.counter(HOUR)
            self._clock = 4 if now == 5 else now
        game.set_counter(HOUR, self._clock)
