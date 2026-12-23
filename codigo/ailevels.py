from __future__ import annotations

import random
import struct
import sys
import time

import memscan as m

RH_OFF = 0xB49D4
LIST_OFF = 0x1278
VALS_OFF = 0x80
FIRST = 254
COUNT = 50
D_INDEX = 3
VALUE_COUNT = 26
MAX_LEVEL = 20
NIGHT_MAX = 999


def _obj_of_card(card: int) -> int:
    if card <= 30:
        return card - 1
    if card == 31:
        return 30
    if card == 32:
        return 41
    if card <= 40:
        return card + 9
    if card <= 49:
        return card - 10
    return 40


CARD_TO_OBJ = [_obj_of_card(c) for c in range(1, COUNT + 1)]


class AiError(Exception):
    pass


def _u32(proc, addr):
    d = proc.read(addr, 4)
    return struct.unpack("<I", d)[0] if d else None


def rh_ptr(proc) -> int:
    import ctypes
    from modbase import modules
    pid = ctypes.windll.kernel32.GetProcessId(ctypes.c_void_p(proc.handle))
    mods = modules(pid)
    if not mods:
        raise AiError("No encuentro el programa del juego en memoria.")
    return mods[0][1] + RH_OFF


def table(proc) -> list[int]:
    rh = _u32(proc, rh_ptr(proc))
    lst = _u32(proc, rh + LIST_OFF) if rh else None
    if not lst:
        raise AiError("No encuentro la lista de objetos del juego.")
    out = []
    for i in range(FIRST, FIRST + COUNT):
        e = proc.read(lst + 8 * i, 8)
        ptr = struct.unpack("<I", e[:4])[0] if e and len(e) == 8 else 0
        off = _u32(proc, ptr + VALS_OFF) if ptr else None
        if not off or off > 0x4000:
            raise AiError("El juego no está en el selector de personajes.")
        arr, cnt = _u32(proc, ptr + off), _u32(proc, ptr + off + 4)
        if not arr or cnt != VALUE_COUNT:
            raise AiError("El juego no está en el selector de personajes.")
        out.append(arr + 16 * D_INDEX + 8)
    return [out[o] for o in CARD_TO_OBJ]


def read_levels(proc) -> list[int]:
    out = []
    for a in table(proc):
        d = proc.read(a, 4)
        v = struct.unpack("<i", d)[0] if d else 0
        if not 0 <= v <= NIGHT_MAX:
            raise AiError("Los valores leídos no parecen niveles; ¿estás en el selector?")
        out.append(v)
    return out


def set_level(proc, index: int, level: int) -> None:
    if not 1 <= index <= COUNT:
        raise AiError("El personaje debe ser del 1 al 50.")
    level = max(0, min(MAX_LEVEL, int(level)))
    addr = table(proc)[index - 1]
    if not proc.write(addr, struct.pack("<i", level)):
        raise AiError("No se pudo escribir en el juego.")


def set_all(proc, level: int) -> None:
    data = struct.pack("<i", max(0, min(MAX_LEVEL, int(level))))
    for addr in table(proc):
        if not proc.write(addr, data):
            raise AiError("No se pudo escribir en el juego.")


LOLBIT_OBJ = 404
LOLBIT_VALUES = ((0, 982), (4, 1), (5, 1), (3, 3))
NIGHT_SLOTS = range(118, 168)


def _object_list(proc):
    rh = _u32(proc, rh_ptr(proc))
    return _u32(proc, rh + LIST_OFF) if rh else None


def _values(proc, handle: int, lst=None):
    lst = lst or _object_list(proc)
    ptr = _u32(proc, lst + 8 * handle) if lst else None
    off = _u32(proc, ptr + VALS_OFF) if ptr else None
    if not off or off > 0x4000 or _u32(proc, ptr + off + 4) != VALUE_COUNT:
        return None
    return _u32(proc, ptr + off)


