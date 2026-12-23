from __future__ import annotations

import os
import shutil
import struct
import time
from pathlib import Path

import ailevels
import candy

PROCESS = "FiveNightsatFreddys2.exe"
APP_ID = 332800
RH_OFF = 0xB39D4
SCREENS = 27
TITLE, WHAT_DAY, NIGHT_SCREEN, STATIC, NEXT_DAY, GAME_OVER_SCREEN, CUSTOM_SCREEN = 1, 2, 3, 4, 5, 6, 12
MENU = TITLE
HANDLES = (3, 1, 2, 4, 5, 6, 7, 0, 8, 9, 10, 11, 12, 13, 15, 14, 16, 22, 18, 17, 19, 20, 21, 23, 24, 25, 26)
START_FROM = (TITLE, CUSTOM_SCREEN, NIGHT_SCREEN, STATIC, GAME_OVER_SCREEN)

NIGHT_NUMBER, NIGHT, HOUR, SECOND, BATTERY, MUSIC = 16, 123, 166, 165, 107, 167
LAST_HOUR, HOUR_SECONDS = 6, 70
BATTERY_FULL = {1: 7000, 2: 6000, 3: 5000, 4: 4000}
MUSIC_FULL = 2000
NIGHTS = range(1, 8)
MAX_AI = 20
ANIMATRONICS = (("Toy Freddy", 128, 186), ("Toy Bonnie", 129, 187), ("Toy Chica", 130, 188), ("Mangle", 131, 189),
                ("Balloon Boy", 132, 185), ("Old Freddy", 124, 181), ("Old Bonnie", 125, 182), ("Old Chica", 126, 183),
                ("Old Foxy", 127, 184), ("Golden Freddy", 178, 190))
ACTIVITY = tuple((name, night) for name, night, _custom in ANIMATRONICS)
CUSTOM = {name: custom for name, _night, custom in ANIMATRONICS}
PUPPET, PAPER_PALS = 133, 134
CHALLENGES = (("20/20/20/20", {"Old Freddy": 20, "Old Bonnie": 20, "Old Chica": 20, "Old Foxy": 20}),
              ("New and Shiny", {"Toy Freddy": 10, "Toy Bonnie": 10, "Toy Chica": 10, "Mangle": 10, "Balloon Boy": 10}),
              ("Double Trouble", {"Old Bonnie": 20, "Toy Bonnie": 20, "Old Foxy": 5}),
              ("Night of Misfits", {"Balloon Boy": 20, "Mangle": 20, "Golden Freddy": 10}),
              ("Foxy Foxy", {"Mangle": 20, "Old Foxy": 20}),
              ("Ladies Night", {"Mangle": 20, "Toy Chica": 20, "Old Chica": 20}),
              ("Freddy's Circus", {"Old Freddy": 20, "Old Foxy": 10, "Balloon Boy": 10, "Toy Freddy": 20, "Golden Freddy": 10}),
              ("Cupcake Challenge", {n: 5 for n, _a, _b in ANIMATRONICS}),
              ("Fazbear Fever", {n: 10 for n, _a, _b in ANIMATRONICS}),
              ("Golden Freddy", {n: 20 for n, _a, _b in ANIMATRONICS}))
CAMS = {"01": 49, "02": 51, "03": 52, "04": 53, "05": 54, "06": 58, "07": 61, "08": 62, "09": 65, "10": 66, "11": 67, "12": 69}
MAP_OBJECT, IN_OFFICE = 47, 137
BODIES = {"Old Bonnie": 111, "Old Chica": 112, "Old Freddy": 113, "Toy Bonnie": 114, "Toy Chica": 115, "Toy Freddy": 116,
          "Balloon Boy": 117, "Puppet": 118, "Mangle": 119, "Old Foxy": 120, "Paper Pals": 121}
NEAR = 30
GOLDEN_AI, MONTH, DAY, DEMO = 178, 218, 217, 34
PLUSH = 194
SCARE_EXIT = 22
SHADOW_SIGNATURE = bytes.fromhex("ffff01000600ffff00000a00" "40420f00" "fffffeff0600")
SHADOW_DICE, SHADOW_COMPARE = 12, 12 + 0x1A
SHADOW_CLOSE = -0xB6
SHADOW_CLOSE_HEAD = bytes.fromhex("17000500ffff00000a00")
NEVER = 0x7FFFFFFF
VIEWING, RANDOM_IMAGE = 48, 146
RARE = (("jj", 9, "JJ"), ("cams", 3, "Imágenes raras de las cámaras"))
PAPER_PALS_FULL = 20
SHADOW_OI = 192
PENDING_DELAY = 1.5


