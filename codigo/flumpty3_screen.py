from __future__ import annotations

import io
import struct
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from flumpty_screen import DIM, GRAY, LEFT, ON, SIZE, WHITE, Canvas, font, hit, ring
import flumpty3
from i18n import tr

GAME_DIR: Path | None = None
RELATIVE = Path("Fangames fnafs") / "One Night at Flumpty's 3" / "data.win"
PNG, IEND = b"\x89PNG\r\n\x1a\n", b"IEND"


def find_data_win() -> Path | None:
    here = Path(__file__).resolve().parent
    exe = Path(sys.executable).resolve().parent
    candidates = ([GAME_DIR / "data.win"] if GAME_DIR else []) + [here / RELATIVE, exe / RELATIVE,
                                                                  here.parent / RELATIVE]
    return next((p for p in candidates if p.is_file()), None)


def _chunks(data: bytes) -> dict:
    found, pos = {}, 8
    while pos + 8 <= len(data):
        name, size = data[pos:pos + 4].decode("latin1"), struct.unpack_from("<I", data, pos + 4)[0]
        found[name] = (pos + 8, size)
        pos += 8 + size
    return found


@lru_cache(maxsize=8)
def sprite(name: str) -> Image.Image | None:
    path = find_data_win()
    if path is None:
        return None
    try:
        data = path.read_bytes()
        chunks = _chunks(data)
        base = chunks["SPRT"][0]
        start, size = chunks["TPAG"]
        for i in range(struct.unpack_from("<I", data, base)[0]):
            at = struct.unpack_from("<I", data, base + 4 + 4 * i)[0]
            name_at = struct.unpack_from("<I", data, at)[0]
            if data[name_at:data.index(b"\0", name_at)].decode("latin1") != name:
                continue
            tpag = next(v for v in struct.unpack_from("<40I", data, at + 4) if start <= v < start + size)
            x, y, w, h, *_rest, page = struct.unpack_from("<11H", data, tpag)
            png = -1
            for _ in range(page + 1):
                png = data.find(PNG, png + 1)
            image = Image.open(io.BytesIO(data[png:data.find(IEND, png) + 8])).convert("RGBA")
            return image.crop((x, y, x + w, y + h))
    except (OSError, KeyError, StopIteration, struct.error, ValueError):
        return None
    return None


BOX, RED = (62, 62, 62), (190, 16, 16)
FACES = ((1, "Redman", "Redman", "redman"), (2, "Beavowl", "Beaver", "beaver"), (3, "Grunkfuss", "Grunkfuss", "grunk"),
         (4, "Blam", "Blam", "blam"), (5, "Eyesaur", "Eyesaur", "eyes"), (7, "Flumpty", "Flumpty", "flumpty"),
         (0, "Golden", "Golden", None))


