from __future__ import annotations

from PIL import Image, ImageDraw, ImageFont

import world as w
import world_maps
from i18n import tr

SIZE = W, H = 720, 580
NAVY, ORANGE, WHITE = (30, 10, 90), (255, 160, 0), (240, 240, 250)
HINT, PANEL = (185, 190, 230), (23, 23, 55, 232)

TABS = (("equipo", "Equipo"), ("pelea", "Pelea"), ("mapa", "Mapa"), ("zonas", "Zonas"), ("extras", "Extras"))
FIGHTS = (("normal", "Enemigos", w.NORMAL), ("boss", "Jefes", w.BOSSES), ("cast", "Rivales", w.CAST))
TOGGLES = (("health", "Vida infinita"), ("instant", "Ganar ya"))
MINIGAMES = (("Pesca", 18), ("In Space", 37), ("Foxy.EXE", 41), ("Rainbow Adventure", 44), ("Halloween", 34))
MONEY = (1000, 100000)

_fonts: dict = {}


def font(name: str, size: int):
    key = (name, size)
    if key not in _fonts:
        try:
            _fonts[key] = ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)
        except OSError:
            _fonts[key] = ImageFont.load_default(size)
    return _fonts[key]


def up(text: str) -> str:
    return tr(text).upper()


class Canvas:
    def __init__(self, image: Image.Image, hover):
        self.image, self.hover, self.hits = image, hover, []
        self.draw = ImageDraw.Draw(image)

    def text(self, xy, text: str, size=16, color=WHITE, name="arialbd.ttf", room=W - 60, **extra):
        while size > 9 and self.draw.textlength(text, font=font(name, size)) > room:
            size -= 1
        self.draw.text(xy, text, font=font(name, size), fill=color, anchor="mm", **extra)

    def button(self, box, text: str, action, on=False, size=16, color=NAVY):
        self.hits.append((box, action))
        lit = on or self.hover == action
        self.draw.rectangle(box, fill=ORANGE if on else ((62, 34, 150) if lit else color), outline=WHITE, width=2)
        x0, y0, x1, y1 = box
        self.text(((x0 + x1) / 2, (y0 + y1) / 2), text, size, NAVY if on else WHITE, room=x1 - x0 - 8)

    def mini(self, box, text: str, action):
        self.hits.append((box, action))
        x0, y0, x1, y1 = box
        lit = self.hover == action
        self.draw.rounded_rectangle(box, 7, fill=(98, 118, 170) if lit else (74, 92, 140), outline=(185, 196, 225), width=2)
        self.draw.rounded_rectangle((x0, y0, x0 + 14, y1), 6, fill=(245, 148, 22), outline=(255, 205, 120), width=2)
        self.text(((x0 + 14 + x1) / 2, (y0 + y1) / 2), text, 14, room=x1 - x0 - 24,
                  stroke_width=1, stroke_fill=(20, 24, 50))


def _background(art: dict) -> Image.Image:
    back = art.get("back")
    if back is None:
        return Image.new("RGBA", SIZE, (90, 130, 190, 255))
    scaled = back.resize((round(back.width * H / back.height), H), Image.LANCZOS)
    left = (scaled.width - W) // 2
    return scaled.crop((left, 0, left + W, H)).convert("RGBA")


def _party(c: Canvas, view: dict, art: dict) -> None:
    c.text((272, 136), "PARTY", 24, name="timesbd.ttf")
    for number in range(1, w.CHARACTERS + 1):
        x, y = 30 + (number - 1) % 8 * 61, 158 + (number - 1) // 8 * 61
        action = ("face", number)
        face = art.get(number)
        if face is None:
            c.draw.rectangle((x, y, x + 55, y + 55), fill=NAVY)
            c.text((x + 28, y + 28), str(number), 16)
        else:
            c.image.alpha_composite(face.resize((56, 56), Image.LANCZOS), (x, y))
        lit = view["picked"] == number or c.hover == action
        c.draw.rectangle((x - 2, y - 2, x + 57, y + 57), outline=ORANGE if lit else (90, 90, 140), width=3 if lit else 1)
        c.hits.append(((x, y, x + 56, y + 56), action))
    c.text((612, 140), up("Nivel"), 15, room=150)
    for i, level in enumerate(w.LEVELS):
        c.button((534, 154 + i * 36, 690, 184 + i * 36), str(level), ("level", level), on=view["level"] == level)
    c.button((534, 304, 690, 340), up("Poner a todos"), ("all",), size=14)
    sure = view["confirm"] == "gear"
    c.button((534, 348, 690, 384), up("¿Seguro?" if sure else "Chips y bytes"), ("gear",), size=14)
    for i, amount in enumerate(MONEY):
        c.button((534, 392 + i * 44, 690, 428 + i * 44), f"+ {amount:,} " + up("Fichas"), ("money", amount), size=14)
    c.button((534, 480, 690, 516), up("Trofeos"), ("trophies",), size=14)
    hint = tr("Toca una carita y un nivel.")
    if view.get("current"):
        hint = f"{tr('El elegido tiene ahora nivel')} {view['current']}"
    c.text((272, 542), hint, 15, HINT, "arial.ttf", room=500)


