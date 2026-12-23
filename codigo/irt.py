from __future__ import annotations

import ctypes
import os
import shutil
import struct
import threading
import time
from pathlib import Path

import memscan
import modbase
from ailevels import AiError

PROCESS = "Five Nights at Freddy's - In Real Time.exe"
BUILD = 0x67B0840A
GLOBAL, NIGHTMGR, HUBMGR = 0x22140E8, 0x2231B80, 0x222D608
LISTENER = 0x22229B0
LOAD_SCENE, CHECK_6AM, SAVE_GAME = 0x362490, 0x363880, 0x351B30
SCENE_WORD = 0x2225E60
SPARE = 0x2617E00
SCENES_AT, TIME_AT = 0x1CD5980, 0x1C6E718
FEC_NAME = -1524
ATTACK_NAMES = (-8744, -9504, -9427, -8798, -8982, -8875, -9306, -9124, -9016)
SAVE = Path(os.environ.get("USERPROFILE", "")) / "AppData/LocalLow/Real Time Studio/Five Nights at Freddy's - In Real Time/realtimesave.bin"
PREFS = r"Software\Real Time Studio\Five Nights at Freddy's - In Real Time"

HUB, NIGHT, FINALE, TITLE = "Minimap", "MainGame", "MainGameFinalCutscene", "Title"
CHARS = (("Bonnie", 0x40), ("Chica", 0x48), ("Freddy", 0x50), ("Foxy", 0x58), ("Sparky", 0x60))
CAMS = ("1A", "1B", "1C", "2A", "2B", "3", "4A", "4B", "5", "6", "7", "8", "9", "OFFICE", "LEFT", "RIGHT", None)
MAX_AI = 20
NIGHTS = ((0, "Noche 1"), (1, "Noche 2"), (2, "Noche 3"), (3, "Noche 4"), (4, "Noche 5"), (5, "Noche 6"), (6, "Noche 7"))
CHALLENGES = ((7, "Bravucones"), (8, "¡No me mires!"), (9, "Pesadilla"), (10, "Sobrecarga"), (11, "20/20/20/20"),
              (12, "6 horas"), (13, "En silencio"))
SCENES = (("Minigame1", "Minijuego 1"), ("Minigame2", "Minijuego 2"), ("OpeningCutscene", "Intro"),
          ("Message1Cutscene", "Mensaje 1"), ("Night5Cutscene", "Mensaje 2"), ("Night5PurpleGuyCutscene", "El hombre morado"),
          ("MainGameFinalCutscene", "Escena final"), ("NewCredits", "Créditos"))
SAFE = (HUB, NIGHT, FINALE, TITLE, "PostNight", "ShowNight", "Game Over") + tuple(n for n, _t in SCENES)
AREAS = ("SupplyCloset", "PiratesCove", "PrizeCounter", "ShowStage", "Entrance", "SafeRoom", "PartsAndService", "Kitchen")
PAPERS = tuple(f"brother_papers_{n}" for n in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 12))
CUTSCENES = tuple("fec.cutscenes_window.name." + n for n in ("commercial_time_1", "commercial_time_2", "donavans_recording_2"))
UNLOCKS = {"areas": (0x48, AREAS), "cutscenes": (0x50, CUTSCENES), "papers": (0x58, PAPERS),
           "challenges": (0x60, ("1", "2", "3", "4", "5"))}
SPEEDS = (1, 2, 4, 10)

IrtError = AiError
NOP2, NOP6 = "9090", "660f1f440000"
RARES = ((0x2F112F, "0f8deb000000", NOP6), (0x2F1145, "0f85d5000000", NOP6),
         (0x2F0E2C, "0f85a6000000", NOP6),
         (0x2F0CA1, "7430", "eb30"),
         (0x2F0F25, "7562", NOP2), (0x2F0FD5, "7572", NOP2),
         (0x2EF7AA, "7531", NOP2), (0x2EF7BC, "751f", NOP2))


def save_backup(folder: Path) -> Path | None:
    if not SAVE.is_file():
        return None
    target = folder / "copias_irt" / time.strftime("realtimesave_%Y-%m-%d_%H-%M-%S.bin")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SAVE, target)
    return target