@lru_cache(maxsize=16)
def pixel_font(size: int):
    for name in ("verdanab.ttf", "arialbd.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


class Page(Canvas):
    def __init__(self, hover, size=SIZE, art: bool = True):
        super().__init__(hover, size, art=False)
        self.art = art and sprite("bgOfficeMain1") is not None
        self.image = Image.new("RGB", size, (10, 12, 18))
        self.draw = ImageDraw.Draw(self.image)

    def pixel(self, xy, text: str, size: int = 22, color=WHITE, anchor: str = "lm", width: int = 0) -> None:
        small = max(11, size // 2)
        while True:
            left, top, right, bottom = pixel_font(small).getbbox(text or " ", mode="1")
            if not width or (right - left) * 2 <= width or small <= 8:
                break
            small -= 1
        mask = Image.new("1", (max(1, right - left + 2), max(1, bottom - top + 1)), 0)
        ImageDraw.Draw(mask).text((-left, -top), text, font=pixel_font(small), fill=1)
        mask = mask.resize((mask.width * 2, mask.height * 2), Image.NEAREST).convert("L")
        x, y = xy
        x -= {"l": 0, "m": mask.width // 2, "r": mask.width}[anchor[0]]
        y -= {"a": 0, "m": mask.height // 2, "d": mask.height}[anchor[1]]
        for dx, ink in ((2, (0, 0, 0)), (0, color)):
            self.image.paste(Image.new("RGB", mask.size, ink), (int(x) + dx, int(y) + dx), mask)
        self.draw = ImageDraw.Draw(self.image)

    def hud(self, box, text: str, action, on: bool = False, size: int = 22) -> None:
        lit = action == self.hover
        self.draw.rectangle(box, fill=(150, 30, 30) if on else (92, 92, 92) if lit else BOX, outline=WHITE, width=3)
        self.pixel(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, ON if on else WHITE, "mm",
                   box[2] - box[0] - 12)
        self.hits.append((box, action))

    def put(self, name: str, xy, height: int) -> bool:
        art = sprite(name) if self.art else None
        if art is None:
            return False
        art = art.resize((max(1, round(art.width * height / art.height)), height), Image.NEAREST)
        self.image.paste(art, (int(xy[0]), int(xy[1])), art)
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


def clear_cache() -> None:
    sprite.cache_clear()
    face.cache_clear()


@lru_cache(maxsize=16)
def face(name: str, size=(128, 96)) -> Image.Image | None:
    art = sprite("spJumpscare" + name)
    if art is None:
        return None
    art = art.crop(art.getbbox())
    k = max(size[0] / art.width, size[1] / art.height)
    art = art.resize((round(art.width * k), round(art.height * k)), Image.LANCZOS)
    x = (art.width - size[0]) // 2
    y = (art.height - size[1]) // 3
    back = Image.new("RGBA", size, (8, 8, 10, 255))
    back.alpha_composite(art.crop((x, y, x + size[0], y + size[1])))
    return back.convert("RGB")


def _key(view: dict, action: str) -> str:
    return f" [{view['keys'][action]}]" if view["keys"].get(action) else ""


def _main(c: Page, view: dict) -> None:
    on = view["on"]
    c.cover("bgOfficeMain1", .12)
    c.pixel((22, 28), tr("Puertas infinitas") + _key(view, "doors"), 24, ON if on.get("doors") else WHITE, width=330)
    c.pixel((22, 62), "Door Power: " + ("99%" if on.get("doors") else "--"), 22)
    if not c.put("spDoorBtn", (22, 82), 74):
        c.draw.rectangle((22, 82, 95, 156), fill=RED)
    c.pixel((58, 172), "DOOR", 18, ON if on.get("doors") else WHITE, "mm")
    c.hits.append(((18, 16, 320, 186), ("do", "doors")))
    hour = view["hour"]
    c.pixel((980, 92), f"{hour or 12} AM" if hour is not None else "-- AM", 56, WHITE, "rm")
    for x, mark, step in ((778, "<", -1), (826, ">", 1)):
        c.hud((x, 124, x + 40, 158), mark, ("clock", step), size=20)
    c.pixel((980, 142), view["status"], 22, ON, "rm", 100)
    lit = on.get("warm")
    if c.put("bgBodyTemp", (26, 330), 210) and lit:
        c.put("bgBodyTempIn", (34, 338), 193)
    elif not c.art:
        c.draw.rectangle((46, 330, 66, 540), outline=WHITE, fill=RED if lit else (0, 0, 0))
    c.pixel((100, 516), tr("Sin frío") + _key(view, "warm"), 22, ON if lit else WHITE, width=200)
    c.hits.append(((22, 326, 100, 546), ("do", "warm")))
    lit = on.get("god")
    if not c.put("bgExposureBar1", (900, 300), 200):
        c.draw.rectangle((940, 300, 970, 500), outline=WHITE, fill=(0, 0, 0))
    if lit:
        c.draw.rectangle((933, 309, 967, 491), outline=ON, width=3)
    c.pixel((980, 520), tr("No me matan") + _key(view, "god"), 22, ON if lit else WHITE, "rm", 230)
    c.hits.append(((896, 296, 984, 536), ("do", "god")))
    for i, (key, label) in enumerate((("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"),
                                      ("freeze", "Congelar a todos"), ("die", "Susto sorpresa"))):
        c.hud((360, 196 + i * 60, 640, 244 + i * 60), tr(label) + _key(view, key), ("do", key), on.get(key, False))
    lit = ("section", "monitor") == c.hover
    c.draw.rectangle((330, 548, 670, 604), fill=(92, 92, 92) if lit else BOX, outline=WHITE, width=3)
    for x in (372, 628):
        c.draw.line((x - 14, 568, x, 584, x + 14, 568), fill=WHITE, width=5)
    c.pixel((500, 576), tr("Monitor"), 28, anchor="mm")
    c.hits.append(((330, 548, 670, 604), ("section", "monitor")))
    lit = on.get("photos")
    color = ON if lit else WHITE
    c.draw.rectangle((704, 560, 766, 602), fill=color)
    c.draw.rectangle((718, 550, 742, 560), fill=color)
    c.draw.ellipse((721, 567, 749, 595), fill=BOX, outline=color, width=2)
    left = view.get("photos")
    c.pixel((780, 580), "∞" if lit else str(left) if left is not None else "--", 40 if lit else 30, color)
    c.pixel((704, 532), tr("Fotos infinitas") + _key(view, "photos"), 20, color, width=200)
    c.hits.append(((700, 522, 880, 606), ("do", "photos")))
    c.hud((150, 558, 290, 600), tr("Teclas"), ("section", "keys"), size=20)
    c.pixel((500, 172), tr(view["message"]), 20, ON, "mm", 620)


DOTS = {"Redman": (235, 60, 60), "Beaver": (210, 160, 90), "Grunkfuss": (150, 220, 255), "Blam": (255, 255, 255)}


def _radar(c: Page, data: dict) -> None:
    k, ox, oy = 330 / 384, 616, 100
    seen: dict = {}
    for name, where in data["who"].items():
        spot = flumpty3.CAM_SPOTS.get(where)
        if not spot:
            continue
        i = seen[where] = seen.get(where, -1) + 1
        x, y = ox + spot[0] * k - 20 + i * 16, oy + spot[1] * k - 30
        badge = ring(face({"Beaver": "Beavowl"}.get(name, name)) if c.art else None, DOTS[name], 28)
        c.image.paste(badge, (round(x - 14), round(y - 14)), badge)
        c.draw = ImageDraw.Draw(c.image)
    lines = [f"{name}: " + (f"CAM {w}" if isinstance(w, int) else tr("En la puerta") if w else tr("aún no"))
             for name, w in data["who"].items()]
    if data.get("flumpty"):
        lines.append(f"Flumpty: {tr('sitio')} {data['flumpty']}")
    for i, text in enumerate(lines):
        c.pixel((622 + (i % 2) * 190, 452 + (i // 2) * 20), text, 15, WHITE, "lm", 180)


def _monitor(c: Page, view: dict) -> None:
    c.cover("bgStatic", .82)
    c.pixel((28, 40), "CAM", 34)
    c.pixel((120, 40), tr("Clic en la cara: te asusta. Debajo: congelarlo."), 18, GRAY, width=500)
    for i, (number, art, name, key) in enumerate(FACES):
        x, y = 28 + (i % 4) * 146, 72 + (i // 4) * 188
        action = ("scare", number) if number else ("flash",)
        picture = face(art) if c.art else None
        if picture is not None:
            c.image.paste(picture, (x + 4, y + 4))
            c.draw = ImageDraw.Draw(c.image)
        c.draw.rectangle((x, y, x + 135, y + 103), outline=ON if action == c.hover else WHITE, width=3)
        c.pixel((x + 68, y + 122), name, 20, anchor="mm", width=132)
        c.hits.append(((x, y, x + 135, y + 130), action))
        if key:
            still = key in view["still"]
            c.hud((x, y + 138, x + 135, y + 170), tr("Quieto") if still else tr("Congelar"), ("still", key), still, 17)
        else:
            c.pixel((x + 68, y + 154), tr("solo fogonazo"), 16, GRAY, "mm", 132)
    if not c.put("bgMonitorMap", (616, 100), 330):
        c.draw.rectangle((622, 80, 960, 452), outline=WHITE, width=2)
    if view.get("radar"):
        _radar(c, view["radar"])
    c.hud((660, 500, 920, 540), tr("Congelar a todos"), ("still_all",), view["freeze"], 20)
    c.pixel((790, 566), tr("Noches superadas: ") + str(view["beaten"]), 18, GRAY, "mm", 300)
    c.hud((400, 556, 600, 600), tr("Volver"), ("section", "main"))
    c.pixel((28, 578), tr(view["message"]), 18, ON, width=360)
    c.draw.rectangle((8, 8, c.image.width - 9, c.image.height - 9), outline=(52, 82, 110), width=4)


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


PAGES = {"main": _main, "monitor": _monitor, "keys": _keys}


def render(view: dict) -> tuple[Image.Image, list]:
    c = Page(view.get("hover"))
    PAGES.get(view.get("section"), _main)(c, view)
    for x, mark, action in ((418, "-", ("zoom", -0.1)), (460, "+", ("zoom", 0.1)),
                            (502, "_", ("min",)), (544, "X", ("close",))):
        if view.get("section") in ("monitor", "keys"):
            x += 400 if view["section"] == "keys" else 230
        c.hud((x, 12, x + 36, 46), mark, action, size=18)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DIM, width=2)
    return c.image, c.hits


def pill(view: dict) -> Image.Image:
    c = Page(view.get("hover"), (210, 46), art=False)
    c.draw.rectangle((0, 0, 209, 45), fill=(92, 92, 92) if view.get("hover") else BOX, outline=WHITE, width=3)
    c.pixel((105, 23), "TRAINER", 24, anchor="mm")
    return c.image
