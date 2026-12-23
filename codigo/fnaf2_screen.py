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
BLACK, WHITE, GRAY, DIM = (10, 8, 10), (240, 236, 228), (160, 154, 150), (92, 84, 84)
PINK, PINK_DARK, ON, RED, GOLD = (246, 132, 170), (96, 40, 62), (255, 150, 190), (226, 40, 52), (244, 206, 70)
STRINGS = ((246, 132, 170), (96, 170, 240), (244, 206, 70), (120, 220, 120), (240, 236, 228))
CAM_TITLES = {"01": "Party Room 1", "02": "Party Room 2", "03": "Party Room 3", "04": "Party Room 4", "05": "Left Air Vent",
              "06": "Right Air Vent", "07": "Main Hall", "08": "Parts/Service", "09": "Show Stage", "10": "Game Area",
              "11": "Prize Corner", "12": "Kid's Cove"}
NAMES = ("Toy Freddy", "Toy Bonnie", "Toy Chica", "Mangle", "Balloon Boy", "Old Freddy", "Old Bonnie", "Old Chica", "Old Foxy",
         "Golden Freddy")
COLORS = {"Toy Freddy": (200, 120, 50), "Toy Bonnie": (70, 150, 240), "Toy Chica": (244, 200, 40), "Mangle": (240, 140, 170),
          "Balloon Boy": (240, 90, 60), "Old Freddy": (160, 100, 50), "Old Bonnie": (130, 100, 200), "Old Chica": (230, 190, 40),
          "Old Foxy": (200, 70, 50), "Golden Freddy": (220, 180, 60), "Puppet": (250, 250, 250), "Paper Pals": (180, 220, 180)}
MAP_ORIGIN, MAP_SIZE = (574, 364), (416, 312)
LABEL = (60, 40)

_art: dict[str, Image.Image] = {}


def set_art(images: dict | None) -> None:
    _art.clear()
    _art.update({k: v for k, v in (images or {}).items() if v is not None})
    _background.cache_clear()
    _face.cache_clear()


@lru_cache(maxsize=32)
def font(size: int, bold: bool = False):
    for name in (("consolab.ttf", "lucon.ttf") if bold else ()) + ("consola.ttf", "lucon.ttf", "cour.ttf", "arial.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


@lru_cache(maxsize=4)
def _background(dim: bool = False) -> Image.Image:
    rng = np.random.default_rng(2)
    w, h = SIZE
    noise = rng.normal(22, 8, (h, w))
    yy, xx = np.mgrid[0:h, 0:w]
    vignette = 1.0 - .7 * np.clip(np.hypot((xx - w / 2) / w, (yy - h / 2) / h) * 1.6, 0, 1)
    base = np.clip(noise * vignette * (.55 if dim else 1), 0, 255)
    image = Image.fromarray(np.stack([base * 1.05, base * .92, base * .9], axis=-1).astype("uint8"))
    d = ImageDraw.Draw(image)
    for x in range(300, 690, 13):
        for step in range(int(rng.integers(3, 9))):
            color = STRINGS[int(rng.integers(0, len(STRINGS)))]
            dot = tuple(int(c * (.5 if dim else .85)) for c in color)
            d.ellipse((x - 1, 4 + step * 9, x + 1, 6 + step * 9), fill=dot)
    return image


@lru_cache(maxsize=16)
def _face(name: str) -> Image.Image | None:
    art = _art.get(name.lower())
    return art.convert("RGBA") if art is not None else None


class Canvas:
    def __init__(self, hover, image):
        self.image, self.draw, self.hover, self.hits = image, ImageDraw.Draw(image), hover, []

    def text(self, xy, text: str, size: int, color=WHITE, anchor="lm", width: int = 0, bold: bool = False) -> None:
        while width and size > 11 and font(size, bold).getlength(text) > width:
            size -= 1
        self.draw.text(xy, text, font=font(size, bold), fill=color, anchor=anchor)

    def option(self, box, text: str, action, on: bool = False, size: int = 22) -> None:
        x0, y0, x1, y1 = box
        lit = action == self.hover
        mark = ">> " if on or lit else "   "
        self.text((x0, (y0 + y1) / 2), mark + text, size, ON if on else WHITE if lit else GRAY, width=x1 - x0)
        self.hits.append((box, action))

    def tag(self, box, text: str, action, on: bool = False, size: int = 20) -> None:
        lit = action == self.hover
        fill = PINK_DARK if on else (74, 66, 86) if lit else (42, 40, 56)
        self.draw.rectangle(box, fill=fill, outline=PINK if on else WHITE, width=2)
        self.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, WHITE, "mm", box[2] - box[0] - 8)
        self.hits.append((box, action))

    def flip_bar(self, box, text: str, action, pink: bool) -> None:
        x0, y0, x1, y1 = box
        lit = action == self.hover
        color = PINK if pink else WHITE
        self.draw.rectangle(box, fill=(34, 14, 22) if pink else (30, 30, 34), outline=color, width=3 if lit else 2)
        h = y1 - y0
        start = x1 - (x1 - x0) * .3
        for i in range(3):
            y = y0 + h * (.28 + .2 * i)
            self.draw.line((start, y, (start + x1 - 12) / 2, y + 6, x1 - 12, y), fill=tuple(int(c * (.55 if not lit else 1)) for c in color), width=2)
        self.text((x0 + 14, (y0 + y1) / 2), text, 19, color, width=round((x1 - x0) * .66), bold=True)
        self.hits.append((box, action))


