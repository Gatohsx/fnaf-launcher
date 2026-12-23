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
BLACK, WHITE, GRAY, DIM, ON, RED = (8, 8, 8), (238, 238, 238), (150, 150, 150), (86, 86, 86), (120, 255, 90), (230, 28, 28)
GO = (52, 128, 44)
TAG = (84, 84, 84)
AI_NAMES = ("Bonnie", "Chica", "Foxy", "Freddy")
COLORS = {"Bonnie": (150, 90, 230), "Chica": (240, 220, 60), "Freddy": (200, 140, 60), "Foxy": (230, 70, 50)}
FACES = {"bonnie": 529, "chica": 530, "freddy": 528, "foxy": 537}
MAP_ORIGIN, MAP_SIZE = (848, 313), 400
MAP_BOX = (9, 43, 381, 365)
CAM_TITLES = {"1A": "Show Stage", "1B": "Dining Area", "1C": "Pirate Cove", "2A": "West Hall", "2B": "W. Hall Corner",
              "3": "Supply Closet", "4A": "East Hall", "4B": "E. Hall Corner", "5": "Backstage", "6": "Kitchen",
              "7": "Restrooms"}

_art: dict[str, Image.Image] = {}


def set_art(images: dict | None) -> None:
    _art.clear()
    _art.update({k: v for k, v in (images or {}).items() if v is not None})
    _static.cache_clear()
    _map.cache_clear()
    _face.cache_clear()


@lru_cache(maxsize=32)
def font(size: int):
    for name in ("consola.ttf", "lucon.ttf", "cour.ttf", "arial.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


@lru_cache(maxsize=4)
def _static(dim: bool = False) -> Image.Image:
    rng = np.random.default_rng(5)
    w, h = SIZE
    noise = rng.normal(34, 17, (h, w)) + rng.normal(0, 9, (h, 1)) * np.ones((1, w))
    yy, xx = np.mgrid[0:h, 0:w]
    vignette = 1.0 - .55 * np.clip(np.hypot((xx - w / 2) / w, (yy - h / 2) / h) * 1.7, 0, 1)
    gray = np.clip(noise * vignette * (.55 if dim else 1), 0, 255)
    image = Image.fromarray(np.stack([gray, gray, gray * 1.02], axis=-1).astype("uint8"))
    return image


@lru_cache(maxsize=1)
def _map() -> Image.Image | None:
    plan = _art.get("map")
    return plan.convert("RGBA").crop(MAP_BOX) if plan is not None else None


@lru_cache(maxsize=8)
def _face(name: str) -> Image.Image | None:
    art = _art.get(name.lower())
    return art.convert("RGBA") if art is not None else None


class Canvas:
    def __init__(self, hover, image):
        self.image, self.draw, self.hover, self.hits = image, ImageDraw.Draw(image), hover, []

    def text(self, xy, text: str, size: int, color=WHITE, anchor="lm", width: int = 0) -> None:
        while width and size > 11 and font(size).getlength(text) > width:
            size -= 1
        self.draw.text(xy, text, font=font(size), fill=color, anchor=anchor)

    def option(self, box, text: str, action, on: bool = False, size: int = 24) -> None:
        x0, y0, x1, y1 = box
        lit = action == self.hover
        mark = ">> " if on or lit else "   "
        self.text((x0, (y0 + y1) / 2), mark + text, size, ON if on else WHITE if lit else GRAY, width=x1 - x0)
        self.hits.append((box, action))

    def tag(self, box, text: str, action, on: bool = False, size: int = 22) -> None:
        lit = action == self.hover
        fill = (60, 120, 50) if on else (112, 112, 112) if lit else TAG
        self.draw.rectangle(box, fill=fill, outline=WHITE, width=2)
        self.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, WHITE, "mm", box[2] - box[0] - 8)
        self.hits.append((box, action))


def _bars(c: Canvas, x: int, y: int, level: int) -> None:
    c.text((x, y), "Usage:", 20, WHITE)
    for i in range(5):
        if i < level:
            c.draw.rectangle((x + 78 + i * 22, y - 13, x + 94 + i * 22, y + 13), fill=ON if i < 3 else (230, 200, 40) if i < 4 else RED)
    return None


def _hud(c: Canvas, view: dict) -> None:
    c.draw.ellipse((26, 26, 62, 62), fill=RED)
    c.text((82, 44), "Five Nights at Freddy's", 28, WHITE)
    status = view.get("status") or {}
    main = view.get("section", "main") == "main" and not view.get("keys_page")
    if status:
        if main:
            c.text((884, 100), f"{status['hour']} AM", 34, WHITE, "rm")
            c.text((884, 132), f"{tr('Noche')} {status['night']}", 20, WHITE, "rm")
            c.text((40, 566), f"Power left: {status['power']}%", 24, WHITE)
            _bars(c, 40, 596, status["usage"])
    elif main:
        c.text((82, 74), tr("Abre Five Nights at Freddy's y entra a una noche."), 16, GRAY, width=420)


