from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

import ailevels
import ps_art
from i18n import tr
from roster import MAIN

SIZE = (980, 660)
MAIN_X, MAIN_R = 12, 756
SIDE_X, SIDE_R = 768, 968

BLACK, WHITE, GRAY, DIM = (0, 0, 0), (255, 255, 255), (158, 166, 184), (78, 86, 104)
GRID, NAVY, NAVY_LIT, LINE = (14, 30, 66), (10, 40, 92), (30, 74, 152), (168, 190, 232)
GREEN, GREEN_LIT, GOLD = (38, 118, 30), (62, 160, 44), (255, 211, 77)

TABS = (("ia", "Personajes"), ("noche", "Noche"), ("secretos", "Secretos"), ("sustos", "Sustos"), ("extras", "Extras"))
SECRETS = ("Shadow Bonnie", "Plushtrap", "N. Chica", "Bonnet", "Minireenas", "Lolbit", "Dee Dee", "XOR")
DEBUG_KEYS = (("R", "Shadow Bonnie"), ("P", "Plushtrap"), ("N", "N. Chica"), ("B", "Bonnet"), ("M", "Minireenas"),
              ("L", "Lolbit"), ("X", "XOR"), ("C+S", "Dee Dee"), ("-", "gasta energía"), ("Tab", "sin perspectiva"),
              ("C+D+Num+", "pasar noche"))
SOUND_ROWS = 17
ALIAS = {"Marionette": "The Marionette (Puppet)", "Nightmare BB": "Nightmare Balloon Boy"}


PORTRAITS = (78, 73, 80, 81, 85, 84, 87, 89, 91, 93, 134, 133, 112, 111, 9, 31, 10, 43, 8, 74, 16, 12, 15, 13, 23,
             25, 107, 110, 30, 104, 109, 17, 34, 46, 69, 70, 99, 36, 37, 38, 40, 41, 105, 108, 106, 21, 103, 102, 128, 127)
_art: dict[int, Image.Image] = {}


def load_portraits(exe: Path | None) -> bool:
    folder = Path(os.environ.get("APPDATA", ".")) / "FnafLauncher" / "ucn_art"
    images = ps_art.load(exe, folder, dict(enumerate(PORTRAITS)))
    _art.clear()
    for card, image in images.items():
        flat = Image.new("RGBA", image.size, (0, 0, 0, 255))
        flat.alpha_composite(image)
        _art[card] = flat.convert("RGB")
    portrait.cache_clear()
    return len(_art) == len(PORTRAITS)


def card_of(name: str) -> int | None:
    name = ALIAS.get(name, name)
    for i, full in enumerate(MAIN):
        if full == name or full.split(" (")[0] == name:
            return i
    return None


@lru_cache(maxsize=256)
def portrait(card: int, width: int, height: int, lit: bool) -> Image.Image | None:
    image = _art.get(card)
    if image is None:
        return None
    scale = max(width / image.width, height / image.height)
    image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    left, top = (image.width - width) // 2, (image.height - height) // 2
    image = image.crop((left, top, left + width, top + height))
    return image if lit else ImageEnhance.Brightness(image).enhance(0.42)


@lru_cache(maxsize=64)
def font(size: int, plain: bool = False):
    for name in (("arial.ttf",) if plain else ("consolab.ttf", "lucon.ttf", "courbd.ttf")):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def up(text: str) -> str:
    return tr(text).upper()


def wrap(text: str, width: float, size: int, plain: bool = False) -> list[str]:
    words, lines = text.split(), [""]
    for word in words:
        candidate = f"{lines[-1]} {word}".strip()
        if lines[-1] and font(size, plain).getlength(candidate) > width:
            lines.append(word)
        else:
            lines[-1] = candidate
    return lines


