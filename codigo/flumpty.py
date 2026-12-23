from __future__ import annotations

import configparser
import os
import threading
import time
from functools import lru_cache
from pathlib import Path

import gm

PROCESS = "ONAF1.exe"
SAVE = Path(os.environ.get("LOCALAPPDATA", ".")) / "ONAF1" / "savedata_onaf1.ini"
HOURS = ((12, "12"), (1, "1"), (2, "2"), (3, "3"), (4, "4"), (5, "5"))
FULL_POWER, HOLD = 40800, 5000
TICKS_PER_HOUR = 4500
BEAT = 0.8
DELAYS = ("Fl_delay", "Bl_delay", "Be_delay", "Rm_delay")
GLOBALS = ("ended", "NT", "nighttimer", "dpower", "camopen", "POSflum", "POSblam", "STAbeav", "POSredm", "STAwall",
           "RANgold", "DIDgold", "DPflum", "DPredm", "KILLSCREEN", "debugmode", "UnlockedHard", "UnlockedStar")
CHARACTERS = (
    ("flumpty", "Flumpty", "Fl_delay", 1, (("POSflum", 100), ("DPflum", 0))),
    ("blam", "Blam", "Bl_delay", 2, (("POSblam", 100),)),
    ("beaver", "Beaver", "Be_delay", 3, (("STAbeav", 0),)),
    ("redman", "Redman", "Rm_delay", 4, (("POSredm", 3), ("DPredm", 0))),
    ("grunk", "Grunkfuss", None, 5, (("STAwall", -1),)),
    ("gold", "Golden Flumpty", None, 6, (("RANgold", 0), ("DIDgold", 0))),
)
HELD = {"grunk": (("STAwall", -1),), "gold": (("RANgold", 0),)}


class NoNight(Exception):
    pass


@lru_cache(maxsize=2)
def variable_keys(data_win: Path) -> dict:
    return gm.variables(data_win)


class Game:

    def __init__(self, proc, data_win: Path):
        self.vars = gm.Vars(proc, variable_keys(data_win))
        self._busy, self._last, self._was = False, 0.0, False
        self._beat_value, self._beat_time = None, 0.0

    @staticmethod
    def _g(name):
        return gm.GLOBAL, name

    @staticmethod
    def _s(name):
        return gm.SELF, name

    def refresh(self, selves: bool = True) -> None:
        wanted = [self._g(n) for n in GLOBALS] + ([self._s(n) for n in DELAYS] if selves else [])
        self.vars.locate(wanted)

    def _refresh_later(self) -> None:
        if self._busy or time.time() - self._last < 1.5:
            return
        self._busy = True

        def work():
            try:
                self.refresh()
            finally:
                self._last, self._busy = time.time(), False
        threading.Thread(target=work, daemon=True).start()

    def get(self, name: str, own: bool = False):
        try:
            return self.vars.get(self._s(name) if own else self._g(name))
        except KeyError:
            self._refresh_later()
            return None

    def set(self, name: str, value: float, own: bool = False) -> bool:
        try:
            self.vars.set(self._s(name) if own else self._g(name), value)
            return True
        except KeyError:
            self._refresh_later()
            return False

    def _beating(self) -> bool:
        clock, now = self.get("nighttimer"), time.monotonic()
        if clock is None:
            return False
        if clock != self._beat_value:
            self._beat_value, self._beat_time = clock, now
        return now - self._beat_time < BEAT

    def in_night(self) -> bool:
        if self.get("ended") != 0 or not self._beating():
            self._was = False
            return False
        if not self._was:
            self._was = True
            self.vars.entries = {k: v for k, v in self.vars.entries.items() if k[0] == gm.GLOBAL}
            self._last = 0.0
            self._refresh_later()
        return self.get("Fl_delay", own=True) is not None and self.get("dpower") is not None

    def need_night(self) -> None:
        if not self.in_night():
            raise NoNight("Solo funciona con una noche en marcha.")


SPOTS = {1: (105, 90), 3: (665, 130), 4: (485, 230), 5: (475, 350), 6: (785, 400), 7: (175, 560), 8: (705, 560),
         "L": (350, 528), "R": (528, 528)}