def in_night(proc) -> bool:
    lst = _object_list(proc)
    if not lst:
        return False
    for h in NIGHT_SLOTS:
        arr = _values(proc, h, lst)
        if not arr or _u32(proc, arr + 8) not in (0, 1):
            return False
    return True


NIGHT_OF_CARD = list(range(118, 128)) + [
    148, 134, 155, 154, 128, 158, 161, 163, 129, 164,
    132, 133, 131, 130, 143, 159, 167, 135, 136, 166,
    137, 142, 160, 145, 146, 147, 165, 162, 138, 139,
    140, 141, 151, 152, 153, 144, 150, 149, 156, 157,
]


def _night_table(proc) -> list[int]:
    if not in_night(proc):
        raise AiError("No hay una noche en marcha.")
    lst = _object_list(proc)
    out = [_values(proc, h, lst) for h in NIGHT_OF_CARD]
    if not all(out):
        raise AiError("No hay una noche en marcha.")
    return out


def read_night(proc) -> list[int]:
    return [_u32(proc, a + 16 * D_INDEX + 8) or 0 for a in _night_table(proc)]


def set_night(proc, levels: dict[int, int]) -> None:
    table_ = _night_table(proc)
    for card, level in levels.items():
        level = max(0, min(NIGHT_MAX, int(level)))
        a = table_[card - 1]
        ok = proc.write(a + 16 * D_INDEX + 8, struct.pack("<i", level))
        if not (ok and proc.write(a + 8, struct.pack("<i", 1 if level else 0))):
            raise AiError("No se pudo escribir en el juego.")


def summon_lolbit(proc) -> None:
    if not in_night(proc):
        raise AiError("Solo funciona con una noche en marcha.")
    arr = _values(proc, LOLBIT_OBJ)
    if not arr:
        raise AiError("Lolbit ya se fue en esta noche. Vuelve a funcionar en la siguiente.")
    for k, v in LOLBIT_VALUES:
        if not proc.write(arr + 16 * k + 8, struct.pack("<i", v)):
            raise AiError("No se pudo escribir en el juego.")


class LolbitGuard:

    LOOKUP_EVERY = 0.5

    def __init__(self):
        self.proc, self.arr, self.looked = None, None, 0.0

    def step(self, proc) -> bool:
        now = time.monotonic()
        if proc is not self.proc or now - self.looked >= self.LOOKUP_EVERY:
            self.proc, self.looked = proc, now
            try:
                self.arr = _values(proc, LOLBIT_OBJ)
            except AiError:
                self.arr = None
        a = self.arr
        if not a or _u32(proc, a + 16 * 4 + 8) != 1 or _u32(proc, a + 16 * 5 + 8) != 3:
            return False
        if _values(proc, LOLBIT_OBJ) != a or not in_night(proc):
            self.arr = None
            return False
        for k in (3, 5, 4, 0):
            proc.write(a + 16 * k + 8, struct.pack("<i", 0))
        return True


MINIREENAS_OBJ = 231
SPRITE_PTR_OFF = 212
OPACITY_OFF = 573
SPRITE_OPACITY_OFF = 167


def set_opacity(proc, handle: int, value: int) -> bool:
    lst = _object_list(proc)
    ptr = _u32(proc, lst + 8 * handle) if lst else None
    sprite = _u32(proc, ptr + SPRITE_PTR_OFF) if ptr else None
    if not sprite:
        return False
    targets = (ptr + OPACITY_OFF, sprite + SPRITE_OPACITY_OFF)
    if any(proc.read(t - 3, 3) != bytes((255, 255, 255)) for t in targets):
        return False
    return all([proc.write(t, bytes((value,))) for t in targets])


