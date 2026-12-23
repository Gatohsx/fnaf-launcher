from __future__ import annotations

import textwrap
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from candy2_screen import hit
from flumpty_screen import ring
from i18n import tr

SIZE = (900, 640)
SOUND_ROWS = 12
AI_NAMES = ("Candy", "Cindy", "Chester", "Penguin", "Blank", "Old Candy", "Rat")
BLACK, CREAM, DIM, GRAY, ON, LIT = (6, 8, 18), (232, 214, 160), (74, 70, 100), (128, 124, 150), (150, 255, 120), (255, 244, 200)


@lru_cache(maxsize=32)
def font(size: int):
    for name in ("lucon.ttf", "cour.ttf", "consola.ttf", "arial.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


_art: Image.Image | None = None


_cards: dict[str, Image.Image] = {}
MAP_ORIGIN = (874, 87)
TAG = (48, 32)
PORTRAITS = {"Candy": "candy", "Cindy": "cindy", "Old Candy": "old"}


def set_art(image: Image.Image | dict | None) -> None:
    global _art
    images = image if isinstance(image, dict) else {"menu": image}
    _art = images.get("menu")
    _cards.clear()
    _cards.update({k: v for k, v in images.items() if k != "menu" and v is not None})
    _background.cache_clear()
    _portrait.cache_clear()
    _poster.cache_clear()


@lru_cache(maxsize=8)
def _portrait(name: str, size: tuple) -> Image.Image | None:
    art = _cards.get(name)
    if art is None:
        return None
    art = art.convert("RGB")
    k = max(size[0] / art.width, size[1] / art.height)
    art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
    left, top = (art.width - size[0]) // 2, (art.height - size[1]) // 2
    return art.crop((left, top, left + size[0], top + size[1]))


@lru_cache(maxsize=1)
def _poster() -> Image.Image | None:
    art = _portrait("wanted", SIZE)
    return Image.blend(Image.new("RGB", SIZE, BLACK), art, .38) if art is not None else None


@lru_cache(maxsize=2)
def _background(dim: bool = False) -> Image.Image:
    rng = np.random.default_rng(11)
    w, h = SIZE
    yy, xx = np.mgrid[0:h, 0:w]
    glow = 1.0 - np.clip(np.hypot((xx - w * .8) / w, (yy - h * .5) / h) * 1.5, 0, 1)
    base = 5 + 12 * glow + rng.normal(0, 2.2, (h, w))
    rgb = np.stack([base * .8, base * .9, base * 1.5 + 3], axis=-1)
    image = Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))
    if _art is not None:
        art = _art.convert("RGBA")
        art = art.resize((round(art.width * h / art.height), h), Image.LANCZOS)
        layer = image.convert("RGBA")
        layer.alpha_composite(art, (w - art.width, 0))
        image = layer.convert("RGB")
    return Image.blend(Image.new("RGB", SIZE, BLACK), image, 0.35) if dim else image


class Canvas:
    def __init__(self, hover, image):
        self.image, self.draw, self.hover, self.hits = image, ImageDraw.Draw(image), hover, []

    def text(self, xy, text: str, size: int, color=CREAM, anchor="lm", width: int = 0) -> None:
        while width and size > 11 and font(size).getlength(text) > width:
            size -= 1
        self.draw.text(xy, text, font=font(size), fill=color, anchor=anchor)

    def option(self, box, text: str, action, on: bool = False, size: int = 26) -> None:
        x0, y0, x1, y1 = box
        color = ON if on else LIT if action == self.hover else CREAM
        self.text((x0, (y0 + y1) / 2), ("> " if on or action == self.hover else "  ") + text, size, color, width=x1 - x0)
        self.hits.append((box, action))

    def chip(self, box, text: str, action, size: int = 26) -> None:
        lit = action == self.hover
        self.draw.rectangle(box, fill=BLACK, outline=LIT if lit else DIM, width=2)
        self.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, LIT if lit else CREAM, "mm",
                  box[2] - box[0] - 8)
        self.hits.append((box, action))


def _header(c: Canvas, title: str) -> None:
    c.text((40, 44), title, 36, LIT)


def _back(c: Canvas) -> None:
    c.option((40, 566, 240, 598), tr("Volver"), ("section", "main"), size=24)


