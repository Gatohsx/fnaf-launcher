from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import lore
import os
import textwrap
from flumpty_screen import ring
from i18n import tr

SIZE = (900, 640)
SOUND_ROWS = 12
WHITE, GRAY, DIM, PURPLE, ON = (236, 236, 240), (150, 146, 162), (70, 62, 86), (150, 70, 230), (150, 255, 120)


PICTURES = {"static": 452, "news1": 36, "news2": 63, "map": 330, "phone": 3,
            "mini1": 75, "w_Candy": 261, "w_Cindy": 278, "w_Blank": 270, "w_Chester": 75, "w_Rat": 41, "w_Cat": 48, "mini2": 151, "mini3": 270, "mini4": 278, "mini5": 261, "mini6": 294}
_art: dict[str, Image.Image] = {}
TAG, TAG_EDGE = (206, 204, 194), (96, 94, 88)


def set_art(images: dict | None) -> None:
    _art.clear()
    _art.update(images or {})
    _scene.cache_clear()
    _map.cache_clear()
    _map.cache_clear()


@lru_cache(maxsize=4)
def _scene(name: str, dark: float) -> Image.Image | None:
    art = _art.get(name)
    if art is None:
        return None
    k = max(SIZE[0] / art.width, SIZE[1] / art.height)
    big = art.convert("RGB").resize((round(art.width * k), round(art.height * k)), Image.LANCZOS)
    left, top = (big.width - SIZE[0]) // 2, (big.height - SIZE[1]) // 2
    return ImageEnhance.Brightness(big.crop((left, top, left + SIZE[0], top + SIZE[1]))).enhance(dark)


_origin = [0, 0]


@lru_cache(maxsize=2)
def _map() -> Image.Image | None:
    art = _art.get("map")
    if art is None:
        return None
    gray = art.convert("L")
    left, top = round(art.width * .58), round(art.height * .4)
    part = gray.crop((left, top, art.width, art.height)).point(lambda v: 255 if v > 90 else 0)
    box = part.getbbox()
    if not box:
        return None
    _origin[:] = [left + box[0], top + box[1]]
    return art.convert("RGB").crop((left + box[0], top + box[1], left + box[2], top + box[3]))


@lru_cache(maxsize=32)
def font(size: int):
    for name in ("courbd.ttf", "cour.ttf", "consolab.ttf", "arialbd.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


@lru_cache(maxsize=4)
def _streak(width: int, height: int) -> Image.Image:
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rectangle((0, height * .3, width * .8, height * .7), fill=210)
    return mask.filter(ImageFilter.GaussianBlur(height * .18))


class Canvas:
    def __init__(self, hover, size=SIZE, scene: str | None = None, dark: float = .22):
        back = _scene(scene, dark) if scene and size == SIZE else None
        self.image = back.copy() if back is not None else Image.new("RGB", size, (3, 2, 6))
        self.draw = ImageDraw.Draw(self.image)
        self.hover = hover
        self.hits: list = []

    def text(self, xy, text: str, size: int, color=WHITE, anchor="lm", width: int = 0) -> None:
        while width and size > 11 and font(size).getlength(text) > width:
            size -= 1
        self.draw.text(xy, text, font=font(size), fill=color, anchor=anchor)

    def glitch(self, xy, text: str, size: int) -> None:
        self.text((xy[0] - 3, xy[1]), text, size, PURPLE)
        self.text((xy[0] + 3, xy[1] + 1), text, size, (60, 40, 140))
        self.text(xy, text, size)

    def option(self, box, text: str, action, on: bool = False, size: int = 26) -> None:
        x0, y0, x1, y1 = box
        lit = action == self.hover
        if lit or on:
            self.image.paste(PURPLE if not on else (40, 140, 60), (x0 - 20, y0), _streak(x1 - x0 + 20, y1 - y0))
        self.text((x0 + 6, (y0 + y1) / 2), text, size, ON if on else WHITE, width=x1 - x0 - 10)
        self.hits.append((box, action))

    def chip(self, box, text: str, action, size: int = 26) -> None:
        lit = action == self.hover
        if lit:
            self.image.paste(PURPLE, box[:2], _streak(box[2] - box[0], box[3] - box[1]))
        self.draw.rectangle(box, outline=WHITE if lit else DIM, width=2)
        self.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, size, anchor="mm", width=box[2] - box[0] - 8)
        self.hits.append((box, action))


