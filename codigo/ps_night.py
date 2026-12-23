from __future__ import annotations

import ctypes
import json
import shutil
import struct
import time
from pathlib import Path

import ailevels
import pizzeria as ps
from i18n import tr

ENEMY_OI = 825
WHO_VALUE = 3
NAMES = {2: "Molten Freddy", 3: "Afton", 4: "Scrap Baby", 5: "Lefty"}
ROOM_OIS = {826 + i: i + 1 for i in range(15)}
GOT_YOU_OI = 841
ROOM_NOTES = {11: "conducto izq.", 12: "¡REJILLA IZQ.!", 13: "¡REJILLA DER.!", 14: "conducto der."}
TEMP_OI, NIGHT_OI, MONOTONY_OI = 777, 860, 885
AD_OI, AD_READY_OI = 870, 872
SELECTION_OI = 771
SCARE_OI, EXIT_OI = 709, 751
COOL = 60
X_OFF, Y_OFF = 76, 84
RH_PTR = 8
NIGHTS = range(1, 7)
SECTION = "FNAF6"
SALVAGE = {number: f"m{number}" for number in NAMES}


def scan(proc, rh: int, lst: int, ois) -> dict[int, list[tuple[int, int]]]:
    wanted = {struct.pack("<H", oi): oi for oi in ois}
    found: dict[int, list[tuple[int, int]]] = {oi: [] for oi in ois}
    for slot in range(ailevels.LIST_SIZE):
        ptr = ailevels._u32(proc, lst + 8 * slot)
        if not ptr:
            continue
        oi = wanted.get(proc.read(ptr + ailevels.OI_OFF, 2))
        if oi is not None and ailevels._u32(proc, ptr + RH_PTR) == rh:
            found[oi].append((slot, ptr))
    return found


def _int(proc, address: int) -> int:
    raw = proc.read(address, 4)
    if not raw:
        raise ailevels.AiError("No se pudo leer el juego.")
    return struct.unpack("<i", raw)[0]


class Night:
    def __init__(self, game: ps.Game):
        self.game = game
        self.cool = self.no_ads = self.frozen = False
        self._night = None

    def active(self) -> bool:
        return self.game.screen() == ps.NIGHT

    def _objects(self, *ois):
        if not self.active():
            raise ailevels.AiError("Solo funciona dentro de una noche.")
        rh, _app = self.game._state()
        lst = ailevels._u32(self.game.proc, rh + ailevels.LIST_OFF)
        if not lst:
            raise ailevels.AiError("La noche todavía está cargando.")
        return lst, scan(self.game.proc, rh, lst, ois)

    def _counter(self, found, oi: int) -> tuple[int, int]:
        if not found[oi]:
            raise ailevels.AiError("La noche todavía está cargando.")
        address = found[oi][0][1] + ailevels.COUNTER_OFF
        return address, ~_int(self.game.proc, address)

    def _put(self, address: int, value: int) -> None:
        if not self.game.proc.write(address, struct.pack("<i", ~value)):
            raise ailevels.AiError("No se pudo escribir en el juego.")

    def step(self) -> None:
        if not self.active():
            self._night = None
            return
        if not (self.cool or self.no_ads or self.frozen):
            return
        _lst, found = self._objects(TEMP_OI, AD_OI, AD_READY_OI, SELECTION_OI, NIGHT_OI, MONOTONY_OI)
        if self.cool:
            address, degrees = self._counter(found, TEMP_OI)
            if degrees > COOL:
                self._put(address, COOL)
        if self.no_ads:
            for oi in (AD_READY_OI, AD_OI):
                address, value = self._counter(found, oi)
                if value > 0:
                    self._put(address, 0)
                    if oi == AD_OI:
                        self._put(self._counter(found, SELECTION_OI)[0], 1)
        if self.frozen:
            address, night = self._counter(found, NIGHT_OI)
            if night > 0:
                self._night = night
                self._put(address, 0)
            address, bored = self._counter(found, MONOTONY_OI)
            if bored:
                self._put(address, 0)

    def set_frozen(self, on: bool) -> None:
        self.frozen = on
        if not on and self._night and self.active():
            _lst, found = self._objects(NIGHT_OI)
            self._put(self._counter(found, NIGHT_OI)[0], self._night)
            self._night = None

    def radar(self) -> list[tuple[str, int | None]]:
        lst, found = self._objects(ENEMY_OI, GOT_YOU_OI, *ROOM_OIS)
        proc = self.game.proc
        rooms = {number: found[oi][0][1] for oi, number in ROOM_OIS.items() if found[oi]}
        if found[GOT_YOU_OI]:
            rooms[0] = found[GOT_YOU_OI][0][1]
        spots = {number: (_int(proc, ptr + X_OFF), _int(proc, ptr + Y_OFF)) for number, ptr in rooms.items()}
        out = []
        for slot, ptr in found[ENEMY_OI]:
            values = ailevels._values(proc, slot, lst)
            name = NAMES.get(_int(proc, values + 16 * WHO_VALUE + 8)) if values else None
            if not name:
                continue
            x, y = _int(proc, ptr + X_OFF), _int(proc, ptr + Y_OFF)
            near = min(spots, key=lambda n: (spots[n][0] - x) ** 2 + (spots[n][1] - y) ** 2, default=None)
            out.append((name, near))
        return sorted(out)

    @staticmethod
    def describe(where: int | None) -> str:
        if where is None:
            return "?"
        if where == 0:
            return tr("¡ENCIMA DE TI!")
        return tr(f"sala {where}") + (f" ({tr(ROOM_NOTES[where])})" if where in ROOM_NOTES else "")

    def scare(self, number: int) -> None:
        _lst, found = self._objects(SCARE_OI)
        address, value = self._counter(found, SCARE_OI)
        if value:
            raise ailevels.AiError("Ya hay un susto en marcha.")
        self._put(address, number)

    def finish(self) -> None:
        _lst, found = self._objects(EXIT_OI)
        address, value = self._counter(found, EXIT_OI)
        if value:
            raise ailevels.AiError("La noche ya está terminando.")
        self._put(address, 1)