def summon_minireenas(proc) -> None:
    if not in_night(proc):
        raise AiError("Solo funciona con una noche en marcha.")
    arr = _values(proc, MINIREENAS_OBJ)
    if not arr:
        raise AiError("Las Minireenas ya se fueron en esta noche. Vuelven a funcionar en la siguiente.")
    if _u32(proc, arr + 8) != 0:
        raise AiError("Las Minireenas ya están en la oficina.")
    set_opacity(proc, MINIREENAS_OBJ, 255)
    proc.write(arr + 16 * 3 + 8, struct.pack("<i", 0))
    if not proc.write(arr + 8, struct.pack("<i", 1)):
        raise AiError("No se pudo escribir en el juego.")


class MinireenasGuard:

    LOOKUP_EVERY = 0.5
    LEAVING, FADED = 3, 215

    def __init__(self):
        self.proc, self.arr, self.looked = None, None, 0.0

    def step(self, proc) -> bool:
        now = time.monotonic()
        if proc is not self.proc or now - self.looked >= self.LOOKUP_EVERY:
            self.proc, self.looked = proc, now
            try:
                self.arr = _values(proc, MINIREENAS_OBJ)
            except AiError:
                self.arr = None
        a = self.arr
        if not a or _u32(proc, a + 8) != self.LEAVING or (_u32(proc, a + 16 * 3 + 8) or 0) < self.FADED:
            return False
        if _values(proc, MINIREENAS_OBJ) != a or not in_night(proc):
            self.arr = None
            return False
        for k in (0, 2, 3):
            proc.write(a + 16 * k + 8, struct.pack("<i", 0))
        set_opacity(proc, MINIREENAS_OBJ, 0)
        return True


SECRET_COUNTERS = {"Shadow Bonnie": 181, "Plushtrap": 182, "N. Chica": 403, "Bonnet": 52}
COUNTER_OFF = 522
BONNET_BODY = 198
PLUSHTRAP_METER = 361
ANIM_OFF = 462
JAWS = ((207, 1083), (208, -710))
Y_OFFS = (84, 264, 284, 292)


def summon_counter(proc, name: str) -> None:
    if not in_night(proc):
        raise AiError("Solo funciona con una noche en marcha.")
    lst = _object_list(proc)
    ptr = _u32(proc, lst + 8 * SECRET_COUNTERS[name]) if lst else None
    raw = proc.read(ptr + COUNTER_OFF, 4) if ptr else None
    value = ~struct.unpack("<i", raw)[0] if raw else -1
    if not 0 <= value <= 20:
        raise AiError(f"No encuentro el contador de {name} en esta noche.")
    if value == 1:
        raise AiError(f"{name} ya viene en camino.")
    if value and name == "Bonnet" and _u32(proc, lst + 8 * BONNET_BODY):
        raise AiError("Bonnet todavía está en la oficina.")
    if name == "N. Chica" and not all(_u32(proc, lst + 8 * h) for h, _ in JAWS):
        raise AiError("Nightmare Chica ya se fue en esta noche. Vuelve a funcionar en la siguiente.")
    if name == "Plushtrap":
        meter = _values(proc, PLUSHTRAP_METER, lst)
        for k in (0, 1) if meter else ():
            proc.write(meter + 16 * k + 8, struct.pack("<i", 0))
    if value:
        proc.write(ptr + COUNTER_OFF, struct.pack("<i", ~0))
        time.sleep(0.05)
    if not proc.write(ptr + COUNTER_OFF, struct.pack("<i", ~1)):
        raise AiError("No se pudo escribir en el juego.")


