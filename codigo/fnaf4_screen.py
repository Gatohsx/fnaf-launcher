from __future__ import annotations

import textwrap
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from candy2_screen import hit
from i18n import tr

SIZE = (900, 640)
SOUND_ROWS = 12
BLACK, WHITE, GRAY, DIM = (8, 4, 6), (236, 228, 222), (156, 140, 138), (84, 52, 56)
RED, RED_DARK, RED_HOT, GOLD = (196, 28, 36), (74, 12, 18), (255, 70, 70), (232, 190, 70)
NAMES = ("Nightmare Bonnie", "Nightmare Chica", "Nightmare Foxy", "Nightmare Freddy", "Nightmare Fredbear")
COLORS = {"Nightmare Bonnie": (96, 130, 190), "Nightmare Chica": (220, 200, 50), "Nightmare Foxy": (190, 70, 60),
          "Nightmare Freddy": (150, 100, 60), "Nightmare Fredbear": (230, 160, 40)}
PORTRAIT = {"Nightmare Bonnie": "bonnie", "Nightmare Chica": "chica", "Nightmare Foxy": "foxy", "Nightmare Freddy": "freddy",
            "Nightmare Fredbear": "fredbear"}
SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
            "8": "abcdefg", "9": "abcdfg"}
NOTES = (
    "Código 2-0-2-0-2-0-2-0 en Extras (con la noche 7 pasada): suma una vez por tecla y la entrada Shadow Freddy pasa a ser 20/20/20/20. Es la noche 8.",
    "Modo trucos del juego: la tecla C en la intro y, en la noche, S + C + 4 salta a las 4 AM y S + C + 6 a las 6 AM.",
    "Las estrellas del título son retos que valen solo si no usas los trucos de Extras: ciego, Mad Freddy, Insta Foxy y All Nightmare.",
    "El modo demo sigue dentro del juego completo: pone DEMO en el título, corta en la noche 3 y enseña «To be continued…».",
    "PELIGRO: mantener Supr (Delete) 2 segundos en el título borra TODO el progreso. El trainer nunca lo pulsa.",
    "La Halloween Edition (HalloweenEdition.exe) no está soportada: es otra build del motor y el trainer solo lee el juego normal.",
    "Con las noches rápidas la hora pasa cada 30 s. A las 5 AM el reloj no se puede parar del todo: sube a las 6 en el mismo instante.")

_art: dict[str, Image.Image] = {}


def set_art(images: dict | None) -> None:
    _art.clear()
    _art.update({k: v for k, v in (images or {}).items() if v is not None})
    _background.cache_clear()
    _portrait.cache_clear()


