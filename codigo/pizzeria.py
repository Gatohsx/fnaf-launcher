from __future__ import annotations

import os
import struct
import time
from pathlib import Path

import ailevels

PROCESS = "Pizzeria Simulator.exe"
APP_ID = 738060
RH_OFF = 0xB39D4
SCREENS = 59
TITLE, SHOP, BLUEPRINT, NIGHT, MENU = 1, 4, 5, 20, 17
SAFE = frozenset({TITLE, SHOP, BLUEPRINT, NIGHT, MENU})
MONEY_OI, SHOWN_MONEY_OI = 89, 159
MONEY_MAX = 999_999
BONUS_OIS = (452, 448)

ENDINGS = (("El incendio", 53), ("Completion", 24), ("Mediocrity", 26), ("Blacklisted", 23), ("Bankruptcy", 22),
           ("Insanity", 25), ("Final malo", 52))
SCENES = (("Intro de Baby", 6), ("Intro retro", 12), ("Tarjeta tutorial", 14), ("Primer día", 13),
          ("Créditos", 35))
MINIGAMES = (("Ballpit", 36), ("Ballpit deluxe", 37), ("Patitos", 38), ("Barril de globos", 40),
             ("Candy Cadet", 41), ("Aros", 42), ("Ladder Castle", 43), ("Rocket Riders", 44), ("Prize King", 45),
             ("Torre de pelotas", 46), ("Carrito de globos", 47), ("Gravity Vortex", 48), ("Limonada", 57),
             ("Ponche de frutas", 58))
SECRET_SCREEN_OI, MAZE_LEVEL_OI, STORY_OI = 18, 644, 1020
PUNCH_OI, PUNCH_VALUE = 1208, 9
SECRETS = (("Midnight Motorist", 8, None), ("La casa (noche)", 10, None), ("Fruity Maze", 11, None),
           ("Fruity Maze nivel 3", 11, (MAZE_LEVEL_OI, 3)), ("Marioneta 1", 49, None), ("Marioneta 2", 50, None),
           ("Marioneta 3", 51, None)) + tuple((f"Pantalla oculta {n}", 19, (SECRET_SCREEN_OI, n)) for n in range(1, 5))
SECRETS += tuple((f"Candy: historia {n}", 41, (STORY_OI, n)) for n in range(1, 4))
SECRETS += (("Ponche raro", 58, (PUNCH_OI, 1, PUNCH_VALUE)),)
PLACES = (("Título", TITLE), ("Tienda", SHOP), ("Blueprint", BLUEPRINT), ("Noche", NIGHT))