def _radar(c: Canvas, data: dict, pick: str | None = None, route: tuple = ()) -> None:
    box = (484, 188, 852, 556)
    c.draw.rectangle(box, outline=DIM, width=1)
    plan, cams = _map(), data["cams"]
    k = (box[2] - box[0] - 8) / MAP_SIZE
    ox, oy = box[0] + 4 - MAP_BOX[0] * k, box[1] + 4 - MAP_BOX[1] * k + 2
    if plan is not None:
        scaled = plan.resize((round(plan.width * k), round(plan.height * k)), Image.LANCZOS)
        c.image.paste(scaled, (round(ox + MAP_BOX[0] * k), round(oy + MAP_BOX[1] * k)), scaled)
        c.draw = ImageDraw.Draw(c.image)

    def at(p):
        return ox + (p[0] - MAP_ORIGIN[0]) * k, oy + (p[1] - MAP_ORIGIN[1]) * k
    goals: list = []
    for name, p in cams.items():
        x, y = at(p)
        spot = ("send", name)
        if name in route:
            goals.append(((x - 19, y - 12, x + 19, y + 12), spot))
        fill = TAG if name not in route else (90, 190, 70) if c.hover == spot else GO
        c.draw.rectangle((x - 17, y - 10, x + 17, y + 10), fill=fill, outline=WHITE, width=1)
        c.text((x, y), name, 13, WHITE, "mm", 30, )
    for side in ("puerta izquierda", "puerta derecha"):
        if side in route:
            x, y = at((MAP_ORIGIN[0] + 198, MAP_ORIGIN[1] + 386))
            c.tag((x - 42, y - 11, x + 42, y + 11), tr("Tu puerta"), ("send", side), True, size=13)
            goals.append(c.hits.pop())
    seen: dict = {}
    for name, where in data["who"].items():
        if where in cams:
            x, y = at(cams[where])
        elif where:
            x, y = at((MAP_ORIGIN[0] + 163, MAP_ORIGIN[1] + 333)) if "izq" in where else at((MAP_ORIGIN[0] + 233, MAP_ORIGIN[1] + 333))
        else:
            continue
        i = seen[where] = seen.get(where, -1) + 1
        x, y = x - 12 + (i % 3) * 20, y - 24 - (i // 3) * 20
        badge = ring(_face(name), WHITE if name == pick else COLORS[name], 34, name)
        c.hits.append(((x - 17, y - 17, x + 17, y + 17), ("pick", name)))
        c.image.paste(badge, (round(x - 17), round(y - 17)), badge)
        c.draw = ImageDraw.Draw(c.image)
    c.hits += goals


def _legend(c: Canvas, data: dict | None, pick: str | None = None) -> None:
    if not data:
        return
    for i, name in enumerate(AI_NAMES if False else ("Bonnie", "Chica", "Freddy", "Foxy")):
        where = data["who"].get(name)
        label = CAM_TITLES.get(where, where) if where else tr("aún no")
        if where and where.startswith("puerta"):
            label = tr("En la puerta") + (" " + tr("izquierda") if "izq" in where else " " + tr("derecha"))
        x, y = 486 + (i % 2) * 190, 574 + (i // 2) * 24
        lit = name == pick or c.hover == ("pick", name)
        c.text((x, y), f"{'>' if name == pick else ''}{name}: {label}", 14, WHITE if lit else COLORS[name], width=186)
        c.hits.append(((x - 4, y - 11, x + 184, y + 11), ("pick", name)))
    hint = tr("Elige a dónde mandar a {}").format(pick) if pick else tr("Clic en una cara para mandarla a otra cámara")
    c.text((668, 541), hint, 14, ON if pick else GRAY, "mm", 368)


def _custom(c: Canvas, view: dict) -> None:
    c.text((40, 110), tr("IA de los animatrónicos"), 26, WHITE)
    for i, name in enumerate(AI_NAMES):
        x, y = 40 + (i % 2) * 400, 160 + (i // 2) * 200
        face = _face(name)
        c.draw.rectangle((x, y, x + 120, y + 120), fill=(20, 20, 20), outline=COLORS[name], width=3)
        if face is not None:
            c.image.paste(face.resize((112, 112), Image.LANCZOS), (x + 4, y + 4))
            c.draw = ImageDraw.Draw(c.image)
        c.text((x + 140, y + 20), name, 26, COLORS[name])
        c.tag((x + 140, y + 56, x + 190, y + 100), "-", ("level", i, -1), size=28)
        c.text((x + 230, y + 78), str(view["levels"][i]), 32, WHITE, "mm")
        c.tag((x + 270, y + 56, x + 320, y + 100), "+", ("level", i, 1), size=28)
    for j, value in enumerate((0, 10, 20)):
        c.tag((560 + j * 80, 520, 630 + j * 80, 560), str(value), ("preset", value), size=22)
    c.tag((800, 520, 870, 560), "1987", ("preset87",), size=19)
    c.text((560, 506), tr("Todos a"), 16, GRAY)
    c.text((40, 520), tr("Nivel 0-20. Rueda del ratón: de 5 en 5."), 16, GRAY, width=500)
    c.option((40, 526, 520, 556), tr("Empezar noche personalizada"), ("custom",), size=22)
    c.option((40, 556, 520, 586), tr("Aplicar a la noche en marcha"), ("apply",), size=22)


SECRETS = ("En el título, mantén C y D y pulsa 1: sale la 6.ª noche; con 2, también la Custom.",
           "En una noche, C + D + «+» del teclado numérico salta a las 6 AM.",
           "Custom Night con Freddy 1, Bonnie 9, Chica 8 y Foxy 7 (1987) y pulsar Play: el juego se cierra con un susto.",
           "Golden Freddy: 1 posibilidad entre 100 000 por segundo. Su cartel sale en la cámara 2B; baja la tablet y aparece en la oficina. Si pasan ~5 s, el juego se cierra con un grito.",
           "Las alucinaciones (la cara de Freddy en pantalla) salen al azar, más con Golden Freddy cerca.",
           "Fotos raras de las cámaras: 1 % o menos al azar (el cartel «IT'S ME», el pasillo con algo, la esquina con Freddy...).",
           "El 31 de octubre salen calabazas en la oficina.",
           "Si tras perder el juego sorteaba 1 entre 10 000, salía el susto que cierra el juego; al abrir el título, 1 entre 1000 de una pantalla rara.",
           "Modo DEMO: el juego aún tiene el interruptor de su demo. Encendido pone «Demo» en el título, te deja solo 2 noches, borra las estrellas y al ganar la 2.ª sale «Thanks for playing the demo!». Las cámaras de la demo no están en el juego: solo quedó esto.",
           "Modo vidas: el juego guarda unas «vidas» (5) que nunca llegó a restar. Con este modo cada game over quita una; con 0, «Continue» te devuelve a la noche 1.",
           "Modo seguro (del trainer): el susto que cierra el juego (Golden Freddy, 1987, el final raro) te manda al título en vez de cerrarlo. Útil para probar sin perder la partida abierta.",
           "Sonidos raros: canción de Foxy, circo, golpes en la puerta, caja de música y la nariz de Freddy (clic).")
NIGHT_EGGS = (("golden", "Golden Freddy en la oficina"), ("golden_poster", "Cartel de Golden Freddy (cam 2B)"),
              ("halluc", "Alucinación (cara de Freddy)"), ("blackout", "Apagón y música de Freddy"),
              ("foxrun", "Foxy corre al pasillo"), ("halloween", "Calabazas de Halloween"))
TITLE_EGGS = (("unlock6", "Salen 6.ª noche y Custom"), ("star3", "Estrella del 20/20"))
PHOTOS = (1, 97, 98, 99, 100)


def _secrets(c: Canvas, view: dict) -> None:
    c.text((40, 108), tr("Forzar en la noche"), 20, WHITE)
    for i, (key, label) in enumerate(NIGHT_EGGS):
        c.option((40 + (i % 2) * 430, 128 + (i // 2) * 30, 460 + (i % 2) * 430, 156 + (i // 2) * 30), tr(label), ("egg", key), size=19)
    c.text((40, 242), tr("Foto rara de cámara (clic otra vez para soltar)"), 16, GRAY)
    for j, v in enumerate(PHOTOS):
        c.tag((40 + j * 72, 254, 106 + j * 72, 284), str(v), ("photo", v), view["photo"] == v, size=18)
    c.text((40, 316), tr("En el título"), 20, WHITE)
    for i, (key, label) in enumerate(TITLE_EGGS):
        c.option((40 + (i % 2) * 430, 336 + (i // 2) * 30, 460 + (i % 2) * 430, 364 + (i // 2) * 30), tr(label), ("egg", key), size=19)
    c.tag((40, 370, 450, 400), tr("Modo DEMO (2 noches, como la demo)"), ("demo",), view.get("demo", False), size=17)
    lives = tr("Modo vidas") + (f": {view.get('lives', 5)}/5" if view.get("lives_mode") else "")
    c.tag((470, 370, 880, 400), lives, ("lives",), view.get("lives_mode", False), size=17)
    safe = tr("Modo seguro (el susto te lleva al título)") + (f": {view.get('saved', 0)}" if view.get("safe") and view.get("saved") else "")
    c.tag((40, 404, 450, 434), safe, ("safe",), view.get("safe", False), size=17)
    c.text((40, 456), tr("Pantallas escondidas del juego"), 20, WHITE)
    for i, (label, screen) in enumerate(view["secret_screens"]):
        c.option((40 + (i % 2) * 430, 478 + (i // 2) * 30, 460 + (i % 2) * 430, 506 + (i // 2) * 30), tr(label), ("secret", screen), size=19)
    c.tag((330, 600, 470, 630), tr("Notas"), ("section", "notes"), size=17)


def _notes(c: Canvas, view: dict) -> None:
    c.text((40, 108), tr("Sacado del código del juego"), 22, WHITE)
    y = 140
    for line in SECRETS:
        for part in textwrap.wrap(tr(line), 88) or [""]:
            c.text((40, y), part, 15, GRAY, width=830)
            y += 19
        y += 4


PAGES = {"custom": _custom, "secrets": _secrets, "notes": _notes}


def render(view: dict) -> tuple[Image.Image, list]:
    section = view.get("section", "main")
    c = Canvas(view.get("hover"), _static(section != "main" or bool(view.get("keys_page"))).copy())
    for x, mark, action in ((736, "-", ("zoom", -0.1)), (772, "+", ("zoom", 0.1)),
                            (808, "_", ("min",)), (844, "X", ("close",))):
        c.tag((x, 12, x + 32, 42), mark, action, size=20)
    _hud(c, view)
    if section != "main":
        PAGES[section](c, view)
        c.option((40, 590, 300, 624), tr("Volver"), ("section", "secrets" if section == "notes" else "main"), size=24)
    elif view["keys_page"]:
        c.text((40, 110), tr("Elige una acción y pulsa F5-F7, F9-F12 o un número del teclado numérico."), 15, GRAY, width=820)
        c.text((40, 134), tr("Clic derecho: quitar la tecla."), 15, GRAY)
        for i, (key, label) in enumerate(view["actions"]):
            y = 168 + i * 42
            waiting = view["waiting"] == key
            bound = tr("pulsa una tecla...") if waiting else view["keys"].get(key) or "—"
            c.option((40, y, 420, y + 38), tr(label), ("bind", key), waiting, 22)
            c.text((450, y + 19), bound, 22, ON if waiting else WHITE, width=200)
        c.option((40, 590, 300, 624), tr("Volver"), ("page",))
    else:
        c.text((40, 112), tr("Ir a la noche"), 18, GRAY)
        for n, label in view["nights"]:
            x = 40 + (n - 1) * 52
            c.tag((x, 128, x + 46, 168), label, ("night", n), size=22 if n < 7 else 18)
        for i, (key, label) in enumerate(view["actions"]):
            y = 188 + i * 38
            text = tr(label) + (f"  [{view['keys'][key]}]" if view["keys"].get(key) else "")
            on = {"stop": view["stop_clock"], "freeze": view["freeze"], "energy": view["energy"]}.get(key, False)
            c.option((40, y, 430, y + 34), text, ("do", key), on, 23)
        c.tag((40, 486, 250, 518), tr("IA de los animatrónicos"), ("section", "custom"), size=15)
        c.tag((260, 486, 340, 518), tr("Teclas"), ("page",), size=17)
        c.tag((350, 486, 450, 518), tr("Secretos"), ("section", "secrets"), size=17)
        if view.get("radar"):
            _radar(c, view["radar"], view.get("pick"), view.get("route", ()))
            _legend(c, view["radar"], view.get("pick"))
    c.text((450, 628), tr(view["message"]), 15, WHITE, "mm", 860)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DIM, width=2)
    return c.image, c.hits


def pill(view: dict) -> Image.Image:
    c = Canvas(view.get("hover"), Image.new("RGB", (210, 46), BLACK))
    c.draw.ellipse((12, 14, 30, 32), fill=RED)
    c.text((124, 23), "TRAINER", 22, WHITE if view.get("hover") else GRAY, "mm")
    c.draw.rectangle((0, 0, 209, 45), outline=WHITE if view.get("hover") else DIM, width=2)
    return c.image
