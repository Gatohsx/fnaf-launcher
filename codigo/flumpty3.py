from __future__ import annotations

import configparser
import os
import random
import struct
import threading
import time
from functools import lru_cache
from pathlib import Path

import gm

PROCESS = "ONAF3.exe"
SAVE = Path(os.environ.get("LOCALAPPDATA", ".")) / "ONAF3" / "savedata_onaf3.ini"
HOURS = ((0, "12"), (1, "1"), (2, "2"), (3, "3"), (4, "4"), (5, "5"))
HOUR_TICKS = 2700
FULL_DOORS = 99
SCARES = {1: "Redman", 2: "Beaver", 3: "Grunkfuss", 4: "Blam", 5: "Eyesaur", 7: "Flumpty"}
BEAT = 0.8
BLOCK = 0x2000
MIN_HOLD = 120
CLOCK = "hourCounter"
CHARACTERS = (
    ("flumpty", "Flumpty", tuple(f"posFlumpty{i}T" for i in range(1, 10))),
    ("blam", "Blam", ("posBlamT",)),
    ("beaver", "Beaver", ("posBeavowlT",)),
    ("grunk", "Grunkfuss", ("posGrunkfussT",)),
    ("redman", "Redman", ("posRedmanT",)),
    ("eyes", "Eyesaur", ("posEyesaurT",)),
)
POSITIONS = ("posBlam", "posBeavowl", "posGrunkfuss", "posRedman", "posEyesaur", "posGolden",
             *(f"posFlumpty{i}" for i in range(1, 10)))
OWN = (*POSITIONS, CLOCK, "currHour", "bodyTempPercent", "doorPower", "exposure", "snapshotNum",
       "jumpscarer", "jumpscareF", "nightStatus", "goldFlumpscareF", *(timer for c in CHARACTERS for timer in c[2]))
GLOBALS = ("onNight",)


def plausible_clock(value: float) -> bool:
    return value == value and 0 <= value <= HOUR_TICKS + 60 and value == int(value)


class NoNight(Exception):
    pass


@lru_cache(maxsize=2)
def variable_keys(exe: Path) -> dict:
    return gm.variables_yyc(exe)


class Game:

    def __init__(self, proc, exe: Path):
        self.vars = gm.Vars(proc, variable_keys(exe))
        self.anchor = None
        self.copies: list = []
        self._seen: dict = {}
        self._busy, self._last, self._beat = False, 0.0, 0.0

    def refresh(self) -> None:
        self.vars.locate([(gm.GLOBAL, n) for n in OWN + GLOBALS])

    def _refresh_later(self, every: float) -> None:
        if self._busy or time.time() - self._last < every:
            return
        self._busy = True

        def work():
            try:
                self.refresh()
            finally:
                self._last, self._busy = time.time(), False
        threading.Thread(target=work, daemon=True).start()

    def _value_at(self, name: str, entry: int):
        return self.vars._value(entry, self.vars.keys[gm.GLOBAL, name])

    def _slots(self, name: str) -> list:
        entries = self.vars.entries.get((gm.GLOBAL, name), [])
        if name not in GLOBALS:
            if self.anchor is None:
                return []
            near = [self.anchor, *getattr(self, "copies", [])]
            entries = sorted((e for e in entries if min(abs(e - a) for a in near) < BLOCK),
                             key=lambda e: min(abs(e - a) for a in near))
        return [p for p in (self._value_at(name, e) for e in entries) if p]

    def get(self, name: str):
        for pointer in self._slots(name):
            raw = self.vars.proc.read(pointer, 8)
            if raw:
                return struct.unpack("<d", raw)[0]
        return None

    def set(self, name: str, value: float) -> bool:
        slots = self._slots(name)
        for pointer in slots:
            self.vars.proc.write(pointer, struct.pack("<d", float(value)))
        return bool(slots)

    def in_night(self) -> bool:
        now = time.monotonic()
        moved = []
        for entry in self.vars.entries.get((gm.GLOBAL, CLOCK), []):
            pointer = self._value_at(CLOCK, entry)
            raw = pointer and self.vars.proc.read(pointer, 8)
            if not raw:
                continue
            value = struct.unpack("<d", raw)[0]
            before = self._seen.get(entry)
            self._seen[entry] = value
            if before is not None and value != before and plausible_clock(value):
                moved.append(entry)
        self.copies = moved or getattr(self, "copies", [])
        if self.anchor in moved:
            self._beat = now
        elif moved:
            self.anchor, self._beat = moved[0], now
        live = self.anchor is not None and now - self._beat < BEAT
        self._refresh_later(10.0 if live else 2.0)
        return live

    def need_night(self) -> None:
        if not self.in_night():
            raise NoNight("Solo funciona con una noche en marcha.")


