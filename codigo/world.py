from __future__ import annotations

import ctypes
import os
import shutil
import struct
import threading
import time
from pathlib import Path

import ailevels
import ps_night

PROCESS = "fnaf-world.exe"
APP_ID = 427920
RH_OFF = 0xAC9B4
SCREENS = 51
TABLE_LENGTH = 50
MAP_SCREEN = 5
BATTLE, ENEMY_TYPE, BOSS, ACTIVE26, CHARACTER2, RAINBOW = 161, 335, 586, 502, 501, 747
RAINBOW_FIGHT = 119
CHARACTERS = 48

NORMAL = ((("Bouncepot", 1), ("Mechrab", 2), ("Gearrat", 3), ("Totemole", 4), ("Chop 'N Roll", 5), ("Boxbyte", 6),
           ("Chillax", 7), ("Flan", 8), ("Seaweed", 9), ("Crabapple", 10), ("Colossal", 11), ("Quarry", 12),
           ("Metalman", 13), ("Goldmine", 14), ("Graveweed", 15), ("Beartrap", 16), ("Prototype", 17),
           ("Tombstack", 18), ("Rot", 19), ("Blacktrap", 20), ("Meringue", 21), ("Dogfight", 22), ("Ballboy", 23),
           ("Tangle", 27), ("Redbear", 28), ("White Rabbit", 29), ("Neon", 51), ("Jangle", 52), ("P. Goon", 53)))
BOSSES = (("Auto Chipper", 1), ("Seagoon", 2), ("Eyesore", 3), ("Mad Endo", 4), ("Browboy", 5), ("Gold Endo", 6),
          ("Bubba", 7), ("Porkpatch", 8), ("Bouncer", 9), ("Animdude (Scott)", 10), ("Snowcone", 11),
          ("Supergoon", 12), ("Overclock", 13), ("Security", 14), ("Chipper's Revenge", 15), ("PurpleGeist", 19),
          ("Chica's Magic Rainbow", RAINBOW_FIGHT))
CAST = (("Balloon Boy", 9), ("JJ", 10), ("Phantom Freddy", 11), ("Phantom Chica", 12), ("Phantom BB", 13),
        ("Phantom Foxy", 14), ("Phantom Mangle", 15), ("Withered Bonnie", 16), ("Withered Chica", 17),
        ("Withered Freddy", 18), ("Withered Foxy", 19), ("Shadow Freddy", 20), ("Marionette", 21),
        ("Phantom Marionette", 22), ("Golden Freddy", 23), ("Paperpals", 24), ("Nightmare Freddy", 25),
        ("Nightmare Bonnie", 26), ("Nightmare Chica", 27), ("Nightmare Foxy", 28), ("Endo-01", 29),
        ("Endo-02", 30), ("Plushtrap", 31), ("Endoplush", 32), ("Springtrap", 33))
PLACES = (("Título", 2), ("Mapa grande", MAP_SCREEN), ("Minas", 8))
ENDINGS = (("Final normal", 20), ("Final difícil", 21), ("Final de Chipper", 22), ("Final del arcoíris", 45),
           ("Los relojes", 29), ("Fredbear", 30), ("El viejo", 15))
LEVELS = (16, 100, 1000, 100000)

SPOTS = (("La llave", 3024, 1275), ("La perla", 455, 54), ("Chipper", 32, 3325),
         ("Sala de las frases", 2087, 707))
GEAR = 21
LIFE_OIS = tuple(range(360, 368))
ENEMY_OI, DAMAGE_VALUE = 222, 11
WALLET_OI, WALLET_VALUE = 621, 19
CRUSH = -10 ** 9
FILE_SLOT_OI = 24
SLOT_OIS = tuple(range(97, 105))
SLOT_LEVEL_OIS = tuple(range(224, 232))