class ChicaGuard:

    LOOKUP_EVERY = 0.5
    NEAR_REST, BACK = 55, 25

    def __init__(self):
        self.proc, self.lst, self.looked, self.closest = None, None, 0.0, None

    def step(self, proc) -> bool:
        now = time.monotonic()
        if proc is not self.proc or now - self.looked >= self.LOOKUP_EVERY:
            self.proc, self.looked = proc, now
            try:
                self.lst = _object_list(proc)
            except AiError:
                self.lst = None
        lst = self.lst
        counter = _u32(proc, lst + 8 * SECRET_COUNTERS["N. Chica"]) if lst else None
        jaws = [_u32(proc, lst + 8 * h) for h, _ in JAWS] if counter else []
        raw = proc.read(counter + COUNTER_OFF, 4) if counter else None
        if not raw or not all(jaws) or ~struct.unpack("<i", raw)[0] != 1:
            self.closest = None
            return False
        lower, rest = jaws[0], JAWS[0][1]
        y = _signed(proc, lower + Y_OFFS[0])
        if y is None:
            return False
        if self.closest is None or y < self.closest:
            self.closest = y
        if y < self.closest + self.BACK or y < rest - self.NEAR_REST or not in_night(proc):
            return False
        proc.write(counter + COUNTER_OFF, struct.pack("<i", ~0))
        for ptr, (_, home) in zip(jaws, JAWS):
            delta = home - _signed(proc, ptr + Y_OFFS[0])
            for off in Y_OFFS:
                proc.write(ptr + off, struct.pack("<i", _signed(proc, ptr + off) + delta))
        self.closest = None
        return True


class PlushtrapGuard:

    LOOKUP_EVERY = 0.5
    SEEN = 115
    SITTING, RUNNING = 13, 14

    def __init__(self):
        self.proc, self.lst, self.looked = None, None, 0.0

    def step(self, proc) -> bool:
        now = time.monotonic()
        if proc is not self.proc or now - self.looked >= self.LOOKUP_EVERY:
            self.proc, self.looked = proc, now
            try:
                self.lst = _object_list(proc)
            except AiError:
                self.lst = None
        lst = self.lst
        counter = _u32(proc, lst + 8 * SECRET_COUNTERS["Plushtrap"]) if lst else None
        raw = proc.read(counter + COUNTER_OFF, 4) if counter else None
        if not raw or ~struct.unpack("<i", raw)[0] != 1:
            return False
        body = _u32(proc, lst + 8 * PLUSHTRAP_METER)
        meter = _values(proc, PLUSHTRAP_METER, lst) if body else None
        anim = proc.read(body + ANIM_OFF, 2) if meter else None
        if not anim or struct.unpack("<H", anim)[0] != self.SITTING:
            return False
        if (_signed(proc, meter + 8) or 0) < self.SEEN or not in_night(proc):
            return False
        proc.write(body + ANIM_OFF, struct.pack("<H", self.RUNNING))
        proc.write(counter + COUNTER_OFF, struct.pack("<i", ~2))
        return True


SCORE_COUNTER = 58
SECRET_VALUE = 100


class SecretPoints:

    LOOKUP_EVERY = 0.5

    def __init__(self):
        self.paid, self.looked = set(), 0.0

    def step(self, proc) -> None:
        now = time.monotonic()
        if not self.paid or now - self.looked < self.LOOKUP_EVERY:
            return
        self.looked = now
        try:
            night = in_night(proc)
        except AiError:
            night = False
        if not night:
            self.paid.clear()

    def award(self, proc, name: str):
        if name in self.paid:
            return None
        lst = _object_list(proc) if in_night(proc) else None
        ptr = _u32(proc, lst + 8 * SCORE_COUNTER) if lst else None
        raw = proc.read(ptr + COUNTER_OFF, 4) if ptr else None
        score = ~struct.unpack("<i", raw)[0] if raw else -1
        if not 0 <= score <= 100000 or score % 10:
            raise AiError("No encuentro el marcador de esta noche.")
        score += SECRET_VALUE
        if not proc.write(ptr + COUNTER_OFF, struct.pack("<i", ~score)):
            raise AiError("No se pudo escribir en el juego.")
        self.paid.add(name)
        return score


SCENES = (("Toy Chica: episodios", 8), ("Toy Chica: final", 9), ("Samurai: episodios", 10),
          ("Samurai: final", 11), ("Final", 12), ("Susto de Golden Freddy", 3),
          ("Lago de Old Man Consequences", 14),
          ("Intro (vuelve al selector)", 0), ("Intermission (se atasca)", 7))
