from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

from candy2_screen import hit
import lore
import os
import textwrap
from flumpty_screen import ring
from i18n import tr

SIZE = (900, 640)
SOUND_ROWS = 12
AI_NAMES = ("Rat", "Cat", "Puppet")
CHALLENGES = ("Linterna pequeña", "Oscuridad al dormir", "Sin música")
BLACK, RED, DARK_RED, TAN, GRAY, ON = (4, 0, 2), (192, 0, 62), (90, 8, 36), (214, 148, 104), (150, 104, 118), (150, 255, 120)


@lru_cache(maxsize=32)
def font(size: int):
    for name in ("cambria.ttc", "georgia.ttf", "times.ttf", "arial.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


_art: Image.Image | None = None


_cards: dict[str, Image.Image] = {}


def set_art(image: Image.Image | dict | None) -> None:
    global _art
    images = image if isinstance(image, dict) else {"menu": image}
    _art = images.get("menu")
    _cards.clear()
    _cards.update({k: v for k, v in images.items() if k != "menu" and v is not None})
    _background.cache_clear()
    _portrait.cache_clear()
    _mini.cache_clear()
    _photo.cache_clear()


@lru_cache(maxsize=8)
def _portrait(name: str, size: tuple) -> Image.Image | None:
    art = _cards.get(name)
    if art is None:
        return None
    art = art.convert("RGB")
    k = max(size[0] / art.width, size[1] / art.height)
    art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
    left, top = (art.width - size[0]) // 2, max(0, (art.height - size[1]) // 3)
    return art.crop((left, top, left + size[0], top + size[1]))


PHOTOS = Path(os.environ.get("APPDATA", ".")) / "FnafLauncher" / "minijuegos" / "candy3"


@lru_cache(maxsize=16)
def _photo(name: str, size: tuple) -> Image.Image | None:
    try:
        art = Image.open(PHOTOS / f"{name}.png").convert("RGB")
    except (OSError, ValueError):
        return None
    k = max(size[0] / art.width, size[1] / art.height)
    art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
    left, top = (art.width - size[0]) // 2, (art.height - size[1]) // 2
    return art.crop((left, top, left + size[0], top + size[1]))


@lru_cache(maxsize=16)
def _mini(name: str, size: tuple) -> Image.Image | None:
    photo = _photo(name, size)
    if photo is not None:
        return photo
    art = _cards.get(name)
    if art is None:
        return None
    art = art.convert("RGBA")
    k = min(size[0] / art.width, size[1] / art.height)
    k = max(1, int(k)) if k >= 1 else k
    art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.NEAREST if k >= 1 else Image.LANCZOS)
    card = Image.new("RGB", size, BLACK)
    card.paste(art, ((size[0] - art.width) // 2, (size[1] - art.height) // 2), art)
    return card


@lru_cache(maxsize=2)
def _background(title_on: bool = True) -> Image.Image:
    image = Image.new("RGB", SIZE, BLACK)
    if _art is not None:
        art = _art.convert("RGBA").resize((round(_art.width * SIZE[1] / _art.height), SIZE[1]), Image.LANCZOS)
        layer = Image.new("RGBA", SIZE, (*BLACK, 255))
        layer.paste(art, (SIZE[0] - art.width, 0), art)
        image = layer.convert("RGB")
    if not title_on:
        return image
    number, title = Image.new("L", SIZE, 0), Image.new("L", SIZE, 0)
    ImageDraw.Draw(number).text((150, 112), "3", font=font(270), fill=255, anchor="mm")
    t = ImageDraw.Draw(title)
    for i, word in enumerate(("Five", "Nights", "at", "Candy's")):
        t.text((38, 50 + i * 40), word, font=font(40), fill=255, anchor="lm")
    image.paste(RED, (0, 0), ImageChops.difference(number, title))
    return image


class Canvas:
    def __init__(self, hover, image):
        self.image, self.draw, self.hover, self.hits = image, ImageDraw.Draw(image), hover, []

    def text(self, xy, text: str, size: int, color=RED, anchor="lm", width: int = 0) -> None:
        while width and size > 11 and font(size).getlength(text) > width:
            size -= 1
        self.draw.text(xy, text, font=font(size), fill=color, anchor=anchor)

    def option(self, box, text: str, action, on: bool = False, size: int = 30) -> None:
        x0, y0, x1, y1 = box
        color = ON if on else TAN if action == self.hover else RED
        self.text((x0, (y0 + y1) / 2), ("> " if on else "") + text, size, color, width=x1 - x0)
        self.hits.append((box, action))

    def chip(self, box, text: str, action, size: int = 30) -> None:
        lit = action == self.hover
        self.draw.rectangle(box, fill=BLACK, outline=TAN if lit else DARK_RED, width=2)
        self.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, TAN if lit else RED, "mm",
                  box[2] - box[0] - 8)
        self.hits.append((box, action))


def _header(c: Canvas, title: str) -> None:
    c.text((40, 44), title, 40, RED)


def _back(c: Canvas) -> None:
    c.option((40, 566, 200, 598), tr("Volver"), ("section", "main"), size=24)


def _custom(c: Canvas, view: dict) -> None:
    _header(c, tr("IA y retos"))
    for i, (name, art) in enumerate(zip(AI_NAMES, ("rat", "cat", "puppet"))):
        x, y = 40 + i * 196, 84
        card = _portrait(art, (176, 168))
        if card is not None:
            c.image.paste(card, (x, y))
            c.draw = ImageDraw.Draw(c.image)
        c.draw.rectangle((x, y, x + 176, y + 168), outline=RED, width=2)
        c.text((x + 88, y + 186), name, 26, TAN, "mm")
        c.chip((x, y + 206, x + 44, y + 244), "-", ("level", i, -1), 26)
        c.text((x + 88, y + 225), str(view["levels"][i]), 30, TAN, "mm")
        c.chip((x + 132, y + 206, x + 176, y + 244), "+", ("level", i, 1), 26)
    c.chip((640, 84, 720, 126), "0", ("preset", 0), 24)
    c.chip((640, 138, 720, 180), "20", ("preset", 20), 24)
    c.text((640, 200), tr("Todos a"), 17, GRAY)
    c.text((40, 344), tr("Puppet solo sale si Rat y Cat están en 0."), 18, GRAY, width=620)
    for i, label in enumerate(CHALLENGES):
        y = 368 + i * 36
        c.option((40, y, 420, y + 34), tr(label), ("mod", i), view["mods"][i], 26)
    c.option((40, 484, 480, 522), tr("Empezar noche personalizada"), ("custom",), size=30)
    c.option((40, 526, 480, 562), tr("Aplicar a la noche en marcha"), ("apply",), size=26)


def _extras(c: Canvas, view: dict) -> None:
    _header(c, "Extras")
    c.option((40, 88, 480, 130), tr("Desbloquear todo"), ("unlock",), size=32)
    c.text((40, 146), tr("Antes guarda una copia de tu partida."), 17, GRAY)
    c.text((40, 190), tr("Ir a"), 22, GRAY)
    for i, (label, screen) in enumerate(view["screens"]):
        y = 214 + i * 38
        c.option((40, y, 400, y + 36), tr(label), ("screen", screen), size=26)
    c.text((450, 96), tr("Lore"), 22, GRAY)
    y = 126
    for line in lore.LORE["candy3"][1]:
        for part in textwrap.wrap(tr(line), 44):
            c.text((450, y), part, 17, TAN)
            y += 22
        y += 10


def _sounds(c: Canvas, view: dict) -> None:
    _header(c, tr("Sonidos"))
    names = view["sounds"]
    if names is None:
        c.text((40, 110), tr("No se pudo leer la lista de sonidos."), 20, GRAY)
        return
    top = view["sound_top"]
    for row, name in enumerate(names[top:top + SOUND_ROWS]):
        i, y = top + row, 84 + row * 37
        c.option((40, y, 500, y + 35), name, ("sound", i), i == view["sound_sel"], 22)
    c.chip((520, 84, 570, 140), "▲", ("scroll", -SOUND_ROWS), 24)
    c.chip((520, 466, 570, 522), "▼", ("scroll", SOUND_ROWS), 24)
    c.option((220, 566, 320, 598), tr("Parar"), ("stop_sound",), size=24)
    c.option((330, 566, 470, 598), tr("Seguidos"), ("chain",), view["sound_chain"], 24)
    c.chip((600, 562, 646, 600), "-", ("volume", -10), 24)
    c.text((700, 581), f"{view['volume']}%", 22, TAN, "mm")
    c.chip((754, 562, 800, 600), "+", ("volume", 10), 24)


def _minigames(c: Canvas, view: dict) -> None:
    _header(c, tr("Minijuegos"))
    for i, (key, title, action, caption) in enumerate(view["minigames"]):
        x, y = 40 + (i % 4) * 205, 80 + (i // 4) * 150
        box = (x, y, x + 195, y + 140)
        lit = c.hover == action
        c.draw.rectangle(box, fill=BLACK, outline=TAN if lit else DARK_RED, width=3 if lit else 2)
        picture = _mini(key, (187, 92))
        if picture is not None:
            c.image.paste(picture, (x + 4, y + 4))
        c.text((x + 97, y + 106), tr(title), 18, TAN if lit else RED, "mm", 185)
        c.text((x + 97, y + 126), tr(caption), 13, GRAY, "mm", 187)
        c.hits.append((box, action))
    c.text((40, 545), tr("Antes de saltar guarda una copia de tu partida."), 17, GRAY)


def _story(c: Canvas, view: dict) -> None:
    _header(c, tr("Historia"))
    for i, (title, row) in enumerate(view["story"]):
        y = 84 + i * 64
        c.text((40, y + 8), tr(title), 19, GRAY, width=460)
        x = 40
        for label, screen, night in row:
            wide = 48 if len(label) < 3 else 26 + 13 * len(label)
            c.chip((x, y + 20, x + wide, y + 56), label, ("story", screen, night), 23)
            x += wide + 8
    c.text((40, 545), tr("Antes de saltar guarda una copia de tu partida."), 17, GRAY)


PAGES = {"custom": _custom, "minigames": _minigames, "extras": _extras, "sounds": _sounds, "story": _story}


def _live(c: Canvas, live: dict) -> None:
    c.draw.rectangle((460, 270, 860, 440), fill=(10, 0, 0), outline=DARK_RED, width=2)
    c.text((660, 292), tr("Ahora mismo"), 22, TAN, "mm")
    for i, (name, (phase, side, active)) in enumerate(live.items()):
        y = 332 + i * 36
        badge = ring(_cards.get(name.lower()), RED if active else DARK_RED, 28, name)
        c.image.paste(badge, (472, y - 14), badge)
        c.draw = ImageDraw.Draw(c.image)
        text = f"{name}: {tr(phase)}" if not phase.startswith("fase") else f"{name}: {phase}"
        c.text((504, y), text + (f" ({tr(side)})" if side else ""), 19, TAN if active else GRAY, "lm", 340)


def render(view: dict) -> tuple[Image.Image, list]:
    section = view.get("section", "main")
    background = _background(section == "main" and not view.get("keys_page")).copy()
    if section != "main":
        background = Image.blend(Image.new("RGB", SIZE, BLACK), background, 0.3)
    c = Canvas(view.get("hover"), background)
    for x, mark, action in ((736, "-", ("zoom", -0.1)), (772, "+", ("zoom", 0.1)),
                            (808, "_", ("min",)), (844, "X", ("close",))):
        c.chip((x, 12, x + 32, 42), mark, action, 22)
    if section != "main":
        PAGES[section](c, view)
        _back(c)
    elif view["keys_page"]:
        c.text((300, 70), tr("Elige una acción y pulsa F5-F7, F9-F12 o un número del teclado numérico."), 18, GRAY, width=560)
        c.text((300, 96), tr("Clic derecho: quitar la tecla."), 18, GRAY)
        for i, (key, label) in enumerate(view["actions"]):
            y = 240 + i * 48
            waiting = view["waiting"] == key
            bound = tr("pulsa una tecla...") if waiting else view["keys"].get(key) or "—"
            c.option((40, y, 400, y + 44), tr(label), ("bind", key), waiting)
            c.text((430, y + 22), bound, 28, ON if waiting else TAN, width=180)
        c.option((40, 544, 300, 584), tr("Volver"), ("page",))
    else:
        c.text((40, 246), tr("Ir a la noche"), 22, GRAY)
        x = 40
        for night, label in view["nights"]:
            wide = 42 if night < 7 else 96
            c.chip((x, 266, x + wide, 312), label, ("night", night), 26)
            x += wide + 8
        for i, (key, label) in enumerate(view["actions"]):
            y = 326 + i * 34
            text = tr(label) + (f"  [{view['keys'][key]}]" if view["keys"].get(key) else "")
            c.option((40, y, 400, y + 36), text, ("do", key),
                     (key == "stop" and view["stop_clock"]) or (key == "freeze" and view["freeze"]), size=27)
        c.option((40, 532, 400, 566), tr("Desbloquear todo"), ("unlock",), size=27)
        x = 40
        for label, action, wide in ((tr("IA y retos"), ("section", "custom"), 112), (tr("Historia"), ("section", "story"), 96),
                                    (tr("Minijuegos"), ("section", "minigames"), 120),
                                    ("Extras", ("section", "extras"), 76), (tr("Sonidos"), ("section", "sounds"), 92),
                                    (tr("Teclas"), ("page",), 74)):
            c.chip((x, 568, x + wide, 600), label, action, 21)
            x += wide + 8
        if view.get("live"):
            _live(c, view["live"])
    c.text((450, 614), tr(view["message"]), 19, TAN, "mm", 860)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DARK_RED, width=2)
    return c.image, c.hits


def pill(view: dict) -> Image.Image:
    c = Canvas(view.get("hover"), Image.new("RGB", (210, 46), BLACK))
    c.text((105, 23), "TRAINER", 26, TAN if view.get("hover") else RED, "mm")
    c.draw.rectangle((0, 0, 209, 45), outline=TAN if view.get("hover") else RED, width=2)
    return c.image