class Game(candy.Game):
    RH_OFF, SCREENS, HANDLES, NIGHTS = RH_OFF, SCREENS, HANDLES, (NIGHT_SCREEN,)


def _need_night(game) -> None:
    if not game.in_night():
        raise ailevels.AiError("Solo funciona con una noche en marcha.")


def hour(game) -> int:
    _need_night(game)
    return game.counter(HOUR)


def night(game) -> int:
    return game.counter(NIGHT) if game.in_night() else game.counter(NIGHT_NUMBER)


def battery_full(night_number: int) -> int:
    return BATTERY_FULL.get(night_number, 3000)


def battery(game) -> int:
    _need_night(game)
    full = battery_full(game.counter(NIGHT))
    return max(0, min(100, round(100 * game.counter(BATTERY) / full)))


def music(game) -> int:
    _need_night(game)
    return max(0, min(100, round(100 * game.value(MUSIC, 0) / MUSIC_FULL)))


def next_hour(game) -> int:
    _need_night(game)
    now = game.counter(HOUR)
    new = 1 if now >= 12 else min(LAST_HOUR, now + 1)
    game.set_counter(HOUR, new)
    game.set_value(SECOND, 0, 0)
    return new


def win_night(game) -> None:
    _need_night(game)
    backup()
    game.set_counter(HOUR, LAST_HOUR)


def full_battery(game) -> None:
    _need_night(game)
    game.set_counter(BATTERY, battery_full(game.counter(NIGHT)))


def wind_music(game) -> None:
    _need_night(game)
    game.set_value(MUSIC, 0, MUSIC_FULL)


def go_night(game, night_number: int) -> None:
    if night_number not in range(1, 7):
        raise ailevels.AiError("Esa noche no existe.")
    if game.screen() not in START_FROM:
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    game.set_counter(NIGHT_NUMBER, night_number)
    game.goto(WHAT_DAY)


def start_custom(game, cheats, levels) -> None:
    if game.screen() not in START_FROM:
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    cheats.pending = [max(0, min(MAX_AI, int(v))) for v in levels]
    cheats._pending_since = None
    if game.screen() != CUSTOM_SCREEN:
        game.goto(CUSTOM_SCREEN)


def challenge_levels(index: int) -> list[int]:
    wanted = CHALLENGES[index][1]
    return [wanted.get(name, 0) for name, _night, _custom in ANIMATRONICS]


def levels(game) -> list[int]:
    _need_night(game)
    return [game.counter(oi) for _name, oi in ACTIVITY]


def set_levels(game, values) -> None:
    _need_night(game)
    for (_name, oi), level in zip(ACTIVITY, values):
        game.set_counter(oi, max(0, min(MAX_AI, int(level))))


def _set_custom_screen(game, values) -> None:
    for (_name, _night, custom), level in zip(ANIMATRONICS, values):
        game.set_counter(custom, level)


SECRET_SCREENS = (("Anuncio del juego", 8), ("Final 1", 9), ("Final 2", 10), ("Final 3", 11), ("Sueño de Freddy", 13),
                  ("Error 1", 14), ("Error 2", 15), ("Estática rara 1", 16), ("Estática rara 2", 17),
                  ("Estática rara 3", 18), ("Fin de la demo", 26), ("Pantalla Custom Night", 12), ("Pantalla de fin", 20))
MINIGAMES = ((19, "Save Them", "Se juega con W A S D. Según el código, si te alcanzan el juego se cierra (el modo seguro lo evita)."),
             (23, "Take Cake to the Children", "Freddy lleva la tarta a los niños de las mesas, con W A S D. No acaba solo: sales con «Ir al menú»."),
             (24, "Give Gifts", "Freddy reparte regalos en las cuatro mesas, con W A S D. No acaba solo: sales con «Ir al menú»."),
             (25, "Get Ready! (Foxy)", "Foxy corre por el pasillo hacia los niños, con W A S D. No acaba solo: sales con «Ir al menú»."))