APP_OFF = 0x18
QUIT_OFF, QUIT_PARAM = 0x30, 0x38
SCREEN_OFF, HANDLES_OFF = 0x1EC, 0xCC
GOTO_SCREEN, SELECTOR = 3, 1


def play_scene(proc, screen: int) -> None:
    rh = _u32(proc, rh_ptr(proc))
    app = _u32(proc, rh + APP_OFF) if rh else None
    if not app or _u32(proc, app + SCREEN_OFF) != SELECTOR or _u32(proc, rh + QUIT_OFF) != 0:
        raise AiError("Las cinemáticas se abren desde la pantalla de selección.")
    _goto(proc, rh, screen)


NIGHT_SCREEN = 2


def to_selector(proc) -> None:
    rh = _u32(proc, rh_ptr(proc))
    if not rh or screen_of(proc) == SELECTOR:
        raise AiError("Ya estás en el selector.")
    _goto(proc, rh, SELECTOR)


def restart_night(proc) -> None:
    if not in_night(proc):
        raise AiError("Solo funciona con una noche en marcha.")
    _goto(proc, _u32(proc, rh_ptr(proc)), NIGHT_SCREEN)


def _goto(proc, rh: int, screen: int) -> None:
    app = _u32(proc, rh + APP_OFF)
    table = _u32(proc, app + HANDLES_OFF) if app else None
    raw = proc.read(table, 32) if table else None
    handles = struct.unpack("<16H", raw) if raw and len(raw) == 32 else ()
    if screen not in handles:
        raise AiError("No encuentro esa cinemática en esta versión del juego.")
    ok = proc.write(rh + QUIT_PARAM, struct.pack("<i", handles.index(screen)))
    if not ok or not proc.write(rh + QUIT_OFF, struct.pack("<i", GOTO_SCREEN)):
        raise AiError("No se pudo escribir en el juego.")


DEBUG_OI = 109
OI_OFF = 0x12
LIST_SIZE = 1500


def _by_oi(proc, lst, oi: int, hint=None):
    for h in ([hint] if hint is not None else []) + list(range(LIST_SIZE)):
        ptr = _u32(proc, lst + 8 * h) if lst else None
        if ptr and proc.read(ptr + OI_OFF, 2) == struct.pack("<H", oi) and proc.read(ptr, 2) == struct.pack("<H", h):
            return h, ptr
    return None, None


DEEDEE_OI, DEEDEE_LEVEL_OI, XOR_OI = 486, 489, 507


def _counter_of(proc, lst, oi: int):
    ptr = _by_oi(proc, lst, oi)[1]
    raw = proc.read(ptr + COUNTER_OFF, 4) if ptr else None
    if not raw:
        raise AiError("No encuentro ese contador en esta noche.")
    return ptr + COUNTER_OFF, ~struct.unpack("<i", raw)[0]


def summon_deedee(proc) -> None:
    if not in_night(proc):
        raise AiError("Solo funciona con una noche en marcha.")
    lst = _object_list(proc)
    state, value = _counter_of(proc, lst, DEEDEE_OI)
    if value:
        raise AiError("Dee Dee ya está en la oficina.")
    if _counter_of(proc, lst, XOR_OI)[1]:
        raise AiError("XOR no deja entrar a Dee Dee en esta noche.")
    level = _counter_of(proc, lst, DEEDEE_LEVEL_OI)[0]
    if not (proc.write(level, struct.pack("<i", ~random.randint(5, 10))) and proc.write(state, struct.pack("<i", ~1))):
        raise AiError("No se pudo escribir en el juego.")