@lru_cache(maxsize=32)
def font(size: int, bold: bool = False, italic: bool = False):
    names = {(False, False): ("georgia.ttf", "times.ttf"), (True, False): ("georgiab.ttf", "timesbd.ttf"),
             (False, True): ("georgiai.ttf", "timesi.ttf"), (True, True): ("georgiaz.ttf", "timesbi.ttf")}[(bold, italic)]
    for name in names + ("georgia.ttf", "times.ttf", "arial.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


@lru_cache(maxsize=4)
def _background(dim: bool = False) -> Image.Image:
    rng = np.random.default_rng(4)
    w, h = SIZE
    noise = rng.normal(18, 9, (h, w))
    yy, xx = np.mgrid[0:h, 0:w]
    vignette = 1.0 - .75 * np.clip(np.hypot((xx - w / 2) / w, (yy - h / 2) / h) * 1.7, 0, 1)
    base = np.clip(noise * vignette * (.6 if dim else 1), 0, 255)
    image = Image.fromarray(np.stack([base * 1.25, base * .55, base * .6], axis=-1).astype("uint8"))
    title = _art.get("title")
    if title is not None:
        back = ImageEnhance.Brightness(title.convert("RGB").resize(SIZE, Image.LANCZOS)).enhance(.22 if dim else .36)
        image = Image.blend(image, back, .75)
    d = ImageDraw.Draw(image)
    for y in range(0, h, 4):
        d.line((0, y, w, y), fill=(0, 0, 0), width=1) if y % 8 == 0 else None
    return image


@lru_cache(maxsize=16)
def _portrait(key: str) -> Image.Image | None:
    art = _art.get(key)
    return art.convert("RGBA") if art is not None else None


class Canvas:
    def __init__(self, hover, image):
        self.image, self.draw, self.hover, self.hits = image, ImageDraw.Draw(image), hover, []

    def text(self, xy, text: str, size: int, color=WHITE, anchor="lm", width: int = 0, bold: bool = False, italic: bool = False) -> None:
        while width and size > 11 and font(size, bold, italic).getlength(text) > width:
            size -= 1
        self.draw.text(xy, text, font=font(size, bold, italic), fill=color, anchor=anchor)

    def option(self, box, text: str, action, on: bool = False, size: int = 22) -> None:
        x0, y0, x1, y1 = box
        lit = action == self.hover
        self.text((x0 + 6, (y0 + y1) / 2 - 1), text, size, RED_HOT if on else WHITE if lit else (176, 52, 56), width=x1 - x0 - 10)
        if on or lit:
            self.draw.line((x0, y1 - 2, x1, y1 - 2), fill=RED_HOT if on else RED, width=2)
        self.hits.append((box, action))

    def tag(self, box, text: str, action, on: bool = False, size: int = 20) -> None:
        lit = action == self.hover
        fill = RED_DARK if on else (46, 14, 20) if lit else (24, 8, 12)
        self.draw.rectangle(box, fill=fill, outline=RED_HOT if on else RED if lit else (120, 30, 36), width=2)
        self.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, WHITE if on or lit else GRAY, "mm", box[2] - box[0] - 8)
        self.hits.append((box, action))

    def bar(self, box, text: str, action, hot: bool = False) -> None:
        x0, y0, x1, y1 = box
        lit = action == self.hover
        color = RED_HOT if hot or lit else RED
        self.draw.rectangle(box, fill=RED_DARK if hot else (22, 6, 10), outline=color, width=3 if lit else 2)
        self.text(((x0 + x1) / 2, (y0 + y1) / 2), text, 19, WHITE, "mm", x1 - x0 - 14, bold=True)
        self.hits.append((box, action))