class Game:

    def __init__(self, proc, base: int):
        self.proc, self.base = proc, base

    def alive(self) -> bool:
        return self.proc.read(self.base, 2) == b"MZ"

    def _state(self) -> tuple[int, int]:
        rh = ailevels._u32(self.proc, self.base + RH_OFF)
        app = ailevels._u32(self.proc, rh + ailevels.APP_OFF) if rh else None
        if not app:
            raise ailevels.AiError("El juego todavía está cargando.")
        return rh, app

    def screen(self) -> int:
        _rh, app = self._state()
        value = ailevels._u32(self.proc, app + ailevels.SCREEN_OFF)
        if value is None or value >= SCREENS:
            raise ailevels.AiError("No reconozco la pantalla del juego.")
        return value

    def goto(self, screen: int) -> None:
        rh, app = self._state()
        if ailevels._u32(self.proc, rh + ailevels.QUIT_OFF) != 0:
            raise ailevels.AiError("El juego está cambiando de pantalla; prueba otra vez.")
        table = ailevels._u32(self.proc, app + ailevels.HANDLES_OFF)
        raw = self.proc.read(table, 2 * SCREENS) if table else None
        handles = struct.unpack(f"<{SCREENS}H", raw) if raw else ()
        if sorted(handles) != list(range(SCREENS)):
            raise ailevels.AiError("Esta versión del juego es distinta; no salto a ciegas.")
        ok = self.proc.write(rh + ailevels.QUIT_PARAM, struct.pack("<i", handles.index(screen)))
        if not ok or not self.proc.write(rh + ailevels.QUIT_OFF, struct.pack("<i", ailevels.GOTO_SCREEN)):
            raise ailevels.AiError("No se pudo escribir en el juego.")

    def clear_bonus(self) -> None:
        rh, _app = self._state()
        lst = ailevels._u32(self.proc, rh + ailevels.LIST_OFF)
        for oi in BONUS_OIS:
            try:
                address, value = ailevels._counter_of(self.proc, lst, oi)
            except ailevels.AiError:
                continue
            if value:
                self.proc.write(address, struct.pack("<i", ~0))

    def set_counter(self, oi: int, value: int) -> None:
        rh, _app = self._state()
        lst = ailevels._u32(self.proc, rh + ailevels.LIST_OFF)
        address, _old = ailevels._counter_of(self.proc, lst, oi)
        if not self.proc.write(address, struct.pack("<i", ~value)):
            raise ailevels.AiError("No se pudo escribir en el juego.")

    def set_value(self, oi: int, index: int, value: int) -> None:
        rh, _app = self._state()
        lst = ailevels._u32(self.proc, rh + ailevels.LIST_OFF)
        slot = ailevels._by_oi(self.proc, lst, oi)[0]
        array = ailevels._values(self.proc, slot, lst) if slot is not None else None
        if not array or not self.proc.write(array + 16 * index + 8, struct.pack("<i", value)):
            raise ailevels.AiError("No encuentro ese objeto en la pantalla.")

    def tweak(self, oi: int, value: int, index: int | None = None) -> None:
        if index is None:
            self.set_counter(oi, value)
        else:
            self.set_value(oi, index, value)

    def add_money(self, amount: int) -> int:
        if self.screen() != SHOP:
            raise ailevels.AiError("El dinero se pone estando en la tienda.")
        rh, _app = self._state()
        lst = ailevels._u32(self.proc, rh + ailevels.LIST_OFF)
        address, money = ailevels._counter_of(self.proc, lst, MONEY_OI)
        shown, _ = ailevels._counter_of(self.proc, lst, SHOWN_MONEY_OI)
        money = max(0, min(MONEY_MAX, money + amount))
        for target in (address, shown):
            if not self.proc.write(target, struct.pack("<i", ~money)):
                raise ailevels.AiError("No se pudo escribir en el juego.")
        return money


def save_dir() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "MMFApplications"


class SaveShield:

    FILES = ("FNAF6", "CERT")
    SETTLE, GIVE_UP = 2.0, 15.0

    def __init__(self, folder: Path | None = None, backup: Path | None = None, clock=time.monotonic):
        self.folder = folder or save_dir()
        self.backup = backup or Path(os.environ.get("APPDATA", "")) / "FnafLauncher" / "ps_respaldo"
        self.clock = clock
        self.saved: dict[str, bytes | None] | None = None
        self._target = self._since = None
        self._entered = False
        self._armed = 0.0

    @property
    def pending(self) -> bool:
        return self.saved is not None

    def arm(self, target: int) -> None:
        if self.saved is None:
            self.saved = {n: (self.folder / n).read_bytes() if (self.folder / n).is_file() else None
                          for n in self.FILES}
            self.backup.mkdir(parents=True, exist_ok=True)
            for name, data in self.saved.items():
                if data is not None:
                    (self.backup / name).write_bytes(data)
        self._target, self._entered, self._since, self._armed = target, False, None, self.clock()

    def drop(self) -> None:
        self.saved = None

    def restore(self) -> bool:
        if self.saved is None:
            return False
        for name, data in self.saved.items():
            path = self.folder / name
            if data is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(data)
        self.saved = None
        return True

    def step(self, screen: int) -> bool:
        if self.saved is None:
            return False
        if screen == self._target:
            self._entered = True
        if screen not in SAFE:
            self._since = None
            return False
        if not self._entered:
            if self.clock() - self._armed > self.GIVE_UP:
                self.saved = None
            return False
        if self._since is None:
            self._since = self.clock()
        return self.clock() - self._since >= self.SETTLE and self.restore()