def pref_name(name: str) -> str:
    h = 5381
    for c in name.encode():
        h = ((h * 33) ^ c) & 0xFFFFFFFF
    return f"{name}_h{h}"


def debug_enabled() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PREFS) as key:
            return bool(winreg.QueryValueEx(key, pref_name("UnlockedDebug"))[0])
    except OSError:
        return False


def set_debug(on: bool) -> None:
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, PREFS) as key:
        winreg.SetValueEx(key, pref_name("UnlockedDebug"), 0, winreg.REG_DWORD, int(on))


class Game:
    def __init__(self, proc, base: int = 0, player: int = 0):
        self.proc = proc
        mods = {} if base else {n.lower(): b for n, b, _s in modbase.modules(proc.pid)}
        self.base, self.player = base or mods.get("gameassembly.dll", 0), player or mods.get("unityplayer.dll", 0)
        if not self.base or not self.player:
            raise IrtError("El juego todavía está arrancando.")
        if (self.i(self.base + (self.i(self.base + 0x3C) or 0) + 8) or 0) & 0xFFFFFFFF != BUILD:
            raise IrtError("Esta versión de In Real Time no es la que conoce el trainer (parche 6).")
        self._nights: tuple = (0, [])
        self._scanning = False
        self.originals: dict = {}

    def _u(self, addr, fmt):
        n = struct.calcsize(fmt)
        d = self.proc.read(addr, n) if addr and addr > 0xFFFF else None
        return struct.unpack(fmt, d)[0] if d else None

    def q(self, a): return self._u(a, "<Q")
    def i(self, a): return self._u(a, "<i")
    def f(self, a): return self._u(a, "<f")
    def b(self, a): return self._u(a, "<B")

    def write(self, addr: int, fmt: str, *values) -> None:
        if not addr or addr <= 0xFFFF or not self.proc.write(addr, struct.pack(fmt, *values)):
            raise IrtError("El juego está cambiando de pantalla.")

    def alive(self) -> bool:
        return self.proc.read(self.base, 2) == b"MZ"

    def text(self, s) -> str | None:
        n = self.i(s + 0x10) if s else None
        if n is None or not 0 <= n < 4096:
            return None
        return (self.proc.read(s + 0x14, n * 2) or b"").decode("utf-16-le", "replace") if n else ""

    def klass(self, obj) -> str:
        return self.klass_name(self.q(obj) if obj else None)

    def klass_name(self, k) -> str:
        p = self.q(k + 0x10) if k else None
        d = self.proc.read(p, 64) if p else None
        return d.split(b"\0")[0].decode("latin1") if d else ""

    def living(self, obj) -> bool:
        return bool(obj and self.q(self.q(obj + 0x10) or 0))

    def strings(self, lst) -> list:
        arr, n = (self.q(lst + 0x10), self.i(lst + 0x18)) if lst else (None, None)
        return [self.text(self.q(arr + 0x20 + 8 * k)) for k in range(n)] if arr and n and n < 200 else []

    def scene(self) -> str:
        path = self.q((self.q((self.q(self.player + SCENES_AT) or 0) + 0x48) or 0) + 0x10)
        d = (self.proc.read(path, 64) if path else None) or b""
        name = d.split(b"\0")[0].decode("latin1")
        return name.rsplit("/", 1)[-1][:-6] if name.endswith(".unity") else ""

    def save(self) -> int:
        k = self.q(self.base + GLOBAL)
        s = self.q(k + 0xB8) if k and k > 0xFFFFFFFF else None
        if not s:
            raise IrtError("El juego todavía está arrancando.")
        return s

    def _instance(self, slot: int):
        k = self.q(self.base + slot)
        s = self.q(k + 0xB8) if k and k > 0xFFFFFFFF else None
        return self.q(s) if s else None

    def night(self):
        if self.scene() not in (NIGHT, FINALE):
            return None
        m = self._instance(NIGHTMGR)
        return m if self.living(m) and self.i(m + 0x8C) is not None else None

    def need_night(self):
        m = self.night()
        if not m:
            raise IrtError("Entra primero en una noche.")
        return m

    def hub(self):
        if self.scene() != HUB:
            return None
        m = self._instance(HUBMGR)
        return m if self.living(m) else None

    def speed(self) -> float:
        return self.f((self.q(self.player + TIME_AT) or 0) + 0xFC) or 0.0

    def set_speed(self, value: float) -> None:
        t = self.q(self.player + TIME_AT)
        if not t or not 0 <= (self.f(t + 0xFC) if self.f(t + 0xFC) is not None else -1) <= 100:
            raise IrtError("El juego está cambiando de pantalla.")
        self.write(t + 0xFC, "<f", value)

    def _string_bytes(self, text: str) -> bytes:
        name = self.q(self.save() + 0x10)
        if not name:
            raise IrtError("El juego todavía está arrancando.")
        raw = struct.pack("<QQi", self.q(name), 0, len(text)) + text.encode("utf-16-le") + b"\0\0"
        return raw + bytes(-len(raw) % 8)

    def aim_scene(self, scene: str) -> None:
        if not self.proc.write(self.base + SPARE, self._string_bytes(scene)):
            raise IrtError("El juego está cambiando de pantalla.")
        self.write(self.base + SCENE_WORD, "<Q", self.base + SPARE)

    def _update_of(self, klass: int) -> int:
        for _ in range(6):
            table = self.q(klass + 0x98) if klass else None
            for n in range(80 if table else 0):
                method = self.q(table + 8 * n)
                if not method or self.q(method + 0x20) != klass:
                    break
                name = self.proc.read(self.q(method + 0x18) or 0, 7)
                if name == b"Update\0":
                    return method
            klass = self.q(klass + 0x58) if klass else None
        raise IrtError("El juego está cambiando de pantalla.")

    def call(self, klass: int, function: int, done, timeout: float = 0.6) -> bool:
        method = self._update_of(klass)
        original = self.proc.read(method, 16)
        first, second = struct.unpack("<QQ", original)
        if not self.base < first < self.base + 0x2000000 or first != second:
            raise IrtError("El juego está ocupado. Prueba otra vez.")
        try:
            self.write(method, "<QQ", self.base + function, self.base + function)
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                if done():
                    return True
                time.sleep(0.001)
            return False
        finally:
            self.proc.write(method, original)

    def load(self, scene: str) -> None:
        before, hub = self.scene(), self._instance(HUBMGR)
        if before not in SAFE:
            raise IrtError("Espera a llegar al título del juego.")
        self.aim_scene(scene)
        try:
            ok = self.call(self.q(self.base + LISTENER), LOAD_SCENE,
                           lambda: self.scene() != before or self._instance(HUBMGR) != hub, 4.0)
        finally:
            if self.scene() != "PostNight":
                self.aim_scene("PostNight")
        if not ok:
            raise IrtError("El juego está en pausa o minimizado. Vuelve a él y prueba otra vez.")

    def save_now(self) -> None:
        end = time.monotonic() + 0.08
        self.call(self.q(self.base + LISTENER), SAVE_GAME, lambda: time.monotonic() > end)

    def _alloc(self, size: int) -> int:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.VirtualAllocEx.restype = ctypes.c_void_p
        kernel.VirtualAllocEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
        at = kernel.VirtualAllocEx(self.proc.handle, None, size, 0x3000, 4)
        if not at:
            raise IrtError("Windows no dejó escribir en el juego.")
        return at

    def set_strings(self, lst: int, texts) -> None:
        arr = self.q(lst + 0x10) if lst else None
        if not arr:
            raise IrtError("El juego todavía está arrancando.")
        blobs = [self._string_bytes(t) for t in texts]
        head = 0x20 + 8 * len(blobs)
        at = self._alloc(head + sum(map(len, blobs)))
        pointers, body, offset = [], b"", head
        for blob in blobs:
            pointers.append(at + offset)
            body += blob
            offset += len(blob)
        data = struct.pack("<QQQQ", self.q(arr), 0, 0, len(blobs)) + struct.pack(f"<{len(blobs)}Q", *pointers) + body
        if not self.proc.write(at, data):
            raise IrtError("Windows no dejó escribir en el juego.")
        self.write(lst + 0x10, "<Qi", at, len(blobs))
        self.write(lst + 0x1C, "<i", (self.i(lst + 0x1C) or 0) + 1)

    def _find(self, tokens: list, regions) -> dict:
        out = {t: [] for t in tokens}
        marks = {struct.pack("<Q", t): t for t in tokens}
        for start, size in regions:
            for off in range(0, size, 0x400000):
                d = self.proc.read(start + off, min(0x400000, size - off))
                for mark, t in marks.items() if d else ():
                    at = d.find(mark)
                    while at >= 0:
                        if at % 8 == 0:
                            out[t].append(start + off + at)
                        at = d.find(mark, at + 8)
        return out

    def _classes(self, spots: list, home: list) -> list:
        return [h - 0x10 for hits in self._find(spots, home).values() for h in hits if self.q(h + 0x30) == h - 0x10]

    def attack_classes(self) -> list:
        k = self.q(self.base + GLOBAL)
        home = [r for r in self.proc.regions() if k and r[0] <= k < r[0] + r[1]]
        return self._classes([self.q(k + 0x10) + n for n in ATTACK_NAMES], home) if home else []

    def scan_nights(self) -> None:
        hub = self.hub()
        global_class = self.q(self.base + GLOBAL)
        if not hub or not global_class:
            return
        names = self.q(global_class + 0x10)
        regions = list(self.proc.regions())
        home = [r for r in regions if r[0] <= global_class < r[0] + r[1]]
        fec = next(iter(self._classes([names + FEC_NAME], home)), None)
        if not fec:
            return
        rest = [r for r in regions if r not in home and r[1] < 8_000_000]
        near = [r for r in rest if abs(r[0] - hub) < 0x40000000]
        for part in (near, [r for r in rest if r not in near]):
            if self._read_hub(hub, self._find([fec], part)[fec]):
                return

    def _read_hub(self, hub: int, found: list) -> bool:
        for obj in found:
            arr = self.q(obj + 0x28) if self.living(obj) else None
            if arr and self.i(arr + 0x18) == 13:
                nights = [self.q(arr + 0x20 + 0x68 * k) for k in range(13)] + [self.q(obj + 0xE0)]
                if [self.i(n + 0x18) for n in nights[:7]] == [1, 2, 3, 4, 5, 6, 7]:
                    self._nights = (hub, nights)
                    return True
        return False

    def hide(self, on: bool) -> None:
        hub = self.hub()
        areas = self.q((self.q(hub + 0x28) or 0) + 0x20) if hub else None
        items, count = (self.q(areas + 0x10), self.i(areas + 0x18)) if areas else (None, None)
        room = self.i(items + 0x18) if items else 0
        if not room or count is None or not 0 <= count <= room:
            return
        if on and count == 0:
            self.write(items + 0x20, "<Q", 0)
            self.write(areas + 0x18, "<i", 1)
        elif not on and count and self.q(items + 0x20) == 0:
            rest = self.proc.read(items + 0x28, 8 * (count - 1)) if count > 1 else b""
            self.proc.write(items + 0x20, (rest or b"") + bytes(8))
            self.write(areas + 0x18, "<i", count - 1)

    def nights_ready(self) -> bool:
        hub = self.hub()
        if hub and self._nights[0] == hub:
            return True
        if hub and not self._scanning:
            self._scanning = True

            def work():
                try:
                    self.scan_nights()
                except (AiError, OSError, TypeError):
                    pass
                finally:
                    self._scanning = False
            threading.Thread(target=work, daemon=True).start()
        return False

    def choose_night(self, index: int) -> None:
        hub, nights = self._nights
        if hub != self.hub() or not nights:
            raise IrtError("Entra en la pizzería (Minimapa) y prueba otra vez.")
        night = nights[index]
        if not self.q(night + 0x30):
            night = nights[13]
        save = self.save()
        self.write(save + 0xE0, "<Q", night)
        self.write(save + 0xE8, "<B", 0)


