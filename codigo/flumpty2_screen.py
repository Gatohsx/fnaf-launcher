from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

import flumpty2
import flumpty_art
from flumpty_screen import DIM, GRAY, ON, SIZE, WHITE, hit, ring
from flumpty3_screen import BOX, RED, Page as _Page
from i18n import tr

GAME_DIR: Path | None = None
RELATIVE = Path("Fangames fnafs") / "One Night at Flumpty's 2" / "data.win"
GREEN = (150, 224, 80)
DOTS = {"flumpty": (120, 140, 255), "blam": (255, 215, 60), "owl": (210, 160, 90), "grunk": (150, 220, 255),
        "eyes": (90, 235, 130), "redman": (255, 55, 55), "gold": (255, 255, 255)}
FACES = (("flumpty", "Flumpty", "sp_death_flumpty", 4), ("blam", "Blam", "sp_death_blam", 2),
         ("owl", "Owl", "sp_death_owl", 1), ("grunk", "Grunkfuss", "sp_death_grunkfuss", 6),
         ("eyes", "Eyesaur", "sp_death_eyesaur", 7), ("redman", "Redman", "sp_death_redman", 3),
         ("gold", "Golden", "bg_death_golden", 5))

ICONS = {"flumpty": "bg_R7_flumptyA", "blam": "bg_R3_blamA", "owl": "bg_R3_owlB", "grunk": "bg_R2_clownA",
         "eyes": "bg_R3_eyesaurA", "redman": "sp_death_redman", "gold": "sp_goldenflumpty"}


def find_data_win() -> Path | None:
    here = Path(__file__).resolve().parent
    exe = Path(sys.executable).resolve().parent
    candidates = ([GAME_DIR / "data.win"] if GAME_DIR else []) + [here / RELATIVE, exe / RELATIVE, here.parent / RELATIVE]
    return next((p for p in candidates if p.is_file()), None)


@lru_cache(maxsize=1)
def _data(path: Path):
    data = path.read_bytes()
    return data, flumpty_art._chunks(data)


@lru_cache(maxsize=32)
def sprite(name: str) -> Image.Image | None:
    path = find_data_win()
    if path is None:
        return None
    try:
        data, chunks = _data(path)
        return flumpty_art._sprite(data, chunks, name)
    except (OSError, KeyError, ValueError):
        return None


def clear_cache() -> None:
    sprite.cache_clear()
    _data.cache_clear()
    face.cache_clear()
    icon.cache_clear()