def _tag(c: Canvas, box, top: str, bottom: str, action, on: bool = False) -> None:
    lit = action == c.hover
    x0, y0, x1, y1 = box
    c.draw.rectangle(box, fill=(240, 238, 226) if lit else TAG, outline=PURPLE if lit or on else TAG_EDGE, width=3)
    c.text(((x0 + x1) / 2, y0 + (y1 - y0) * .30), top, 14, (40, 40, 44), "mm", x1 - x0 - 8)
    c.text(((x0 + x1) / 2, y0 + (y1 - y0) * .70), bottom, 22, (20, 20, 24), "mm", x1 - x0 - 8)
    c.hits.append((box, action))


PHOTOS = Path(os.environ.get("APPDATA", ".")) / "FnafLauncher" / "minijuegos" / "candy2"


@lru_cache(maxsize=8)
def _photo(night: int, size: tuple) -> Image.Image | None:
    try:
        art = Image.open(PHOTOS / f"mini{night}.png").convert("RGB")
    except (OSError, ValueError):
        return None
    k = max(size[0] / art.width, size[1] / art.height)
    art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
    left, top = (art.width - size[0]) // 2, (art.height - size[1]) // 2
    return ImageEnhance.Brightness(art.crop((left, top, left + size[0], top + size[1]))).enhance(1.8)


def _mini_tag(c: Canvas, box, night, action) -> None:
    _tag(c, box, "", "", action)
    x0, y0, x1, y1 = box
    photo = _photo(night, (x1 - x0 - 8, 36))
    art = None if photo is not None else _art.get(f"mini{night}")
    if photo is not None:
        c.image.paste(photo, (x0 + 4, y0 + 4))
        c.draw = ImageDraw.Draw(c.image)
    if art is not None:
        art = art.convert("RGBA")
        k = 38 / art.height
        art = art.resize((max(1, round(art.width * k)), 38), Image.NEAREST)
        c.image.paste(art, (round((x0 + x1 - art.width) / 2), y0 + 5), art)
        c.draw = ImageDraw.Draw(c.image)
    c.text(((x0 + x1) / 2, y1 - 9), f"Mini {night}", 13, (20, 20, 24), "mm", x1 - x0 - 8)


def _phone(c: Canvas, xy, on: bool) -> None:
    art = _art.get("phone")
    if art is None:
        c.draw.ellipse((xy[0], xy[1], xy[0] + 26, xy[1] + 26), outline=ON if on else DIM, width=3)
        return
    icon = art.convert("RGBA").resize((30, 30), Image.LANCZOS)
    if not on:
        icon = ImageEnhance.Brightness(icon).enhance(.35)
    c.image.paste(icon, (int(xy[0]), int(xy[1])), icon)
    c.draw = ImageDraw.Draw(c.image)


def _extras(c: Canvas, view: dict) -> None:
    c.option((60, 96, 500, 144), tr("Desbloquear todo"), ("unlock",), size=30)
    c.text((66, 164), tr("Si ya tienes partida, antes guarda una copia."), 17, GRAY)
    for i, (title, screen, night) in enumerate(view["story"]):
        y = 196 + i * 50
        c.option((60, y, 500, y + 46), tr(title), ("story", screen, night))
    c.text((530, 96), tr("Lore"), 20, GRAY)
    y = 124
    for line in lore.LORE["candy2"][1]:
        for part in textwrap.wrap(tr(line), 38):
            c.text((530, y), part, 15, WHITE)
            y += 19
        y += 8
    c.text((34, 470), tr("Secretos (de noche)"), 20, GRAY)
    c.text((34, 500), tr("Cámara 11 vacía: haz clic. Escribe MARK. Clic en la nariz del póster: chillido."), 18, WHITE, width=830)
    c.text((34, 526), tr("Los tres sonidos están también en la pestaña Sonidos (23, 36 y 37)."), 18, GRAY, width=830)