def _custom(c: Canvas, view: dict) -> None:
    _header(c, tr("IA de los personajes"))
    for i, name in enumerate(AI_NAMES):
        x, y = 40 + (i % 4) * 168, 76 + (i // 4) * 188
        card = _portrait(PORTRAITS.get(name, ""), (156, 88)) if name in PORTRAITS else None
        if card is not None:
            c.image.paste(card, (x, y))
            c.draw = ImageDraw.Draw(c.image)
        else:
            c.draw.rectangle((x, y, x + 156, y + 88), fill=(10, 12, 24))
            c.text((x + 78, y + 44), "?", 40, DIM, "mm")
        c.draw.rectangle((x, y, x + 156, y + 88), outline=DIM, width=2)
        c.text((x + 78, y + 104), name, 22, CREAM, "mm", 156)
        c.chip((x, y + 120, x + 40, y + 156), "-", ("level", i, -1), 24)
        c.text((x + 78, y + 138), str(view["levels"][i]), 26, LIT, "mm")
        c.chip((x + 116, y + 120, x + 156, y + 156), "+", ("level", i, 1), 24)
    for j, value in enumerate((0, 10, 20)):
        c.chip((560 + j * 88, 264, 640 + j * 88, 308), str(value), ("preset", value), 22)
    c.text((560, 328), tr("Todos a"), 16, GRAY)
    c.text((40, 458), tr("Nivel 0-20. Rueda del ratón: de 5 en 5."), 17, GRAY, width=700)
    c.option((40, 488, 600, 524), tr("Empezar noche personalizada"), ("custom",), size=26)
    c.option((40, 526, 600, 562), tr("Aplicar a la noche en marcha"), ("apply",), size=24)


SECRETS = ("Null: chip Shadow. Para que corra el reloj: cámara 1 con visión nocturna y baja el monitor.",
           "Cámara 11 (doble clic = visión nocturna): Markiplier, Dawko (1.er dibujo del tablón central).",
           "Honk: clic en las narices del póster de Candy y Cindy.",
           "Gato de origami (solo en Null): se esconde en una cámara; el panel dice cuál. Clic = -1 hora.")


def _secrets(c: Canvas, view: dict) -> None:
    c.text((40, 40), tr("Secretos"), 34, LIT)
    y = 96
    for line in SECRETS:
        for part in textwrap.wrap(tr(line), 58) or [""]:
            c.text((40, y), part, 22, CREAM)
            y += 28
        y += 18
    c.text((40, 540), tr("Sacado de las wikis de fans; no los he podido ver en el juego."), 17, GRAY, width=800)


PAGES = {"custom": _custom, "secrets": _secrets}


COLORS = {"Candy": (90, 140, 255), "Cindy": (255, 120, 200), "Chester": (230, 190, 70), "Penguin": (210, 230, 255),
          "Blank": (255, 255, 255), "Old Candy": (120, 130, 200), "Rat": (210, 100, 60)}


def _radar(c: Canvas, data: dict) -> None:
    c.draw.rectangle((500, 90, 880, 400), fill=(4, 4, 12), outline=DIM, width=2)
    cams = data["cams"]
    if cams:
        xs, ys = [p[0] for p in cams.values()], [p[1] for p in cams.values()]
        k = min(300 / max(max(xs) - min(xs), 1), 240 / max(max(ys) - min(ys), 1))
        plan = _cards.get("map")
        if plan is not None:
            box = (487, 163, 801, 525)
            k = min(364 / (box[2] - box[0]), 296 / (box[3] - box[1]))
            scaled = plan.convert("RGBA").crop(box).resize((round((box[2] - box[0]) * k), round((box[3] - box[1]) * k)), Image.LANCZOS)
            px, py = 500 + (380 - scaled.width) // 2, 94 + (302 - scaled.height) // 2
            c.image.paste(scaled, (px, py), scaled)
            c.draw = ImageDraw.Draw(c.image)

        def at(p):
            if plan is None:
                return 540 + (p[0] - min(xs)) * k, 126 + (p[1] - min(ys)) * k
            return px + (p[0] + TAG[0] / 2 - MAP_ORIGIN[0] - box[0]) * k, py + (p[1] + TAG[1] / 2 - MAP_ORIGIN[1] - box[1]) * k
        for n, p in cams.items():
            x, y = at(p)
            c.draw.rectangle((x - 11, y - 7, x + 11, y + 7) if plan else (x - 15, y - 10, x + 15, y + 10),
                             outline=GRAY, fill=(6, 6, 10) if plan else None, width=1 if plan else 2)
            c.text((x, y), str(n), 11 if plan else 14, GRAY, "mm", False)
        seen: dict = {}
        for name, where in data["who"].items():
            if where in cams:
                i = seen[where] = seen.get(where, -1) + 1
                x, y = at(cams[where])
                x, y = x - 12 + (i % 3) * 13, y - 20 - (i // 3) * 15
                badge = ring(_cards.get(PORTRAITS.get(name, "")), COLORS[name], 24, name)
                c.image.paste(badge, (round(x - 12), round(y - 12)), badge)
                c.draw = ImageDraw.Draw(c.image)
    for i, (name, where) in enumerate(data["who"].items()):
        x, y = 504 + (i % 2) * 190, 416 + (i // 2) * 24
        badge = ring(_cards.get(PORTRAITS.get(name, "")), COLORS[name], 20, name)
        c.image.paste(badge, (x - 2, y - 10), badge)
        c.draw = ImageDraw.Draw(c.image)
        label = f"CAM {where}" if isinstance(where, int) else tr("En la puerta") if where else tr("aún no")
        c.text((x + 20, y), f"{name}: {label}", 15, CREAM, "lm", 160)


def render(view: dict) -> tuple[Image.Image, list]:
    section = view.get("section", "main")
    image = (_poster() if section == "secrets" else None) or _background(section != "main" or bool(view.get("keys_page")))
    c = Canvas(view.get("hover"), image.copy())
    for x, mark, action in ((736, "-", ("zoom", -0.1)), (772, "+", ("zoom", 0.1)),
                            (808, "_", ("min",)), (844, "X", ("close",))):
        c.chip((x, 12, x + 32, 42), mark, action, 22)
    if section != "main":
        PAGES[section](c, view)
        _back(c)
    elif view["keys_page"]:
        c.text((40, 70), tr("Elige una acción y pulsa F5-F7, F9-F12 o un número del teclado numérico."), 16, GRAY, width=820)
        c.text((40, 96), tr("Clic derecho: quitar la tecla."), 16, GRAY)
        for i, (key, label) in enumerate(view["actions"]):
            y = 130 + i * 44
            waiting = view["waiting"] == key
            bound = tr("pulsa una tecla...") if waiting else view["keys"].get(key) or "—"
            c.option((40, y, 420, y + 40), tr(label), ("bind", key), waiting, 24)
            c.text((450, y + 20), bound, 24, ON if waiting else LIT, width=200)
        c.option((40, 540, 300, 578), tr("Volver"), ("page",))
    else:
        c.text((40, 52), "Five Nights at Candy's", 30, LIT)
        c.text((40, 84), "REMASTERED", 22, CREAM)
        c.text((40, 124), view.get("status", ""), 20, ON, width=520)
        c.text((40, 156), tr("Ir a la noche"), 20, GRAY)
        x = 40
        for night, label in view["nights"]:
            wide = 44 if night < 7 else 92
            c.chip((x, 176, x + wide, 220), tr(label), ("night", night), 24)
            x += wide + 8
        for i, (key, label) in enumerate(view["actions"]):
            y = 238 + i * 36
            text = tr(label) + (f"  [{view['keys'][key]}]" if view["keys"].get(key) else "")
            on = {"stop": view["stop_clock"], "freeze": view["freeze"], "energy": view["energy"],
                  "mouse": view.get("mouse", True)}.get(key, False)
            c.option((40, y, 480, y + 34), text, ("do", key), on, 25)
        c.option((40, 530, 480, 564), tr("Desbloquear todo"), ("unlock",), size=25)
        x = 40
        for label, action, wide in ((tr("IA de los personajes"), ("section", "custom"), 262), (tr("Teclas"), ("page",), 100),
                                     (tr("Secretos"), ("section", "secrets"), 140)):
            c.chip((x, 572, x + wide, 606), label, action, 21)
            x += wide + 8
        if view.get("radar"):
            _radar(c, view["radar"])
    c.text((450, 624), tr(view["message"]), 17, CREAM, "mm", 860)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DIM, width=2)
    return c.image, c.hits


def pill(view: dict) -> Image.Image:
    c = Canvas(view.get("hover"), Image.new("RGB", (210, 46), BLACK))
    c.text((105, 23), "TRAINER", 24, LIT if view.get("hover") else CREAM, "mm")
    c.draw.rectangle((0, 0, 209, 45), outline=LIT if view.get("hover") else DIM, width=2)
    return c.image
