from __future__ import annotations

import io
import textwrap
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from candy2_screen import hit
from i18n import tr

SIZE = (900, 600)
SOUND_ROWS = 12
BLACK, WHITE, GRAY, DIM = (18, 19, 20), (240, 240, 240), (168, 172, 176), (74, 76, 80)
SKY, BLUE, GREEN, RED, PURPLE = (88, 170, 228), (36, 98, 172), (46, 200, 98), (196, 44, 44), (98, 34, 78)
GRADIENTS = {"blue": ((50, 130, 214), (22, 52, 96)), "green": ((50, 206, 104), (22, 92, 48)), "red": ((206, 48, 48), (92, 20, 22))}
NAMES = ("Bonnie", "Chica", "Freddy", "Foxy", "Sparky")
COLORS = {"Bonnie": (140, 104, 224), "Chica": (222, 190, 50), "Freddy": (206, 126, 58), "Foxy": (214, 78, 70), "Sparky": (180, 140, 90)}
ROW = {"Donavan": 0, "Freddy": 1, "Bonnie": 2, "Chica": 3, "Foxy": 4}
APPS = (("main", "Vigilancia", "map", "blue"), ("ai", "Personal", "avatar", "red"), ("nights", "Noches", "catalog", "green"),
        ("scenes", "Escenas", "film", "blue"), ("save", "Partida", "unlocks", "red"), ("keys", "Teclas", "mouse", "green"))
PLACES = {"1A": (252, 158), "1B": (252, 250), "1C": (104, 280), "2A": (184, 370), "2B": (184, 452), "3": (128, 384), "4A": (318, 370),
          "4B": (318, 452), "5": (52, 190), "6": (400, 366), "7": (490, 236), "8": (480, 160), "9": (300, 80), "OFFICE": (255, 446),
          "LEFT": (196, 446), "RIGHT": (314, 446)}
CROP, MAP_AT, MAP_SCALE = (16, 16, 540, 484), (122, 50), 0.86
TIPS = {"main": "¡Hola! Abre una noche y te chivo dónde está cada uno.",
        "night": "Si alguno sale en rojo, lo tienes en la puerta.",
        "ai": "Pon la IA de cada uno y pulsa Aplicar: se queda aunque el juego la cambie. Otro clic la suelta.",
        "nights": "Son repeticiones: puedes jugarlas todas sin mover tu historia.",
        "scenes": "Las escenas del juego, cuando quieras. Se guarda copia de tu partida antes de saltar.",
        "save": "Antes de tocar tu partida guardo una copia en la carpeta del launcher.",
        "keys": "Elige una acción y pulsa F5-F7, F10-F12 o un número del teclado numérico. Clic derecho: quitarla."}

_art: dict[str, Image.Image] = {}
_fonts: dict[str, bytes] = {}


def set_art(images: dict | None, fonts: dict | None = None) -> None:
    _art.clear()
    _art.update(images or {})
    _fonts.clear()
    _fonts.update(fonts or {})
    for cached in (font, _desktop, _map, _sprite, _bar, _icon, _thumb):
        cached.cache_clear()


