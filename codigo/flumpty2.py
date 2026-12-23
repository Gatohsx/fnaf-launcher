from __future__ import annotations

import configparser
import os
import time
from pathlib import Path

import flumpty
import gm
from flumpty import NoNight

PROCESS = "ONAF2.exe"
SAVE = Path(os.environ.get("LOCALAPPDATA", ".")) / "ONAF2" / "savedata_onaf2.ini"
HOUR_TICKS = 2700
NIGHT_END = 6 * HOUR_TICKS
HOURS = ((0, "12"), (1, "1"), (2, "2"), (3, "3"), (4, "4"), (5, "5"))
HOLD = 5000
GLOBALS = ("nighttime", "battery", "ended", "KILLSCREEN", "camopen", "camview", "hardmode", "exposure", "laptopon",
           "ventleft", "UnlockedHard", "UnlockedStar")
CHARACTERS = (
    ("flumpty", "Flumpty", "flum_timer", 4, (("flum_status", 0), ("flum_doorS", 0), ("flum_doorT", 0), ("flum_doorF", -1)),
     ("flum_status", 13)),
    ("blam", "Blam", "blam_timer", 2, (("blam_status", 0), ("blam_doorS", 0), ("blam_doorT", 0), ("blam_doorF", -1)),
     ("blam_status", 6)),
    ("owl", "Owl", "owl_timer", 1, (("owl_status", 1), ("owl_ventF", -1), ("owl_see", 0)), None),
    ("grunk", "Grunkfuss", "grunk_timer", 6, (("grunk_status", 0), ("grunk_roomS", 0), ("grunk_roomT", 0),
                                              ("grunk_roomF", -1)), ("grunk_status", 2)),
    ("eyes", "Eyesaur", "eyes_timer", 7, (("eyes_status", 0), ("eyes_doorS", 0), ("eyes_doorT", 0), ("eyes_doorF", -1)),
     ("eyes_status", 4)),
    ("redman", "Redman", "redm_timer", 3, (("redm_status", 0), ("redm_load", 0)), ("redm_status", 1)),
    ("gold", "Golden Flumpty", "gold_timer", 5, (("gold_status", 0),), ("gold_status", 1)),
)
SELVES = tuple(sorted({name for c in CHARACTERS for name, _v in c[4]} | {c[2] for c in CHARACTERS}
                      | {n for c in CHARACTERS if c[5] for n in (c[5][0],)} | {"hour", "owl_status"}))
CAM_SPOTS = {1: (28, 88), 2: (353, 88), 3: (191, 160), 4: (143, 214), 5: (237, 214), 6: (32, 291), 7: (348, 291),
             "puerta": (191, 335)}
BLAM_CAMS = {0: 6, 1: 6, 2: 3, 3: 3, 4: 7, 5: 7, 6: "puerta", 7: 6}
EYES_CAMS = {0: 1, 1: 1, 2: 3, 3: 6, 4: "puerta"}
OWL_CAMS = {0: 3, 1: 3, 2: 4, 3: 5}
GRUNK_CAMS = {0: 2, 1: 2, 2: "oficina"}


class Game(flumpty.Game):

    def refresh(self, selves: bool = True) -> None:
        wanted = [self._g(n) for n in GLOBALS] + ([self._s(n) for n in SELVES] if selves else [])
        self.vars.locate(wanted)

    def _beating(self) -> bool:
        clock, now = self.get("nighttime"), time.monotonic()
        if clock is None:
            return False
        if clock != self._beat_value:
            self._beat_value, self._beat_time = clock, now
        return now - self._beat_time < flumpty.BEAT

    def in_night(self) -> bool:
        if self.get("ended") != 0 or not self._beating():
            self._was = False
            return False
        if not self._was:
            self._was = True
            self.vars.entries = {k: v for k, v in self.vars.entries.items() if k[0] == gm.GLOBAL}
            self._last = 0.0
            self._refresh_later()
        return self.get("flum_timer", own=True) is not None and self.get("battery") is not None


def places(game) -> dict:
    def read(name):
        value = game.get(name, own=True)
        return None if value is None else int(value)
    flum, blam, owl, grunk = read("flum_status"), read("blam_status"), read("owl_status"), read("grunk_status")
    eyes, redm, gold = read("eyes_status"), read("redm_status"), read("gold_status")
    return {"flumpty": None if flum is None else "puerta" if flum == 13 else flum or 3,
            "blam": BLAM_CAMS.get(blam), "owl": OWL_CAMS.get(owl), "grunk": GRUNK_CAMS.get(grunk),
            "eyes": EYES_CAMS.get(eyes),
            "redman": "oficina" if redm == 1 else None,
            "gold": "oficina" if gold == 1 else None}


def go_hour(game, hour: int) -> None:
    game.need_night()
    if hour not in dict(HOURS):
        raise NoNight("Esa hora no existe.")
    game.set("nighttime", hour * HOUR_TICKS)
    game.set("hour", hour, own=True)


def next_hour(game) -> None:
    game.need_night()
    now = int(game.get("nighttime") or 0)
    game.set("nighttime", (now // HOUR_TICKS + 1) * HOUR_TICKS - 1)


def win_night(game) -> None:
    game.need_night()
    game.set("nighttime", NIGHT_END - 1)


def full_battery(game) -> None:
    game.need_night()
    game.set("battery", 1)


def scare(game, number: int) -> None:
    game.need_night()
    game.set("KILLSCREEN", number)
    game.set("ended", 1)


def send_away(game, who: str | None = None) -> None:
    game.need_night()
    for key, _name, timer, _kill, home, _danger in CHARACTERS:
        if who in (None, key):
            for name, value in home:
                game.set(name, value, own=True)
            game.set(timer, HOLD, own=True)


def _parser(save: Path) -> configparser.ConfigParser:
    parser = configparser.ConfigParser()
    parser.optionxform = str
    if save.is_file():
        parser.read(save, encoding="utf-8")
    return parser


def unlock_all(save: Path | None = None) -> None:
    save = save or SAVE
    parser = _parser(save)
    if not parser.has_section("Section1"):
        parser.add_section("Section1")
    for key in ("KeyHard", "KeyStar"):
        parser.set("Section1", key, '"1.000000"')
    save.parent.mkdir(parents=True, exist_ok=True)
    with save.open("w", encoding="utf-8") as f:
        parser.write(f, space_around_delimiters=False)


def unlocked(save: Path | None = None) -> tuple[bool, bool]:
    try:
        parser = _parser(save or SAVE)
        return tuple(parser.get("Section1", k, fallback="0").strip('"') not in ("0", "0.000000", "")
                     for k in ("KeyHard", "KeyStar"))
    except (configparser.Error, OSError):
        return False, False


class Cheats:

    def __init__(self):
        self.battery = self.god = False
        self.still: set = set()

    @property
    def freeze(self) -> bool:
        return len(self.still) == len(CHARACTERS)

    def toggle_all(self) -> None:
        self.still = set() if self.freeze else {c[0] for c in CHARACTERS}

    def step(self, game) -> None:
        if not game.in_night():
            return
        if self.battery or self.god:
            game.set("battery", 1)
        if self.god:
            game.set("exposure", 0)
        for key, _name, timer, _kill, home, danger in CHARACTERS:
            stopped = self.god or key in self.still
            if not stopped:
                continue
            value = game.get(timer, own=True)
            if value is not None and value < HOLD // 2:
                game.set(timer, HOLD, own=True)
            if self.god and danger:
                state = game.get(danger[0], own=True)
                if state is not None and int(state) == danger[1]:
                    for name, v in home:
                        game.set(name, v, own=True)