PLAYER_OIS = (388, 775, 918, 1056)
PERSPECTIVE_OIS = (613, 719, 784, 830, 860, 1209, 1221, 1222, 1278, 1286)
SPEED, CURVE_FORCE, GO_OI, FAR = 120, 0x200, 604, 30000
AREA_OI = 130
CODE_SCREENS = (8, 10, 11, 15, 16, 17)
LIMIT = 1500
CODE_LIMITS = ((0x40C10E, "b820feffff", 1, -LIMIT), (0x40C118, "81c6e0010000", 2, LIMIT),
               (0x40C135, "b8d4feffff", 1, -LIMIT), (0x40C13F, "81c62c010000", 2, LIMIT))
KEYS = {(0, -1): (0x57, 0x26), (0, 1): (0x53, 0x28), (-1, 0): (0x41, 0x25), (1, 0): (0x44, 0x27)}
user32 = ctypes.windll.user32


def save_dir() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "MMFApplications"


def unlock(text: str, level: int) -> dict[str, str]:
    values = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    wanted = {}
    for number in range(1, CHARACTERS + 1):
        wanted[f"{number}have"] = "1"
        wanted[f"{number}lv"] = str(level)
        wanted[f"{number}next"] = values.get(f"{number}next", "0")
    return {key: value for key, value in wanted.items() if values.get(key) != value}


def _write_keys(file: Path, section: str, keys: dict[str, str]) -> None:
    write = ctypes.windll.kernel32.WritePrivateProfileStringW
    for key, value in keys.items():
        if not write(section, key, value, str(file)):
            raise OSError(f"No pude escribir {key} en el guardado.")


def _backup(name: str) -> Path:
    folder = Path(os.environ.get("APPDATA", "")) / "FnafLauncher" / "world_respaldo"
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / f"{name}_{time.strftime('%d-%m_%H-%M-%S')}"
    shutil.copy2(save_dir() / name, copy)
    return copy


def set_party(shown_level: int, slot: int = 1) -> None:
    path, _values = _read_save(slot)
    _backup(path.name)
    text = path.read_bytes().decode("latin-1")
    _write_keys(path, "fnafw", unlock(text, max(0, shown_level - 1)))


def give_trophies() -> None:
    path = save_dir() / "info"
    if not path.is_file():
        raise OSError("No encuentro el guardado de trofeos de FNaF World.")
    _backup("info")
    _write_keys(path, "info", {f"beatgame{n}": "1" for n in range(1, 8)})


def _read_save(slot: int = 1) -> tuple[Path, dict[str, str]]:
    path = save_dir() / f"fnafw{slot}"
    if not path.is_file():
        raise OSError("No encuentro el guardado de FNaF World (juega una vez y guarda).")
    text = path.read_bytes().decode("latin-1")
    return path, dict(line.split("=", 1) for line in text.splitlines() if "=" in line)


def set_character(number: int, shown_level: int, slot: int = 1) -> None:
    path, values = _read_save(slot)
    _backup(path.name)
    _write_keys(path, "fnafw", {f"{number}have": "1", f"{number}lv": str(max(0, shown_level - 1)),
                                f"{number}next": values.get(f"{number}next", "0")})


def character_level(number: int, slot: int = 1) -> int:
    _path, values = _read_save(slot)
    try:
        return int(values.get(f"{number}lv", "0")) + 1
    except ValueError:
        return 1


def give_gear(slot: int = 1) -> None:
    path, _values = _read_save(slot)
    _backup(path.name)
    _write_keys(path, "fnafw", {f"{kind}{n}": "1" for kind in "cp" for n in range(1, GEAR + 1)})


def add_tokens(amount: int, slot: int = 1) -> int:
    path, values = _read_save(slot)
    try:
        total = int(values.get("tokens", "0")) + amount
    except ValueError:
        total = amount
    total = min(total, 999_999_999)
    _backup(path.name)
    _write_keys(path, "fnafw", {"tokens": str(total)})
    return total


def held(codes) -> bool:
    return any(user32.GetAsyncKeyState(c) & 0x8000 for c in codes)