SPOT_NAMES = {1: "CAM 1", 3: "CAM 3", 4: "CAM 4", 5: "CAM 5", 6: "CAM 6", 7: "CAM 2A", 8: "CAM 2B",
              "L": "Puerta izq.", "R": "Puerta der."}


def places(game) -> dict:
    def read(name):
        value = game.get(name)
        return None if value is None else int(value)
    flum, blam, beav, redm = read("POSflum"), read("POSblam"), read("STAbeav"), read("POSredm")
    return {"flumpty": None if flum in (None, 100) else "L" if flum == 0 else flum,
            "blam": None if blam in (None, 100) else "R" if blam == 0 else blam,
            "beaver": None if beav is None else 8 if beav >= 4 else 6,
            "redman": None if redm in (None, 100) else "L" if redm == 0 else redm,
            "grunk_wall": read("STAwall"), "gold": read("RANgold") == 1}


def go_hour(game, hour: int) -> None:
    game.need_night()
    if hour not in dict(HOURS):
        raise NoNight("Esa hora no existe.")
    game.set("NT", hour)
    game.set("nighttimer", 0)


def next_hour(game) -> None:
    game.need_night()
    game.set("nighttimer", TICKS_PER_HOUR - 1)


def win_night(game) -> None:
    game.need_night()
    game.set("NT", 5)
    game.set("nighttimer", TICKS_PER_HOUR - 1)


def full_power(game) -> None:
    game.need_night()
    game.set("dpower", FULL_POWER)


def drain_power(game) -> None:
    game.need_night()
    game.set("dpower", 0)


def scare(game, number: int) -> None:
    game.need_night()
    game.set("KILLSCREEN", number)


def send_away(game, who: str | None = None) -> None:
    game.need_night()
    for key, _name, delay, _kill, home in CHARACTERS:
        if who in (None, key):
            for name, value in home:
                game.set(name, value)
            if delay:
                game.set(delay, HOLD, own=True)
    if who is None:
        game.set("KILLSCREEN", 0)


def unlock_all(save: Path | None = None) -> None:
    save = save or SAVE
    parser = configparser.ConfigParser()
    parser.optionxform = str
    if save.is_file():
        parser.read(save, encoding="utf-8")
    if not parser.has_section("Section1"):
        parser.add_section("Section1")
    for key in ("KeyHard", "KeyStar"):
        parser.set("Section1", key, '"1.000000"')
    save.parent.mkdir(parents=True, exist_ok=True)
    with save.open("w", encoding="utf-8") as f:
        parser.write(f, space_around_delimiters=False)


def unlocked(save: Path | None = None) -> tuple[bool, bool]:
    parser = configparser.ConfigParser()
    parser.optionxform = str
    try:
        parser.read(save or SAVE, encoding="utf-8")
        return tuple(parser.get("Section1", k, fallback="0").strip('"') not in ("0", "0.000000", "")
                     for k in ("KeyHard", "KeyStar"))
    except (configparser.Error, OSError):
        return False, False


class Cheats:

    def __init__(self):
        self.power = self.god = self.debug = False
        self.still: set = set()

    @property
    def freeze(self) -> bool:
        return len(self.still) == len(CHARACTERS)

    def toggle_all(self) -> None:
        self.still = set() if self.freeze else {c[0] for c in CHARACTERS}

    def step(self, game) -> None:
        if not game.in_night():
            return
        if self.debug:
            game.set("debugmode", 1)
        if self.power:
            game.set("dpower", FULL_POWER)
        for key, _name, delay, _kill, _home in CHARACTERS:
            if key not in self.still:
                continue
            if delay:
                game.set(delay, HOLD, own=True)
            for name, value in HELD.get(key, ()):
                game.set(name, value)
        if self.god:
            game.set("KILLSCREEN", 0)
            for key, *_rest in CHARACTERS:
                for name, value in HELD.get(key, ()):
                    game.set(name, value)
            game.set("DPflum", 0)
            game.set("DPredm", 0)