def summon_xor(proc) -> None:
    if not in_night(proc):
        raise AiError("Solo funciona con una noche en marcha.")
    state, value = _counter_of(proc, _object_list(proc), XOR_OI)
    if value >= 2:
        raise AiError("XOR ya salió en esta noche.")
    if not proc.write(state, struct.pack("<i", ~2)):
        raise AiError("No se pudo escribir en el juego.")


OFFICE_OI = 482
OFFICES = {"Sister Location": 1, "FNaF 3": 2, "FNaF 4": 3}


def set_office(proc, name: str) -> None:
    if not in_night(proc):
        raise AiError("Solo funciona con una noche en marcha.")
    address = _counter_of(proc, _object_list(proc), OFFICE_OI)[0]
    if not proc.write(address, struct.pack("<i", ~OFFICES[name])):
        raise AiError("No se pudo escribir en el juego.")


FACE_DOOR, FACE_VENT, FACE_BIG, FACE_DEATH = 500, 501, 506, 526
FACES = {"En la puerta": (FACE_DOOR, 1),
         "En la ventilación": (FACE_VENT, 1),
         "Grande (monitor)": (FACE_BIG, 170)}
DEATH_SCREEN = 4


def _face_value(proc, oi: int):
    lst = _object_list(proc)
    handle = _by_oi(proc, lst, oi)[0]
    arr = _values(proc, handle, lst) if handle is not None else None
    return arr + 8 if arr else None


def show_face(proc, name: str) -> None:
    if not in_night(proc):
        raise AiError("Solo funciona con una noche en marcha.")
    oi, value = FACES[name]
    address = _face_value(proc, oi)
    if not address or not proc.write(address, struct.pack("<i", value)):
        raise AiError("No encuentro la cara en esta noche.")


class GameOverFace:

    WAIT, VALUE, TRIES, TIMEOUT = 1.2, 230, 8, 30.0

    def __init__(self):
        self.deadline = None
        self.since = None
        self.tries = 0

    def arm(self, now: float) -> None:
        self.deadline, self.since, self.tries = now + self.TIMEOUT, None, 0

    def step(self, proc, now: float) -> None:
        if self.deadline is None:
            return
        if now > self.deadline:
            self.deadline = None
            return
        rh = _u32(proc, rh_ptr(proc))
        if not rh or _u32(proc, rh + QUIT_OFF) != 0 or screen_of(proc) != DEATH_SCREEN:
            return
        if self.since is None:
            self.since = now
        address = _face_value(proc, FACE_DEATH)
        raw = proc.read(address, 4) if address else None
        if raw and struct.unpack("<i", raw)[0] >= self.VALUE:
            proc.write(address, struct.pack("<i", self.VALUE))
            self.deadline = None
        elif now - self.since < self.WAIT:
            return
        elif address or self.tries >= self.TRIES:
            self.deadline = None
        else:
            self.tries, self.since = self.tries + 1, None
            _goto(proc, rh, DEATH_SCREEN)


CRITTERS = {"Bouncepot": 492, "Tangle": 494, "White Rabbit": 495, "Sombrero": 493}


def summon_critter(proc, name: str) -> None:
    if not in_night(proc):
        raise AiError("Solo funciona con una noche en marcha.")
    lst = _object_list(proc)
    handle = _by_oi(proc, lst, CRITTERS[name])[0]
    arr = _values(proc, handle, lst) if handle is not None else None
    if not arr:
        raise AiError(f"{name} no está disponible en esta noche.")
    if not proc.write(arr + 8, struct.pack("<i", 1)):
        raise AiError("No se pudo escribir en el juego.")


TEMP_OI = 235
TEMP_MIN, TEMP_MAX = 0, 999


