from __future__ import annotations

import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import tjoc
from candy2_screen import hit
from i18n import tr

SIZE = (860, 580)
SOUND_ROWS = 12
GLASS = (22, 22, 838, 530)
WHITE, GRAY, DIM = (226, 228, 230), (142, 146, 150), (62, 64, 68)
RED, BLUE, GREEN = (255, 96, 84), (120, 168, 255), (108, 236, 140)
PAGES = (("main", "Noche"), ("chat", "Monitor"), ("room", "Parcela"), ("keys", "Teclas"))
ONLY_DEV = ("chat", "room")
COLORS = ("#ffffff", "#ff2030", "#ff9020", "#ffe040", "#30ff60", "#30d0ff", "#5060ff", "#e050ff")
ENTRY = (52, 206, 808, 244)
CLIP_ROWS = 9
SPEEDS = ((0.0, "Pausa"), (0.25, "x0.25"), (0.5, "x0.5"), (1.0, "x1"), (2.0, "x2"))
LAMPS = ((0, "Apagada"), (1, "Poca"), (2, "Normal"), (3, "Mucha"))
MOVES = (("here", "Delante de mí"), ("far", "Alejar"), ("near", "Acercar"), ("left", "Izquierda"), ("right", "Derecha"), ("up", "Subir"),
         ("down", "Bajar"), ("turn-", "Girar -"), ("turn+", "Girar +"), ("big", "Más grande"), ("small", "Más pequeño"))
FACES = {"freddy": ("SK_Ignited_Freddy", 0.36, 0.0, 0.26), "bonnie": ("SK_Ignited_Bonnie", 0.13, 0.11, 0.30), "chica": ("Ignited_Chica_send", 0.28, 0.0, 0.46),
         "foxy": ("SK_Ignited_Foxy_OLD", 0.38, 0.0, 0.23), "inner": ("SK_Inner_Freddy", 0.36, 0.0, 0.28), "cake": ("SK_IgnitedCupcake_3", 0.0, 0.34, 1.0),
         "creator": ("SK_TheCreator", 0.32, 0.0, 0.36)}
TIPS = {"main": "Creator te vigila. Pulsa un poder para encenderlo.", "chat": "Pulsa la casilla y escribe: sale en su monitor letra a letra. Intro: mensaje nuevo.",
        "room": "Un sitio fuera del mapa para mirar a todos con calma. Levántate de la silla antes de ir.",
        "keys": "Elige una acción y pulsa F5-F7, F9-F12 o un número del teclado numérico. Clic derecho: quitarla."}

_faces: dict[str, Image.Image] = {}


def load_art(folder: Path | None) -> None:
    _faces.clear()
    _face.cache_clear()
    for key, (name, x, y, w) in FACES.items():
        path = folder / f"{name}.png" if folder else None
        if path and path.is_file():
            with Image.open(path) as image:
                side = round(w * image.width)
                left, top = round(x * image.width), round(y * image.height)
                _faces[key] = image.convert("RGB").crop((left, top, left + side, top + side)).resize((92, 92), Image.LANCZOS)


@lru_cache(maxsize=16)
def _face(key: str, lit: bool) -> Image.Image | None:
    image = _faces.get(key)
    if image is None:
        return None
    return image if lit else Image.blend(image, Image.new("RGB", image.size), 0.35)