SECRET_SCREENS_ALL = SECRET_SCREENS + tuple((n, s) for s, n, _d in MINIGAMES)


def go_secret(game, screen: int) -> None:
    if screen not in [s for _label, s in SECRET_SCREENS_ALL]:
        raise ailevels.AiError("Esa pantalla no está en la lista.")
    if game.screen() not in START_FROM:
        raise ailevels.AiError("Vuelve al menú o entra a una noche.")
    if screen in (9, 10, 11):
        backup()
    game.goto(screen)


def _shadow_address(game) -> int:
    address = getattr(game, "_shadow_at", None)
    if address and game.proc.read(address, len(SHADOW_SIGNATURE)) in (SHADOW_SIGNATURE, SHADOW_SIGNATURE[:12] + struct.pack("<i", 1) + SHADOW_SIGNATURE[16:]):
        return address
    found = []
    for base, size in game.proc.regions():
        data = game.proc.read(base, size) if size <= 0x4000000 else None
        i = data.find(SHADOW_SIGNATURE) if data else -1
        while i != -1:
            found.append(base + i)
            i = data.find(SHADOW_SIGNATURE, i + 1)
    if not found:
        raise ailevels.AiError("No encuentro la regla de Shadow Bonnie (¿otra versión del juego?).")
    if len(found) > 1:
        raise ailevels.AiError("Encuentro la regla de Shadow Bonnie más de una vez; no toco nada.")
    game._shadow_at = found[0]
    return found[0]


def shadow_bonnie(game, on: bool | None = None) -> str:
    _need_night(game)
    start = _shadow_address(game)
    if on is None:
        on = game.proc.read(start + SHADOW_DICE, 4) != struct.pack("<i", 1)
    compare = game.proc.read(start + SHADOW_COMPARE, 4)
    if compare not in (struct.pack("<i", 1), struct.pack("<i", 0)):
        raise ailevels.AiError("La regla de Shadow Bonnie no es la que esperaba; no toco nada.")
    close = start + SHADOW_CLOSE
    if game.proc.read(close - len(SHADOW_CLOSE_HEAD), len(SHADOW_CLOSE_HEAD)) != SHADOW_CLOSE_HEAD \
            or game.proc.read(close, 4) not in (struct.pack("<i", 0), struct.pack("<i", NEVER)):
        raise ailevels.AiError("No encuentro la regla que cierra el juego con Shadow Bonnie; no toco nada.")
    dice, want, count = (1, 0, NEVER) if on else (1000000, 1, 0)
    if not game.proc.write(start + SHADOW_DICE, struct.pack("<i", dice)) \
            or not game.proc.write(start + SHADOW_COMPARE, struct.pack("<i", want)) \
            or not game.proc.write(close, struct.pack("<i", count)):
        raise ailevels.AiError("No se pudo escribir en el juego.")
    game._shadow_on = on
    return "Shadow Bonnie saldrá cada vez que bajes la tablet y y se va solo a los 2 s sin cerrar el juego (el trainer anula la regla que lo cierra). Se apaga al cambiar de noche." \
        if on else "Shadow Bonnie vuelve a 1 entre un millón."


def egg(game, key: str) -> str:
    _need_night(game)
    if key == "golden":
        game.set_counter(GOLDEN_AI, 10)
        return "Golden Freddy: su cartel sale en la oficina con la cámara abierta. Baja la máscara de Freddy a tiempo o te pilla."
    if key == "puppet":
        game.set_value(MUSIC, 0, 60)
        return "Caja de música casi vacía: la Marioneta sale en unos segundos. ¡Dale cuerda!"
    if key == "dark":
        game.set_counter(BATTERY, 1)
        return "Linterna sin pilas: te quedas a oscuras en el pasillo."
    if key == "halloween":
        game.set_counter(MONTH, 10)
        game.set_counter(DAY, 31)
        return "Fecha puesta en 31 de octubre: mira la oficina para ver la calabaza y las luces."
    if key == "plush":
        for index in range(10):
            game.set_value(PLUSH, index, 1)
        return "Todos los peluches en el escritorio. Mira la oficina sin la tablet."
    if key == "paperpals":
        game.set_counter(PAPER_PALS, PAPER_PALS_FULL)
        return "Paper Pals puestos al máximo: salen en la fiesta (cámara 4) y pueden asomarse en la oficina."
    if key == "shadow":
        return shadow_bonnie(game)
    raise ailevels.AiError("Ese secreto no existe.")


