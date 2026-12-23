from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import flumpty
import flumpty_art
from i18n import tr

SIZE = (1000, 620)
WHITE, GRAY, DIM, ON = (240, 240, 244), (150, 148, 160), (84, 70, 96), (255, 214, 120)
LEFT = 40


@lru_cache(maxsize=32)
def font(size: int):
    for name in ("l_10646.ttf", "verdana.ttf", "tahoma.ttf", "arial.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


@lru_cache(maxsize=4)
def _background(size, art_ok: bool) -> Image.Image:
    w, h = size
    art = flumpty_art.sprite("menubackground") if art_ok else None
    if art is not None:
        scaled = art.resize((w, round(art.height * w / art.width)), Image.LANCZOS)
        canvas = Image.new("RGB", size, (0, 0, 0))
        canvas.paste(scaled, (0, 0))
        return canvas
    rng = np.random.default_rng(7)
    yy, xx = np.mgrid[0:h, 0:w]
    glow = 1.0 - np.clip(np.hypot((xx - w * .76) / w, (yy - h * .45) / h) * 1.7, 0, 1)
    tint = np.clip(1.0 - xx / (w * .5), 0, 1)
    base = 8 + 40 * glow + rng.normal(0, 4, (h, w))
    rgb = np.stack([base + 14 * tint, base, base + 18 * tint], axis=-1)
    return Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))


class Canvas:
    def __init__(self, hover, size=SIZE, art: bool = True):
        self.image = _background(size, art).copy()
        self.draw = ImageDraw.Draw(self.image)
        self.hover = hover
        self.hits: list = []
        self.has_art = art and flumpty_art.sprite("menubackground") is not None

    def shade(self, box, alpha: float) -> None:
        layer = Image.new("RGB", (box[2] - box[0], box[3] - box[1]), (0, 0, 0))
        self.image.paste(Image.blend(self.image.crop(box), layer, alpha), box[:2])
        self.draw = ImageDraw.Draw(self.image)

    def fade(self, top: int, full: int, alpha: float) -> None:
        w, h = self.image.size
        ramp = np.clip((np.arange(top, h) - top) / max(1, full - top), 0, 1) * alpha
        area = np.asarray(self.image.crop((0, top, w, h)), dtype=float) * (1 - ramp)[:, None, None]
        self.image.paste(Image.fromarray(area.astype("uint8")), (0, top))
        self.draw = ImageDraw.Draw(self.image)

    def text(self, xy, text: str, size: int, color=WHITE, anchor="lm", width: int = 0, glow: bool = False) -> None:
        while width and size > 11 and font(size).getlength(text) > width:
            size -= 1
        if glow:
            layer = Image.new("RGB", self.image.size, (0, 0, 0))
            ImageDraw.Draw(layer).text(xy, text, font=font(size), fill=color, anchor=anchor)
            layer = layer.filter(ImageFilter.GaussianBlur(6))
            self.image.paste(Image.composite(layer, self.image, layer.convert("L").point(lambda v: min(255, v * 2))))
            self.draw = ImageDraw.Draw(self.image)
        self.draw.text(xy, text, font=font(size), fill=color, anchor=anchor)

    def option(self, box, text: str, action, on: bool = False, size: int = 26, enabled: bool = True) -> None:
        x0, y0, x1, y1 = box
        lit = enabled and action == self.hover
        color = GRAY if not enabled else ON if on else WHITE
        self.text((x0 + 6, (y0 + y1) / 2), text, size, color, width=x1 - x0 - 10, glow=lit or on)
        if enabled:
            self.hits.append((box, action))

    def chip(self, box, text: str, action, size: int = 24, on: bool = False) -> None:
        lit = action == self.hover
        self.shade(box, .55)
        self.draw.rectangle(box, outline=ON if on else WHITE if lit else DIM, width=2)
        self.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, ON if on else WHITE, anchor="mm",
                  width=box[2] - box[0] - 8, glow=lit)
        self.hits.append((box, action))


BOX, RED = (62, 62, 62), (190, 16, 16)
KILLS = {"flumpty": "sp_kill_flumpty", "blam": "sp_kill_blam", "beaver": "sp_kill_beaver", "redman": "sp_kill_redman",
         "grunk": "sp_kill_clown", "gold": "sp_kill_golden"}