def _battery(c: Canvas, x: int, y: int, percent: int | None) -> None:
    c.text((x, y - 14), "flashlight", 15, WHITE)
    c.draw.rectangle((x, y, x + 74, y + 26), outline=WHITE, width=2)
    c.draw.rectangle((x + 74, y + 7, x + 79, y + 19), fill=WHITE)
    cells = 0 if percent is None else (percent + 19) // 20 if percent > 0 else 0
    for i in range(5):
        color = (WHITE if i < cells else (40, 38, 44)) if percent is not None else (40, 38, 44)
        if i < cells and percent is not None and percent <= 20:
            color = RED
        c.draw.rectangle((x + 4 + i * 14, y + 4, x + 14 + i * 14, y + 22), fill=color)
    if percent is not None:
        c.text((x + 90, y + 13), f"{percent}%", 16, GRAY)


def _hud(c: Canvas, view: dict) -> None:
    status = view.get("status") or {}
    main = view.get("section", "main") == "main" and not view.get("keys_page")
    _battery(c, 28, 34, status.get("battery") if status else None)
    c.text((28, 84), "Five Nights at Freddy's 2", 20, PINK, bold=True)
    if status and main:
        c.text((884, 100), f"{status['hour']} AM", 34, WHITE, "rm", bold=True)
        c.text((884, 132), f"{tr('Noche')} {status['night']}", 20, WHITE, "rm", bold=True)
        percent = status["music"]
        c.text((28, 112), tr("Caja de música"), 14, GRAY)
        c.draw.rectangle((28, 124, 176, 136), outline=GRAY, width=1)
        c.draw.rectangle((30, 126, 30 + round(144 * percent / 100), 134), fill=RED if percent < 20 else PINK)
    elif main:
        c.text((28, 112), tr("Abre Five Nights at Freddy's 2 y entra a una noche."), 14, GRAY, width=400)


