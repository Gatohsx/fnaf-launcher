from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import candy
import ps_art
import lore
import textwrap
from flumpty_screen import ring
from i18n import tr

SIZE = (900, 640)
BLACK, WHITE, CREAM, GRAY, DIM = (0, 0, 0), (255, 255, 255), (255, 226, 190), (150, 140, 132), (74, 66, 60)
RED, GREEN, LIT = (255, 62, 48), (104, 230, 128), (48, 36, 28)

TABS = (("custom", "Custom Night"), ("night", "La noche"), ("story", "Historia"), ("extra", "Extras"),
        ("sounds", "Sonidos"))
PLACES = (("Título", 1), ("Custom Night", 8), ("Extras del juego", 2))
SOUND_ROWS = 14
PICTURES = {"Candy": 309, "Cindy": 781, "Chester": 785, "Penguin": 789, "Old Candy": 793, "Rat": 801, "Blank": 797,
            "back": 81, "scare0": 620, "scare1": 376, "map": 484}
MAP_ORIGIN = (617, 107)
TAG = (48, 32)
ART: dict[str, Image.Image] = {}


def load_art(exe: Path | None) -> None:
    folder = Path(os.environ.get("APPDATA", "")) / "FnafLauncher" / "candy_art"
    ART.clear()
    ART.update(ps_art.load(exe, folder, PICTURES))
    _background.cache_clear()


