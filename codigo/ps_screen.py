from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import pizzeria as ps
import ps_art
import ps_night
import ps_rescue
from i18n import tr

SIZE = (679, 604)
SCREEN = (14, 42, 665, 590)
W, H = SCREEN[2] - SCREEN[0], SCREEN[3] - SCREEN[1]

BG = (9, 13, 28)
LINE = (190, 192, 238)
DIM = (108, 112, 160)
LIT = (147, 180, 238)
DARK = (10, 14, 30)
RED = (238, 120, 132)

TAB_NAMES = {"noche": "Noche", "radar": "Radar", "historia": "Historia", "extras": "Extras"}
MENUS = {"noche": (("preparar", "Preparar noche"), ("trucos", "Trucos"), ("sustos", "Sustos"), ("rescate", "Rescate")),
         "historia": (("finales", "Finales"), ("escenas", "Cinemáticas"), ("secretos", "Secretos"), ("galeria", "Galería")),
         "extras": (("juegos", "Minijuegos"), ("pizzeria", "Pizzería"), ("demandas", "Demandas"), ("ir", "Ir a"))}
TITLES = {key: text for menu in MENUS.values() for key, text in menu}
LISTS = {"finales": ps.ENDINGS, "escenas": ps.SCENES, "juegos": ps.MINIGAMES, "secretos": ps.SECRETS}
TOGGLES = (("cool", "Sin calor"), ("no_ads", "Sin anuncios"), ("frozen", "Congelarlos"))
CATEGORIES = (("animas", "Animatrónicos"), ("planos", "Planos"), ("papeles", "Papeles"), ("sinusar", "Sin usar"))
RESCUE_TOGGLES = (("calm", "Que no se enoje"), ("shock", "Descarga infinita"))
OFFICE_TOGGLES = (("no_risk", "Sin riesgo"), ("perfect", "Pizzería perfecta"))
ROOM_XY = {1: (869, 544), 2: (1007, 544), 3: (1145, 542), 4: (1287, 540), 5: (1427, 538), 6: (869, 682),
           7: (1007, 680), 8: (1285, 680), 9: (1427, 680), 10: (869, 816), 11: (1005, 822), 12: (1085, 820),
           13: (1211, 820), 14: (1285, 822), 15: (1425, 818), 0: (1148, 690)}
ORIGIN = (842, 514)
FACE_BOX = {2: (480, 0, 1440, 960), 3: (430, 0, 1440, 1010), 4: (264, 0, 1272, 1008), 5: (380, 0, 1420, 1040)}

_fonts: dict = {}


def up(text: str) -> str:
    return tr(text).upper()


def font(size: int):
    if size not in _fonts:
        for name in ("consola.ttf", "lucon.ttf", "cour.ttf"):
            path = Path("C:/Windows/Fonts") / name
            if path.is_file():
                _fonts[size] = ImageFont.truetype(str(path), size)
                break
        else:
            _fonts[size] = ImageFont.load_default()
    return _fonts[size]


def text_width(text: str, size: int, spacing: int) -> float:
    return sum(font(size).getlength(c) for c in text) + spacing * max(0, len(text) - 1)


def write(draw, xy, text: str, size: int = 20, color=LINE, spacing: int = 3, anchor: str = "lm") -> None:
    x, y = xy
    width = text_width(text, size, spacing)
    x -= width / 2 if anchor == "mm" else width if anchor == "rm" else 0
    for char in text:
        draw.text((x, y), char, font=font(size), fill=color, anchor="lm")
        x += font(size).getlength(char) + spacing