def _sounds(c: Canvas, view: dict) -> None:
    names = view["sounds"]
    if names is None:
        c.text((34, 130), tr("No se pudo leer la lista de sonidos."), 20, GRAY)
        return
    top = view["sound_top"]
    for row, name in enumerate(names[top:top + SOUND_ROWS]):
        i, y = top + row, 84 + row * 37
        c.option((60, y, 700, y + 35), name, ("sound", i), i == view["sound_sel"], 22)
    c.chip((740, 84, 790, 140), "▲", ("scroll", -SOUND_ROWS), 24)
    c.chip((740, 466, 790, 522), "▼", ("scroll", SOUND_ROWS), 24)
    c.option((260, 542, 380, 576), tr("Parar"), ("stop_sound",), size=22)
    c.option((410, 542, 590, 576), tr("Seguidos"), ("chain",), view["sound_chain"], 22)
    c.chip((640, 542, 686, 576), "-", ("volume", -10), 22)
    c.text((740, 559), f"{view['volume']}%", 22, anchor="mm")
    c.chip((794, 542, 840, 576), "+", ("volume", 10), 22)


PAGES = {"extras": ("Extras", _extras), "sounds": ("Sonidos", _sounds)}


def render(view: dict) -> tuple[Image.Image, list]:
    section = view.get("section", "main")
    scene = {"main": "static", "extras": "news1", "sounds": "static"}.get(section, "static")
    if view.get("keys_page"):
        scene = "static"
    c = Canvas(view.get("hover"), scene=scene, dark=.5 if section == "extras" else .16)
    c.glitch((34, 46), "Candy's 2" if section == "main" else tr(PAGES[section][0]), 46)
    for x, mark, action in ((736, "-", ("zoom", -0.1)), (772, "+", ("zoom", 0.1)),
                            (808, "_", ("min",)), (844, "X", ("close",))):
        c.chip((x, 12, x + 32, 42), mark, action, 22)
    if section != "main":
        PAGES[section][1](c, view)
        c.option((60, 542, 220, 576), tr("Volver"), ("section", "main"), size=22)
    elif view["keys_page"]:
        _keys(c, view)
    else:
        _office(c, view)
    c.text((450, 604), tr(view["message"]), 19, GRAY, "mm", 860)
    c.draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=DIM, width=2)
    return c.image, c.hits


def _keys(c: Canvas, view: dict) -> None:
    box = (40, 84, 860, 590)
    c.draw.rectangle(box, fill=(196, 194, 186), outline=(30, 30, 34), width=3)
    c.draw.rectangle((box[0] + 3, box[1] + 3, box[2] - 3, box[1] + 30), fill=(40, 40, 120))
    c.text((box[0] + 12, box[1] + 17), "KEYS.EXE - " + tr("Teclas"), 17, (240, 240, 250), "lm")
    ink = (20, 20, 26)
    c.text((60, 138), tr("Elige una acción y pulsa F5-F7, F9-F12 o un número del teclado numérico."), 17, ink, "lm", 780)
    c.text((60, 164), tr("Clic derecho: quitar la tecla."), 17, (80, 80, 90), "lm")
    for i, (key, label) in enumerate(view["bindable"]):
        y = 190 + i * 40
        waiting = view["waiting"] == key
        lit = waiting or c.hover == ("bind", key)
        if lit:
            c.draw.rectangle((56, y, 840, y + 34), fill=(150, 150, 220))
        bound = tr("pulsa una tecla...") if waiting else view["keys"].get(key) or "- - -"
        c.text((70, y + 18), tr(label), 22, ink, "lm", 480)
        c.text((620, y + 18), bound, 22, (120, 20, 20) if waiting else ink, "lm", 200)
        c.hits.append(((56, y, 840, y + 34), ("bind", key)))
    btn = (660, 540, 840, 578)
    lit = c.hover == ("page",)
    c.draw.rectangle(btn, fill=(222, 220, 212) if lit else (196, 194, 186), outline=(20, 20, 24), width=3)
    c.text(((btn[0] + btn[2]) / 2, (btn[1] + btn[3]) / 2), tr("Volver"), 22, ink, "mm")
    c.hits.append((btn, ("page",)))


COLORS = {"Candy": (90, 140, 255), "Cindy": (255, 120, 200), "Blank": (235, 235, 235), "Chester": (230, 190, 70),
          "Rat": (200, 90, 60), "Cat": (170, 110, 230)}