class Canvas:
    def __init__(self, hover):
        self.image = Image.new("RGB", SIZE, BLACK)
        self.draw = ImageDraw.Draw(self.image)
        self.hover = hover
        self.hits: list[tuple[tuple[int, int, int, int], tuple]] = []
        for x in range(20, SIZE[0], 70):
            self.draw.line((x, 0, x, SIZE[1]), fill=GRID)
        for y in range(34, SIZE[1], 70):
            self.draw.line((0, y, SIZE[0], y), fill=GRID)

    def text(self, xy, text: str, size: int, color=WHITE, anchor: str = "mm", plain: bool = False) -> None:
        self.draw.text(xy, text, font=font(size, plain), fill=color, anchor=anchor)

    def label(self, box, text: str, size: int, color=WHITE) -> None:
        x0, y0, x1, y1 = box
        while True:
            lines = wrap(text, x1 - x0 - 10, size)
            wide = max(font(size).getlength(line) for line in lines)
            if size <= 9 or (wide <= x1 - x0 - 8 and len(lines) * size <= y1 - y0):
                break
            size -= 1
        top = (y0 + y1) / 2 - (len(lines) - 1) * (size + 1) / 2
        for i, line in enumerate(lines):
            self.text(((x0 + x1) / 2, top + i * (size + 1)), line, size, color)

    def panel(self, box, title: str = "") -> None:
        self.draw.rectangle(box, fill=BLACK, outline=DIM, width=2)
        if title:
            self.text((box[0] + 12, box[1] + 15), title, 17, WHITE, "lm")

    def button(self, box, text: str, action, style: str = "blue", size: int = 17, on: bool = False) -> None:
        lit = action == self.hover
        fill, edge, width, color = NAVY_LIT if lit or on else NAVY, LINE, 2, WHITE
        if style == "box":
            fill, edge, width = (45, 48, 58) if lit else BLACK, WHITE, 3
            if on:
                fill, color = WHITE, BLACK
        elif style == "green":
            fill, edge, width = GREEN_LIT if lit else GREEN, WHITE, 3
        self.draw.rectangle(box, fill=fill, outline=WHITE if on and style == "blue" else edge, width=width)
        self.label(box, text, size, color)
        self.hits.append((box, action))

    def check(self, x: int, y: int, on: bool, action, text: str, size: int = 15, side: int = 26) -> None:
        box = (x, y, x + side, y + side)
        lit = action == self.hover
        self.draw.rectangle(box, fill=GREEN_LIT if on else (30, 34, 42) if lit else BLACK, outline=WHITE, width=3)
        if on:
            self.draw.line((x + side * .2, y + side * .52, x + side * .42, y + side * .75, x + side * .82,
                            y + side * .25), fill=WHITE, width=4)
        self.text((x + side + 10, y + side / 2), text, size, WHITE, "lm")
        self.hits.append(((x, y, x + side + 12 + int(font(size).getlength(text)), y + side), action))