def list_pointers(proc, lst: int) -> list[int]:
    out: list[int] = []
    for start in range(0, ailevels.LIST_SIZE, 128):
        block = proc.read(lst + 8 * start, 8 * 128)
        if block:
            out += struct.unpack("<256I", block)[::2]
        else:
            out += [(ailevels._u32(proc, lst + 8 * h) or 0) for h in range(start, start + 128)]
    return out


class Game:

    def __init__(self, proc, base: int, pid: int):
        self.proc, self.base, self.pid = proc, base, pid

    def alive(self) -> bool:
        return self.proc.read(self.base, 2) == b"MZ"

    def _state(self) -> tuple[int, int]:
        rh = ailevels._u32(self.proc, self.base + RH_OFF)
        app = ailevels._u32(self.proc, rh + ailevels.APP_OFF) if rh else None
        if not app:
            raise ailevels.AiError("El juego todavía está cargando.")
        return rh, app

    def _list(self) -> int:
        rh, _app = self._state()
        lst = ailevels._u32(self.proc, rh + ailevels.LIST_OFF)
        if not lst:
            raise ailevels.AiError("El juego todavía está cargando.")
        return lst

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
        raw = self.proc.read(table, 2 * TABLE_LENGTH) if table else None
        handles = struct.unpack(f"<{TABLE_LENGTH}H", raw) if raw and len(raw) == 2 * TABLE_LENGTH else ()
        if not handles or max(handles) >= TABLE_LENGTH or screen not in handles:
            raise ailevels.AiError("Esta versión del juego es distinta; no salto a ciegas.")
        ok = self.proc.write(rh + ailevels.QUIT_PARAM, struct.pack("<i", handles.index(screen)))
        if not ok or not self.proc.write(rh + ailevels.QUIT_OFF, struct.pack("<i", ailevels.GOTO_SCREEN)):
            raise ailevels.AiError("No se pudo escribir en el juego.")

    def set_counter(self, oi: int, value: int) -> None:
        address, _old = ailevels._counter_of(self.proc, self._list(), oi)
        if not self.proc.write(address, struct.pack("<i", ~value)):
            raise ailevels.AiError("No se pudo escribir en el juego.")

    def counter(self, oi: int) -> int:
        return ailevels._counter_of(self.proc, self._list(), oi)[1]

    def set_value(self, oi: int, index: int, value: int) -> None:
        lst = self._list()
        slot = ailevels._by_oi(self.proc, lst, oi)[0]
        array = ailevels._values(self.proc, slot, lst) if slot is not None else None
        if not array or not self.proc.write(array + 16 * index + 8, struct.pack("<i", value)):
            raise ailevels.AiError("No encuentro ese objeto en la pantalla.")

    def force_fight(self, kind: str, number: int) -> None:
        if self.screen() != MAP_SCREEN:
            raise ailevels.AiError("Ponte a caminar por el mapa grande.")
        try:
            if self.counter(BATTLE) != 0:
                raise ailevels.AiError("Ya estás en una batalla.")
        except ailevels.AiError as e:
            if "batalla" in str(e):
                raise
            raise ailevels.AiError("El mapa todavía está cargando; prueba otra vez.") from e
        if kind == "boss":
            if number == RAINBOW_FIGHT:
                self.set_value(RAINBOW, 0, 2)
                number = 19
            self.set_counter(BATTLE, 1)
            self.set_counter(BOSS, number)
        elif kind == "cast":
            self.set_value(CHARACTER2, 4, number)
            self.set_value(ACTIVE26, 1, 1)
            self.set_value(ACTIVE26, 2, 0)
        else:
            self.set_counter(BATTLE, 1)
            self.set_counter(ENEMY_TYPE, number)


    def objects(self, *ois) -> dict:
        rh, _app = self._state()
        return ps_night.scan(self.proc, rh, self._list(), ois)

    def show_tokens(self, total: int) -> None:
        lst = self._list()
        for slot, _ptr in self.objects(WALLET_OI)[WALLET_OI]:
            array = ailevels._values(self.proc, slot, lst)
            if array:
                self.proc.write(array + 16 * WALLET_VALUE + 8, struct.pack("<i", total))

    def file_slot(self) -> int | None:
        found = self.objects(FILE_SLOT_OI)[FILE_SLOT_OI]
        raw = self.proc.read(found[0][1] + ailevels.COUNTER_OFF, 4) if found else None
        value = ~struct.unpack("<i", raw)[0] if raw else 0
        return value if value in (1, 2, 3) else None

    def show_levels(self, shown_level: int, number: int | None = None) -> None:
        if self.screen() != MAP_SCREEN:
            return
        found = self.objects(*SLOT_OIS, *SLOT_LEVEL_OIS)
        for slot_oi, level_oi in zip(SLOT_OIS, SLOT_LEVEL_OIS):
            if not found[slot_oi] or not found[level_oi]:
                continue
            raw = self.proc.read(found[slot_oi][0][1] + ailevels.COUNTER_OFF, 4)
            if raw and (number is None or ~struct.unpack("<i", raw)[0] == number):
                self.proc.write(found[level_oi][0][1] + ailevels.COUNTER_OFF,
                                struct.pack("<i", ~max(0, shown_level - 1)))

    def unstick(self, walls) -> bool:
        found = self.objects(*PLAYER_OIS)
        player = next((entry[1] for oi in PLAYER_OIS for entry in found[oi]), None)
        if not player:
            return False
        x, y = struct.unpack("<ii", self.proc.read(player + 0x4C, 4) + self.proc.read(player + 0x54, 4))
        spot = walls.escape(x, y)
        if not spot:
            return False
        self.proc.write(player + 0x4C, struct.pack("<i", spot[0]))
        self.proc.write(player + 0x54, struct.pack("<i", spot[1]))
        return True

    def enter_zone(self, x: int, y: int, area: int) -> None:
        self.teleport(x, y)
        self.set_counter(AREA_OI, area)

    def enter_hidden(self, screen: int, go: int) -> None:
        here = self.screen()
        if here != MAP_SCREEN and here not in CODE_SCREENS:
            raise ailevels.AiError("Ponte a caminar por el mapa grande.")
        if go:
            self.set_counter(GO_OI, go)
        if not (go == 1 and here == MAP_SCREEN):
            self.goto(screen)

    def leave_hidden(self) -> None:
        if self.screen() not in CODE_SCREENS:
            raise ailevels.AiError("Ahora no estás en una zona del código.")
        try:
            self.set_counter(GO_OI, 0)
        except ailevels.AiError:
            pass
        self.goto(MAP_SCREEN)

    def teleport(self, x: int, y: int) -> None:
        if self.screen() != MAP_SCREEN:
            raise ailevels.AiError("Ponte a caminar por el mapa grande.")
        found = self.objects(*PLAYER_OIS)
        player = next((entry[1] for oi in PLAYER_OIS for entry in found[oi]), None)
        if not player:
            raise ailevels.AiError("El mapa todavía está cargando; prueba otra vez.")
        self.proc.write(player + 0x4C, struct.pack("<i", x))
        self.proc.write(player + 0x54, struct.pack("<i", y))