def places(game) -> dict:
    lst = game._list()
    cams = {n: p for n, oi in CAMS.items() if (p := game.xy(oi, lst))}
    origin = game.xy(MAP_OBJECT, lst)
    office = game.xy(IN_OFFICE, lst)
    who = {}
    for name, oi in BODIES.items():
        p = game.xy(oi, lst)
        found = None
        if p:
            near = min(((abs(p[0] - cx) + abs(p[1] - cy), n) for n, (cx, cy) in cams.items()), default=None)
            if near and near[0] <= NEAR * 2:
                found = near[1]
            elif office and abs(p[0] - office[0]) + abs(p[1] - office[1]) <= NEAR * 3:
                found = "oficina"
        who[name] = found
    return {"origin": origin, "cams": cams, "who": who}


def restart(game) -> None:
    _need_night(game)
    game.goto(WHAT_DAY)


def go_menu(game) -> None:
    game.goto(TITLE)


def save_path() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "MMFApplications" / "freddy2"


def backup(path: Path | None = None, folder: Path | None = None) -> Path | None:
    path = path or save_path()
    if not path.is_file():
        return None
    folder = folder or path.parent.parent / "FnafLauncher" / "copias_fnaf2"
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / f"freddy2_{time.strftime('%Y-%m-%d_%H-%M-%S')}"
    shutil.copy2(path, copy)
    return copy


class Cheats:

    def __init__(self):
        self.flashlight = self.music = self.freeze = self.stop_clock = False
        self.held: dict[int, int] = {}
        self.pending = None
        self._pending_since = None
        self.hold = None
        self.safe = False
        self.saved = 0
        self.rare = None
        self._clock = None
        self._last_screen = None

    def rebase(self) -> None:
        self._clock = None

    def _always(self, game) -> None:
        screen = game.screen()
        self._last_screen = screen
        if self.safe and screen == SCARE_EXIT:
            game.goto(TITLE)
            self.saved += 1
            self._last_screen = TITLE
            return
        if self.pending is not None and screen == CUSTOM_SCREEN:
            now = time.monotonic()
            if self._pending_since is None:
                self._pending_since = now
            elif now - self._pending_since >= PENDING_DELAY:
                levels_, self.pending, self._pending_since = self.pending, None, None
                try:
                    _set_custom_screen(game, levels_)
                    game.goto(WHAT_DAY)
                except ailevels.AiError:
                    self.pending, self._pending_since = levels_, None
        elif self.pending is not None and screen not in (CUSTOM_SCREEN, TITLE):
            self.pending = self._pending_since = None

    def step(self, game) -> None:
        try:
            self._always(game)
        except ailevels.AiError:
            pass
        if not game.in_night():
            self.held.clear()
            self._clock = None
            return
        for job in (self._hold, self._battery, self._music, self._freeze, self._time, self._rare):
            try:
                job(game)
            except ailevels.AiError:
                pass

    def _rare(self, game) -> None:
        value = {key: v for key, v, _label in RARE}.get(self.rare)
        if value is None or game.counter(RANDOM_IMAGE) == value:
            return
        if self.rare == "jj" and game.counter(VIEWING) != 0:
            return
        game.set_counter(RANDOM_IMAGE, value)

    def _hold(self, game) -> None:
        if self.hold is not None and not self.freeze:
            set_levels(game, self.hold)

    def _battery(self, game) -> None:
        if self.flashlight:
            full = battery_full(game.counter(NIGHT))
            if game.counter(BATTERY) < full:
                game.set_counter(BATTERY, full)

    def _music(self, game) -> None:
        if self.music and game.value(MUSIC, 0) < MUSIC_FULL:
            game.set_value(MUSIC, 0, MUSIC_FULL)

    def _freeze(self, game) -> None:
        targets = [oi for _name, oi in ACTIVITY] + [PUPPET]
        if self.freeze:
            for oi in targets:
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
            self._clock = (game.counter(HOUR), game.value(SECOND, 0))
        game.set_counter(HOUR, self._clock[0])
        game.set_value(SECOND, 0, min(self._clock[1], HOUR_SECONDS - 5))