@lru_cache(maxsize=24)
def font(size: int):
    for name in ("consolab.ttf", "lucon.ttf", "arialbd.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


@lru_cache(maxsize=1)
def _monitor() -> Image.Image:
    image = Image.new("RGB", SIZE, (12, 12, 13))
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=(46, 47, 50), width=2)
    x0, y0, x1, y1 = GLASS
    d.rectangle((x0 - 4, y0 - 4, x1 + 4, y1 + 4), fill=(4, 4, 5), outline=(30, 31, 33))
    w, h = x1 - x0, y1 - y0
    dice = random.Random(7)
    grain = Image.frombytes("L", (w // 2, h // 2), bytes(dice.choice((6, 9, 12, 16, 24)) for _ in range((w // 2) * (h // 2))))
    glass = grain.resize((w, h), Image.NEAREST).convert("RGB")
    lines = ImageDraw.Draw(glass)
    for y in range(0, h, 3):
        lines.line((0, y, w, y), fill=(5, 5, 6))
    image.paste(glass, (x0, y0))
    d.text((SIZE[0] / 2, 555), "SPARK", font=font(13), fill=(120, 122, 126), anchor="mm")
    return image


class Canvas:
    def __init__(self, hover):
        self.image, self.hover, self.hits = _monitor().copy(), hover, []
        self.draw = ImageDraw.Draw(self.image)
        self.glow = Image.new("RGB", SIZE)
        self.light = ImageDraw.Draw(self.glow)

    def text(self, xy, text: str, size: int = 15, color=WHITE, anchor="lm", width: int = 0) -> None:
        while width and size > 9 and font(size).getlength(text) > width:
            size -= 1
        for d in (self.draw, self.light):
            d.text(xy, text, font=font(size), fill=color, anchor=anchor)

    def button(self, box, text: str, action, on: bool = False, size: int = 14, color=WHITE) -> None:
        x0, y0, x1, y1 = box
        lit = action == self.hover
        if on:
            self.draw.rectangle(box, fill=tuple(v // 5 for v in color), outline=color, width=2)
        else:
            self.draw.rectangle(box, fill=(34, 35, 38) if lit else (13, 13, 15), outline=color if lit else DIM)
        self.text(((x0 + x1) / 2, (y0 + y1) / 2), text, size, color if on or lit else GRAY, "mm", x1 - x0 - 10)
        self.hits.append((box, action))

    def done(self) -> Image.Image:
        from PIL import ImageChops
        return ImageChops.add(self.image, self.glow.filter(ImageFilter.GaussianBlur(4)).point(lambda v: v * 6 // 10))


def _shell(c: Canvas, view: dict) -> None:
    c.text((40, 44), "Creator.", 17)
    x = 142
    for key, name in PAGES:
        if key in ONLY_DEV and not view["dev"]:
            continue
        label = tr(name)
        w = round(font(15).getlength(label)) + 26
        c.button((x, 31, x + w, 57), label, ("section", key), view["section"] == key, 15, RED)
        x += w + 8
    for x, mark, action in ((714, "-", ("zoom", -0.1)), (744, "+", ("zoom", 0.1)), (774, "_", ("min",)), (804, "x", ("close",))):
        c.button((x, 32, x + 25, 56), mark, action)
    c.draw.line((40, 68, 820, 68), fill=DIM)
    said = view["message"]
    c.draw.line((40, 490, 820, 490), fill=DIM)
    c.text((40, 510), "> " + tr(said or TIPS[view["section"]]), 14, WHITE if said else BLUE, "lm", 760)
    led = GREEN if view["online"] else RED
    c.draw.ellipse((820, 550, 830, 560), fill=(255, 180, 60) if view["busy"] else led)


def _main(c: Canvas, view: dict) -> None:
    s = view["status"]
    if not s:
        c.text((40, 98), tr("Conectando con el juego..." if view["busy"] and view["online"] else view["where"]), 16, RED, "lm", 760)
    elif s["room"]:
        c.text((40, 98), tr("Estás en la parcela."), 16, GREEN)
    else:
        c.text((40, 98), tr("Hora {} de 12").format(s["hour"]), 20)
        c.text((230, 98), tr("Linterna {} %").format(s["torch"]), 16, GRAY)
        for i, (name, spot) in enumerate(s["places"].items()):
            x, y = 40 + i % 2 * 390, 134 + i // 2 * 26
            near = spot != "Fuera"
            c.text((x, y), name, 16, RED if near else GRAY)
            c.text((x + 90, y), tr(spot), 16, WHITE if near else DIM, "lm", 270)
    c.text((40, 200), tr("Poderes"), 15, BLUE)
    for i, (key, label) in enumerate(view["switches"]):
        x, y = 40 + i % 3 * 262, 214 + i // 3 * 46
        c.button((x, y, x + 252, y + 38), tr(label), ("do", key), view["powers"].get(key, False), 15, GREEN)
    c.text((40, 370), tr("Ahora mismo"), 15, BLUE)
    for i, (key, label) in enumerate(view["orders"]):
        x = 40 + i * 197
        c.button((x, 386, x + 189, 426), tr(label), ("do", key), False, 15)
    if not view["dev"]:
        c.text((40, 456), tr("Con los avisos encendidos, el trainer te habla en el monitor y en los subtítulos."), 14, GRAY, "lm", 780)
        return
    c.button((40, 436, 820, 476), tr("Salir de la parcela" if view["in_room"] else "Ir a la parcela"), ("do", "leave" if view["in_room"] else "room"), False, 16, RED)


def _chat(c: Canvas, view: dict) -> None:
    c.text((40, 96), tr("Color"), 15, BLUE)
    for i, color in enumerate(COLORS):
        box = (130 + i * 62, 80, 184 + i * 62, 112)
        c.draw.rectangle(box, fill=color, outline=WHITE if color == view["color"] else (0, 0, 0), width=3)
        c.hits.append((box, ("color", color)))
    c.text((40, 140), tr("Escribe en directo, borra y vuelve a escribir: sin límite de tiempo."), 15, GRAY, "lm", 770)
    c.text((40, 166), tr("Mientras escribes, el teclado es del panel. Esc lo devuelve al juego."), 15, GRAY, "lm", 770)
    x0, y0, x1, y1 = ENTRY
    c.draw.rectangle((40, y0 - 8, 820, y1 + 8), fill=(6, 6, 7), outline=WHITE if view["typing"] else DIM, width=2)
    for i, (key, label) in enumerate((("erase", "Borrar el último"), ("clear", "Borrar todo"), ("pc", "Traer el monitor aquí"))):
        x = 40 + i * 262
        c.button((x, 276, x + 252, 320), tr(label), ("do", key), False, 15, RED if key == "clear" else WHITE)
    c.button((40, 336, 302, 380), tr("Saltar el chat"), ("do", "skip"), view["powers"].get("skip", False), 15, GREEN)
    c.text((322, 358), tr("Borrar también quita los mensajes de Creator."), 14, GRAY, "lm", 490)


def _room(c: Canvas, view: dict) -> None:
    if not view["in_room"]:
        c.button((40, 86, 820, 134), tr("Ir a la parcela"), ("do", "room"), False, 18, RED)
        for i, line in enumerate(("Quita a los enemigos de la noche y al que te mata cuando se va la luz.", "Trae animatrónicos, muebles y el monitor, y mira todas sus animaciones.",
                                  "Hay animaciones del salón, un nivel que no está en la demo.", "Al salir, la noche empieza de cero.")):
            c.text((40, 166 + i * 28), "- " + tr(line), 15, GRAY, "lm", 770)
        return
    for i, (key, label) in enumerate((("bring", "Traer"), ("move", "Mover"), ("clips", "Animaciones"))):
        c.button((40 + i * 152, 78, 184 + i * 152, 106), tr(label), ("tab", key), view["tab"] == key, 14, BLUE)
    c.button((650, 78, 820, 106), tr("Salir de la parcela"), ("do", "leave"), False, 14, RED)
    {"bring": _bring, "move": _move, "clips": _clips}[view["tab"]](c, view)


def _bring(c: Canvas, view: dict) -> None:
    for i, (key, name, *_rest) in enumerate(tjoc.DOLLS):
        x, action = 40 + i * 112, ("doll", key)
        box = (x, 118, x + 104, 234)
        lit = action == c.hover
        c.draw.rectangle(box, fill=(13, 13, 15), outline=RED if lit else DIM)
        face = _face(key, lit)
        if face is not None:
            c.image.paste(face, (x + 6, 121))
        c.text((x + 52, 224), tr(name), 13, RED if lit else GRAY, "mm", 98)
        c.hits.append((box, action))
    for i, name in enumerate(tjoc.THINGS):
        x, y = 40 + i % 6 * 131, 246 + i // 6 * 38
        c.button((x, y, x + 125, y + 32), tr(name), ("thing", name), False, 13)
    c.button((40 + 4 * 131, 322, 40 + 4 * 131 + 256, 354), tr("Monitor de Creator"), ("do", "pc"), False, 14, BLUE)
    c.text((40, 390), tr("Luz"), 15, BLUE)
    for i, (level, label) in enumerate(LAMPS):
        c.button((130 + i * 104, 374, 228 + i * 104, 406), tr(label), ("lamp", level), view["lamp"] == level, 13, GREEN)
    c.button((560, 374, 686, 406), tr("Paredes"), ("do", "walls"), view["walls"], 13, GREEN)
    c.button((694, 374, 820, 406), tr("Quitar todo"), ("do", "drop_all"), False, 13, RED)
    c.text((40, 446), tr("Salen delante de ti, mirándote. Muévete por la parcela como siempre."), 14, GRAY, "lm", 770)


def _chosen(c: Canvas, view: dict) -> bool:
    if not view["dolls"]:
        c.text((40, 150), tr("Trae antes a alguien a la parcela."), 16, RED)
        return False
    c.button((40, 118, 78, 150), "<", ("pick", -1))
    c.button((330, 118, 368, 150), ">", ("pick", 1))
    c.text((204, 134), f"{tr(view['dolls'][view['sel']])} ({view['sel'] + 1}/{len(view['dolls'])})", 16, WHITE, "mm", 240)
    return True


def _move(c: Canvas, view: dict) -> None:
    if not _chosen(c, view):
        return
    for i, (how, label) in enumerate(MOVES):
        x, y = 40 + i % 4 * 197, 168 + i // 4 * 54
        c.button((x, y, x + 189, y + 44), tr(label), ("move", how), False, 14)
    c.button((631, 276, 820, 320), tr("Quitar"), ("do", "drop"), False, 14, RED)
    c.text((40, 350), tr("Alejar, acercar y los lados van según hacia dónde miras."), 14, GRAY, "lm", 770)


def _clips(c: Canvas, view: dict) -> None:
    if not _chosen(c, view):
        return
    for i, (rate, label) in enumerate(SPEEDS):
        c.button((390 + i * 87, 118, 472 + i * 87, 150), tr(label), ("rate", rate), view["rate"] == rate, 13, GREEN)
    clips, top = view["clips"], view["top"]
    if not clips:
        c.text((40, 190), tr("Los muebles no tienen animaciones."), 15, GRAY)
    for i, clip in enumerate(clips[top * 2:(top + CLIP_ROWS) * 2]):
        x, y = 40 + i % 2 * 380, 162 + i // 2 * 35
        c.button((x, y, x + 372, y + 30), tr(tjoc.CLIP_NAMES.get(clip, clip)), ("clip", clip), clip == view["clip"], 14, GREEN)
    if (len(clips) + 1) // 2 > CLIP_ROWS:
        c.button((796, 162, 820, 306), "^", ("scroll", -2))
        c.button((796, 312, 820, 472), "v", ("scroll", 2))


def _keys(c: Canvas, view: dict) -> None:
    for i, (key, label) in enumerate(view["actions"]):
        x, y = 40 + i % 2 * 394, 78 + i // 2 * 45
        action, waiting = ("bind", key), view["waiting"] == key
        c.button((x, y, x + 384, y + 40), "", action, waiting, 14, RED)
        c.text((x + 12, y + 20), tr(label), 14, WHITE if waiting else GRAY, "lm", 250)
        c.text((x + 372, y + 20), tr("Pulsa...") if waiting else view["keys"].get(key, "-"), 14, RED if waiting else BLUE, "rm", 100)


def render(view: dict):
    c = Canvas(view["hover"])
    _shell(c, view)
    {"main": _main, "chat": _chat, "room": _room, "keys": _keys}[view["section"]](c, view)
    return c.done(), c.hits


def pill(view: dict) -> Image.Image:
    w, h = 250, 44
    image = _monitor().crop((22, 22, 22 + w, 22 + h))
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, w - 1, h - 1), outline=RED if view["hover"] else (70, 72, 76), width=2)
    d.text((14, h // 2), "Creator.", font=font(17), fill=WHITE, anchor="lm")
    d.rectangle((100, 13, 108, 30), fill=WHITE)
    d.text((w - 14, h // 2), f"TRAINER {view['keys'].get('panel', '')}".strip(), font=font(15), fill=RED, anchor="rm")
    return image