CAM_SPOTS = {1: (270, 28), 2: (187, 68), 3: (395, 68), 4: (55, 160), 5: (153, 178), 6: (301, 214), 7: (330, 307),
             "puerta": (125, 350)}
WALKERS = (("Blam", "posBlam"), ("Beaver", "posBeavowl"), ("Grunkfuss", "posGrunkfuss"), ("Redman", "posRedman"))


def place_of(code: float):
    code = int(code)
    if code <= 0:
        return None
    cam = code // 10
    return cam if cam in CAM_SPOTS else "puerta" if cam == 10 else cam


def places(game) -> dict:
    who = {}
    for name, var in WALKERS:
        value = game.get(var)
        if value is not None:
            who[name] = place_of(value)
    spots = [i for i in range(1, 10) if (game.get(f"posFlumpty{i}") or 0) >= 1]
    return {"who": who, "flumpty": spots[0] if spots else None, "golden": (game.get("posGolden") or 0) >= 1}


def go_hour(game, hour: int) -> None:
    game.need_night()
    if hour not in dict(HOURS):
        raise NoNight("Esa hora no existe.")
    game.set("currHour", hour)
    game.set(CLOCK, 0)


def next_hour(game) -> None:
    game.need_night()
    game.set(CLOCK, HOUR_TICKS - 1)


def win_night(game) -> None:
    game.need_night()
    game.set("currHour", 5)
    game.set(CLOCK, HOUR_TICKS - 1)


def full_doors(game) -> None:
    game.need_night()
    game.set("doorPower", FULL_DOORS)


def scare(game, number: int) -> None:
    game.need_night()
    if number not in SCARES:
        raise NoNight("Ese susto no existe.")
    game.set("jumpscarer", number)
    game.set("jumpscareF", 0)
    game.set("nightStatus", 1)


def die(game) -> None:
    scare(game, random.choice(list(SCARES)))


def golden_flash(game) -> None:
    game.need_night()
    game.set("goldFlumpscareF", 1)


def _save_parser(save: Path) -> configparser.ConfigParser:
    parser = configparser.ConfigParser()
    parser.optionxform = str
    if save.is_file():
        parser.read(save, encoding="utf-8")
    return parser


def nights_beaten(save: Path | None = None) -> int:
    try:
        text = _save_parser(save or SAVE).get("Section1", "NightsBeaten", fallback="0")
        return int(float(text.strip('"') or 0))
    except (configparser.Error, OSError, ValueError):
        return 0


class Cheats:

    def __init__(self):
        self.warm = self.doors = self.photos = self.god = False
        self.still: set = set()
        self._held: dict = {}
        self._photos = None
        self._anchor = None

    @property
    def freeze(self) -> bool:
        return len(self.still) == len(CHARACTERS)

    def toggle_all(self) -> None:
        self.still = set() if self.freeze else {c[0] for c in CHARACTERS}

    def step(self, game) -> None:
        if not game.in_night():
            return
        if game.anchor != self._anchor:
            self._anchor, self._held, self._photos = game.anchor, {}, None
        if self.warm or self.god:
            game.set("bodyTempPercent", 1)
        if self.god:
            game.set("exposure", 0)
        if self.doors:
            game.set("doorPower", FULL_DOORS)
        if not self.photos:
            self._photos = None
        else:
            left = game.get("snapshotNum")
            if left is not None:
                self._photos = max(left, self._photos or 0)
                game.set("snapshotNum", self._photos)
        for key, _name, timers in CHARACTERS:
            stopped = self.god or key in self.still
            for timer in timers:
                if not stopped:
                    self._held.pop(timer, None)
                    continue
                if timer not in self._held:
                    value = game.get(timer)
                    if value is None or value <= 0:
                        continue
                    self._held[timer] = max(value, MIN_HOLD)
                game.set(timer, self._held[timer])