def _ia(c: Canvas, view: dict) -> None:
    levels = view["levels"]
    width, height, gap = 70, 90, 4
    for i in range(ailevels.COUNT):
        x = MAIN_X + (i % 10) * (width + gap)
        y = 40 + (i // 10) * (height + gap)
        box = (x, y, x + width, y + height)
        level = None if levels is None else levels[i]
        picture = portrait(i, width, height, bool(level) or ("card", i) == c.hover)
        if picture is None:
            c.label(box, MAIN[i].split(" (")[0], 11, GRAY)
        else:
            c.image.paste(picture, (x, y))
        c.draw.rectangle(box, outline=WHITE if ("card", i) == c.hover else LINE if level else DIM,
                         width=3 if ("card", i) == c.hover else 1)
        c.draw.text((x + width - 4, y + height - 2), "-" if level is None else str(level),
                    font=font(22 if (level or 0) < 100 else 19), fill=WHITE if level else GRAY, anchor="rd",
                    stroke_width=3, stroke_fill=BLACK)
        c.hits.append((box, ("card", i)))
    for k, level in enumerate((0, 5, 10, 20)):
        x = MAIN_X + k * 112
        c.button((x, 514, x + 104, 558), f"{up('Todos')} {level}", ("set", level), "box", 17)
    c.button((466, 514, 608, 558), up("Guardar alineación"), ("save",), size=14)
    c.button((614, 514, MAIN_R, 558), up("Cargar alineación"), ("load",), size=14)

    c.text((MAIN_X, 582), up("Nivel libre"), 14, WHITE, "lm")
    x = MAIN_X + 122
    for delta in (-100, -10, -1):
        c.button((x, 566, x + 48, 598), f"{delta:+}", ("brush", delta), "box", 14)
        x += 52
    c.text((x + 28, 582), str(view["brush"]), 22, GOLD)
    x += 60
    for delta in (1, 10, 100):
        c.button((x, 566, x + 48, 598), f"{delta:+}", ("brush", delta), "box", 14)
        x += 52
    c.button((x + 8, 566, MAIN_R, 598), f"{up('Todos')} {view['brush']}", ("brush_all",), size=15)
    c.check(MAIN_X, 604, view["brush_mode"], ("brush_mode",), tr("Clic en un retrato le pone el nivel libre"), 13, 22)
    c.text((MAIN_R, 615), tr("clic +1 · derecho -1 · rueda ±5"), 12, GRAY, "rm", True)


def _noche(c: Canvas, view: dict) -> None:
    cards = (("energy", "Energía infinita", "La batería deja de bajar.  [F1]"),
             ("debug", "Debug de Scott", "Teclas de prueba que el juego trae apagadas."),
             ("demo", "Versión demo", "Con más de 2000 puntos, GO no empieza la noche."))
    for k, (key, title, hint) in enumerate(cards):
        x = MAIN_X + k * 250
        box = (x, 40, x + 244, 176)
        on = view[key]
        c.draw.rectangle(box, fill=(12, 34, 14) if on else NAVY if ("toggle", key) == c.hover else BLACK,
                         outline=WHITE if on else DIM, width=3)
        c.label((x + 6, 48, x + 238, 88), up(title), 18)
        for i, line in enumerate(wrap(tr(hint), 224, 13, True)[:2]):
            c.text((x + 122, 102 + i * 16), line, 13, GRAY, plain=True)
        c.check(x + 106, 138, on, ("toggle", key), "", side=30)
        c.hits.append((box, ("toggle", key)))

    c.panel((MAIN_X, 188, 372, 330), up("Temperatura"))
    c.text((192, 234), f"{view['temp']}°", 44, GOLD)
    for k, delta in enumerate((-10, -1, 1, 10)):
        x = MAIN_X + 14 + k * 85
        c.button((x, 262, x + 77, 294), f"{delta:+}", ("temp", delta), "box", 16)
    c.check(MAIN_X + 14, 300, view["frozen"], ("freeze",), tr("Congelar"), 14, 22)

    c.panel((384, 188, MAIN_R, 330), "FAZ-COINS")
    c.button((398, 224, 566, 312), "+100\n[F4]" if False else "+100  [F4]", ("coins", 100), "box", 20)
    c.button((576, 224, 742, 312), "+1000", ("coins", 1000), "box", 24)

    c.button((MAIN_X, 344, 372, 396), up("Reiniciar noche"), ("restart",), size=19)
    c.button((384, 344, MAIN_R, 396), up("Volver al selector"), ("selector",), size=19)

    if view["debug"]:
        c.panel((MAIN_X, 410, MAIN_R, 590), up("Teclas del debug (en la noche)"))
        for i, (key, what) in enumerate(DEBUG_KEYS):
            x, y = MAIN_X + 16 + (i // 6) * 370, 444 + (i % 6) * 24
            c.text((x, y), key, 14, GOLD, "lm")
            c.text((x + 90, y), tr(what), 14, WHITE, "lm")


def _secretos(c: Canvas, view: dict) -> None:
    c.text((MAIN_X, 48), up("Secretos (durante una noche)"), 17, WHITE, "lm")
    for i, name in enumerate(SECRETS):
        x, y = MAIN_X + (i % 4) * 187, 64 + (i // 4) * 62
        c.button((x, y, x + 181, y + 54), name.upper(), ("secret", name), size=16)
    c.check(MAIN_X, 192, view["points"], ("points",), tr("Los secretos dan puntos (+100, una vez por noche)"), 14, 24)

    rows = (("Oficina", [(name, ("office", name)) for name in ailevels.OFFICES], 236),
            ("FNaF World", [(name, ("critter", name)) for name in ailevels.CRITTERS], 326),
            ("La cara", [(name, ("face", name)) for name in ailevels.FACES]
             + [("En el game over", ("face_over",))], 416))
    for title, items, y in rows:
        c.text((MAIN_X, y + 8), up(title), 17, WHITE, "lm")
        width = (MAIN_R - MAIN_X - (len(items) - 1) * 8) // len(items)
        for k, (name, action) in enumerate(items):
            x = MAIN_X + k * (width + 8)
            c.button((x, y + 24, x + width, y + 76), up(name), action, "box", 15)
    c.text((MAIN_X, 510), tr("La cara: en la noche, tenue y fugaz como en el juego. Game over te mata."), 13, GRAY,
           "lm", True)


def _sustos(c: Canvas, view: dict) -> None:
    width, height, gap = 79, 100, 4
    order = sorted(ailevels.JUMPSCARES.items(), key=lambda item: item[1])
    for i, (number, who) in enumerate(order):
        x = MAIN_X + (i % 9) * (width + gap)
        y = 40 + (i // 9) * (height + gap)
        box = (x, y, x + width, y + height)
        lit = ("scare", number) == c.hover or view["playing"] == number
        card = card_of(who)
        picture = None if card is None else portrait(card, width, 72, True)
        c.draw.rectangle(box, fill=BLACK)
        if picture is None:
            c.text((x + width / 2, y + 36), "?", 40, WHITE if lit else GRAY)
        else:
            c.image.paste(picture if lit else ImageEnhance.Brightness(picture).enhance(0.72), (x, y))
        c.label((x, y + 74, x + width, y + height), who, 11)
        c.draw.rectangle(box, outline=GOLD if view["playing"] == number else WHITE if lit else DIM,
                         width=3 if lit else 1)
        c.hits.append((box, ("scare", number)))
    c.check(MAIN_X, 574, view["watch"], ("watch",), tr("Solo ver (sin game over: vuelve al selector)"), 15, 28)


def _extras(c: Canvas, view: dict) -> None:
    c.text((MAIN_X, 48), up("Cinemáticas"), 17, WHITE, "lm")
    for i, (title, screen) in enumerate(ailevels.SCENES):
        y = 64 + i * 54
        c.button((MAIN_X, y, 352, y + 46), up(title), ("scene", screen, title), size=15)

    c.panel((366, 38, MAIN_R, 630), up("Sonidos del juego"))
    names = view["sounds"]
    if names is None:
        c.text((561, 200), tr("No se pudo leer la lista de sonidos."), 14, GRAY, plain=True)
        return
    top = view["sound_top"]
    for row, name in enumerate(names[top:top + SOUND_ROWS]):
        i, y = top + row, 66 + row * 26
        box = (374, y, 706, y + 25)
        if i == view["sound_sel"]:
            c.draw.rectangle(box, fill=NAVY_LIT)
        elif ("sound", i) == c.hover:
            c.draw.rectangle(box, fill=(36, 40, 52))
        c.text((382, y + 13), name[:36], 15, WHITE, "lm")
        c.hits.append((box, ("sound", i)))
    c.button((712, 66, 748, 122), "▲", ("scroll", -SOUND_ROWS), "box", 16)
    c.button((712, 450, 748, 506), "▼", ("scroll", SOUND_ROWS), "box", 16)
    c.button((376, 514, 560, 552), "■ STOP", ("stop_sound",), "box", 16)
    c.check(572, 520, view["sound_chain"], ("chain",), tr("Seguidos"), 14, 26)
    c.text((376, 590), tr("Volumen"), 14, GRAY, "lm", True)
    c.button((470, 572, 514, 608), "-", ("volume", -10), "box", 20)
    c.text((560, 590), f"{view['volume']}%", 18, GOLD)
    c.button((606, 572, 650, 608), "+", ("volume", 10), "box", 20)


PAGES = {"ia": _ia, "noche": _noche, "secretos": _secretos, "sustos": _sustos, "extras": _extras}


def primary(view: dict) -> tuple[str, tuple]:
    section = view["section"]
    if section == "ia":
        return up("Al azar"), ("random",)
    if section == "noche":
        return up("Saltar noche") + " [F3]", ("skip",)
    if section == "secretos":
        return up("Los 4 de World"), ("world_all",)
    if section == "sustos":
        return (up("Parar"), ("stop_all",)) if view["watching"] else (up("Ver todos"), ("watch_all",))
    return up("Play"), ("play",)


def render(view: dict) -> tuple[Image.Image, list]:
    c = Canvas(view.get("hover"))
    c.text((MAIN_X, 19), "TRAINER", 22, WHITE, "lm")
    c.text((MAIN_X + 110, 19), up(view["status"]), 13, GOLD if view["in_night"] else GRAY, "lm")
    for x, mark, action in ((SIDE_R - 146, "-", ("zoom", -0.1)), (SIDE_R - 108, "+", ("zoom", 0.1)),
                            (SIDE_R - 70, "_", ("min",)), (SIDE_R - 32, "X", ("close",))):
        c.button((x, 5, x + 32, 31), mark, action, "box", 16)

    PAGES[view["section"]](c, view)

    for i, (key, title) in enumerate(TABS):
        y = 40 + i * 68
        c.button((SIDE_X, y, SIDE_R, y + 60), up(title), ("tab", key), "box", 22, on=view["section"] == key)

    info = view["notice"] or view["message"]
    box = (SIDE_X, 388, SIDE_R, 524)
    if view.get("card_name"):
        c.draw.rectangle(box, fill=NAVY, outline=LINE, width=2)
        c.label((SIDE_X + 4, 392, SIDE_R - 4, 520), view["card_name"], 16)
    elif info:
        c.draw.rectangle(box, fill=NAVY if view["notice"] else BLACK, outline=LINE, width=2)
        lines = [line for part in tr(info).split("\n") for line in wrap(part, SIDE_R - SIDE_X - 16, 15, True)]
        for i, line in enumerate(lines[:7]):
            c.text(((SIDE_X + SIDE_R) / 2, 456 - (min(len(lines), 7) - 1) * 9 + i * 18), line, 15, plain=True)

    text, action = primary(view)
    c.button((SIDE_X, 536, SIDE_R, 644), text, action, "green", 34)
    return c.image, c.hits


def pill(view: dict) -> Image.Image:
    notice = view["notice"]
    lines = [line for part in tr(notice).split("\n") for line in wrap(part, 196, 14, True)] if notice else []
    image = Image.new("RGB", (210, 48 + (len(lines) * 18 + 10 if lines else 0)), BLACK)
    draw = ImageDraw.Draw(image)
    draw.rectangle((2, 2, 207, 45), fill=(45, 48, 58) if view.get("hover") else BLACK, outline=WHITE, width=3)
    draw.text((105, 24), "TRAINER", font=font(22), fill=GREEN_LIT if view["energy"] else WHITE, anchor="mm")
    if lines:
        draw.rectangle((2, 49, 207, image.height - 3), fill=NAVY, outline=LINE, width=2)
        for i, line in enumerate(lines):
            draw.text((105, 62 + i * 18), line, font=font(14, True), fill=WHITE, anchor="mm")
    return image


def hit(hits, x: float, y: float):
    for (x0, y0, x1, y1), action in reversed(hits):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return action
    return None