class Temperature:
    def __init__(self):
        self.handle = None

    def _address(self, proc):
        if not in_night(proc):
            raise AiError("Solo funciona con una noche en marcha.")
        self.handle, ptr = _by_oi(proc, _object_list(proc), TEMP_OI, self.handle)
        if not ptr:
            raise AiError("No encuentro la temperatura en esta noche.")
        return ptr + COUNTER_OFF

    def read(self, proc) -> int:
        raw = proc.read(self._address(proc), 4)
        if not raw:
            raise AiError("No se pudo leer la temperatura.")
        return ~struct.unpack("<i", raw)[0]

    def write(self, proc, degrees: int) -> None:
        degrees = max(TEMP_MIN, min(TEMP_MAX, int(degrees)))
        if not proc.write(self._address(proc), struct.pack("<i", ~degrees)):
            raise AiError("No se pudo escribir en el juego.")


JUMPSCARES = {
    1: "Nightmare Fredbear", 2: "Nightmare", 3: "Marionette", 4: "Nightmarionne", 5: "Music Man", 6: "Nightmare BB",
    7: "Happy Frog", 8: "Mr. Hippo", 9: "Pigpatch", 10: "Nedd Bear", 11: "Orville Elephant", 12: "Ennard",
    13: "Mangle", 14: "Springtrap", 15: "Withered Chica", 16: "Molten Freddy", 17: "Toy Bonnie", 18: "Toy Chica",
    19: "Jack-O-Chica", 20: "Rockstar Chica", 21: "Freddy Fazbear", 22: "Nightmare Freddy", 23: "Chica",
    24: "Lefty", 25: "Withered Bonnie", 26: "Toy Freddy", 27: "Funtime Foxy", 28: "Ballora", 29: "Rockstar Bonnie",
    30: "Rockstar Foxy", 31: "Nightmare Bonnie", 32: "Circus Baby", 33: "Nightmare Mangle", 34: "Scraptrap (Afton)",
    35: "Scrap Baby", 36: "Rockstar Freddy", 37: "Foxy", 38: "Plushtrap", 39: "Nightmare Chica", 40: "Bonnet",
    41: "Fredbear",
}
JUMPSCARE_OI, FADE_OI = 277, 213


def jumpscare(proc, number: int) -> None:
    if number not in JUMPSCARES:
        raise AiError("Ese susto no existe.")
    if not in_night(proc):
        raise AiError("Solo funciona con una noche en marcha.")
    lst = _object_list(proc)
    state, value = _counter_of(proc, lst, JUMPSCARE_OI)
    if value:
        raise AiError("Ya hay un susto en marcha.")
    handle = _by_oi(proc, lst, FADE_OI)[0]
    fade = _values(proc, handle, lst) if handle is not None else None
    if fade:
        proc.write(fade + 8, struct.pack("<i", 255))
        proc.write(fade + 16 + 8, struct.pack("<i", 1))
    if not proc.write(state, struct.pack("<i", ~number)):
        raise AiError("No se pudo escribir en el juego.")


class HighLevels:

    SETTLE = 8

    def __init__(self):
        self.wanted: dict[int, int] = {}
        self.night_steps, self.left_night = 0, False

    def remember(self, levels: dict[int, int]) -> None:
        for card, level in levels.items():
            if level > MAX_LEVEL:
                self.wanted[card] = min(level, NIGHT_MAX)
            else:
                self.wanted.pop(card, None)

    def shown(self, levels: list[int]) -> list[int]:
        return [self.wanted.get(card, v) if v == MAX_LEVEL else v for card, v in enumerate(levels, 1)]

    def step(self, proc) -> None:
        if in_night(proc):
            self.night_steps += 1
            if self.night_steps == self.SETTLE and self.wanted:
                now = read_night(proc)
                high = {card: v for card, v in self.wanted.items() if now[card - 1] == MAX_LEVEL}
                if high:
                    set_night(proc, high)
            return
        self.left_night = self.left_night or self.night_steps > 0
        self.night_steps = 0
        if self.left_night:
            levels = read_levels(proc)
            for card, level in enumerate(levels, 1):
                if level > MAX_LEVEL:
                    set_level(proc, card, MAX_LEVEL)
                    self.wanted[card] = level
            self.left_night = False