@lru_cache(maxsize=16)
def pixel_font(size: int):
    for name in ("verdanab.ttf", "arialbd.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


class Room(Canvas):

    def __init__(self, hover, size=SIZE, art: bool = True):
        super().__init__(hover, size, art=False)
        self.art = art and flumpty_art.sprite("roombg") is not None
        self.image = Image.new("RGB", size, (10, 8, 16))
        self.draw = ImageDraw.Draw(self.image)

    def pixel(self, xy, text: str, size: int = 22, color=WHITE, anchor: str = "lm", width: int = 0) -> None:
        small = max(9, size // 2)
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
        for d, ink in ((2, (0, 0, 0)), (0, color)):
            self.image.paste(Image.new("RGB", mask.size, ink), (int(x) + d, int(y) + d), mask)
        self.draw = ImageDraw.Draw(self.image)

    def hud(self, box, text: str, action, on: bool = False, size: int = 22) -> None:
        lit = action == self.hover
        self.draw.rectangle(box, fill=(150, 30, 30) if on else (92, 92, 92) if lit else BOX, outline=WHITE, width=3)
        self.pixel(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, ON if on else WHITE, "mm",
                   box[2] - box[0] - 12)
        self.hits.append((box, action))

    def put(self, name: str, xy, height: int = 0, width: int = 0, dark: float = 0.0) -> bool:
        art = flumpty_art.sprite(name) if self.art else None
        if art is None:
            return False
        k = height / art.height if height else width / art.width
        art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
        if dark:
            art = Image.blend(art, Image.new("RGB", art.size, (0, 0, 0)), dark)
        self.image.paste(art, (int(xy[0]), int(xy[1])))
        self.draw = ImageDraw.Draw(self.image)
        return True

    def cover(self, name: str, dark: float = 0.0, box=None) -> None:
        art = flumpty_art.sprite(name) if self.art else None
        if art is None:
            return
        x0, y0, x1, y1 = box or (0, 0, *self.image.size)
        w, h = x1 - x0, y1 - y0
        k = max(w / art.width, h / art.height)
        big = art.resize((round(art.width * k), round(art.height * k)), Image.LANCZOS)
        left, top = (big.width - w) // 2, (big.height - h) // 2
        self.image.paste(big.crop((left, top, left + w, top + h)), (x0, y0))
        self.draw = ImageDraw.Draw(self.image)
        if dark:
            self.shade((x0, y0, x1, y1), dark)


def clear_cache() -> None:
    flumpty_art.sprite.cache_clear()
    face.cache_clear()


@lru_cache(maxsize=16)
def face(key: str, size=(150, 104)) -> Image.Image | None:
    art = flumpty_art.sprite(KILLS[key])
    if art is None:
        return None
    box = art.convert("L").point(lambda v: 255 if v > 24 else 0).getbbox() or (0, 0, *art.size)
    art = art.crop(box)
    k = min(size[0] / art.width, size[1] / art.height)
    art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
    back = Image.new("RGB", size, (6, 4, 10))
    back.paste(art, ((size[0] - art.width) // 2, (size[1] - art.height) // 2))
    return back


def ring(picture: Image.Image | None, color, d: int = 30, letter: str = "") -> Image.Image:
    big = d * 3
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
    inner = Image.new("RGBA", (big, big), color + (255,))
    if picture is not None:
        side = min(picture.size)
        crop = picture.convert("RGBA").crop(((picture.width - side) // 2, 0, (picture.width + side) // 2, side))
        inner.paste(crop.resize((big - 12, big - 12), Image.LANCZOS), (6, 6))
    if picture is None and letter:
        ImageDraw.Draw(inner).text((big // 2, big // 2), letter[:1].upper(), font=font(round(big * .62)), fill=(10, 10, 14), anchor="mm")
    out.paste(inner, (0, 0), mask)
    ImageDraw.Draw(out).ellipse((1, 1, big - 2, big - 2), outline=color + (255,), width=9)
    ImageDraw.Draw(out).ellipse((0, 0, big - 1, big - 1), outline=(0, 0, 0, 255), width=3)
    return out.resize((d, d), Image.LANCZOS)


def _key(view: dict, action: str) -> str:
    return f" [{view['keys'][action]}]" if view["keys"].get(action) else ""


def _door(c: Room, view: dict, x: int, door: str, light: str, action: str, label: str, side: str) -> None:
    lit = view["on"].get(action)
    if not c.put(door, (x, 196), 118):
        c.draw.rectangle((x, 196, x + 72, 314), fill=RED)
    c.hits.append(((x - 6, 190, x + 80, 318), ("do", action)))
    if lit:
        c.draw.rectangle((x - 5, 191, x + 77, 315), outline=ON, width=3)
    anchor = "l" if side == "l" else "r"
    px = x + (92 if side == "l" else -20)
    c.pixel((px, 216), tr(label) + _key(view, action), 20, ON if lit else WHITE, anchor + "m", 230)


def _main(c: Room, view: dict) -> None:
    on = view["on"]
    c.cover("roombg", .42)
    left = view.get("power")
    c.put("sp_batterypower", (22, 74), 92)
    inner = (30, 100, 30 + round(140 * (1 if on.get("infinite") else (left or 0))), 126)
    if left is not None or on.get("infinite"):
        c.draw.rectangle(inner, fill=(40, 200, 60) if left is None or left > .25 else RED)
    c.pixel((22, 40), tr("Energía infinita") + _key(view, "infinite"), 22, ON if on.get("infinite") else WHITE, width=300)
    c.hits.append(((18, 24, 330, 176), ("do", "infinite")))
    hour = view["hour"]
    c.pixel((982, 64), f"{12 if hour in (None, 0) else hour} AM" if hour is not None else "-- AM", 60, WHITE, "rm")
    for x, mark, step in ((808, "<", -1), (856, ">", 1)):
        c.hud((x, 108, x + 40, 142), mark, ("clock", step), size=20)
    c.pixel((982, 160), view["status"], 22, ON, "rm", 190)
    _door(c, view, 26, "door1door", "door1light", "god", "No me matan", "l")
    _door(c, view, 902, "door2door", "door2light", "away", "Alejar a todos", "r")
    c.put("door1light", (26, 330), 118)
    c.hits.append(((20, 326, 100, 452), ("do", "power")))
    c.pixel((118, 360), tr("Energía llena") + _key(view, "power"), 20, WHITE, "lm", 230)
    c.put("door2light", (902, 330), 118)
    c.hits.append(((896, 326, 978, 452), ("do", "freeze")))
    c.pixel((882, 360), tr("Congelar a todos") + _key(view, "freeze"), 20, ON if on.get("freeze") else WHITE, "rm", 230)
    for i, (key, label) in enumerate((("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("die", "Morir"))):
        c.hud((370, 216 + i * 62, 630, 266 + i * 62), tr(label) + _key(view, key), ("do", key), on.get(key, False))
    for i, (h, label) in enumerate(view["hours"]):
        c.hud((296 + i * 70, 40, 296 + i * 70 + 62, 78), label, ("hour", h), view["hour"] == h, 18)
    for x, label, action in ((300, tr("Personajes"), ("section", "characters")),
                             (456, tr("Partida"), ("section", "game")), (612, tr("Teclas"), ("section", "keys"))):
        c.hud((x, 548, x + 144, 596), label, action, size=20)
    c.pixel((500, 524), tr(view["message"]), 18, ON, "mm", 600)


DOT = {"flumpty": (120, 140, 255), "blam": (255, 215, 60), "beaver": (170, 110, 60), "redman": (255, 50, 50),
       "grunk": (230, 140, 230), "gold": (255, 230, 120)}
def _dots(c: Room, where: dict) -> None:
    seen: dict = {}
    for key in ("flumpty", "blam", "beaver", "redman"):
        spot = where.get(key)
        if spot is None or spot not in flumpty.SPOTS:
            continue
        n = seen.get(spot, 0)
        seen[spot] = n + 1
        gx, gy = flumpty.SPOTS[spot]
        x, y = 672 + gx * 330 / 880 + n * 15 - 8, 74 + gy * 270 / 720 + (n // 2) * 12 - 6
        badge = ring(face(key, (96, 96)) if c.art else None, DOT[key], 26)
        c.image.paste(badge, (round(x - 13), round(y - 13)), badge)
        c.draw = ImageDraw.Draw(c.image)


def _where_label(where: dict, key: str) -> str:
    if key == "grunk":
        wall = where.get("grunk_wall")
        return "" if wall is None or wall < 0 else tr("En la pared") + f" {min(100, round(wall * 100 / 28))}%"
    if key == "gold":
        return tr("¡Aquí!") if where.get("gold") else ""
    if key not in where:
        return ""
    spot = where[key]
    return tr("Aún no") if spot is None else tr(flumpty.SPOT_NAMES.get(spot, "?"))


def _characters(c: Room, view: dict) -> None:
    c.cover("scamroomG", .86)
    c.pixel((26, 38), "CAM", 34)
    c.pixel((120, 38), tr("Clic en la cara: te asusta. Debajo: quieto y alejar."), 18, GRAY, width=560)
    for i, (key, name, kill) in enumerate(view["characters"]):
        x, y = 26 + (i % 3) * 218, 74 + (i // 3) * 216
        picture = face(key) if c.art else None
        if picture is not None:
            c.image.paste(picture, (x + 3, y + 3))
            c.draw = ImageDraw.Draw(c.image)
        c.draw.rectangle((x, y, x + 156, y + 110), outline=ON if ("scare", kill) == c.hover else WHITE, width=3)
        place = _where_label(view.get("where") or {}, key)
        if place:
            c.draw.rectangle((x + 3, y + 84, x + 153, y + 107), fill=(0, 0, 0))
            c.draw.ellipse((x + 8, y + 90, x + 20, y + 102), fill=DOT[key])
            c.pixel((x + 26, y + 96), place, 15, ON, "lm", 124)
        c.pixel((x + 78, y + 128), name, 20, anchor="mm", width=156)
        c.hits.append(((x, y, x + 156, y + 140), ("scare", kill)))
        still = key in view["still"]
        c.hud((x, y + 146, x + 74, y + 178), tr("Quieto") if still else tr("Parar"), ("still", key), still, 15)
        c.hud((x + 82, y + 146, x + 156, y + 178), tr("Alejar"), ("away", key), size=15)
    map_art = flumpty_art.sprite("scamborder") if c.art else None
    if map_art is not None:
        part = map_art.crop((830, 280, 1270, 640))
        c.image.paste(part.resize((330, 270), Image.LANCZOS), (672, 74))
        c.draw = ImageDraw.Draw(c.image)
    c.draw.rectangle((672, 74, 1001, 343), outline=WHITE, width=3)
    _dots(c, view.get("where") or {})
    c.hud((672, 362, 972, 408), tr("Congelar a todos"), ("still_all",), view["freeze"], 20)
    c.hud((672, 420, 972, 466), tr("Alejar a todos"), ("away", None), size=20)
    c.hud((400, 556, 600, 600), tr("Volver"), ("section", "main"))
    c.pixel((26, 582), tr(view["message"]), 18, ON, width=360)


def _game(c: Room, view: dict) -> None:
    c.cover("menubackground", .72)
    hard, star = view["unlocked"]
    c.pixel((40, 44), tr("Partida"), 40)
    c.put("menubutton2", (40, 120), 40) or c.pixel((40, 138), "Hard Boiled Mode", 28)
    c.pixel((500, 138), tr("sí") if hard else tr("no"), 28, ON if hard else GRAY)
    c.put("menustar", (40, 196), 76)
    c.pixel((140, 232), tr("Estrella: ") + (tr("sí") if star else tr("no")), 28, ON if star else GRAY, width=320)
    c.hud((40, 304, 420, 352), tr("Desbloquear todo"), ("unlock",), hard and star, 22)
    c.pixel((40, 378), tr("Antes de cambiar la partida se guarda una copia."), 18, GRAY, width=900)
    c.hud((40, 420, 420, 468), tr("Modo debug del juego"), ("debug",), view["debug"], 22)
    for i, line in enumerate((tr("Enciende las teclas de prueba que dejó el creador, dentro de la noche:"),
                              tr("5 / 6 = las 5 AM    C = las 4 AM    P = sin energía    B = lanza a Beaver"),
                              tr("Y saca arriba los temporizadores y las posiciones."))):
        c.pixel((40, 496 + i * 24), line, 18, GRAY if i == 0 else WHITE, width=920)
    c.hud((400, 556, 600, 600), tr("Volver"), ("section", "main"))
    c.pixel((620, 578), tr(view["message"]), 18, ON, width=360)


def _keys(c: Room, view: dict) -> None:
    c.cover("bg_gameover", .8)
    c.pixel((40, 44), tr("Teclas"), 40)
    c.pixel((40, 92), tr("Elige una acción y pulsa F5-F7, F9-F12 o un número del teclado numérico."), 18, GRAY, width=920)
    c.pixel((40, 116), tr("Clic derecho: quitar la tecla."), 18, GRAY)
    for i, (key, label) in enumerate(view["bindable"]):
        y = 142 + i * 46
        waiting = view["waiting"] == key
        bound = tr("pulsa una tecla...") if waiting else view["keys"].get(key) or "---"
        lit = waiting or c.hover == ("bind", key)
        c.pixel((60, y + 18), tr(label), 24, ON if lit else WHITE, width=480)
        c.pixel((600, y + 18), bound, 24, ON if waiting else WHITE, width=340)
        c.hits.append(((50, y, 560, y + 38), ("bind", key)))
    c.hud((400, 556, 600, 600), tr("Volver"), ("section", "main"))


PAGES = {"main": _main, "characters": _characters, "game": _game, "keys": _keys}


def render(view: dict) -> tuple[Image.Image, list]:
    c = Room(view.get("hover"))
    section = view.get("section")
    PAGES.get(section, _main)(c, view)
    for i, (mark, action) in enumerate((("-", ("zoom", -0.1)), ("+", ("zoom", 0.1)), ("_", ("min",)), ("X", ("close",)))):
        x = 790 + i * 42 if section in (None, "main") else 840 + i * 40
        y = 556 if section in (None, "main") else 12
        c.hud((x, y, x + 36, y + 30), mark, action, size=16)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DIM, width=2)
    return c.image, c.hits


def pill(view: dict) -> Image.Image:
    c = Room(view.get("hover"), (210, 46), art=False)
    c.draw.rectangle((0, 0, 209, 45), fill=(92, 92, 92) if view.get("hover") else BOX, outline=WHITE, width=3)
    c.pixel((105, 23), "TRAINER", 24, anchor="mm")
    return c.image


def hit(hits, x: float, y: float):
    for (x0, y0, x1, y1), action in reversed(hits):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return action
    return None
