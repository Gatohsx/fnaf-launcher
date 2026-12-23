from __future__ import annotations

import random
import re

from PIL import Image, ImageDraw

import itp
from i18n import tr
from world_screen import Canvas, font

SIZE = W, H = 720, 620
COVER, PAPER, INK = (38, 23, 18), (224, 207, 168), (58, 38, 24)
ORANGE, DARKRED, FADED, STICKY = (222, 130, 20), (150, 38, 28), (122, 98, 72), (214, 188, 96)
HAND, THIN = "segoeprb.ttf", "segoepr.ttf"

ART = ("cover", "page", "tab_on", "tab_off", "on", "ring", "note", "bunny", "title")

TABS = (("trucos", "Trucos"), ("salas", "Salas"), ("tools", "Herramientas"))
VIEWPORT = (190, 568)
THUMB = (212, 120)


def up(text: str) -> str:
    return tr(text).upper()


def photo_name(scene: str, room: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", f"{scene}__{room}") + ".png"


_stretched: dict = {}
_cache: list = []


def _art(art: dict, key: str, size) -> Image.Image | None:
    source = art.get(key)
    if source is None:
        return None
    mark = (key, size, id(source))
    if mark not in _stretched:
        _stretched[mark] = source.convert("RGBA").resize(size, Image.LANCZOS)
    return _stretched[mark]


def _torn(draw: ImageDraw.ImageDraw, box, fill, edge) -> None:
    x0, y0, x1, y1 = box
    rng = random.Random(x0 * 7 + y0 * 13 + x1)
    points = [(x, y0 + rng.randrange(-2, 3)) for x in range(x0, x1, 26)]
    points += [(x1 + rng.randrange(-2, 3), y) for y in range(y0, y1, 18)]
    points += [(x, y1 + rng.randrange(-2, 3)) for x in range(x1, x0, -26)]
    points += [(x0 + rng.randrange(-2, 3), y) for y in range(y1, y0, -18)]
    draw.polygon(points, fill=fill, outline=edge)


def _scribble(draw: ImageDraw.ImageDraw, box, color) -> None:
    x0, y0, x1, y1 = box
    rng = random.Random(x0 + y0 * 3)
    for _ in range(3):
        j = lambda v: v + rng.randrange(-3, 4)
        draw.line([(j(x0), j(y0)), (j(x1), j(y0)), (j(x1), j(y1)), (j(x0), j(y1)), (j(x0), j(y0) - 2)],
                  fill=color, width=2)


def _piece(c: Canvas, art: dict, key: str, box, fill, edge) -> None:
    x0, y0, x1, y1 = box
    image = _art(art, key, (x1 - x0, y1 - y0))
    if image is not None:
        c.image.alpha_composite(image, (x0, y0))
    else:
        _torn(c.draw, box, fill, edge)


def _ring(c: Canvas, art: dict, box) -> None:
    x0, y0, x1, y1 = box
    image = _art(art, "ring", (x1 - x0 + 10, y1 - y0 + 10))
    if image is not None and x0 >= 5 and y0 >= 5:
        c.image.alpha_composite(image, (x0 - 5, y0 - 5))
    else:
        _scribble(c.draw, (x0 - 3, y0 - 3, x1 + 3, y1 + 3), ORANGE)


def button(c: Canvas, box, text: str, action, size=16, on=False, danger=False, art=None):
    art = art if art is not None else {}
    c.hits.append((box, action))
    _piece(c, art, "on" if on else "tab_off", box, ORANGE if on else (236, 222, 188), (140, 108, 74))
    x0, y0, x1, y1 = box
    if c.hover == action:
        _ring(c, art, box)
    c.text(((x0 + x1) / 2, (y0 + y1) / 2), text, size, DARKRED if danger else INK, HAND, room=x1 - x0 - 26)


def _wrap(c: Canvas, text: str, width: int, size: int) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        probe = f"{line} {word}".strip()
        if line and c.draw.textlength(probe, font=font(THIN, size)) > width:
            lines.append(line)
            line = word
        else:
            line = probe
    return lines + [line]


def _background(art: dict) -> Image.Image:
    image = Image.new("RGBA", SIZE, COVER + (255,))
    d = ImageDraw.Draw(image)
    cover = _art(art, "cover", SIZE)
    if cover is not None:
        image.alpha_composite(cover)
    else:
        rng = random.Random(7)
        for _ in range(2600):
            x, y = rng.randrange(W), rng.randrange(H)
            shade = rng.randrange(-9, 10)
            d.line((x, y, x + rng.randrange(4, 26), y + rng.randrange(-2, 3)),
                   fill=tuple(v + shade for v in COVER), width=2)
        d.rectangle((4, 4, W - 5, H - 5), outline=(70, 46, 32), width=3)
    box = (12, 152, W - 12, H - 40)
    page = _art(art, "page", (box[2] - box[0], box[3] - box[1]))
    if page is not None:
        image.alpha_composite(page, box[:2])
    else:
        d.rectangle((box[0] + 5, box[1] + 5, box[2] + 5, box[3] + 5), fill=(14, 8, 6))
        d.rectangle(box, fill=PAPER)
        rng = random.Random(11)
        for _ in range(900):
            x, y = rng.randrange(box[0], box[2]), rng.randrange(box[1], box[3])
            d.point((x, y), fill=(196, 176, 136))
        for x in range(box[0] + 30, box[2] - 20, 44):
            d.ellipse((x - 6, box[1] + 6, x + 6, box[1] + 18), fill=(74, 56, 40))
            d.arc((x - 5, box[1] - 9, x + 7, box[1] + 14), 90, 300, fill=(150, 148, 144), width=3)
    return image


def _powers(c: Canvas, view: dict) -> None:
    art = view.get("art") or {}
    for i, (key, text) in enumerate(itp.POWERS):
        x, y = 44 + i % 2 * 322, 194 + i // 2 * 68
        name = tr(text.split("  ", 1)[-1])
        button(c, (x, y, x + 310, y + 58), f"{name}  [F{i + 2}]", ("power", key), size=17,
               on=bool(view["powers"].get(key)), art=art)
    battery = view.get("battery", -1)
    c.text((W / 2, 342), f"{tr('Batería')}: {battery}%" if battery >= 0 else tr("Entra a la partida."), 18, INK, HAND)
    _scribble(c.draw, (180, 360, 540, 378), INK)
    if battery > 0:
        c.draw.rectangle((184, 363, 184 + int(352 * min(battery, 100) / 100), 375), fill=ORANGE)
    button(c, (44, 398, 354, 448), tr("Logros activados" if view.get("achievements") else "Logros bloqueados"),
           ("achievements",), on=bool(view.get("achievements")), art=art)
    button(c, (366, 398, 676, 448), tr("Guardar imágenes"), ("act", "imagenes"), art=art)
    button(c, (44, 460, 354, 504), tr("Conseguir las 3 estrellas"), ("stars",), art=art)
    button(c, (366, 460, 676, 504), tr("Explorador"), ("explorer",), art=art)
    c.text((W / 2, 538), tr("Con trucos puestos no se ganan logros, salvo que los actives."), 14, FADED, THIN)


def _scrolled(c: Canvas, height: int, scroll: int, paint) -> int:
    top, bottom = VIEWPORT
    room = bottom - top
    height = max(height, room)
    scroll = max(0, min(scroll, height - room))
    page = Canvas(Image.new("RGBA", (W, room), (0, 0, 0, 0)), c.hover)
    paint(page, scroll)
    c.image.alpha_composite(page.image, (0, top))
    for (x0, y0, x1, y1), action in page.hits:
        y0, y1 = max(top, y0 + top), min(bottom, y1 + top)
        if y1 - y0 >= 8:
            c.hits.append(((x0, y0, x1, y1), action))
    c.draw = ImageDraw.Draw(c.image)
    if height > room:
        length = max(30, room * room // height)
        start = top + (room - length) * scroll // (height - room)
        c.draw.line((W - 24, top, W - 24, bottom), fill=FADED, width=2)
        c.draw.rectangle((W - 27, start, W - 21, start + length), fill=ORANGE)
    return height - room


def _rooms(c: Canvas, view: dict) -> int:
    rooms, thumbs, art = view.get("rooms") or [], view.get("thumbs") or {}, view.get("art") or {}
    width, tall = THUMB
    if not rooms:
        c.text((W / 2, 320), tr("Entra a la partida para ver las salas."), 18, INK, HAND)
        return 0

    def paint(page: Canvas, scroll: int) -> None:
        if scroll < 60:
            button(page, (170, 6 - scroll, 550, 48 - scroll), tr("Tomar foto a todas las salas"), ("act", "fotos"),
                   size=15, art=art)
        for i, room in enumerate(rooms):
            x, y = 26 + i % 3 * (width + 12), 62 + i // 3 * (tall + 46) - scroll
            if y + tall + 40 < 0 or y - 16 > page.image.height:
                continue
            action = ("room", room)
            page.draw.rectangle((x - 5, y - 5, x + width + 5, y + tall + 30), fill=(244, 236, 214),
                                outline=(150, 124, 92))
            thumb = thumbs.get(room)
            if thumb is not None:
                page.image.alpha_composite(thumb, (x, y))
            else:
                page.draw.rectangle((x, y, x + width, y + tall), fill=(52, 38, 30))
                page.text((x + width / 2, y + tall / 2), tr("Sin foto todavía"), 13, PAPER, THIN)
            page.draw = ImageDraw.Draw(page.image)
            page.draw.polygon(((x + 78, y - 12), (x + 136, y - 9), (x + 134, y + 7), (x + 76, y + 4)),
                              fill=(206, 186, 138))
            page.text((x + width / 2, y + tall + 15), room.replace("_", " "), 14, INK, HAND, room=width)
            if page.hover == action:
                _scribble(page.draw, (x - 7, y - 7, x + width + 7, y + tall + 32), ORANGE)
            page.hits.append(((x, y, x + width, y + tall + 28), action))

    return _scrolled(c, 66 + -(-len(rooms) // 3) * (tall + 46), view.get("scroll", 0), paint)


def _tools(c: Canvas, view: dict) -> int:
    page_data, art = view["tools"], view.get("art") or {}
    items, note = page_data["items"], page_data.get("note", "")
    lines = _wrap(c, note, W - 140, 16) if note else []
    head = 46 + (len(lines) * 26 + 12 if lines else 0)
    columns = 1 if note else 2
    rows = -(-len(items) // columns)

    def paint(page: Canvas, scroll: int) -> None:
        if page_data.get("back"):
            button(page, (30, 4 - scroll, 160, 38 - scroll), "‹  " + tr("Volver"), ("tool_back",), size=14, art=art)
        page.text((W / 2, 22 - scroll), page_data["title"], 19, DARKRED, HAND, room=W - 360)
        for i, line in enumerate(lines):
            page.text((W / 2, 58 + i * 26 - scroll), line, 16, INK, THIN)
        for i, (text, action, danger) in enumerate(items):
            if columns == 1:
                x0, x1, y = 150, 570, head + i * 50 - scroll
            else:
                x0 = 34 + i % 2 * 330
                x1, y = x0 + 320, head + i // 2 * 50 - scroll
            if y + 50 < 0 or y > page.image.height:
                continue
            button(page, (x0, y, x1, y + 42), text, action, size=15, danger=danger, art=art)

    return _scrolled(c, head + rows * 50 + 8, view.get("scroll", 0), paint)


def render(view: dict) -> tuple[Image.Image, list, int]:
    art = view.get("art") or {}
    mark = tuple(sorted((key, id(image)) for key, image in art.items()))
    if not _cache or _cache[0] != mark:
        _cache[:] = [mark, _background(art)]
    c = Canvas(_cache[1].copy(), view.get("hover"))
    left, bunny = 18, art.get("bunny")
    if bunny is not None:
        width = round(92 * bunny.width / bunny.height)
        c.image.alpha_composite(_art(art, "bunny", (width, 92)), (14, 5))
        left = 24 + width
    title = art.get("title")
    if title is not None:
        width = round(98 * title.width / title.height)
        c.image.alpha_composite(_art(art, "title", (width, 98)), (408 - width // 2, 2))
    c.draw = ImageDraw.Draw(c.image)
    c.draw.text((left, 50), "TRAINER", font=font(HAND, 32), fill=PAPER, anchor="lm",
                stroke_width=2, stroke_fill=(10, 5, 3))
    if title is None:
        for row, (text, size) in enumerate((("Into", 30), ("The Pit", 30))):
            c.text((408, 34 + row * 34), text, size, (250, 200, 20), HAND, room=220,
                   stroke_width=2, stroke_fill=(10, 5, 3))
    button(c, (W - 100, 12, W - 60, 48), "_", ("min",), size=16, art=art)
    button(c, (W - 52, 12, W - 12, 48), "X", ("close",), size=16, danger=True, art=art)
    for i, (key, text) in enumerate(TABS):
        x, active = 18 + i * 230, view["tab"] == key
        box = (x, 102 if active else 108, x + 224, 152)
        action = ("tab", key)
        c.hits.append((box, action))
        _piece(c, art, "tab_on" if active else "tab_off", box, PAPER if active else (176, 152, 114), (110, 84, 56))
        if c.hover == action and not active:
            _ring(c, art, box)
        c.text((x + 112, (box[1] + box[3]) / 2), tr(text), 18, DARKRED if active else INK, HAND, room=200)
    limit = 0
    if view["tab"] == "trucos":
        _powers(c, view)
    elif view["tab"] == "salas":
        limit = _rooms(c, view)
    else:
        limit = _tools(c, view)
    if view.get("msg"):
        _piece(c, art, "note", (16, H - 36, W - 16, H - 6), STICKY, (150, 126, 60))
        c.text((W / 2, H - 21), view["msg"], 14, INK, HAND)
    return c.image, c.hits, limit


def pill(hover: bool) -> Image.Image:
    image = Image.new("RGBA", (130, 34), COVER)
    d = ImageDraw.Draw(image)
    _torn(d, (4, 4, 125, 29), PAPER, (110, 84, 56))
    d.text((65, 16), "TRAINER", font=font(HAND, 16), fill=DARKRED if hover else INK, anchor="mm")
    return image