def clock(c: Canvas, right: int, top: int, text: str, height: int = 46) -> None:
    w = round(height * .52)
    gap = round(height * .22)
    x = right
    for char in reversed(text):
        if char == ":":
            x -= round(gap * 1.6)
            for dy in (.3, .7):
                c.draw.ellipse((x, top + height * dy - 3, x + 5, top + height * dy + 3), fill=RED_HOT)
            x -= gap
            continue
        x -= w
        t = max(3, height // 11)
        h2 = height / 2
        seg = {"a": (x + t, top, x + w - t, top + t), "g": (x + t, top + h2 - t / 2, x + w - t, top + h2 + t / 2),
               "d": (x + t, top + height - t, x + w - t, top + height),
               "f": (x, top + t, x + t, top + h2 - 2), "b": (x + w - t, top + t, x + w, top + h2 - 2),
               "e": (x, top + h2 + 2, x + t, top + height - t), "c": (x + w - t, top + h2 + 2, x + w, top + height - t)}
        for name, box in seg.items():
            c.draw.rectangle(box, fill=RED_HOT if name in SEGMENTS.get(char, "") else (44, 10, 14))
        x -= gap


def _clock_text(hour: int) -> str:
    return f"{'12' if hour == 12 else f'{hour:02d}'}:00"


def _hud(c: Canvas, view: dict) -> None:
    status = view.get("status") or {}
    main = view.get("section", "main") == "main" and not view.get("keys_page")
    c.text((28, 40), "Five Nights at Freddy's 4", 27, RED_HOT, bold=True, italic=True)
    c.draw.line((28, 62, 330, 62), fill=RED, width=2)
    if status and main:
        clock(c, 872, 84, _clock_text(status["hour"]), 44)
        c.text((872, 152), f"{tr('Noche')} {status['night']}" if status["night"] < 7 else tr("Pesadilla") if status["night"] == 7 else "20/20/20/20",
               24, WHITE, "rm", italic=True)
    elif main and view.get("halloween"):
        c.text((28, 84), tr("Esto es la Halloween Edition: el trainer no funciona con ella. Abre el Five Nights at Freddy's 4 normal."), 15,
               RED_HOT, width=420, italic=True)
    elif main:
        c.text((28, 84), tr("Abre Five Nights at Freddy's 4 y entra a una noche."), 15, GRAY, width=420, italic=True)


def _faces(c: Canvas, view: dict, top: int = 190, height: int = 210, left: int = 470, right: int = 880) -> None:
    status = view.get("status") or {}
    live = status.get("levels") if status else None
    step = (right - left) / len(NAMES)
    for i, name in enumerate(NAMES):
        x = left + step * i
        art = _portrait(PORTRAIT[name])
        if art is not None:
            k = min((step - 6) / art.width, height / art.height)
            image = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
            c.image.paste(image, (round(x + (step - image.width) / 2), top + height - image.height), image)
            c.draw = ImageDraw.Draw(c.image)
        else:
            c.draw.rectangle((x + 8, top + 30, x + step - 8, top + height), outline=COLORS[name], width=2)
        level = live[i] if live else None
        c.text((x + step / 2, top + height + 22), "—" if level is None else str(level), 30, COLORS[name] if level else GRAY, "mm", bold=True)
        c.text((x + step / 2, top + height + 48), name.replace("Nightmare ", ""), 14, GRAY, "mm", italic=True)
    c.text((left, top + height + 78), tr("IA que llevan ahora"), 14, GRAY, italic=True)


def _ai(c: Canvas, view: dict) -> None:
    c.text((40, 108), tr("Las pesadillas"), 26, WHITE, bold=True, italic=True)
    c.text((40, 138), tr("Pon la IA de cada una y pulsa Aplicar: se mantiene aunque el juego la cambie a ciertas horas. Otro clic la suelta."), 14, GRAY,
           width=830, italic=True)
    step = 164
    for i, name in enumerate(NAMES):
        x = 40 + i * step
        art = _portrait(PORTRAIT[name])
        c.draw.rectangle((x, 160, x + 150, 340), fill=(14, 4, 8), outline=COLORS[name], width=2)
        if art is not None:
            k = min(138 / art.width, 168 / art.height)
            image = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
            c.image.paste(image, (round(x + (150 - image.width) / 2), 166), image)
            c.draw = ImageDraw.Draw(c.image)
        c.text((x + 75, 358), str(view["levels"][i]), 30, COLORS[name], "mm", bold=True)
        c.tag((x, 376, x + 70, 406), "−", ("level", i, -1), size=24)
        c.tag((x + 80, 376, x + 150, 406), "+", ("level", i, 1), size=24)
        c.text((x + 75, 420), name.replace("Nightmare ", ""), 14, GRAY, "mm", italic=True)
    y = 442
    for j, (label, values) in enumerate((("Todas a 0", 0), ("Todas a 10", 10), ("Todas a 20", 20))):
        c.tag((40 + j * 130, y, 160 + j * 130, y + 30), tr(label), ("preset", values), size=16)
    c.tag((440, y, 590, y + 30), tr("Noche 7"), ("levels", (15, 15, 15, 6, 0)), size=16)
    c.tag((600, y, 750, y + 30), tr("20/20/20/20"), ("levels", (20, 20, 20, 6, 0)), size=16)
    c.bar((40, 488, 250, 526), tr("Soltar IA") if view["hold"] else tr("Aplicar"), ("apply",), view["hold"])
    c.text((270, 507), tr("Foxy solo se mueve hasta 10: su dado es de 10 caras."), 13, GRAY, italic=True, width=400)
    on = view.get("switches") or {}
    c.text((40, 552), tr("Trucos y retos del juego (con una noche en marcha):"), 14, GRAY, italic=True)
    x, y = 40, 566
    for key, label in view["switch_list"]:
        w = round(font(14).getlength(tr(label))) + 24
        if x + w > 860:
            x, y = 40, y + 32
        c.tag((x, y, x + w, y + 26), tr(label), ("switch", key), bool(on.get(key)), size=14)
        x += w + 8


def _secrets(c: Canvas, view: dict) -> None:
    c.text((40, 112), tr("Secretos"), 26, WHITE, bold=True, italic=True)
    c.tag((40, 146, 330, 182), tr("Trucos del juego (C + S + 4 / 6)"), ("egg", "cheats"), view["cheats"], size=15)
    c.tag((340, 146, 560, 182), tr("Modo demo (título)"), ("egg", "demo"), size=15)
    c.tag((570, 146, 860, 182), tr("Desbloquear todo (guardado)"), ("unlock",), size=15)
    c.text((40, 204), tr("Desbloquear pone las noches extra y las seis estrellas. Hace copia del guardado y el juego solo lo lee al abrirse: ciérralo y ábrelo."), 13, GRAY,
           width=820, italic=True)
    y = 232
    for line in NOTES:
        for j, part in enumerate(textwrap.wrap(tr(line), 96)):
            c.text((40, y + j * 18), part, 14, WHITE if line.startswith("PELIGRO") else GRAY, width=830, italic=True)
        y += 18 * len(textwrap.wrap(tr(line), 96)) + 10
    c.bar((40, 580, 250, 618), tr("Abrir pantallas"), ("section", "screens"))


def _screens(c: Canvas, view: dict) -> None:
    c.text((40, 112), tr("Pantallas del juego"), 26, WHITE, bold=True, italic=True)
    c.text((40, 142), tr("Desde el título o una noche. Algunas cierran el juego o vuelven solas al título."), 14, GRAY, italic=True, width=830)
    for i, (screen, label, note) in enumerate(view["secret_screens"]):
        y = 172 + i * 46
        c.option((40, y, 330, y + 34), tr(label), ("screen", screen), size=21)
        c.text((350, y + 16), tr(note), 14, GRAY, width=520, italic=True)


VOLVER = {"ai": (700, 490, 880, 524)}
PAGES = {"ai": _ai, "secrets": _secrets, "screens": _screens}


def render(view: dict) -> tuple[Image.Image, list]:
    section = view.get("section", "main")
    c = Canvas(view.get("hover"), _background(section != "main" or bool(view.get("keys_page"))).copy())
    for x, mark, action in ((736, "-", ("zoom", -0.1)), (772, "+", ("zoom", 0.1)),
                            (808, "_", ("min",)), (844, "X", ("close",))):
        c.tag((x, 12, x + 32, 42), mark, action, size=20)
    _hud(c, view)
    if section != "main":
        PAGES[section](c, view)
        c.option(VOLVER.get(section, (560, 600, 760, 630)), tr("Volver"), ("section", "secrets" if section == "screens" else "main"), size=22)
    elif view["keys_page"]:
        c.text((40, 150), tr("Elige una acción y pulsa F5-F7, F9-F12 o un número del teclado numérico."), 15, GRAY, width=820, italic=True)
        c.text((40, 174), tr("Clic derecho: quitar la tecla."), 15, GRAY, italic=True)
        for i, (key, label) in enumerate(view["actions"]):
            y = 204 + i * 38
            waiting = view["waiting"] == key
            bound = tr("pulsa una tecla...") if waiting else view["keys"].get(key) or "—"
            c.option((40, y, 420, y + 34), tr(label), ("bind", key), waiting, 21)
            c.text((450, y + 17), bound, 21, RED_HOT if waiting else WHITE, width=200)
        c.option((40, 600, 300, 630), tr("Volver"), ("page",))
    else:
        c.text((40, 162), tr("Ir a la noche"), 16, GRAY, italic=True)
        for n, label in view["nights"]:
            x = 40 + (n - 1) * 52
            c.tag((x, 178, x + 46, 214), label, ("night", n), size=21 if len(label) == 1 else 15)
        for i, (key, label) in enumerate(view["actions"]):
            y = 232 + i * 38
            text = tr(label) + (f"  [{view['keys'][key]}]" if view["keys"].get(key) else "")
            on = {"stop": view["stop_clock"], "freeze": view["freeze"], "safe": view["safe"]}.get(key, False)
            c.option((40, y, 430, y + 34), text, ("do", key), on, 21)
        c.bar((40, 566, 260, 606), tr("Las pesadillas"), ("section", "ai"), True)
        c.bar((274, 566, 424, 606), tr("Secretos"), ("section", "secrets"))
        c.tag((436, 574, 520, 600), tr("Teclas"), ("page",), size=15)
        _faces(c, view)
    c.text((450, 628), tr(view["message"]), 14, WHITE, "mm", 860, italic=True)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DIM, width=2)
    return c.image, c.hits


def pill(view: dict) -> Image.Image:
    c = Canvas(view.get("hover"), Image.new("RGB", (210, 46), BLACK))
    for i in range(4):
        c.draw.rectangle((12 + i * 9, 14, 17 + i * 9, 32), fill=RED_HOT if view.get("hover") else (110, 24, 30))
    c.text((140, 23), "TRAINER", 22, WHITE if view.get("hover") else GRAY, "mm", bold=True, italic=True)
    c.draw.rectangle((0, 0, 209, 45), outline=RED_HOT if view.get("hover") else DIM, width=2)
    return c.image