class Canvas:

    def __init__(self, hover):
        self.layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.layer)
        self.hover = hover
        self.hits: list[tuple[tuple[int, int, int, int], tuple]] = []

    def button(self, box, text: str, action, on: bool = False, color=LINE, size: int = 21,
               center: bool = True) -> None:
        x0, y0, x1, y1 = box
        if on:
            self.draw.rectangle(box, fill=LIT + (255,))
        elif action == self.hover:
            self.draw.rectangle(box, fill=color + (55,))
        self.draw.rectangle(box, outline=(LIT if on else color) + (255,), width=2)
        while size > 11 and text_width(text, size, 3 if size > 17 else 1) > x1 - x0 - 14:
            size -= 1
        spacing = 3 if size > 17 else 1
        at = ((x0 + x1) / 2, (y0 + y1) / 2) if center else (x0 + 10, (y0 + y1) / 2)
        write(self.draw, at, text, size, DARK if on else color, spacing, "mm" if center else "lm")
        self.hits.append((box, action))


def face(art, number: int, side: int) -> Image.Image | None:
    image = art.get(number)
    if image is None:
        return None
    return image.crop(FACE_BOX[number]).resize((side, side), Image.LANCZOS)


def _faces(c: Canvas, art, top: int, side: int, chosen, action_name: str) -> None:
    gap = (W - 4 * side) // 5
    for i, (number, name) in enumerate(ps_night.NAMES.items()):
        x = gap + i * (side + gap)
        box = (x, top, x + side, top + side + 26)
        action = (action_name, number)
        on = chosen is None or number in chosen
        picture = face(art, number, side - 6)
        if picture is not None:
            if not on:
                picture.putalpha(picture.getchannel("A").point(lambda v: v // 4))
            c.layer.alpha_composite(picture, (x + 3, top + 3))
        if action == c.hover:
            c.draw.rectangle(box, fill=LINE + (40,))
        lit = chosen is not None and on
        if lit:
            c.draw.rectangle((x, top + side, x + side, top + side + 26), fill=LIT + (255,))
        c.draw.rectangle(box, outline=(LIT if lit else LINE if on else DIM) + (255,), width=3 if lit else 2)
        label = name.split()[1] if number == 4 else name.split()[0]
        write(c.draw, (x + side / 2, top + side + 13), label.upper(), 17, DARK if lit else LINE if on else DIM, 1, "mm")
        c.hits.append((box, action))


def _column(c: Canvas, rows, top: int = 140, width: int = 330, height: int = 46, gap: int = 18) -> None:
    x = (W - width) // 2
    for i, (text, action, extra) in enumerate(rows):
        y = top + i * (height + gap)
        c.button((x, y, x + width, y + height), text, action, **extra)


def _content(c: Canvas, view: dict, art: dict) -> None:
    tab, page = view["tab"], view["page"]
    if tab == "radar":
        _radar(c, view, art)
        return
    if not page:
        rows = [(up(text), ("page", key), {}) for key, text in MENUS[tab]]
        if tab == "noche":
            sure = view["confirm"] == "finish"
            rows.append((up("¿Seguro? Avanza" if sure else "Terminar noche"), ("finish",), {"color": RED}))
        elif tab == "historia":
            keep = view["keep"]
            rows.append((up(f"Guardar logros: {'sí' if keep else 'no'}"), ("keep",), {"on": keep}))
        else:
            rows.append((up("Sonidos"), ("sounds",), {}))
        if len(rows) > 4:
            _column(c, rows, 108, height=42, gap=12)
        else:
            _column(c, rows)
        return

    c.button((14, 74, 130, 106), up("< Back"), ("back",), size=17)
    write(c.draw, (W / 2, 90), up(TITLES[page]), 24, LINE, 5, "mm")
    if page in LISTS:
        items = LISTS[page]
        columns = 2 if len(items) > 7 else 1
        per_column = -(-len(items) // columns)
        width = 300 if columns == 2 else 360
        left = (W - columns * width - (columns - 1) * 16) // 2
        step = min(52, (370 // max(1, per_column)))
        for i, (name, screen, *tweak) in enumerate(items):
            x = left + (i // per_column) * (width + 16)
            y = 126 + (i % per_column) * step
            c.button((x, y, x + width, y + step - 9), up(name),
                     ("play", screen, name, tweak[0] if tweak else None), size=19)
    elif page == "pizzeria":
        write(c.draw, (W / 2, 126), up("Dinero (en la tienda)"), 16, DIM, 2, "mm")
        for i, amount in enumerate((1000, 10000, 100000)):
            x = 70 + i * 176
            c.button((x, 140, x + 160, 180), f"+ ${amount:,}", ("money", amount), size=19)
        write(c.draw, (W / 2, 208), up("En el blueprint"), 16, DIM, 2, "mm")
        _column(c, [_switch(view, "office", key, text) for key, text in OFFICE_TOGGLES], 222, height=42, gap=12)
        write(c.draw, (W / 2, 350), up("Para la noche"), 16, DIM, 2, "mm")
        sure = view["confirm"] == "upgrades"
        _column(c, [(up("¿Seguro? Cambia tu partida" if sure else "Mejoras de oficina gratis"), ("upgrades",), {})],
                364, height=42)
        write(c.draw, (W / 2, 440), tr("Impresora, internet y técnico."), 17, DIM, 1, "mm")
    elif page == "rescate":
        _rescue(c, view, art)
    elif page == "galeria":
        _gallery(c, view, art)
    elif page == "demandas":
        _lawsuits(c, view)
    elif page == "ir":
        _column(c, [(up(name), ("travel", screen, name), {}) for name, screen in ps.PLACES], 140, 300, 44, 14)
    elif page == "preparar":
        write(c.draw, (W / 2, 126), up("Noche"), 17, DIM, 3, "mm")
        for n in ps_night.NIGHTS:
            x = (W - 6 * 52 + 8) // 2 + (n - 1) * 52
            c.button((x, 140, x + 44, 180), str(n), ("night", n), on=view["night"] == n)
        write(c.draw, (W / 2, 204), up("¿Quién sale?"), 17, DIM, 3, "mm")
        _faces(c, art, 220, 132, view["who"], "who")
        c.button((140, 400, W - 140, 446), up("Jugar esta noche >"), ("start",), color=LIT)
        sure = view["confirm"] == "keep_night"
        c.button((170, 456, W - 170, 490), up("¿Seguro? Cambia tu día" if sure else "Fijar en mi partida"),
                 ("keep_night",), size=17)
    elif page == "trucos":
        _column(c, [(f"{'■' if view['toggles'].get(key) else '□'} {up(text)}", ("toggle", key),
                     {"on": bool(view["toggles"].get(key))}) for key, text in TOGGLES], 150)
        write(c.draw, (W / 2, 390), tr("Solo dentro de una noche."), 18, DIM, 1, "mm")
    elif page == "sustos":
        _faces(c, art, 160, 140, None, "scare")
        write(c.draw, (W / 2, 370), tr("Pulsa una cara."), 20, LINE, 2, "mm")
        write(c.draw, (W / 2, 402), tr("Cuenta como morir."), 18, RED, 2, "mm")


def _switch(view: dict, group: str, key: str, text: str):
    on = bool(view.get(group, {}).get(key))
    return (f"{'■' if on else '□'} {up(text)}", ("switch", group, key), {"on": on})


def _rescue(c: Canvas, view: dict, art: dict) -> None:
    meter = view.get("meter")
    if meter is None:
        write(c.draw, (W / 2, 126), up("¿A quién rescatas?"), 17, DIM, 3, "mm")
        _faces(c, art, 142, 132, {ps_rescue.WHO[view["day"]]}, "rescue_who")
        c.button((140, 320, W - 140, 362), up("Jugar rescate >"), ("rescue",), color=LIT)
    else:
        aggression, earned = meter
        danger = aggression >= ps_rescue.ATTACK_AT
        write(c.draw, (W / 2, 128), f"{up('Agresividad')}: {aggression}", 22, RED if danger else LINE, 2, "mm")
        c.draw.rectangle((100, 150, W - 100, 180), outline=LINE + (255,), width=2)
        fill = int((W - 208) * min(aggression, 1200) / 1200)
        if fill > 0:
            c.draw.rectangle((104, 154, 104 + fill, 176), fill=(RED if danger else LIT) + (255,))
        mark = 104 + (W - 208) * ps_rescue.ATTACK_AT // 1200
        c.draw.line((mark, 146, mark, 184), fill=RED + (255,), width=2)
        write(c.draw, (W / 2, 204), tr("¡TE VA A ATACAR!") if danger else f"{tr('Premio')}: ${earned:,}", 19,
              RED if danger else LIT, 1, "mm")
    _column(c, [_switch(view, "rescue", key, text) for key, text in RESCUE_TOGGLES], 384, height=42, gap=12)


def _gallery(c: Canvas, view: dict, art: dict) -> None:
    category = view.get("cat", "animas")
    for i, (key, text) in enumerate(CATEGORIES):
        x = 24 + i * 153
        c.button((x, 112, x + 147, 144), up(text), ("cat", key), on=key == category, size=16)
    items = ps_art.GALLERY[category]
    index = view.get("picture", 0) % len(items)
    parts, number = items[index]
    title = " · ".join(tr(part) for part in parts)
    write(c.draw, (W / 2, 166), f"{title}   {index + 1}/{len(items)}", 18,
          RED if category == "sinusar" else LINE, 1, "mm")
    picture = art.get(f"g{number}")
    if picture is None:
        write(c.draw, (W / 2, 330), tr("No pude leer esa imagen."), 18, DIM, 1, "mm")
    else:
        box = (430, 350)
        shown = picture.crop(picture.getbbox()) if category == "animas" and picture.getbbox() else picture.copy()
        scale = min(box[0] / shown.width, box[1] / shown.height, 3)
        shown = shown.resize((max(1, int(shown.width * scale)), max(1, int(shown.height * scale))), Image.LANCZOS)
        c.layer.alpha_composite(shown, ((W - shown.width) // 2, 184 + (box[1] - shown.height) // 2))
    c.button((26, 310, 86, 360), "<", ("picture", -1))
    c.button((W - 86, 310, W - 26, 360), ">", ("picture", 1))


def _lawsuits(c: Canvas, view: dict) -> None:
    write(c.draw, (W / 2, 128), up("Ver una demanda (práctica)"), 17, DIM, 2, "mm")
    for i in range(10):
        x, y = 119 + (i % 5) * 88, 146 + (i // 5) * 62
        c.button((x, y, x + 76, y + 50), str(i + 1), ("lawsuit", i + 1), size=22)
    write(c.draw, (W / 2, 288), tr("Al volver, tu partida queda como estaba."), 17, DIM, 1, "mm")
    sure = view["confirm"] == "clear_lawsuits"
    c.button((150, 340, W - 150, 386), up("¿Seguro? Cambia tu partida" if sure else "Quitar mis demandas"),
             ("clear_lawsuits",), color=RED, size=18)


def _radar(c: Canvas, view: dict, art: dict) -> None:
    left, top = (W - 613) // 2, 74
    if art.get("map") is not None:
        c.layer.alpha_composite(art["map"], (left, top))
    else:
        for number, (x, y) in ROOM_XY.items():
            if number:
                px, py = left + x - ORIGIN[0], top + y - ORIGIN[1]
                c.draw.rectangle((px - 24, py - 24, px + 24, py + 24), outline=LINE + (255,), width=2)
    rows = view["radar"]
    if rows is None:
        write(c.draw, (W / 2, 450), tr("Entra en una noche."), 20, DIM, 2, "mm")
        return
    used: dict[int, int] = {}
    for i, (number, name, room, text) in enumerate(rows):
        write(c.draw, (24 + (i % 2) * 318, 440 + (i // 2) * 28), f"{name.upper()}: {text}", 15,
              RED if room in (0, 12, 13) else LINE, 0)
        if room not in ROOM_XY:
            continue
        shift = used.get(room, 0)
        used[room] = shift + 1
        x = left + ROOM_XY[room][0] - ORIGIN[0] + shift * 26
        y = top + ROOM_XY[room][1] - ORIGIN[1]
        picture = face(art, number, 62)
        if picture is not None:
            c.layer.alpha_composite(picture, (max(0, min(W - 62, x - 31)), max(0, y - 31)))
        else:
            write(c.draw, (x, y), name[0], 30, RED, 0, "mm")


def _frame() -> Image.Image:
    image = Image.new("RGBA", SIZE, (52, 54, 50, 255))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, SIZE[0] - 1, SIZE[1] - 1), outline=(122, 124, 116), width=2)
    draw.rectangle((SCREEN[0] - 3, SCREEN[1] - 3, SCREEN[2] + 2, SCREEN[3] + 2), outline=(16, 18, 16), width=3)
    write(draw, (SCREEN[0] + 2, SCREEN[1] // 2), "FAZBEAR ENT.", 18, (176, 178, 168), 4)
    return image


def render(view: dict, art: dict):
    c = Canvas(view.get("hover"))
    tabs = view["tabs"]
    left = (W - len(tabs) * 150 - (len(tabs) - 1) * 11) // 2
    for i, key in enumerate(tabs):
        x = left + i * 161
        c.button((x, 14, x + 150, 56), up(TAB_NAMES[key]), ("tab", key), on=key == view["tab"], size=20)
    _content(c, view, art)
    message = view.get("msg") or ""
    if message:
        words, lines = message.split(), [""]
        for word in words:
            candidate = f"{lines[-1]} {word}".strip()
            if text_width(candidate, 16, 1) > W - 30 and lines[-1]:
                lines.append(word)
            else:
                lines[-1] = candidate
        for i, line in enumerate(lines[:2]):
            write(c.draw, (W / 2, 510 + i * 20), line, 16, LIT, 1, "mm")

    screen = Image.new("RGBA", (W, H), BG + (255,))
    glow = c.layer.filter(ImageFilter.GaussianBlur(3))
    screen.alpha_composite(glow)
    screen.alpha_composite(c.layer)
    scan = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lines_draw = ImageDraw.Draw(scan)
    for y in range(0, H, 4):
        lines_draw.line((0, y, W, y), fill=(0, 0, 0, 45))
    screen.alpha_composite(scan)

    panel = _frame()
    panel.paste(screen, SCREEN[:2])
    hits = [((x0 + SCREEN[0], y0 + SCREEN[1], x1 + SCREEN[0], y1 + SCREEN[1]), a)
            for (x0, y0, x1, y1), a in c.hits]
    top = ImageDraw.Draw(panel)
    for x, mark, action in ((SIZE[0] - 90, "_", ("min",)), (SIZE[0] - 50, "X", ("close",))):
        box = (x, 6, x + 36, 34)
        top.rectangle(box, fill=(110, 40, 48) if action == view.get("hover") else (38, 40, 38), outline=(150, 152, 144))
        write(top, (x + 18, 20), mark, 20, (222, 222, 214), 0, "mm")
        hits.append((box, action))
    return panel, hits


def pill(hover: bool = False) -> Image.Image:
    image = Image.new("RGBA", (190, 48), BG + (255,))
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.rectangle((4, 4, 185, 43), outline=LINE + (255,), width=2, fill=LINE + (60,) if hover else None)
    write(draw, (95, 24), "TRAINER", 22, LINE, 5, "mm")
    image.alpha_composite(layer.filter(ImageFilter.GaussianBlur(3)))
    image.alpha_composite(layer)
    return image


def hit(hits, x: float, y: float):
    for (x0, y0, x1, y1), action in hits:
        if x0 <= x <= x1 and y0 <= y <= y1:
            return action
    return None