def _radar(c: Canvas, data: dict) -> None:
    box = (530, 84, 860, 360)
    c.draw.rectangle(box, fill=(10, 8, 16), outline=DIM, width=2)
    plan, cams = _map(), data["cams"]
    k, ox, oy = 1.0, 540, 92
    if plan is not None:
        k = min(300 / plan.width, 190 / plan.height)
        scaled = plan.resize((round(plan.width * k), round(plan.height * k)), Image.LANCZOS)
        ox, oy = 530 + (330 - scaled.width) // 2, 100 + (190 - scaled.height) // 2
        c.image.paste(scaled, (ox, oy))
        c.draw = ImageDraw.Draw(c.image)

    def at(p):
        if plan is None:
            return 570 + p[0] % 250, 110 + p[1] % 130
        return ox + (p[0] + 22 - _origin[0]) * k, oy + (p[1] + 10 - _origin[1]) * k
    for n, p in cams.items():
        x, y = at(p)
        c.draw.rectangle((x - 12, y - 8, x + 12, y + 8), outline=GRAY, fill=(10, 8, 16), width=2)
        c.text((x, y), str(n - 10), 13, GRAY, "mm", False)
    seen: dict = {}
    for name, where in data["who"].items():
        if where in cams:
            i = seen[where] = seen.get(where, -1) + 1
            x, y = at(cams[where])
            x, y = x - 14 + (i % 3) * 16, max(100, y - 20 - (i // 3) * 16)
            badge = ring(_art.get("w_" + name), COLORS[name], 26, name)
            c.image.paste(badge, (round(x - 13), round(y - 13)), badge)
            c.draw = ImageDraw.Draw(c.image)
    for i, (name, where) in enumerate(data["who"].items()):
        x, y = 544 + (i % 2) * 160, 306 + (i // 2) * 22
        badge = ring(_art.get("w_" + name), COLORS[name], 20, name)
        c.image.paste(badge, (x - 2, y - 10), badge)
        c.draw = ImageDraw.Draw(c.image)
        label = f"CAM {where - 10}" if isinstance(where, int) else tr(where).capitalize() if where else tr("aún no")
        c.text((x + 20, y), f"{name}: {label}", 14, WHITE, "lm")


def _office(c: Canvas, view: dict) -> None:
    plan = _map()
    online = view.get("online", True)
    radar = view.get("radar")
    if radar:
        _radar(c, radar)
    elif plan is not None:
        w = 330
        plan = plan.resize((w, round(plan.height * w / plan.width)), Image.LANCZOS)
        c.image.paste(plan, (530, 84))
        c.draw = ImageDraw.Draw(c.image)
    if not radar:
        c.draw.rectangle((530, 84, 860, 84 + (plan.height if plan is not None else 240)), outline=DIM, width=2)
    c.text((695, 372), tr("En línea") if online else "Connection lost", 17,
           ON if online else (220, 90, 90), "mm")
    if not online:
        c.text((695, 394), "Reconnecting...", 15, GRAY, "mm")
    c.text((34, 102), tr("Ir a la noche"), 19, GRAY)
    for i, (night, label) in enumerate(view["nights"]):
        x, y = 34 + (i % 4) * 118, 120 + (i // 4) * 70
        _tag(c, (x, y, x + 108, y + 60), "Cam" if str(night).isdigit() and night < 7 else "Mode", label, ("night", night))
    c.text((34, 272), tr("Ir al minijuego"), 19, GRAY)
    for i, night in enumerate(view["minigames"]):
        x, y = 34 + (i % 6) * 78, 290
        _mini_tag(c, (x, y, x + 70, y + 54), night, ("minigame", night))
    for i, (key, label) in enumerate(view["actions"]):
        x, y = 34 + (i // 4) * 400, 372 + (i % 4) * 36
        on = (key == "stop" and view["stop_clock"]) or (key == "freeze" and view["freeze"])
        _phone(c, (x, y + 2), on)
        text = tr(label) + (f"  [{view['keys'][key]}]" if view["keys"].get(key) else "")
        c.option((x + 40, y, x + 360, y + 34), text, ("do", key), on, 23)
    for x, wide, label, action in ((60, 200, "Extras", ("section", "extras")),
                                   (280, 200, tr("Sonidos"), ("section", "sounds")), (500, 200, tr("Teclas"), ("page",))):
        c.chip((x, 534, x + wide, 576), label, action, 24)


def pill(view: dict) -> Image.Image:
    c = Canvas(view.get("hover"), (210, 46))
    c.image.paste(PURPLE, (0, 0), _streak(210, 46))
    c.text((105, 23), "TRAINER", 26, anchor="mm")
    c.draw.rectangle((0, 0, 209, 45), outline=WHITE if view.get("hover") else DIM, width=2)
    return c.image


def hit(hits, x: float, y: float):
    for (x0, y0, x1, y1), action in reversed(hits):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return action
    return None