@lru_cache(maxsize=32)
def font(size: int):
    for name in ("consolab.ttf", "lucon.ttf", "courbd.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


@lru_cache(maxsize=1)
def _background() -> Image.Image:
    image = Image.new("RGB", SIZE, BLACK)
    back = ART.get("back")
    if back is not None:
        scaled = back.convert("RGB").resize((round(back.width * SIZE[1] / back.height), SIZE[1]), Image.LANCZOS)
        image.paste(ImageEnhance.Brightness(scaled).enhance(0.22), (SIZE[0] - scaled.width + 190, 0))
    return image


class Canvas:
    def __init__(self, hover, size=SIZE):
        self.image = _background().copy() if size == SIZE else Image.new("RGB", size, BLACK)
        self.draw = ImageDraw.Draw(self.image)
        self.ink = Image.new("L", size, 0)
        self.glow_draw = ImageDraw.Draw(self.ink)
        self.hover = hover
        self.hits: list[tuple[tuple[int, int, int, int], tuple]] = []

    def text(self, xy, text: str, size: int, color=CREAM, anchor: str = "mm", glow: bool = True) -> None:
        self.draw.text(xy, text, font=font(size), fill=color, anchor=anchor)
        if glow:
            self.glow_draw.text(xy, text, font=font(size), fill=255, anchor=anchor)

    def fit(self, xy, text: str, size: int, width: int, color=CREAM, anchor: str = "mm") -> None:
        while size > 9 and font(size).getlength(text) > width:
            size -= 1
        self.text(xy, text, size, color, anchor)

    def button(self, box, text: str, action, size: int = 20, color=CREAM, on: bool = False) -> None:
        lit = action == self.hover
        if on or lit:
            self.draw.rectangle(box, fill=LIT)
        self.draw.rectangle(box, outline=WHITE if lit else color if on else DIM, width=3 if on else 2)
        self.fit(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, box[2] - box[0] - 16,
                 WHITE if lit else color)
        self.hits.append((box, action))

    def check(self, x: int, y: int, on: bool, action, text: str) -> None:
        lit = action == self.hover
        box = (x, y, x + 26, y + 26)
        self.draw.rectangle(box, fill=LIT if lit else BLACK, outline=WHITE if lit else CREAM, width=2)
        if on:
            self.draw.line((x + 5, y + 13, x + 11, y + 20, x + 21, y + 6), fill=GREEN, width=4)
        self.text((x + 38, y + 13), text, 18, GREEN if on else CREAM, "lm")
        self.hits.append(((x, y, x + 42 + int(font(18).getlength(text)), y + 26), action))

    def done(self) -> Image.Image:
        halo = self.ink.filter(ImageFilter.GaussianBlur(4)).point(lambda v: min(255, int(v * 1.5)))
        warm = Image.merge("RGB", (halo.point(lambda v: v * 160 // 255), halo.point(lambda v: v * 105 // 255),
                                   halo.point(lambda v: v * 60 // 255)))
        return ImageChops.multiply(ImageChops.screen(self.image, warm), _scanlines(self.image.size))


@lru_cache(maxsize=4)
def _scanlines(size) -> Image.Image:
    lines = Image.new("RGB", size, WHITE)
    draw = ImageDraw.Draw(lines)
    for y in range(0, size[1], 3):
        draw.line((0, y, size[0], y), fill=(196, 196, 196))
    return lines


def _card(c: Canvas, view: dict, i: int, x: int, y: int) -> None:
    name, oi = candy.CHARACTERS[i]
    level = None if view["levels"] is None else view["levels"][i]
    c.fit((x + 100, y + 14), name, 24, 190)
    box = (x + 36, y + 32, x + 164, y + 160)
    picture = ART.get(name)
    lit = ("card", i) == c.hover
    if picture is None:
        c.draw.rectangle(box, fill=(18, 16, 16))
    else:
        face = picture.convert("RGB")
        c.image.paste(face if level or lit else ImageEnhance.Brightness(face).enhance(0.4), box[:2])
    c.draw.rectangle(box, outline=WHITE if lit else CREAM if level else DIM, width=2)
    c.hits.append((box, ("card", i)))
    for dx, mark, step in ((40, "<", -1), (160, ">", 1)):
        arrow = (x + dx - 22, y + 166, x + dx + 22, y + 204)
        action = ("level", i, step)
        c.text((x + dx, y + 185), mark, 36, WHITE if action == c.hover else CREAM)
        c.hits.append((arrow, action))
    c.text((x + 100, y + 185), "-" if level is None else str(level), 34, RED if level == candy.MAX_ACTIVITY else CREAM)


def _custom(c: Canvas, view: dict) -> None:
    for i in range(len(candy.CHARACTERS)):
        row, column = (0, i) if i < 4 else (1, (0, 2, 1)[i - 4])
        _card(c, view, i, 30 + column * 210 + row * 105, 92 + row * 214)
    c.button((30, 532, 200, 578), "Reset", ("all", 0), 26)
    c.button((214, 532, 384, 578), "7/20", ("all", candy.MAX_ACTIVITY), 26, RED)
    c.button((398, 532, 654, 578), tr("Congelar a todos"), ("toggle", "freeze"), 19, on=view["freeze"])
    c.button((668, 532, 870, 578), tr("Al azar"), ("random",), 22)


RADAR = (262, 92, 486, 340)
PALETTE = {"Candy": (90, 140, 255), "Cindy": (255, 120, 200), "Chester": (230, 190, 70), "Penguin": (210, 230, 255),
           "Old Candy": (60, 80, 150), "Rat": (200, 90, 60)}


def _radar(c: Canvas, view: dict) -> None:
    x0, y0, x1, y1 = RADAR
    c.draw.rectangle(RADAR, fill=(6, 6, 10), outline=DIM, width=2)
    data = view.get("radar")
    if not data or not data["cams"]:
        c.fit(((x0 + x1) // 2, (y0 + y1) // 2), tr("Entra en una noche para ver el plano."), 15, x1 - x0 - 16, GRAY)
        return
    cams = data["cams"]
    xs, ys = [p[0] for p in cams.values()], [p[1] for p in cams.values()]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1)
    k = min((x1 - x0 - 56) / span, (y1 - y0 - 56) / span)
    plan = ART.get("map")
    if plan is not None:
        plan = plan.convert("RGBA")
        box = plan.getchannel("A").getbbox()
        k = min((x1 - x0 - 8) / (box[2] - box[0]), (y1 - y0 - 8) / (box[3] - box[1]))
        scaled = plan.crop(box).resize((round((box[2] - box[0]) * k), round((box[3] - box[1]) * k)), Image.LANCZOS)
        px, py = x0 + (x1 - x0 - scaled.width) // 2, y0 + (y1 - y0 - scaled.height) // 2
        c.image.paste(scaled, (px, py), scaled)
        c.draw = ImageDraw.Draw(c.image)

    def at(p):
        if plan is None:
            return x0 + 28 + (p[0] - min(xs)) * k, y0 + 28 + (p[1] - min(ys)) * k
        return (px + (p[0] + TAG[0] / 2 - MAP_ORIGIN[0] - box[0]) * k, py + (p[1] + TAG[1] / 2 - MAP_ORIGIN[1] - box[1]) * k)
    for n, p in cams.items():
        x, y = at(p)
        c.draw.rectangle((x - 11, y - 7, x + 11, y + 7), outline=GRAY, fill=(6, 6, 10), width=1 if plan else 2)
        c.text((x, y), str(n), 11 if plan else 13, GRAY, "mm", False)
    seen: dict = {}
    for name, cam in data["who"].items():
        if cam is None or cam not in cams:
            continue
        i = seen.get(cam, 0)
        seen[cam] = i + 1
        x, y = at(cams[cam])
        x, y = x + (i % 2) * 18 - 9, y - 12 - (i // 2) * 18
        badge = ring(ART.get(name), PALETTE.get(name, CREAM), 28, name)
        c.image.paste(badge, (round(x - 14), round(y - 14)), badge)
        c.draw = ImageDraw.Draw(c.image)
    for k2, (name, cam) in enumerate(data["who"].items()):
        y = 232 + k2 * 18
        badge = ring(ART.get(name), PALETTE.get(name, CREAM), 18, name)
        c.image.paste(badge, (28, y - 9), badge)
        c.draw = ImageDraw.Draw(c.image)
        c.fit((52, y), f"{name}: " + (f"CAM {cam}" if cam else tr("aún no")), 14, 190, CREAM, "lm")


def _night(c: Canvas, view: dict) -> None:
    _radar(c, view)
    c.check(30, 98, view["energy"], ("toggle", "energy"), tr("Energía infinita"))
    c.check(30, 140, view["freeze"], ("toggle", "freeze"), tr("Congelar a todos"))
    c.check(30, 182, view["secrets"], ("toggle", "secrets"), tr("Secretos siempre"))
    for k, (text, action) in enumerate((("Pasar 1 hora", ("hour",)), ("Saltar a las 6 AM", ("skip",)),
                                        ("Provocar apagón", ("blackout",)), ("Reiniciar noche", ("restart",)))):
        y = 96 + k * 58
        c.button((500, y, 870, y + 48), tr(text), action, 22)
    c.text((30, 352), tr("Sustos"), 26, CREAM, "lm")
    for k, (text, who) in enumerate(candy.SCARES):
        x = 30 + k * 428
        box, action = (x, 376, x + 412, 544), ("scare", who)
        lit = action == c.hover
        picture = ART.get(f"scare{who}")
        c.draw.rectangle(box, fill=BLACK)
        if picture is not None:
            face = picture.convert("RGB").resize((192, 135), Image.LANCZOS)
            c.image.paste(face if lit else ImageEnhance.Brightness(face).enhance(0.75), (x + 8, 392))
        c.draw.rectangle(box, outline=WHITE if lit else DIM, width=3 if lit else 2)
        c.fit((x + 308, 460), tr(text), 20, 196, WHITE if lit else CREAM)
        c.hits.append((box, action))
    c.check(30, 558, view["watch"], ("watch",), tr("Solo ver (sin game over: vuelve al título)"))


def _extra(c: Canvas, view: dict) -> None:
    c.text((30, 106), tr("Ir a"), 26, CREAM, "lm")
    for k, (name, screen) in enumerate(PLACES):
        y = 132 + k * 56
        c.button((30, y, 390, y + 46), tr(name), ("go", screen, name), 22)
    c.check(470, 134, view["big"], ("big",), tr("Pantalla grande"))
    c.button((470, 188, 870, 240), tr("Desbloquear todo"), ("unlock",), 24)
    c.text((470, 262), tr("Antes hace una copia del guardado."), 14, GRAY, "lm", False)
    c.text((30, 452), tr("Secretos"), 26, CREAM, "lm")
    for k, line in enumerate(("Con visión nocturna mira las cámaras 1, 3, 6, 8 y 10.",
                              "Para Shadow Candy: cámara 1 y baja el monitor.")):
        c.fit((30, 488 + k * 28), tr(line), 17, 840, GRAY, "lm")


def _sounds(c: Canvas, view: dict) -> None:
    names = view["sounds"]
    if names is None:
        c.fit((450, 200), tr("No se pudo leer la lista de sonidos."), 20, 840)
        return
    top = view["sound_top"]
    for row, name in enumerate(names[top:top + SOUND_ROWS]):
        i, y = top + row, 90 + row * 33
        box = (30, y, 800, y + 31)
        if i == view["sound_sel"] or ("sound", i) == c.hover:
            c.draw.rectangle(box, fill=LIT)
        c.text((40, y + 16), name[:58], 18, WHITE if i == view["sound_sel"] else CREAM, "lm",
               i == view["sound_sel"])
        c.hits.append((box, ("sound", i)))
    c.button((814, 90, 870, 160), "▲", ("scroll", -SOUND_ROWS), 24)
    c.button((814, 478, 870, 548), "▼", ("scroll", SOUND_ROWS), 24)
    c.button((30, 560, 230, 600), "■ STOP", ("stop_sound",), 20)
    c.check(254, 567, view["sound_chain"], ("chain",), tr("Seguidos"))
    c.text((640, 580), tr("Volumen"), 16, GRAY, "rm", False)
    c.button((652, 560, 704, 600), "-", ("volume", -10), 24)
    c.text((760, 580), f"{view['volume']}%", 20)
    c.button((818, 560, 870, 600), "+", ("volume", 10), 24)


def _story(c: Canvas, view: dict) -> None:
    for i, (title, row) in enumerate(candy.STORY):
        y = 110 + i * 130
        c.text((30, y), tr(title), 26, CREAM, "lm")
        x = 30
        for label, screen, night, seven in row:
            wide = 70 if len(label) < 3 else max(150, 16 * len(tr(label)))
            c.button((x, y + 28, x + wide, y + 84), tr(label), ("story", screen, night, seven), 22)
            x += wide + 16
    y = 494
    c.text((30, y), tr("Lore"), 22, GRAY, "lm")
    for line in lore.LORE["candy1"][1]:
        for part in textwrap.wrap(tr(line), 80):
            y += 24
            c.text((30, y), part, 17, CREAM, "lm")


PAGES = {"custom": _custom, "night": _night, "story": _story, "extra": _extra, "sounds": _sounds}


def render(view: dict) -> tuple[Image.Image, list]:
    c = Canvas(view.get("hover"))
    c.text((30, 26), "TRAINER", 28, CREAM, "lm")
    c.fit((170, 28), tr(view["status"]), 15, 540, GRAY, "lm")
    for x, mark, action in ((732, "-", ("zoom", -0.1)), (768, "+", ("zoom", 0.1)),
                            (804, "_", ("min",)), (840, "X", ("close",))):
        c.button((x, 10, x + 30, 40), mark, action, 18)
    for k, (key, title) in enumerate(TABS):
        x = 30 + k * 169
        on = view["section"] == key
        c.button((x, 48, x + 164, 80), f">> {tr(title)}" if on else tr(title), ("tab", key), 20, on=on)

    PAGES[view["section"]](c, view)

    info = view["notice"] or view["message"]
    if info:
        c.fit((450, 620), " · ".join(tr(info).split("\n")), 17, 860, GREEN if view["notice"] else CREAM)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DIM, width=2)
    return c.done(), c.hits


def pill(view: dict) -> Image.Image:
    notice = view["notice"]
    c = Canvas(view.get("hover"), (210, 76 if notice else 46))
    c.draw.rectangle((2, 2, 207, 43), fill=LIT if view.get("hover") else BLACK, outline=CREAM, width=2)
    c.text((105, 23), "TRAINER", 24, WHITE if view.get("hover") else CREAM)
    if notice:
        c.fit((105, 60), tr(notice), 14, 198, GREEN)
    return c.done()


def hit(hits, x: float, y: float):
    for (x0, y0, x1, y1), action in reversed(hits):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return action
    return None