def animatronics(game: Game, manager: int) -> list:
    return [game.q(manager + off) for _n, off in CHARS]


def hour(game: Game) -> int:
    return game.i(game.need_night() + 0x8C)


def levels(game: Game) -> list:
    return [game.i(a + 0x58) or 0 if a else 0 for a in animatronics(game, game.need_night())]


def set_levels(game: Game, values) -> None:
    for a, v in zip(animatronics(game, game.need_night()), values):
        if a:
            game.write(a + 0x58, "<i", max(0, min(MAX_AI, int(v))))


def state_of(game: Game, animatronic) -> int:
    return game.q((game.q(animatronic + 0x28) or 0) + 0x20) or 0


def places(game: Game) -> list:
    out = []
    for a in animatronics(game, game.need_night()):
        cam = game.i((game.q(a + 0x48) or 0) + 0x20) if a else None
        out.append(CAMS[cam] if cam is not None and 0 <= cam < len(CAMS) else None)
    return out


def disarm(game: Game, klass: int) -> None:
    wait, attack = game.proc.read(klass + 0x1D8, 16), game.proc.read(klass + 0x1E8, 16)
    if wait and attack and wait != attack and game.base < struct.unpack("<Q", wait[:8])[0] < game.base + 0x2000000:
        game.originals.setdefault(klass, attack)
        game.proc.write(klass + 0x1E8, wait)