class Page(_Page):
    def __init__(self, hover, size=SIZE, art: bool = True):
        _Page.__init__(self, hover, size, art=False)
        self.art = art and sprite("bg_officeON") is not None

    def put(self, name: str, xy, height: int) -> bool:
        art = sprite(name) if self.art else None
        if art is None:
            return False
        art = art.convert("RGB").resize((max(1, round(art.width * height / art.height)), height), Image.NEAREST)
        self.image.paste(art, (int(xy[0]), int(xy[1])))
        self.draw = ImageDraw.Draw(self.image)
        return True

    def cover(self, name: str, dark: float = 0.0) -> None:
        art = sprite(name) if self.art else None
        if art is None:
            return
        w, h = self.image.size
        k = max(w / art.width, h / art.height)
        big = art.convert("RGB").resize((round(art.width * k), round(art.height * k)), Image.LANCZOS)
        self.image.paste(big, ((w - big.width) // 2, (h - big.height) // 2))
        self.draw = ImageDraw.Draw(self.image)
        if dark:
            self.shade((0, 0, w, h), dark)


@lru_cache(maxsize=16)
def face(name: str, size=(128, 96)) -> Image.Image | None:
    art = sprite(name)
    if art is None:
        return None
    art = art.convert("RGB")
    box = art.point(lambda v: 255 if v > 24 else 0).convert("L").getbbox()
    if box:
        art = art.crop(box)
    k = max(size[0] / art.width, size[1] / art.height)
    art = art.resize((max(size[0], round(art.width * k)), max(size[1], round(art.height * k))), Image.LANCZOS)
    x, y = (art.width - size[0]) // 2, (art.height - size[1]) // 3
    return art.crop((x, y, x + size[0], y + size[1]))


@lru_cache(maxsize=16)
def icon(key: str) -> Image.Image | None:
    art = sprite(ICONS[key])
    if art is None:
        return None
    art = art.convert("RGB")
    box = art.point(lambda v: 255 if v > 30 else 0).convert("L").getbbox()
    return art.crop(box) if box else art


def _key(view: dict, action: str) -> str:
    return f" [{view['keys'][action]}]" if view["keys"].get(action) else ""


def _bar(c: Page, name: str, xy, height: int, fraction: float | None, lit: bool, color) -> None:
    if not c.put(name, xy, height):
        c.draw.rectangle((xy[0], xy[1], xy[0] + height * 5, xy[1] + height), outline=WHITE, width=3)
    width = round(height * 5)
    if fraction is not None or lit:
        inner = (xy[0] + 6, xy[1] + 6, xy[0] + 6 + round((width - 22) * (1 if lit else fraction)), xy[1] + height - 6)
        c.draw.rectangle(inner, fill=color)


def _main(c: Page, view: dict) -> None:
    on = view["on"]
    c.cover("bg_officeON", .55)
    lit = on.get("infinite")
    _bar(c, "bg_batterybar", (24, 22), 44, view.get("battery"), lit, GREEN)
    c.pixel((24, 86), tr("Batería infinita") + _key(view, "infinite"), 22, GREEN if lit else WHITE, width=300)
    c.hits.append(((18, 14, 330, 112), ("do", "infinite")))
    lit = on.get("god")
    _bar(c, "bg_exposure", (590, 22), 42, 0.0, lit, (210, 60, 60))
    c.pixel((976, 86), tr("No me matan") + _key(view, "god"), 22, ON if lit else WHITE, "rm", 330)
    c.hits.append(((584, 14, 982, 112), ("do", "god")))
    hour = view["hour"]
    c.pixel((500, 160), f"{hour or 12} AM" if hour is not None else "-- AM", 60, WHITE, "mm")
    for x, mark, step in ((372, "<", -1), (592, ">", 1)):
        c.hud((x, 138, x + 40, 182), mark, ("clock", step), size=22)
    c.pixel((500, 206), view["status"], 22, GREEN, "mm", 400)
    for i, (key, label) in enumerate((("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("away", "Alejar a todos"),
                                      ("freeze", "Congelar a todos"), ("die", "Susto sorpresa"))):
        c.hud((340, 236 + i * 50, 660, 278 + i * 50), tr(label) + _key(view, key), ("do", key), on.get(key, False))
    lit = ("section", "cams") == c.hover
    c.draw.rectangle((24, 530, 976, 594), fill=(26, 46, 18) if lit else (8, 16, 6), outline=GREEN, width=4)
    c.pixel((500, 562), tr("Cámaras: quién está dónde"), 30, GREEN, "mm", 880)
    c.hits.append(((24, 528, 976, 592), ("section", "cams")))
    c.hud((24, 484, 164, 520), tr("Teclas"), ("section", "keys"), size=20)
    c.hud((176, 484, 346, 520), tr("Partida"), ("section", "game"), size=20)
    c.pixel((500, 112), tr(view["message"]), 20, ON, "mm", 240)


def _spot(where):
    return flumpty2.CAM_SPOTS.get(where if where in flumpty2.CAM_SPOTS else "puerta")


def _radar(c: Page, view: dict, ox: int, oy: int) -> None:
    if not c.put("bg_maptop", (ox, oy), 376):
        c.draw.rectangle((ox, oy, ox + 382, oy + 376), outline=WHITE, width=2)
    where = view.get("where") or {}
    seen: dict = {}
    for key, _name, _art, _n in FACES:
        place = where.get(key)
        if place is None:
            continue
        spot = _spot(place)
        i = seen[spot] = seen.get(spot, -1) + 1
        x, y = ox + spot[0] - 20 + i * 20, oy + spot[1] - 8 + (i % 2) * 12
        badge = ring(icon(key) if c.art else None, DOTS[key], 36)
        c.image.paste(badge, (round(x - 18), round(y - 18)), badge)
        c.draw = ImageDraw.Draw(c.image)


def _label(place) -> str:
    if place is None:
        return tr("aún no")
    if place == "puerta":
        return tr("En la puerta")
    if place == "oficina":
        return tr("En tu oficina")
    return f"CAM {place}"


def _cams(c: Page, view: dict) -> None:
    c.cover("bg_desktop", .75)
    c.pixel((28, 36), tr("Cámaras"), 34, GREEN)
    c.pixel((200, 36), tr("Clic en la cara: te asusta. Debajo: congelar o alejar."), 18, GRAY, width=600)
    _radar(c, view, 28, 70)
    where = view.get("where") or {}
    for i, (key, name, art, number) in enumerate(FACES):
        x, y = 436 + (i % 4) * 138, 70 + (i // 4) * 186
        picture = face(art) if c.art else None
        if picture is not None:
            c.image.paste(picture.resize((128, 80)), (x + 3, y + 3))
            c.draw = ImageDraw.Draw(c.image)
        c.draw.rectangle((x, y, x + 134, y + 86), outline=GREEN if ("scare", number) == c.hover else WHITE, width=3)
        badge = ring(icon(key) if c.art else None, DOTS[key], 22)
        c.image.paste(badge, (x + 2, y + 90), badge)
        c.draw = ImageDraw.Draw(c.image)
        c.pixel((x + 26, y + 100), name, 17, anchor="lm", width=108)
        c.pixel((x + 4, y + 116), _label(where.get(key)) if where else "", 14, GRAY, width=128)
        c.hits.append(((x, y, x + 134, y + 110), ("scare", number)))
        still = key in view["still"]
        c.hud((x, y + 128, x + 134, y + 156), tr("Quieto") if still else tr("Congelar"), ("still", key), still, 16)
    c.hud((470, 450, 700, 490), tr("Congelar a todos"), ("still_all",), view["freeze"], 20)
    c.hud((716, 450, 950, 490), tr("Alejar a todos"), ("away", None), size=20)
    c.pixel((28, 468), tr("Las cámaras del 1 al 7 son las del propio juego."), 16, GRAY, width=380)
    c.hud((400, 556, 600, 600), tr("Volver"), ("section", "main"))
    c.pixel((28, 578), tr(view["message"]), 18, ON, width=360)
    c.draw.rectangle((8, 8, c.image.width - 9, c.image.height - 9), outline=GREEN, width=3)


def _game(c: Page, view: dict) -> None:
    c.cover("bg_desktop", .8)
    c.pixel((28, 36), tr("Partida"), 34, GREEN)
    hard, star = view["unlocked"]
    c.pixel((60, 110), tr("Modo difícil: ") + (tr("desbloqueado") if hard else tr("bloqueado")), 24, WHITE if hard else GRAY)
    c.pixel((60, 150), tr("Estrella: ") + (tr("desbloqueada") if star else tr("bloqueada")), 24, WHITE if star else GRAY)
    c.hud((60, 200, 420, 250), tr("Desbloquear todo"), ("unlock",), size=22)
    c.pixel((60, 286), tr("Hace una copia de tu partida antes de tocarla."), 18, GRAY, width=880)
    c.hud((400, 556, 600, 600), tr("Volver"), ("section", "main"))
    c.pixel((28, 578), tr(view["message"]), 18, ON, width=360)
    c.draw.rectangle((8, 8, c.image.width - 9, c.image.height - 9), outline=GREEN, width=3)


def _keys(c: Page, view: dict) -> None:
    c.draw.rectangle((0, 0, c.image.width, c.image.height), fill=RED)
    c.pixel((40, 44), "A fatal error has occurred...", 30)
    c.pixel((40, 88), tr("Elige una acción y pulsa F5-F7, F9-F12 o un número del teclado numérico."), 18, width=920)
    c.pixel((40, 114), tr("Clic derecho: quitar la tecla."), 18)
    for i, (key, label) in enumerate(view["bindable"]):
        y = 146 + i * 46
        waiting = view["waiting"] == key
        bound = tr("pulsa una tecla...") if waiting else view["keys"].get(key) or "---"
        lit = waiting or c.hover == ("bind", key)
        c.pixel((60, y + 18), tr(label), 24, ON if lit else WHITE, width=480)
        c.pixel((600, y + 18), bound, 24, ON if waiting else WHITE, width=340)
        c.hits.append(((50, y, 560, y + 38), ("bind", key)))
    c.hud((400, 556, 600, 600), tr("Volver"), ("section", "main"))


PAGES = {"main": _main, "cams": _cams, "game": _game, "keys": _keys}


def render(view: dict) -> tuple[Image.Image, list]:
    c = Page(view.get("hover"))
    PAGES.get(view.get("section"), _main)(c, view)
    shift = 0 if view.get("section", "main") == "main" else 400
    for x, mark, action in ((418, "-", ("zoom", -0.1)), (460, "+", ("zoom", 0.1)),
                            (502, "_", ("min",)), (544, "X", ("close",))):
        c.hud((x + shift, 12, x + 36 + shift, 46), mark, action, size=18)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DIM, width=2)
    return c.image, c.hits


def pill(view: dict) -> Image.Image:
    c = Page(view.get("hover"), (210, 46), art=False)
    c.draw.rectangle((0, 0, 209, 45), fill=(92, 92, 92) if view.get("hover") else BOX, outline=WHITE, width=3)
    c.pixel((105, 23), "TRAINER", 24, anchor="mm")
    return c.image