class Battle:

    def __init__(self, game: Game):
        self.game = game
        self.health = self.instant = False
        self._best: dict[int, int] = {}

    def step(self) -> None:
        if self.game.screen() != MAP_SCREEN:
            self._best.clear()
            return
        found = self.game.objects(BATTLE, ENEMY_OI, *LIFE_OIS)
        if not found[BATTLE] or self._counter(found[BATTLE][0][1]) <= 0:
            self._best.clear()
            return
        proc = self.game.proc
        for oi in LIFE_OIS:
            if not found[oi]:
                continue
            address = found[oi][0][1]
            now = self._counter(address)
            best = self._best[oi] = max(now, self._best.get(oi, 0))
            if self.health and now < best:
                proc.write(address + ailevels.COUNTER_OFF, struct.pack("<i", ~best))
        if self.instant:
            lst = self.game._list()
            for slot, _ptr in found[ENEMY_OI]:
                array = ailevels._values(proc, slot, lst)
                if array:
                    proc.write(array + 16 * DAMAGE_VALUE + 8, struct.pack("<i", CRUSH))

    def _counter(self, ptr: int) -> int:
        raw = self.game.proc.read(ptr + ailevels.COUNTER_OFF, 4)
        if not raw:
            raise ailevels.AiError("No se pudo leer el juego.")
        return ~struct.unpack("<i", raw)[0]