def shield(game: Game) -> None:
    for a in animatronics(game, game.need_night()):
        state = state_of(game, a) if a else 0
        if state and game.klass(state).endswith("OfficeState"):
            disarm(game, game.q(state))
            door = game.q(state + 0x50)
            if door and game.b(door + 0xB8):
                game.write(door + 0xB8, "<B", 0)


def unshield(game: Game) -> None:
    for k, data in list(game.originals.items()):
        game.proc.write(k + 0x1E8, data)
    game.originals.clear()


def win(game: Game) -> None:
    m = game.need_night()
    if game.b(m + 0xBA):
        raise IrtError("Ya te han pillado: espera a que acabe el susto.")
    game.write(m + 0x8C, "<i", 6)
    game.call(game.q(m), CHECK_6AM, lambda: bool(game.b(m + 0xB8)) or game.night() != m)


def fill_power(game: Game, manager: int) -> None:
    full = game.i(manager + 0xAC) or 0
    game.write(manager + 0xA8, "<i", full if 0 < full <= 100000 else 1000)


def set_rares(game: Game, on: bool) -> None:
    for rva, factory, forced in RARES:
        old, new = bytes.fromhex(factory if on else forced), bytes.fromhex(forced if on else factory)
        now = game.proc.read(game.base + rva, len(new))
        if now == new:
            continue
        if now != old or not game.proc.write(game.base + rva, new):
            raise IrtError("No pude cambiar las rarezas en este juego.")