def backup(folder: Path | None = None, target: Path | None = None) -> Path:
    folder = folder or ps.save_dir()
    target = target or (ps.SaveShield().backup / time.strftime("noche_%Y%m%d_%H%M%S"))
    target.mkdir(parents=True, exist_ok=True)
    for name in ps.SaveShield.FILES:
        if (folder / name).is_file():
            shutil.copy2(folder / name, target / name)
    return target


def read_key(path: Path, key: str) -> str | None:
    buffer = ctypes.create_unicode_buffer(256)
    ctypes.windll.kernel32.GetPrivateProfileStringW(SECTION, key, "\x01", buffer, 256, str(path))
    return None if buffer.value == "\x01" else buffer.value


def write_key(path: Path, key: str, value: str | None) -> None:
    if not ctypes.windll.kernel32.WritePrivateProfileStringW(SECTION, key, value, str(path)):
        raise OSError("No se pudo escribir en la partida.")


class Setup:

    WAIT, GIVE_UP = 2.0, 15.0

    def __init__(self, folder: Path | None = None, pending: Path | None = None, clock=time.monotonic):
        self.path = (folder or ps.save_dir()) / "FNAF6"
        self.note = pending or ps.SaveShield().backup / "noche_pendiente.json"
        self.clock = clock
        self._since = None
        self._armed = 0.0
        try:
            self.original: dict | None = json.loads(self.note.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.original = None

    @property
    def pending(self) -> bool:
        return self.original is not None

    def current(self) -> tuple[int, set[int]]:
        night = read_key(self.path, "night") or ""
        return (int(night) if night.isdigit() and int(night) in NIGHTS else 1,
                {number for number, key in SALVAGE.items() if read_key(self.path, key) == "1"})

    def arm(self, night: int, who) -> None:
        if night not in NIGHTS:
            raise ailevels.AiError("La noche va del 1 al 6.")
        if not self.path.is_file():
            raise ailevels.AiError("No encuentro tu partida. Juega un poco primero.")
        wanted = {"night": str(night), **{key: "1" if n in who else "0" for n, key in SALVAGE.items()}}
        if self.original is None:
            self.original = {key: read_key(self.path, key) for key in wanted}
            self.note.parent.mkdir(parents=True, exist_ok=True)
            self.note.write_text(json.dumps(self.original), encoding="utf-8")
        self._since, self._armed = None, self.clock()
        for key, value in wanted.items():
            write_key(self.path, key, value)

    def keep_night(self, night: int) -> None:
        if night not in NIGHTS:
            raise ailevels.AiError("La noche va del 1 al 6.")
        if self.pending:
            raise ailevels.AiError("Espera a que cargue la noche.")
        write_key(self.path, "night", str(night))

    def restore(self) -> bool:
        if self.original is None:
            return False
        for key, value in self.original.items():
            write_key(self.path, key, value)
        self.original = None
        self.note.unlink(missing_ok=True)
        return True

    def step(self, screen: int) -> bool:
        if self.original is None:
            return False
        if screen == ps.NIGHT:
            if self._since is None:
                self._since = self.clock()
            if self.clock() - self._since >= self.WAIT:
                return self.restore()
        else:
            self._since = None
        return self.clock() - self._armed > self.GIVE_UP and self.restore()
