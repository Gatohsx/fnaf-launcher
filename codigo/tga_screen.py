from __future__ import annotations

import math
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from i18n import tr

SIZE = (900, 640)
WHITE, GRAY, DIM, GOLD = (255, 255, 255), (176, 170, 190), (96, 88, 112), (255, 214, 90)
ON = (150, 255, 120)
ROWS_TOP, ROWS_BOTTOM = 96, 566


@lru_cache(maxsize=32)
def font(size: int):
    for name in ("Inkfree.ttf", "segoeprb.ttf", "segoeuib.ttf", "arialbd.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def clean(text: str) -> str:
    return re.sub(r"^[^\w¿¡(«#]+", "", tr(text)).rstrip(" ›").strip()


def wrap(text: str, width: float, size: int) -> list[str]:
    out = []
    for part in text.split("\n"):
        line = ""
        for word in part.split():
            candidate = f"{line} {word}".strip()
            if line and font(size).getlength(candidate) > width:
                out.append(line)
                line = word
            else:
                line = candidate
        out.append(line)
    return out


@lru_cache(maxsize=4)
def _background(size) -> Image.Image:
    small = Image.new("RGB", (90, 64), (4, 2, 8))
    pixels = small.load()
    for x in range(90):
        for y in range(64):
            left = max(0.0, 1 - math.hypot((x - 24) / 46, (y - 26) / 44))
            right = max(0.0, 1 - math.hypot((x - 70) / 40, (y - 18) / 40))
            pixels[x, y] = (int(4 + 92 * left + 24 * right), int(2 + 4 * left + 52 * right), int(8 + 66 * left + 6 * right))
    return small.resize(size, Image.BICUBIC)


def star(draw, x: float, y: float, r: float, width: int = 2, fill=None) -> None:
    points = [(x + (r if k % 2 == 0 else r * .44) * math.sin(k * math.pi / 5),
               y - (r if k % 2 == 0 else r * .44) * math.cos(k * math.pi / 5)) for k in range(10)]
    draw.polygon(points, outline=WHITE, fill=fill, width=width)


def icon(draw, name: str, x: int, y: int, color=WHITE) -> None:
    def line(*points, w=4):
        draw.line([(x + a, y + b) for a, b in points], fill=color, width=w, joint="curve")

    def box(a, b, c, d, w=4):
        draw.rounded_rectangle((x + a, y + b, x + c, y + d), 5, outline=color, width=w)

    def oval(a, b, c, d, w=4):
        draw.ellipse((x + a, y + b, x + c, y + d), outline=color, width=w)

    def dot(a, b, r=4):
        draw.ellipse((x + a - r, y + b - r, x + a + r, y + b + r), fill=color)

    if name == "cordura":
        oval(8, 4, 56, 52)
        draw.arc((x + 18, y + 14, x + 46, y + 42), 0, 270, fill=color, width=4)
        draw.arc((x + 25, y + 21, x + 39, y + 35), 180, 90, fill=color, width=4)
        line((20, 50), (20, 62))
    elif name == "resistencia":
        dot(40, 8, 7)
        line((36, 18), (26, 36), (38, 46), (34, 62))
        line((26, 36), (12, 52))
        line((34, 22), (50, 32), (60, 26))
        line((34, 22), (18, 24), (10, 34))
    elif name == "velocidad":
        line((38, 2), (16, 34), (30, 34), (24, 62), (50, 24), (34, 24), (38, 2))
    elif name == "congelar":
        for angle in range(0, 180, 60):
            dx, dy = 28 * math.cos(math.radians(angle)), 28 * math.sin(math.radians(angle))
            line((32 - dx, 32 - dy), (32 + dx, 32 + dy))
        for angle in range(0, 360, 60):
            dot(32 + 28 * math.cos(math.radians(angle)), 32 + 28 * math.sin(math.radians(angle)), 4)
    elif name == "reloj":
        oval(6, 6, 58, 58)
        line((32, 16), (32, 32), (44, 40))
    elif name == "paredes":
        draw.arc((x + 12, y + 4, x + 52, y + 44), 180, 360, fill=color, width=4)
        line((12, 24), (12, 58), (20, 50), (28, 58), (36, 50), (44, 58), (52, 50), (52, 24))
        dot(24, 26)
        dot(40, 26)
    elif name == "info":
        line((6, 4), (6, 58), (60, 58))
        for a, top in ((18, 36), (32, 18), (46, 28)):
            box(a - 4, top, a + 5, 58, 3)
    elif name == "brillo":
        oval(18, 6, 46, 36)
        line((24, 36), (26, 48), (38, 48), (40, 36))
        line((26, 56), (38, 56))
        for a, b, c, d in ((2, 20, 10, 20), (54, 20, 62, 20), (8, 2, 14, 8), (56, 2, 50, 8)):
            line((a, b), (c, d), w=3)
    elif name == "camara":
        box(4, 18, 42, 50)
        line((42, 28), (60, 18), (60, 50), (42, 40))
    elif name == "tp":
        draw.arc((x + 14, y + 4, x + 50, y + 40), 150, 30, fill=color, width=4)
        line((16, 31), (32, 60), (48, 31))
        dot(32, 22, 6)
    elif name == "caja":
        box(10, 28, 54, 60)
        line((10, 28), (4, 14), (26, 8), (32, 28))
        line((54, 28), (60, 14), (38, 8), (32, 28))
    elif name == "ocultos":
        oval(14, 28, 50, 62)
        oval(18, 2, 29, 32)
        oval(35, 2, 46, 32)
        dot(25, 42)
        dot(39, 42)
    elif name == "fases":
        line((4, 12), (22, 6), (42, 14), (60, 8), (60, 52), (42, 58), (22, 50), (4, 56), (4, 12))
        line((22, 6), (22, 50), w=3)
        line((42, 14), (42, 58), w=3)
    elif name == "cinematicas":
        box(6, 24, 58, 58)
        line((6, 20), (54, 6), (58, 16), (10, 30), (6, 20))
        line((20, 16), (28, 22), w=3)
        line((36, 11), (44, 17), w=3)
    elif name == "modelos":
        oval(6, 6, 44, 44)
        line((39, 39), (60, 60), w=7)
    elif name == "sala":
        for a, top in ((32, 8), (13, 18), (51, 18)):
            dot(a, top + 6, 7)
            draw.arc((x + a - 11, y + top + 16, x + a + 11, y + top + 44), 180, 360, fill=color, width=4)
    elif name == "zona":
        line((14, 60), (14, 4), (50, 4), (50, 60))
        line((4, 60), (60, 60))
        dot(41, 34)
    elif name == "logros":
        line((18, 6), (46, 6), (44, 28), (32, 38), (20, 28), (18, 6))
        draw.arc((x + 6, y + 8, x + 26, y + 28), 90, 270, fill=color, width=4)
        draw.arc((x + 38, y + 8, x + 58, y + 28), 270, 90, fill=color, width=4)
        line((32, 38), (32, 52))
        line((20, 58), (44, 58))


class Canvas:
    def __init__(self, hover, size=SIZE):
        self.image = _background(size).copy()
        self.draw = ImageDraw.Draw(self.image)
        self.ink = Image.new("L", size, 0)
        self.glow = ImageDraw.Draw(self.ink)
        self.hover = hover
        self.hits: list[tuple[tuple[int, int, int, int], tuple]] = []

    def text(self, xy, text: str, size: int, color=WHITE, anchor: str = "mm", glow: bool = False) -> None:
        thick = 1 if size < 30 else 0
        self.draw.text(xy, text, font=font(size), fill=color, anchor=anchor, stroke_width=thick, stroke_fill=color)
        if glow:
            self.glow.text(xy, text, font=font(size), fill=255, anchor=anchor)

    def fit(self, xy, text: str, size: int, width: int, color=WHITE, anchor: str = "mm", glow: bool = False) -> None:
        while size > 11 and font(size).getlength(text) > width:
            size -= 1
        self.text(xy, text, size, color, anchor, glow)

    def small(self, box, mark: str, action) -> None:
        lit = action == self.hover
        self.draw.rounded_rectangle(box, 6, outline=GOLD if lit else DIM, width=2)
        x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        if mark in ("up", "down"):
            tip = -9 if mark == "up" else 9
            self.draw.polygon([(x, y + tip), (x - 11, y - tip), (x + 11, y - tip)], fill=GOLD if lit else WHITE)
        else:
            self.text((x, y), mark, 22, GOLD if lit else WHITE)
        self.hits.append((box, action))

    def tile(self, box, name: str, label: str, action, on: bool = False) -> None:
        x0, y0, x1, y1 = box
        lit = action == self.hover
        color = ON if on else GOLD if lit else WHITE
        if on:
            self.draw.rounded_rectangle(box, 12, fill=(20, 46, 26), outline=ON, width=2)
        elif lit:
            self.draw.rounded_rectangle(box, 12, outline=GOLD, width=2)
        cx = (x0 + x1) // 2
        icon(self.draw, name, cx - 32, y0 + 10, color)
        if on or lit:
            icon(self.glow, name, cx - 32, y0 + 10, 255)
        lines = wrap(label, x1 - x0 - 8, 19)[:2]
        for i, text in enumerate(lines):
            self.fit((cx, y0 + 88 + i * 20 - (len(lines) - 1) * 4), text, 19, x1 - x0 - 6, color)
        self.hits.append((box, action))

    def button(self, box, text: str, action, strong: bool = False, size: int = 22) -> None:
        lit = action == self.hover
        self.draw.rounded_rectangle(box, 10, fill=(52, 24, 70) if lit else (16, 10, 26),
                                    outline=GOLD if strong else WHITE if lit else DIM, width=2)
        self.fit(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, box[2] - box[0] - 18,
                 GOLD if strong else WHITE, glow=lit)
        self.hits.append((box, action))

    def photo(self, xy, path: str, label: str, action) -> None:
        x, y = xy
        lit = action == self.hover
        picture = photo(path)
        if picture:
            self.image.paste(picture, (x + 4, y + 4))
        self.draw.rectangle((x, y, x + 155, y + 155), outline=GOLD if lit else WHITE, width=4)
        for i, line in enumerate(wrap(label, 154, 19)[:2]):
            self.fit((x + 78, y + 172 + i * 21), line, 19, 158, GOLD if lit else WHITE)
        self.hits.append(((x, y, x + 156, y + 200), action))

    def done(self) -> Image.Image:
        halo = self.ink.filter(ImageFilter.GaussianBlur(5))
        return ImageChops.screen(self.image, Image.merge("RGB", (halo, halo, halo)))


def _title(c: Canvas, text: str) -> None:
    size = 50
    while size > 24 and font(size).getlength(text) > 500:
        size -= 2
    c.text((450, 48), text, size, anchor="mm", glow=True)
    half = font(size).getlength(text) / 2
    for side in (-1, 1):
        star(c.draw, 450 + side * (half + 30), 46, 15, fill=WHITE)


def _home(c: Canvas, view: dict) -> None:
    for i, (key, label, on) in enumerate(view["powers"]):
        x, y = 36 + (i % 4) * 210, 92 + (i // 4) * 126
        c.tile((x, y, x + 198, y + 118), key, clean(label), ("power", key), on)
    for i in range(24):
        star(c.draw, 30 + i * 36.5, 357 + 4 * (i % 2), 9 if i % 2 == 0 else 5, 1)
    actions = view["actions"]
    columns = 5 if len(actions) > 8 else 4
    width = 828 // columns
    for i, (key, label) in enumerate(actions):
        row, column = divmod(i, columns)
        in_row = min(columns, len(actions) - row * columns)
        x = 450 - in_row * width // 2 + column * width
        y = 374 + row * 106
        c.tile((x + 4, y, x + width - 4, y + 104), key, clean(label), ("action", key))


@lru_cache(maxsize=32)
def photo(path: str, side: int = 148) -> Image.Image | None:
    try:
        return Image.open(path).convert("RGB").resize((side, side), Image.LANCZOS)
    except OSError:
        return None


def layout(entries: list) -> list:
    rows: list = []
    for index, entry in enumerate(entries):
        if entry[0] == "note":
            rows.append(("note", wrap(tr(entry[1]), 780, 19)))
        elif len(entry) > 3 and entry[3]:
            if rows and rows[-1][0] == "photos" and len(rows[-1][1]) < 5:
                rows[-1][1].append((index, entry))
            else:
                rows.append(("photos", [(index, entry)]))
        elif rows and rows[-1][0] == "items" and len(rows[-1][1]) == 1:
            rows[-1][1].append((index, entry))
        else:
            rows.append(("items", [(index, entry)]))
    return rows


def _height(row) -> int:
    if row[0] == "photos":
        return 214
    return len(row[1]) * 23 + 8 if row[0] == "note" else 50


def last_top(rows: list) -> int:
    used, top = 0, len(rows)
    while top > 0 and used + _height(rows[top - 1]) <= ROWS_BOTTOM - ROWS_TOP:
        top -= 1
        used += _height(rows[top])
    return min(top, max(0, len(rows) - 1))


def _page(c: Canvas, view: dict) -> None:
    rows = layout(view["entries"])
    last = last_top(rows)
    y = ROWS_TOP
    for row in rows[min(view["top"], last):]:
        if y + _height(row) > ROWS_BOTTOM:
            break
        if row[0] == "note":
            for i, line in enumerate(row[1]):
                c.text((450, y + 12 + i * 23), line, 19, GRAY)
        elif row[0] == "photos":
            for column, (index, (_kind, text, _strong, art)) in enumerate(row[1]):
                c.photo((34 + column * 168, y + 6), art, clean(text), ("item", index))
        else:
            for column, (index, (_kind, text, strong, *_art)) in enumerate(row[1]):
                x = 40 + column * 392
                c.button((x, y, x + 380, y + 43), clean(text), ("item", index), strong)
        y += _height(row)
    if last:
        c.small((836, ROWS_TOP, 876, ROWS_TOP + 60), "up", ("scroll", -3))
        c.small((836, ROWS_BOTTOM - 60, 876, ROWS_BOTTOM), "down", ("scroll", 3))
    action = ("back",)
    color = GOLD if action == c.hover else WHITE
    c.draw.line((44, 584, 84, 624), fill=color, width=8)
    c.draw.line((84, 584, 44, 624), fill=color, width=8)
    c.hits.append(((34, 574, 96, 634), action))


def render(view: dict) -> tuple[Image.Image, list]:
    c = Canvas(view.get("hover"))
    _title(c, clean(view["title"]))
    for x, mark, action in ((736, "-", ("zoom", -0.1)), (772, "+", ("zoom", 0.1)),
                            (808, "_", ("min",)), (844, "X", ("close",))):
        c.small((x, 10, x + 32, 40), mark, action)
    if view["entries"] is None:
        _home(c, view)
    else:
        _page(c, view)
    if view["message"]:
        lines = wrap(tr(view["message"]), 660, 18)[:3]
        for i, line in enumerate(lines):
            c.text((470, 604 + i * 20 - (len(lines) - 1) * 10), line, 18, ON if view["entries"] is None else GRAY)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DIM, width=2)
    return c.done(), c.hits


def pill(view: dict) -> Image.Image:
    c = Canvas(view.get("hover"), (210, 46))
    c.draw.rounded_rectangle((2, 2, 207, 43), 10, outline=GOLD if view.get("hover") else WHITE, width=2)
    star(c.draw, 32, 23, 13, fill=ON if view["any_on"] else None)
    c.text((118, 23), "TRAINER", 26, GOLD if view.get("hover") else WHITE, glow=True)
    return c.done()


def hit(hits, x: float, y: float):
    for (x0, y0, x1, y1), action in reversed(hits):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return action
    return None