def progress(game: Game) -> dict:
    s = game.save()
    return {"night": game.i(s), "cash": game.i(s + 4), "six": bool(game.b(s + 0xE)),
            **{k: len(game.strings(game.q(s + off))) for k, (off, _n) in UNLOCKS.items()}}


def add_cash(game: Game, amount: int) -> None:
    s = game.save()
    game.write(s + 4, "<i", max(0, min(99_999_999, (game.i(s + 4) or 0) + amount)))


def set_story_night(game: Game, night: int) -> None:
    game.write(game.save(), "<i", max(1, min(7, night)))


def unlock(game: Game, what: str) -> None:
    if game.scene() not in (HUB, TITLE):
        raise IrtError("Hazlo en la pizzería (Minimapa) o en el título.")
    s = game.save()
    if what == "six":
        game.write(s + 0xE, "<B", 1)
        return
    off, names = UNLOCKS[what]
    lst = game.q(s + off)
    have = [t for t in game.strings(lst) if t]
    game.set_strings(lst, have + [n for n in names if n not in have])


class Cheats:

    def __init__(self):
        self.power = self.stop_clock = self.freeze = self.safe = self.blind = self.rare = False
        self._rared = False
        self.speed, self.hold, self.target = 1, None, None
        self.jump = None
        self.news = ""
        self._hour = self._levels = self._manager = None
        self._fast, self._armed, self._since, self._hidden = False, None, 0.0, False

    def go(self, game: Game, scene: str) -> None:
        self.jump = None
        game.load(scene)

    def go_night(self, game: Game, index: int) -> None:
        if not game.hub():
            game.load(HUB)
        self.jump = {"night": index, "at": time.monotonic(), "seen": None}

    def next_hour(self, game: Game) -> None:
        now = hour(game)
        if now >= 5:
            win(game)
        else:
            if self._manager != game.night():
                self._manager, self._hour, self._levels = game.night(), None, None
            self.target, self._since = now + 1, time.monotonic()

    def step(self, game: Game) -> None:
        self._jump(game)
        if self.rare != self._rared:
            try:
                set_rares(game, self.rare)
                self._rared = self.rare
            except AiError as e:
                self.rare, self.news = self._rared, str(e)
        manager = game.night()
        if manager != self._manager:
            self._manager, self._hour, self._levels, self.target = manager, None, None, None
        self._clock(game, manager)
        if not manager:
            self._hide(game)
            return
        busy = self.target is not None
        if self.power or busy:
            fill_power(game, manager)
        if self.safe or busy:
            if self._armed != manager:
                self._armed = manager
                threading.Thread(target=self._disarm_all, args=(game,), daemon=True).start()
            shield(game)
        elif game.originals:
            self._armed = None
            unshield(game)
        self._ai(game, busy)

    def release(self, game: Game) -> None:
        for undo in (lambda: unshield(game), lambda: game.hide(False), lambda: self._rared and set_rares(game, False), lambda: self._fast and game.set_speed(1)):
            try:
                undo()
            except (AiError, OSError):
                pass

    def _hide(self, game: Game) -> None:
        if self.blind or self._hidden:
            game.hide(self.blind)
            self._hidden = self.blind

    @staticmethod
    def _disarm_all(game: Game) -> None:
        try:
            for klass in game.attack_classes():
                disarm(game, klass)
        except (AiError, OSError, TypeError):
            pass

    def _clock(self, game: Game, manager) -> None:
        if manager and self.target is not None:
            if game.i(manager + 0x8C) >= self.target:
                self.target = None
            elif time.monotonic() - self._since > 50:
                self.target = None
                self.news = "Aquí la hora no corre sola todavía (en la noche 3 manda Foxy). «6 AM» sí funciona."
        elif manager and self.stop_clock:
            now = game.i(manager + 0x8C)
            if self._hour is None:
                self._hour = min(now, 4)
            if self._hour < now < 6:
                game.write(manager + 0x8C, "<i", self._hour)
        else:
            self._hour = None
        want = 100 if manager and self.target is not None else self.speed if manager or game.scene() == HUB else 1
        now = game.speed()
        if want != 1 or self._fast:
            if now > 0 and abs(now - want) > 0.01:
                game.set_speed(want)
            self._fast = want != 1

    def _ai(self, game: Game, busy: bool) -> None:
        if self.freeze or busy:
            now = levels(game)
            if self._levels is None:
                self._levels = now
            if any(now):
                set_levels(game, [0] * 5)
        elif self._levels is not None:
            set_levels(game, self.hold or self._levels)
            self._levels = None
        elif self.hold and levels(game) != self.hold:
            set_levels(game, self.hold)

    def _jump(self, game: Game) -> None:
        j, now = self.jump, time.monotonic()
        if not j:
            return
        if now - j["at"] > 40:
            self.jump, self.news = None, "La pizzería no cargó a tiempo. Prueba otra vez."
            return
        if not game.hub():
            j["seen"] = None
            return
        j["seen"] = j["seen"] or now
        if now - j["seen"] < 0.8 or not game.nights_ready():
            return
        self.jump = None
        game.choose_night(j["night"])
        game.load("ShowNight")