def _radar(c: Canvas, data: dict) -> None:
    box = (480, 158, 864, 458)
    plan = _art.get("map")
    k = 366 / MAP_SIZE[0]
    letters = {"Puppet": "M", "Paper Pals": "P"}
    ox, oy = box[0] + 8, box[1] + 10
    c.draw.rectangle(box, outline=DIM, width=1)
    if plan is not None:
        scaled = plan.convert("RGBA").resize((round(MAP_SIZE[0] * k), round(MAP_SIZE[1] * k)), Image.LANCZOS)
        c.image.paste(scaled, (ox, oy), scaled)
        c.draw = ImageDraw.Draw(c.image)

    def at(p):
        return ox + (p[0] - MAP_ORIGIN[0]) * k, oy + (p[1] - MAP_ORIGIN[1]) * k
    w, h = LABEL[0] * k, LABEL[1] * k
    for name, p in data["cams"].items():
        x, y = at(p)
        c.draw.rectangle((x, y, x + w, y + h), fill=(52, 52, 70), outline=WHITE, width=1)
        c.text((x + w / 2, y + h / 2), name, 15, WHITE, "mm", bold=True)
    seen: dict = {}
    for name, where in data["who"].items():
        if where in data["cams"]:
            x, y = at(data["cams"][where])
            x, y = x + 2, y - 27
        elif where == "oficina":
            x, y = ox + 108 * k, oy + 262 * k
        else:
            continue
        i = seen[where] = seen.get(where, -1) + 1
        x, y = x + (i % 3) * 20 - 6, y - (i // 3) * 20
        badge = ring(_face(name), COLORS.get(name, WHITE), 30, letters.get(name, name))
        c.image.paste(badge, (round(x), round(y)), badge)
        c.draw = ImageDraw.Draw(c.image)


def _legend(c: Canvas, data: dict | None) -> None:
    if not data:
        return
    for i, name in enumerate(data["who"]):
        where = data["who"][name]
        label = tr("aún no") if not where else tr("Oficina") if where == "oficina" else f"{where} {CAM_TITLES.get(where, where)}"
        c.text((484 + (i % 2) * 192, 470 + (i // 2) * 17), f"{name}: {label}", 11, COLORS.get(name, WHITE), width=186)


def _custom(c: Canvas, view: dict) -> None:
    c.text((40, 118), tr("IA de los animatrónicos"), 24, WHITE, bold=True)
    for i, name in enumerate(NAMES):
        x, y = 40 + (i % 5) * 168, 140 + (i // 5) * 130
        face = _face(name)
        c.draw.rectangle((x, y, x + 76, y + 76), fill=(20, 18, 22), outline=COLORS[name], width=3)
        if face is not None:
            c.image.paste(face.resize((70, 70), Image.LANCZOS), (x + 3, y + 3))
            c.draw = ImageDraw.Draw(c.image)
        c.text((x + 84, y + 16), name, 13, COLORS[name], width=78)
        c.text((x + 84, y + 40), str(view["levels"][i]), 26, WHITE, "lm", bold=True)
        c.tag((x, y + 84, x + 34, y + 112), "-", ("level", i, -1), size=22)
        c.tag((x + 42, y + 84, x + 76, y + 112), "+", ("level", i, 1), size=22)
    c.text((40, 410), tr("Retos de la Custom Night"), 18, WHITE, bold=True)
    for i, (label, _levels) in enumerate(view["challenges"]):
        c.option((40 + (i % 2) * 300, 430 + (i // 2) * 26, 340 + (i % 2) * 300, 456 + (i // 2) * 26), label, ("challenge", i), size=17)
    c.text((660, 410), tr("Todos a"), 16, GRAY)
    for j, value in enumerate((0, 10, 20)):
        c.tag((660 + j * 64, 424, 716 + j * 64, 456), str(value), ("preset", value), size=19)
    c.text((660, 478), tr("Rueda del ratón: de 5 en 5."), 13, GRAY, width=230)
    for i, part in enumerate(textwrap.wrap(tr("Dentro de la noche el juego recorta a 15 (Old Foxy 17, Golden Freddy 10)."), 34)):
        c.text((660, 500 + i * 16), part, 12, GRAY, width=232)
    c.option((40, 566, 360, 592), tr("Empezar la Custom Night"), ("custom",), size=19)
    hold = tr("Aplicar y mantener en esta noche")
    c.option((380, 566, 760, 592), hold, ("apply",), view.get("hold", False), size=19)


SECRETS = ("Dentro de una noche el juego recorta la IA: todos a 15 como mucho, Old Foxy a 17 y Golden Freddy a 10, aunque pongas 20 en la Custom Night.",
           "En el título, mantén Supr para borrar el progreso: el trainer nunca lo toca.",
           "En una noche, con el ratón sobre la cornetita de fiesta (honk) y C + D apretadas, «+» del teclado numérico pasa al día siguiente.",
           "Golden Freddy: con la cámara abierta, cada 5 s sale su cartel en la oficina. Baja la máscara de Freddy mientras está o te pilla; si la partida lo ve venir, el juego se cierra.",
           "El susto que cierra el juego sale de los minijuegos de 8 bits («Save Them») y de una rareza de la noche.",
           "La Marioneta sale cuando la caja de música llega a 0: dale cuerda sin parar si tienes cerca a Toy Chica.",
           "Los peluches del escritorio (cupcake, Toy Bonnie, Bonnie, Balloon Boy, Foxy, Chica, Freddy, Golden Freddy…) aparecen al superar cada reto de la Custom Night.",
           "El 31 de octubre salen una calabaza y luces en la oficina.",
           "Tras perder, el juego sortea 1 entre 10 para enseñarte un minijuego (Give Gifts, Give Life, Cupcake…); y 1 entre 1000 una estática rara.",
           "Hay cuatro minijuegos de 8 bits (Save Them, Take Cake to the Children, Give Gifts y Get Ready! con Foxy), probados abriéndolos en vivo. Están en la página Minijuegos.",
           "Tres estáticas raras (1 entre 1000 tras una derrota), dos pantallas de error y la pantalla de fin existen solas: están en Secretos.",
           "Shadow Bonnie (el objeto RWQFSFASXC): 1 entre un millón cada vez que bajas la tablet. Si sale en la oficina, el juego se cierra a los 4 s salvo que enciendas la linterna (Ctrl). El botón de Secretos cambia en memoria el dado de esa regla (para que salga siempre) y anula la regla que cierra el juego; probado en vivo: se va solo a los 2 s. Pulsa otra vez para devolverlo.",
           "JJ (la muñeca de globo): 1 entre 1000 cada vez que vuelves a la oficina sin la tablet, asoma en el escritorio. Probado en vivo: el trainer fija el dado en 9 justo después de que el juego lo tire (página Raros).",
           "Imágenes raras de las cámaras (mismo dado): con 3 sale un robot en la ventilación izquierda (cámara 5, con linterna); con 100 o menos, Shadow Freddy en Parts/Service (cámara 8) y un robot en la esquina de premios (cámara 11, solo con la Marioneta fuera de la caja; 1 de cada 10 en el juego). Cada una suma al apagón. Probados la 5 y la 8.",
           "Paper Pals: el juego los saca casi nunca (contador 134). Con el botón de Raros van al máximo.",
           "Truco del juego: ratón sobre la nariz de Freddy («honk»), C + D apretadas y la tecla + del teclado numérico = pasa a la noche siguiente. Funciona.",
           "Dentro de los minijuegos: en Save Them sale el hombre morado por la derecha y, si te toca, el juego se cierra (el modo seguro lo evita); cada 30 s hay 1 posibilidad entre 3 de que acabe la partida. En Take Cake la Marioneta te asusta al azar cuando se acaba el tiempo.",
           "Modo seguro (del trainer): la pantalla que cierra el juego te manda al título en vez de cerrarlo.",
           "Los 10 retos de la Custom Night (20/20/20/20, Fazbear Fever, Golden Freddy…) están en la página de IA con sus niveles exactos.")
NIGHT_EGGS = (("golden", "Golden Freddy en la oficina"), ("puppet", "Caja de música casi vacía (Marioneta)"),
              ("dark", "Linterna sin pilas"), ("halloween", "Calabaza de Halloween"), ("plush", "Todos los peluches"),
              ("shadow", "Shadow Bonnie en cada tablet"))


def _secrets(c: Canvas, view: dict) -> None:
    c.text((40, 108), tr("Forzar en la noche"), 20, WHITE, bold=True)
    for i, (key, label) in enumerate(NIGHT_EGGS):
        c.option((40 + (i % 2) * 430, 130 + (i // 2) * 30, 460 + (i % 2) * 430, 158 + (i // 2) * 30), tr(label), ("egg", key), size=18)
    safe = tr("Modo seguro (el susto te lleva al título)") + (f": {view.get('saved', 0)}" if view.get("safe") and view.get("saved") else "")
    c.tag((40, 232, 450, 262), safe, ("safe",), view.get("safe", False), size=17)
    c.text((40, 296), tr("Pantallas escondidas del juego"), 20, WHITE, bold=True)
    for i, (label, screen) in enumerate(view["secret_screens"]):
        c.option((40 + (i % 2) * 430, 320 + (i // 2) * 30, 460 + (i % 2) * 430, 348 + (i // 2) * 30), tr(label), ("secret", screen), size=18)
    c.tag((330, 580, 470, 610), tr("Notas"), ("section", "notes"), size=17)
    c.tag((490, 580, 660, 610), tr("Minijuegos"), ("section", "minigames"), size=17)
    c.tag((680, 580, 800, 610), tr("Raros"), ("section", "rare"), size=17)


def _notes(c: Canvas, view: dict) -> None:
    c.text((40, 108), tr("Sacado del código del juego"), 22, WHITE, bold=True)
    y = 140
    for line in SECRETS:
        for part in textwrap.wrap(tr(line), 88) or [""]:
            c.text((40, y), part, 15, GRAY, width=830)
            y += 19
        y += 5


def _minigames(c: Canvas, view: dict) -> None:
    c.text((40, 108), tr("Minijuegos de 8 bits"), 22, WHITE, bold=True)
    c.text((40, 138), tr("Se abren desde el título o una noche. Para salir: «Ir al menú» del panel."), 14, GRAY, width=830)
    for i, (screen, name, what) in enumerate(view["minigames"]):
        y = 176 + i * 92
        c.option((40, y, 400, y + 34), name, ("secret", screen), size=22)
        for j, part in enumerate(textwrap.wrap(tr(what), 86)):
            c.text((60, y + 42 + j * 18), part, 14, GRAY, width=800)


RARE_TEXT = {
    "jj": "JJ, la muñeca de globo, asoma en el borde del escritorio al volver a la oficina sin la tablet (en el juego: 1 entre 1000).",
    "cams": "Robot en la ventilación (cámara 5, con linterna), Shadow Freddy en Parts/Service (cámara 8, con linterna) y el robot de la esquina de premios (cámara 11, solo con la Marioneta ya fuera de la caja; en el juego, 1 de cada 10). Salen a la vez con el mismo dado y cada uno suma al apagón.",
}


def _rare(c: Canvas, view: dict) -> None:
    c.text((40, 108), tr("Secretos al azar"), 22, WHITE, bold=True)
    c.text((40, 138), tr("Mientras estén puestos, el trainer fija el dado del juego (se tira al volver a la oficina)."), 14, GRAY, width=830)
    y = 176
    for key, _value, label in view["rare_list"]:
        c.tag((40, y, 400, y + 36), tr(label), ("rare", key), view.get("rare") == key, size=20)
        for j, part in enumerate(textwrap.wrap(tr(RARE_TEXT[key]), 86)):
            c.text((60, y + 46 + j * 18), part, 14, GRAY, width=800)
        y += 46 + 18 * 3 + 14
    c.tag((40, y, 400, y + 36), tr("Paper Pals al máximo"), ("egg", "paperpals"), size=20)
    c.text((60, y + 46), tr("Salen en la fiesta (cámara 4) y asoman en la oficina. En el juego casi nunca salen."), 14, GRAY, width=800)
    for j, part in enumerate(textwrap.wrap(tr("Truco del propio juego (funciona): ratón sobre la nariz de Freddy, C + D apretadas y pulsa + del teclado numérico = pasar a la noche siguiente."), 90)):
        c.text((40, y + 92 + j * 18), part, 14, GRAY, width=830)


PAGES = {"custom": _custom, "secrets": _secrets, "notes": _notes, "minigames": _minigames, "rare": _rare}


def render(view: dict) -> tuple[Image.Image, list]:
    section = view.get("section", "main")
    c = Canvas(view.get("hover"), _background(section != "main" or bool(view.get("keys_page"))).copy())
    for x, mark, action in ((736, "-", ("zoom", -0.1)), (772, "+", ("zoom", 0.1)),
                            (808, "_", ("min",)), (844, "X", ("close",))):
        c.tag((x, 12, x + 32, 42), mark, action, size=20)
    _hud(c, view)
    if section != "main":
        PAGES[section](c, view)
        c.option((40, 600, 300, 628), tr("Volver"), ("section", "secrets" if section in ("notes", "rare") else "main"), size=22)
    elif view["keys_page"]:
        c.text((40, 150), tr("Elige una acción y pulsa F5-F7, F9-F12 o un número del teclado numérico."), 15, GRAY, width=820)
        c.text((40, 174), tr("Clic derecho: quitar la tecla."), 15, GRAY)
        for i, (key, label) in enumerate(view["actions"]):
            y = 204 + i * 38
            waiting = view["waiting"] == key
            bound = tr("pulsa una tecla...") if waiting else view["keys"].get(key) or "—"
            c.option((40, y, 420, y + 34), tr(label), ("bind", key), waiting, 21)
            c.text((450, y + 17), bound, 21, ON if waiting else WHITE, width=200)
        c.option((40, 600, 300, 628), tr("Volver"), ("page",))
    else:
        c.text((40, 162), tr("Ir a la noche"), 17, GRAY)
        for n, label in view["nights"]:
            x = 40 + (n - 1) * 52
            c.tag((x, 178, x + 46, 214), label, ("night", n), size=21 if n < 7 else 17)
        for i, (key, label) in enumerate(view["actions"]):
            y = 226 + i * 36
            text = tr(label) + (f"  [{view['keys'][key]}]" if view["keys"].get(key) else "")
            on = {"stop": view["stop_clock"], "freeze": view["freeze"], "flashlight": view["flashlight"],
                  "music": view["music"]}.get(key, False)
            c.option((40, y, 430, y + 32), text, ("do", key), on, 21)
        c.flip_bar((40, 580, 270, 622), tr("Animatrónicos y retos"), ("section", "custom"), True)
        c.flip_bar((284, 580, 440, 622), tr("Secretos"), ("section", "secrets"), False)
        c.tag((452, 586, 560, 616), tr("Minijuegos"), ("section", "minigames"), size=16)
        c.tag((572, 586, 652, 616), tr("Teclas"), ("page",), size=16)
        if view.get("radar"):
            _radar(c, view["radar"])
            _legend(c, view["radar"])
    c.text((450, 632), tr(view["message"]), 14, WHITE, "mm", 860)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DIM, width=2)
    return c.image, c.hits


def pill(view: dict) -> Image.Image:
    c = Canvas(view.get("hover"), Image.new("RGB", (210, 46), BLACK))
    for i, color in enumerate(STRINGS[:4]):
        c.draw.ellipse((12 + i * 9, 18, 18 + i * 9, 24), fill=color if view.get("hover") else tuple(int(v * .6) for v in color))
    c.text((140, 23), "TRAINER", 22, WHITE if view.get("hover") else GRAY, "mm", bold=True)
    c.draw.rectangle((0, 0, 209, 45), outline=PINK if view.get("hover") else DIM, width=2)
    return c.image