class DeeDeeWatch:

    def __init__(self):
        self.before, self.handle = None, None

    def _state(self, proc) -> int:
        if not in_night(proc):
            return 0
        self.handle, ptr = _by_oi(proc, _object_list(proc), DEEDEE_OI, self.handle)
        raw = proc.read(ptr + COUNTER_OFF, 4) if ptr else None
        return ~struct.unpack("<i", raw)[0] if raw else 0

    def _snapshot(self, proc):
        lst = _object_list(proc)
        secrets = {}
        for name, handle in SECRET_COUNTERS.items():
            ptr = _u32(proc, lst + 8 * handle)
            raw = proc.read(ptr + COUNTER_OFF, 4) if ptr else None
            secrets[name] = ~struct.unpack("<i", raw)[0] if raw else 0
        for name, handle, k in (("Minireenas", MINIREENAS_OBJ, 0), ("Lolbit", LOLBIT_OBJ, 4)):
            arr = _values(proc, handle, lst)
            secrets[name] = (_u32(proc, arr + 16 * k + 8) or 0) if arr else 0
        return read_night(proc), secrets

    def step(self, proc):
        if self._state(proc):
            if self.before is None:
                self.before = self._snapshot(proc)
            return None
        if self.before is None:
            return None
        before, self.before = self.before, None
        if not in_night(proc):
            return None
        levels, secrets = self._snapshot(proc)
        added = [(card, new) for card, (old, new) in enumerate(zip(before[0], levels), 1) if new > old]
        return added + [(name, None) for name, v in secrets.items() if v == 1 and before[1].get(name) != 1]


class DebugMode:
    def __init__(self):
        self.handle = None

    def step(self, proc, on: bool) -> bool:
        if not in_night(proc):
            return False
        self.handle, ptr = _by_oi(proc, _object_list(proc), DEBUG_OI, self.handle)
        raw = proc.read(ptr + COUNTER_OFF, 4) if ptr else None
        value = ~struct.unpack("<i", raw)[0] if raw else -1
        if value not in (0, 1):
            return False
        return value == int(on) or bool(proc.write(ptr + COUNTER_OFF, struct.pack("<i", ~int(on))))


DEMO_OI = 107


def screen_of(proc):
    rh = _u32(proc, rh_ptr(proc))
    app = _u32(proc, rh + APP_OFF) if rh else None
    return _u32(proc, app + SCREEN_OFF) if app else None


class DemoMode:
    def __init__(self):
        self.handle = None

    def step(self, proc, on: bool) -> bool:
        if screen_of(proc) != SELECTOR:
            return False
        self.handle, ptr = _by_oi(proc, _object_list(proc), DEMO_OI, self.handle)
        raw = proc.read(ptr + COUNTER_OFF, 4) if ptr else None
        value = ~struct.unpack("<i", raw)[0] if raw else -1
        if value not in (0, 1):
            return False
        return value == int(on) or bool(proc.write(ptr + COUNTER_OFF, struct.pack("<i", ~int(on))))


def _signed(proc, addr):
    raw = proc.read(addr, 4)
    return struct.unpack("<i", raw)[0] if raw else None


def main(argv: list[str]) -> int:
    pid = m.find_pid(m.DEFAULT_PROCESS)
    if not pid:
        print("Ultimate Custom Night no está abierto.")
        return 1
    proc = m.Proc(pid)
    try:
        if argv == ["lolbit"]:
            summon_lolbit(proc)
            print("Lolbit invocado.")
            return 0
        if argv[:1] == ["set"] and len(argv) == 3:
            set_level(proc, int(argv[1]), int(argv[2]))
        from roster import MAIN
        for i, v in enumerate(read_levels(proc), 1):
            print(f"{i:>2}. {MAIN[i - 1]:<28} {v}")
    except AiError as e:
        print(e)
        return 1
    finally:
        proc.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