def patch_camera(game: Game) -> int:
    done = 0
    for va, expected, skip, value in CODE_LIMITS:
        at = game.base + va - 0x400000
        now = game.proc.read(at, len(expected) // 2)
        if not now:
            continue
        if now.hex() == expected:
            done += bool(game.proc.write(at + skip, struct.pack("<i", value)))
        elif now.hex() == expected[:2 * skip] + struct.pack("<i", value).hex() + expected[2 * skip + 8:]:
            done += 1
    return done


class Noclip:

    def __init__(self, game: Game):
        self.game = game
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        patch_camera(self.game)
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(0.5)

    def _loop(self) -> None:
        game, proc = self.game, self.game.proc
        pack = lambda v: struct.pack("<i", v)
        last = refreshed = time.monotonic()
        ax = ay = 0.0
        player, perspectives, focus, battle = 0, [], False, False
        while not self._stop.is_set():
            try:
                now = time.monotonic()
                dt, last = min(now - last, 0.05), now
                if now - refreshed > 0.2 or not player:
                    refreshed = now
                    rh = ailevels._u32(proc, game.base + RH_OFF)
                    lst = ailevels._u32(proc, rh + ailevels.LIST_OFF) if rh else 0
                    if not lst:
                        player = 0
                        time.sleep(0.05)
                        continue
                    perspectives = [p for p in (ailevels._by_oi(proc, lst, oi)[1] for oi in PERSPECTIVE_OIS) if p]
                    player = next((p for p in (ailevels._by_oi(proc, lst, oi)[1] for oi in PLAYER_OIS) if p), 0)
                    go = ailevels._by_oi(proc, lst, GO_OI)[1]
                    if go:
                        proc.write(go + 0x4C, pack(FAR))
                        proc.write(go + 0x54, pack(FAR))
                    flags = proc.read(rh + 0x28, 1)[0]
                    if flags & 4:
                        proc.write(rh + 0x28, bytes([flags & ~4]))
                    owner = ctypes.c_ulong()
                    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(owner))
                    focus = owner.value == game.pid
                    try:
                        battle = bool(ailevels._counter_of(proc, lst, BATTLE)[1])
                    except ailevels.AiError:
                        battle = False
                for ptr in perspectives:
                    proc.write(ptr + CURVE_FORCE, pack(0))
                if not player or not focus or battle:
                    time.sleep(0.005)
                    continue
                dx = sum(d[0] for d, codes in KEYS.items() if held(codes))
                dy = sum(d[1] for d, codes in KEYS.items() if held(codes))
                if dx or dy:
                    ax, ay = ax + dx * SPEED * dt, ay + dy * SPEED * dt
                    mx, my = int(ax), int(ay)
                    ax, ay = ax - mx, ay - my
                    if mx or my:
                        x, y = struct.unpack("<ii", proc.read(player + 0x4C, 4) + proc.read(player + 0x54, 4))
                        proc.write(player + 0x4C, pack(x + mx))
                        proc.write(player + 0x54, pack(y + my))
                time.sleep(0.005)
            except (ailevels.AiError, OSError, struct.error, ValueError, TypeError):
                player = 0
                time.sleep(0.05)