@lru_cache(maxsize=48)
def font(size: int, face: str = "lcd"):
    if face in _fonts:
        return ImageFont.truetype(io.BytesIO(_fonts[face]), size)
    for name in ("consolab.ttf" if face == "pixel" else "consola.ttf", "lucon.ttf", "arial.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def clean(text: str) -> str:
    for old, new in (("« ", '"'), (" »", '"'), ("«", '"'), ("»", '"'), ("—", "-"), ("–", "-"), ("−", "-"), ("…", "..."), ("×", "x"), ("œ", "oe"), ("’", "'"),
                     ("\u202f", " "), ("\xa0", " ")):
        text = text.replace(old, new)
    return text


@lru_cache(maxsize=2)
def _desktop() -> Image.Image:
    wall = _art.get("wall")
    if wall is None:
        return Image.new("RGB", SIZE, SKY)
    left = (wall.width - SIZE[0]) // 2
    return wall.convert("RGB").crop((left, 0, left + SIZE[0], SIZE[1]))


@lru_cache(maxsize=64)
def _bar(color: str, w: int, h: int) -> Image.Image:
    art = _art.get(color)
    if art is not None:
        return art.convert("RGB").crop((3, 3, art.width - 3, art.height - 3)).resize((w, h), Image.LANCZOS)
    top, bottom = GRADIENTS[color]
    strip = Image.new("RGB", (1, h))
    for y in range(h):
        strip.putpixel((0, y), tuple(round(a + (b - a) * y / max(1, h - 1)) for a, b in zip(top, bottom)))
    return strip.resize((w, h))


@lru_cache(maxsize=2)
def _map(dim: bool = False) -> Image.Image:
    x0, y0, x1, y1 = CROP
    size = (round((x1 - x0) * MAP_SCALE), round((y1 - y0) * MAP_SCALE))
    if "walls" not in _art:
        image = Image.new("RGB", size, (40, 22, 40))
        ImageDraw.Draw(image).rectangle((0, 0, size[0] - 1, size[1] - 1), outline=DIM)
        return image
    image = Image.new("RGB", _art["walls"].size, (0, 0, 0))
    inside = Image.new("L", image.size, 0)
    d = ImageDraw.Draw(inside)
    for box in ((176, 24, 434, 150), (24, 134, 82, 230), (76, 140, 436, 324), (430, 116, 534, 194), (430, 190, 514, 314), (92, 342, 164, 412),
                (160, 310, 350, 476), (346, 318, 456, 404), (432, 300, 478, 324)):
        d.rectangle(box, fill=255)
    if "floor" in _art:
        image.paste(_art["floor"].convert("RGB"), (0, 0), inside)
    for key in ("stuff", "decor", "tables", "walls"):
        if key in _art:
            image.paste(_art[key], (0, 0), _art[key])
    image = image.crop(CROP).resize(size, Image.LANCZOS)
    return ImageEnhance.Brightness(image).enhance(0.35) if dim else image


@lru_cache(maxsize=32)
def _sprite(name: str, height: int) -> Image.Image | None:
    sheet = _art.get("sparky" if name == "Sparky" else "chars")
    if sheet is None:
        return None
    top = 0 if name == "Sparky" else ROW[name] * 70
    cell = sheet.crop((2, top + 2, 52, top + 69))
    box = cell.getbbox()
    cell = cell.crop(box) if box else cell
    return cell.resize((max(1, round(cell.width * height / cell.height)), height), Image.NEAREST)


@lru_cache(maxsize=16)
def _icon(name: str, side: int) -> Image.Image:
    if name in ("avatar", "catalog", "unlocks") and name in _art:
        return _art[name].resize((side, side), Image.LANCZOS)
    tile = Image.new("RGBA", (side, side), WHITE + (255,))
    tile.paste(_bar({"map": "blue", "mouse": "green", "film": "blue"}.get(name, "red"), side - 4, side - 4), (2, 2))
    if name == "map" and "walls" in _art:
        small = _art["walls"].crop(CROP).resize((side - 10, side - 14), Image.LANCZOS)
        white = Image.new("RGBA", small.size, WHITE + (255,))
        tile.paste(white, (5, 7), small.getchannel("A"))
    elif name in _art:
        art = _art[name]
        inner = side - 18
        k = min(inner / art.width, inner / art.height)
        art = art.resize((round(art.width * k), round(art.height * k)), Image.NEAREST if name == "mouse" else Image.LANCZOS)
        tile.paste(art, ((side - art.width) // 2, (side - art.height) // 2), art)
    return tile


@lru_cache(maxsize=64)
def _thumb(key: str, w: int, h: int, lit: bool = False) -> Image.Image:
    image = Image.new("RGB", (w, h), (10, 10, 14))
    art = _art.get(key)
    if key == "n11":
        d = ImageDraw.Draw(image)
        for i, name in enumerate(("Freddy", "Bonnie", "Chica", "Foxy")):
            x, y = i % 2 * w // 2, i // 2 * h // 2
            d.rectangle((x + 2, y + 2, x + w // 2 - 3, y + h // 2 - 3), fill=tuple(v // 4 for v in COLORS[name]))
            face = _sprite(name, 40)
            if face is not None:
                image.paste(face, (x + (w // 2 - face.width) // 2, y + 5), face)
    elif art is not None:
        k = max(w / art.width, h / art.height) if key != "n12" else min(w / art.width, h / art.height)
        art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
        image.paste(art, ((w - art.width) // 2, (h - art.height) // 2), art)
    return ImageEnhance.Brightness(image).enhance(1.35) if lit else image


class Canvas:
    def __init__(self, hover, image):
        self.image, self.draw, self.hover, self.hits = image, ImageDraw.Draw(image), hover, []

    def paste(self, art, at) -> None:
        if art is not None:
            self.image.paste(art, (round(at[0]), round(at[1])), art if art.mode == "RGBA" else None)

    def text(self, xy, text: str, size: int = 16, color=WHITE, anchor="lm", width: int = 0, face: str = "lcd") -> None:
        text = clean(text)
        while width and size > 9 and font(size, face).getlength(text) > width:
            size -= 1
        self.draw.text(xy, text, font=font(size, face), fill=color, anchor=anchor)

    def block(self, xy, text: str, width: int, size: int = 15, color=GRAY, lines: int = 9, step: int = 0) -> int:
        text = clean(text)
        while True:
            chars = max(8, int(width / max(1.0, font(size, "text").getlength("n"))))
            rows = textwrap.wrap(text, chars) or [""]
            if len(rows) <= lines or size <= 11:
                break
            size -= 1
        step = step or size + 4
        for i, row in enumerate(rows):
            self.draw.text((xy[0], xy[1] + i * step), row, font=font(size, "text"), fill=color, anchor="la")
        return xy[1] + len(rows) * step

    def button(self, box, text: str, action, on: bool = False, size: int = 16, color: str = "") -> None:
        x0, y0, x1, y1 = box
        lit = action == self.hover
        if on or color:
            self.image.paste(_bar(color or "green", x1 - x0, y1 - y0), (x0, y0))
            self.draw.rectangle(box, outline=WHITE, width=2 if on or lit else 1)
        else:
            self.draw.rectangle(box, fill=(74, 76, 82) if lit else (48, 49, 53), outline=WHITE if lit else GRAY, width=1)
        self.text(((x0 + x1) / 2, (y0 + y1) / 2), text, size, WHITE, "mm", x1 - x0 - 10)
        self.hits.append((box, action))

    def meter(self, box, part: float, color: str = "green") -> None:
        x0, y0, x1, y1 = box
        self.draw.rectangle(box, fill=(34, 35, 38), outline=GRAY)
        w = round((x1 - x0 - 3) * max(0.0, min(1.0, part)))
        if w > 0:
            self.image.paste(_bar(color, w, y1 - y0 - 3), (x0 + 2, y0 + 2))


def _shell(c: Canvas, view: dict) -> None:
    section = view["section"]
    for i, (key, name, icon, _color) in enumerate(APPS):
        y = 12 + i * 78
        action = ("section", key)
        if key == section or action == c.hover:
            c.draw.rectangle((6, y - 4, 103, y + 70), fill=(58, 128, 190) if key == section else (72, 148, 206))
        c.paste(_icon(icon, 48), (31, y))
        c.text((55, y + 59), tr(name), 15, WHITE, "mm", 94)
        c.hits.append(((6, y - 4, 103, y + 70), action))
    _key, name, _icon_name, color = next(a for a in APPS if a[0] == section)
    c.draw.rectangle((112, 10, 890, 538), fill=BLACK, outline=WHITE, width=2)
    c.image.paste(_bar(color, 774, 28), (114, 12))
    c.draw.line((114, 40, 888, 40), fill=WHITE)
    c.text((124, 27), tr(name), 15, WHITE, "lm", 300, face="pixel")
    c.text((640, 27), "In Real Time", 15, WHITE, "rm")
    for x, mark, action in ((762, "-", ("zoom", -0.1)), (793, "+", ("zoom", 0.1)), (824, "_", ("min",)), (855, "X", ("close",))):
        box = (x, 14, x + 26, 37)
        c.draw.rectangle(box, fill=(110, 112, 118) if c.hover == action else (58, 59, 63), outline=WHITE)
        c.text((x + 13, 26), mark, 16, WHITE, "mm")
        c.hits.append((box, action))
    said = view["message"]
    pose = "helpy2" if said else {"main": "helpy1", "nights": "helpy1"}.get(section, "helpy0")
    c.draw.rectangle((112, 548, 890, 592), fill=BLACK, outline=WHITE, width=2)
    c.draw.polygon(((112, 560), (98, 568), (112, 576)), fill=WHITE)
    helpy = _art.get(pose)
    if helpy is not None:
        c.paste(helpy, (4, SIZE[1] - helpy.height))
    c.block((124, 555), tr(said or TIPS["night" if section == "main" and view["status"] else section]), 756, 15, WHITE if said else GRAY, 2, 17)


def _hour(h: int) -> str:
    return f"{12 if h == 0 else h} AM"


def _spot(cam: str, i: int, crowd: int) -> tuple[float, float]:
    x, y = PLACES[cam]
    if crowd > 1:
        x += (i - (crowd - 1) / 2) * 30
    return MAP_AT[0] + (x - CROP[0]) * MAP_SCALE, MAP_AT[1] + (y - CROP[1]) * MAP_SCALE


def _radar(c: Canvas, status: dict | None) -> None:
    c.paste(_map(not status), MAP_AT)
    w, h = _map().size
    c.draw.rectangle((MAP_AT[0] - 1, MAP_AT[1] - 1, MAP_AT[0] + w, MAP_AT[1] + h), outline=GRAY)
    if not status:
        return
    groups: dict = {}
    for name, cam in zip(NAMES, status["places"]):
        if cam in PLACES:
            groups.setdefault(cam, []).append(name)
    x, y = _spot("OFFICE", 0, 1)
    c.paste(_sprite("Donavan", 30), (x - 11, y - 15))
    for cam, names in groups.items():
        for i, name in enumerate(names):
            x, y = _spot(cam, i, len(names))
            art = _sprite(name, 34)
            if cam in ("LEFT", "RIGHT", "OFFICE"):
                c.draw.rectangle((x - 15, y - 21, x + 15, y + 20), outline=(255, 60, 60), width=2)
            if art is not None:
                c.paste(art, (x - art.width / 2, y - 17))
            else:
                c.draw.ellipse((x - 8, y - 8, x + 8, y + 8), fill=COLORS[name])


def _where(cam) -> str:
    if cam is None:
        return tr("no está")
    return {"LEFT": tr("¡puerta izq.!"), "RIGHT": tr("¡puerta der.!"), "OFFICE": tr("¡oficina!")}.get(cam, f"CAM {cam}")


def _main(c: Canvas, view: dict) -> None:
    status = view["status"]
    _radar(c, status)
    if not status:
        x, y = MAP_AT[0] + _map().width / 2, MAP_AT[1] + 180
        c.text((x, y), tr(view["where"]), 17, WHITE, "mm", 420)
    for i, name in enumerate(NAMES):
        x = 122 + i * 91
        c.draw.rectangle((x, 462, x + 86, 530), fill=(30, 31, 34), outline=DIM)
        c.paste(_sprite(name, 44), (x + 4, 474))
        level = str(status["levels"][i]) if status else "-"
        cam = status["places"][i] if status else None
        near = cam in ("LEFT", "RIGHT", "OFFICE")
        c.text((x + 82, 474), name, 13, COLORS[name], "rm", 50)
        c.text((x + 82, 495), f"{tr('IA')} {level}", 15, WHITE, "rm", 48)
        c.text((x + 82, 516), _where(cam) if status else "-", 13, (255, 90, 90) if near else GRAY, "rm", 78)
    x0, x1 = 590, 880
    title = tr(status["name"]) if status else tr("Sin noche en marcha")
    c.text((x0, 58), title, 17, WHITE, "lm", 180)
    c.text((x1, 60), _hour(status["hour"]) if status else "-- AM", 17, WHITE, "rm", face="pixel")
    c.meter((x0, 78, x1, 96), status["power"] / 100 if status else 0, "green" if status and status["power"] > 25 else "red")
    c.text(((x0 + x1) / 2, 88), f"{tr('Energía')} {status['power']}%" if status else tr("Energía"), 14, WHITE, "mm")
    on = {"power": view["power"], "stop": view["stop_clock"], "freeze": view["freeze"], "safe": view["safe"], "blind": view["blind"], "rare": view["rare"],
          "hour": view["skipping"]}
    for i, (key, label) in enumerate(view["actions"]):
        y = 106 + i * 38
        text = tr(label) + (f" [{view['keys'][key]}]" if view["keys"].get(key) else "")
        c.button((x0, y, x1, y + 32), text, ("do", key), on.get(key, False), 16, "blue" if key in ("hour", "win") and not on.get(key) else "")
    y = 106 + len(view["actions"]) * 38 + 8
    c.text((x0, y + 16), tr("Velocidad"), 16, GRAY, "lm", 90)
    for i, speed in enumerate(view["speeds"]):
        x = x0 + 98 + i * 49
        c.button((x, y, x + 44, y + 32), f"x{speed}", ("speed", speed), view["speed"] == speed)


def _ai(c: Canvas, view: dict) -> None:
    c.text((126, 62), tr("El personal de esta noche"), 20, WHITE, width=740)
    live = view["status"]["levels"] if view["status"] else None
    for i, name in enumerate(NAMES):
        x = 126 + i * 152
        c.draw.rectangle((x, 84, x + 142, 262), fill=(30, 31, 34), outline=COLORS[name], width=2)
        art = _sprite(name, 134)
        if art is not None:
            c.paste(art, (x + 71 - art.width / 2, 106))
        c.text((x + 8, 96), name, 15, COLORS[name])
        c.text((x + 134, 96), str(live[i]) if live else "-", 15, GRAY, "rm")
        c.text((x + 71, 288), str(view["levels"][i]), 26, WHITE, "mm", face="pixel")
        c.button((x, 312, x + 66, 344), "-", ("level", i, -1), size=22)
        c.button((x + 76, 312, x + 142, 344), "+", ("level", i, 1), size=22)
    for j, n in enumerate((0, 5, 10, 20)):
        c.button((126 + j * 122, 364, 238 + j * 122, 396), tr(f"Todos a {n}"), ("preset", n))
    c.button((126, 412, 420, 456), tr("Soltar IA") if view["hold"] else tr("Aplicar"), ("apply",), view["hold"], 20, "red")
    c.block((436, 412), tr("El número de arriba a la derecha es la IA que llevan ahora. La rueda del ratón sube y baja de 2 en 2."), 440, 15, GRAY, 3)
    c.block((126, 474), tr("Sparky solo anda en la noche 6 (CAM 5). En las demás, subirle la IA no lo hace aparecer."), 750, 14, GRAY, 2)


def _nights(c: Canvas, view: dict) -> None:
    c.text((126, 60), tr("Historia"), 18, WHITE)
    c.text((126, 236), tr("Desafíos"), 18, WHITE)
    for row, nights in enumerate((view["nights"], view["challenges"])):
        for i, (index, label) in enumerate(nights):
            x, y = 126 + i * 108, 76 + row * 176
            action = ("night", index)
            lit = action == c.hover
            c.image.paste(_thumb(f"n{index}", 98, 98, lit), (x, y))
            c.draw.rectangle((x - 1, y - 1, x + 98, y + 98), outline=WHITE if lit else GRAY, width=2 if lit else 1)
            c.draw.rectangle((x - 1, y + 101, x + 98, y + 127), fill=PURPLE if lit else (58, 24, 52), outline=WHITE if lit else GRAY)
            c.text((x + 49, y + 114), tr(label), 14, WHITE, "mm", 92)
            c.hits.append(((x - 1, y - 1, x + 98, y + 127), action))
    c.block((126, 400), tr("Pasa primero por la pizzería y desde allí abre la noche: tarda unos 8 segundos. Vale desde el título en adelante."), 750, 15, GRAY, 2)
    c.block((126, 446), tr("El modo de 6 horas dura 6 horas de verdad (una por hora de juego). Con «6 AM» ves su final secreto y cobras 10 millones."),
            750, 15, GRAY, 2)
    c.block((126, 492), tr("En la noche 3 manda Foxy: el reloj va por fases suyas, así que pasar la hora puede no hacer nada. «6 AM» sí."), 750, 15, GRAY, 2)


def _scenes(c: Canvas, view: dict) -> None:
    for i, (scene, label) in enumerate(view["scenes"]):
        x, y = 126 + i % 4 * 190, 56 + i // 4 * 152
        action = ("scene", scene)
        lit = action == c.hover
        c.image.paste(_thumb(f"s{i}", 178, 110, lit), (x, y))
        c.draw.rectangle((x - 1, y - 1, x + 178, y + 110), outline=WHITE if lit else GRAY, width=2 if lit else 1)
        c.draw.rectangle((x - 1, y + 113, x + 178, y + 139), fill=BLUE if lit else (24, 48, 82), outline=WHITE if lit else GRAY)
        c.text((x + 89, y + 126), tr(label), 15, WHITE, "mm", 168)
        c.hits.append(((x - 1, y - 1, x + 178, y + 139), action))
    c.button((126, 372, 374, 410), tr("Ir a la pizzería"), ("scene", "Minimap"), size=17, color="green")
    c.button((386, 372, 634, 410), tr("Ir al título"), ("scene", "Title"), size=17, color="red")
    y = c.block((126, 428), tr("El hombre morado empieza en la pizzería y al avanzar cambia el nombre de tu partida a Michael: es parte del juego."), 750, 15,
                GRAY, 2)
    c.block((126, y + 8), tr("La escena final arranca la última noche de la historia tal cual."), 750, 15, GRAY, 2)
    if view["demo"]:
        c.button((646, 372, 873, 410), tr("Ver la demo"), ("demo",), size=17, color="blue")


def _save(c: Canvas, view: dict) -> None:
    p = view["progress"]
    if not p:
        c.text((501, 280), tr("Abre el juego y espera al título."), 18, GRAY, "mm", 700)
        return
    c.text((126, 64), tr("Dinero"), 18, WHITE)
    c.text((872, 64), f"${p['cash']:,}", 20, GREEN, "rm", 420, face="pixel")
    for i, n in enumerate((100, 1000, 10000, 1000000)):
        c.button((126 + i * 189, 86, 306 + i * 189, 118), f"+${n:,}", ("cash", n))
    c.text((126, 146), tr("Noche de la historia"), 18, WHITE)
    c.button((372, 130, 410, 162), "-", ("story", -1), size=20)
    c.text((436, 147), str(p["night"]), 20, WHITE, "mm", face="pixel")
    c.button((462, 130, 500, 162), "+", ("story", 1), size=20)
    c.button((622, 130, 873, 162), tr("Guardar partida ahora"), ("savenow",), color="blue")
    rows = (("areas", "Zonas de la pizzería", 8), ("papers", "Papeles del hermano", 11), ("cutscenes", "Vídeos de la F.E.C.", 3),
            ("challenges", "Desafíos ganados", 5), ("six", "Estrella de 6 horas", 1))
    for i, (key, label, total) in enumerate(rows):
        y = 182 + i * 38
        have = min(total, int(p[key]))
        c.text((126, y + 16), tr(label), 16, WHITE, "lm", 228)
        c.meter((362, y + 6, 560, y + 26), have / total)
        c.text((598, y + 16), f"{have}/{total}", 16, WHITE, "mm")
        c.button((640, y, 873, y + 32), tr("Completo") if have >= total else tr("Desbloquear"), ("unlock", key), have >= total)
    c.button((126, 382, 494, 420), tr("Desbloquear todo"), ("unlock", "all"), size=18, color="red")
    c.button((505, 382, 873, 420), tr("Menú de pruebas del juego (F9)"), ("debug",), view["debug"], 16)
    c.block((126, 434), tr("Con las zonas compradas los animatrónicos de la pizzería dejan de perseguirte (basta el escenario)."), 750, 15, GRAY, 2)
    c.block((126, 480), tr("El menú de pruebas lo dejaron dentro los creadores. Se activa al reabrir el juego: F9 enseña y cambia toda la partida."), 750, 15,
            GRAY, 2)


def _keys(c: Canvas, view: dict) -> None:
    for i, (key, label) in enumerate(view["actions"]):
        y = 58 + i * 46
        waiting = view["waiting"] == key
        c.button((126, y, 560, y + 38), tr(label), ("bind", key), waiting, 17)
        bound = tr("pulsa una tecla...") if waiting else view["keys"].get(key) or "-"
        c.text((590, y + 19), bound, 18, GREEN if waiting else WHITE, "lm", 280)


PAGES = {"main": _main, "ai": _ai, "nights": _nights, "scenes": _scenes, "save": _save, "keys": _keys}


def render(view: dict) -> tuple[Image.Image, list]:
    c = Canvas(view.get("hover"), _desktop().copy())
    _shell(c, view)
    PAGES[view["section"]](c, view)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=WHITE, width=1)
    return c.image, c.hits


def pill(view: dict) -> Image.Image:
    c = Canvas(view.get("hover"), Image.new("RGB", (196, 44), BLACK))
    c.image.paste(_bar("green" if view.get("hover") else "blue", 192, 40), (2, 2))
    art = _sprite("Freddy", 34)
    if art is not None:
        c.paste(art, (10, 5))
    c.text((116, 23), "TRAINER", 17, WHITE, "mm", face="pixel")
    c.draw.rectangle((0, 0, 195, 43), outline=WHITE, width=2)
    return c.image