def _fight(c: Canvas, view: dict, art: dict) -> None:
    kind = view["fights"]
    for i, (key, text, _items) in enumerate(FIGHTS):
        c.button((126 + i * 160, 126, 274 + i * 160, 156), up(text), ("fights", key), on=key == kind, size=14)
    items = next(items for key, _text, items in FIGHTS if key == kind)
    columns = 3 if len(items) <= 24 else 4
    width = (W - 62 - (columns - 1) * 8) // columns
    rows = -(-len(items) // columns)
    step = min(42, 268 // max(1, rows))
    for i, (name, number) in enumerate(items):
        x, y = 31 + i % columns * (width + 8), 170 + i // columns * step
        c.mini((x, y, x + width, y + step - 6), name, ("fight", kind, number, name))
    c.draw.line((34, 446, W - 34, 446), fill=(90, 96, 150), width=2)
    c.text((W / 2, 466), up("Durante la pelea"), 15)
    for i, (key, text) in enumerate(TOGGLES):
        x = 122 + i * 244
        c.button((x, 482, x + 232, 520), up(text), ("toggle", key), on=bool(view["toggles"].get(key)))
    c.text((W / 2, 542), tr("La pelea se abre caminando por el mapa grande."), 15, HINT, "arial.ttf")


def _map(c: Canvas, view: dict, art: dict) -> None:
    c.text((W / 2, 136), up("Viajar a un rincón"), 17)
    for i, (name, _x, _y) in enumerate(w.SPOTS):
        x, y = 120 + i % 2 * 250, 156 + i // 2 * 46
        c.mini((x, y, x + 230, y + 36), tr(name), ("spot", i))
    c.text((W / 2, 310), up("Ir a"), 17)
    for i, (name, screen) in enumerate(w.PLACES):
        x = 70 + i * 196
        c.button((x, 326, x + 184, 364), up(name), ("travel", screen, name), size=14)
    c.button((190, 410, W - 190, 456), up("Atravesar paredes"), ("noclip",), on=view["noclip"], size=18)
    c.text((W / 2, 482), tr("Con las teclas WASD o las flechas."), 15, HINT, "arial.ttf")
    c.text((W / 2, 542), tr("Para viajar a un rincón, ponte en el mapa grande."), 15, HINT, "arial.ttf")


VIEWPORT = (112, 550)
ZONES_HEIGHT = 790


def max_scroll(tab: str) -> int:
    return ZONES_HEIGHT - (VIEWPORT[1] - VIEWPORT[0]) if tab == "zonas" else 0


def _zones(c: Canvas, view: dict, art: dict) -> None:
    thumbs = view.get("zones") or {}
    width, height = world_maps.SIZE
    scroll = max(0, min(view.get("scroll", 0), max_scroll("zonas")))
    page = Canvas(Image.new("RGBA", (W, ZONES_HEIGHT), (0, 0, 0, 0)), c.hover)

    def card(index: int, place: int, top: int, name: str, action) -> None:
        x, y = 22 + place % 3 * (width + 10), top + place // 3 * (height + 28)
        if index in thumbs:
            page.image.alpha_composite(thumbs[index], (x, y))
        else:
            page.draw.rectangle((x, y, x + width, y + height), fill=NAVY)
        lit = c.hover == action
        page.draw.rectangle((x - 2, y - 2, x + width + 1, y + height + 1), outline=ORANGE if lit else WHITE,
                            width=3 if lit else 1)
        page.text((x + width / 2, y + height + 12), name, 14, ORANGE if lit else WHITE, room=width)
        page.hits.append(((x, y, x + width, y + height + 20), action))

    page.text((W / 2, 14), up("Mapa grande"), 17)
    for i, (name, *_rest) in enumerate(world_maps.ZONES):
        card(i, i, 32, name, ("zone", i))
    page.text((W / 2, 466), up("Zonas del código"), 17)
    for i, (name, *_rest) in enumerate(world_maps.HIDDEN):
        card(len(world_maps.ZONES) + i, i, 484, name, ("hidden", i))
    page.button((262, 660, 682, 704), up("Volver al mapa grande"), ("back",), size=15)
    page.text((W / 2, 776), tr("De las zonas del código se vuelve con el botón de arriba."), 14, HINT, "arial.ttf")

    top, bottom = VIEWPORT
    c.image.alpha_composite(page.image.crop((0, scroll, W, scroll + bottom - top)), (0, top))
    for (x0, y0, x1, y1), action in page.hits:
        y0, y1 = max(top, y0 - scroll + top), min(bottom, y1 - scroll + top)
        if y1 - y0 >= 8:
            c.hits.append(((x0, y0, x1, y1), action))
    c.draw = ImageDraw.Draw(c.image)
    length = (bottom - top) * (bottom - top) // ZONES_HEIGHT
    start = top + (bottom - top - length) * scroll // max_scroll("zonas")
    c.draw.rectangle((W - 22, top, W - 17, bottom), fill=(60, 60, 110))
    c.draw.rectangle((W - 22, start, W - 17, start + length), fill=ORANGE)


def _extras(c: Canvas, view: dict, art: dict) -> None:
    c.text((W / 2, 136), up("Finales"), 17)
    for i, (name, screen) in enumerate(w.ENDINGS):
        x, y = 46 + i % 3 * 214, 154 + i // 3 * 44
        c.button((x, y, x + 200, y + 36), up(name), ("travel", screen, name), size=14)
    c.text((W / 2, 310), up("Minijuegos"), 17)
    for i, (name, screen) in enumerate(MINIGAMES):
        x, y = 46 + i % 3 * 214, 328 + i // 3 * 44
        c.button((x, y, x + 200, y + 36), up(name), ("travel", screen, name), size=14)
    c.button((220, 448, W - 220, 492), up("Sonidos"), ("sounds",), size=18)


PAGES = {"equipo": _party, "pelea": _fight, "mapa": _map, "zonas": _zones, "extras": _extras}


def render(view: dict, art: dict) -> tuple[Image.Image, list]:
    c = Canvas(_background(art), view.get("hover"))
    c.draw.text((18, 30), "TRAINER", font=font("timesbd.ttf", 34), fill=WHITE, anchor="lm",
                stroke_width=3, stroke_fill=(20, 10, 50))
    c.text((270, 30), up("Partida"), 16, room=90, stroke_width=2, stroke_fill=(20, 10, 50))
    for number in (1, 2, 3):
        x = 322 + (number - 1) * 44
        c.button((x, 14, x + 36, 46), str(number), ("slot", number), on=view.get("slot", 1) == number, size=18)
    c.button((W - 92, 14, W - 56, 46), "_", ("min",), size=18)
    c.button((W - 48, 14, W - 12, 46), "X", ("close",), size=18)
    for i, (key, text) in enumerate(TABS):
        x = 14 + i * 139
        c.button((x, 60, x + 134, 102), up(text), ("tab", key), on=view["tab"] == key, size=19)
    shade = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    ImageDraw.Draw(shade).rectangle((14, 110, W - 14, H - 14), fill=PANEL, outline=WHITE, width=2)
    c.image.alpha_composite(shade)
    c.draw = ImageDraw.Draw(c.image)
    PAGES[view["tab"]](c, view, art)
    if view.get("msg"):
        c.draw.rectangle((16, H - 26, W - 16, H - 16), fill=PANEL[:3])
        c.text((W / 2, H - 25), view["msg"], 15, ORANGE)
    return c.image, c.hits


def pill(hover: bool) -> Image.Image:
    image = Image.new("RGBA", (130, 32), NAVY)
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, 129, 31), outline=ORANGE if hover else WHITE, width=2)
    d.text((65, 16), "TRAINER", font=font("timesbd.ttf", 18), fill=WHITE, anchor="mm")
    return image


def hit(hits: list, x: float, y: float):
    for (x0, y0, x1, y1), action in reversed(hits):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return action
    return None
