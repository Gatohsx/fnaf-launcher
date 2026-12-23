from __future__ import annotations

import math
import ctypes
import os
import queue
import random
import subprocess
import threading
import time
import tkinter as tk
import urllib.parse
import webbrowser
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageTk

from banner import get_banner
import epic
import i18n
from i18n import tr
from config import Game, UserConfig, data_dir, load_games, resource_dir
import hangwatch
import silencio
from editor import UCN_APP_ID, UcnEditor
from pizzeria import APP_ID as PS_APP_ID
from world import APP_ID as WORLD_APP_ID
from itp import APP_ID as ITP_APP_ID
from candy import APP_ID as CANDY_APP_ID
from tga import APP_ID as TGA_APP_ID

CANDY2_APP_ID = 900110234
CANDY3_APP_ID = 900130420
CANDYR_APP_ID = 900426659
FLUMPTY_APP_ID = 900124881
FLUMPTY3_APP_ID = 900529078
FNAF1_APP_ID = 319510
FLUMPTY2_APP_ID = 900124882
FNAF2_APP_ID = 332800
FNAF4_APP_ID = 388090
IRT_APP_ID = 900832545
TJOC_APP_ID = 2948730
from tga import dev as is_dev
TRAINER_IDS = frozenset({UCN_APP_ID, PS_APP_ID, WORLD_APP_ID, ITP_APP_ID, CANDY_APP_ID, TGA_APP_ID, CANDY2_APP_ID,
                         CANDY3_APP_ID, CANDYR_APP_ID, FLUMPTY_APP_ID, FLUMPTY2_APP_ID,
                         FLUMPTY3_APP_ID, FNAF1_APP_ID, FNAF2_APP_ID, FNAF4_APP_ID, IRT_APP_ID, TJOC_APP_ID})
from language_ui import LanguagePanel, LoadingScreen
from music import MusicPlayer
from temas import THEMES, Themes
from steam_detect import DetectResult, detect_game

SECTIONS = (("games", "Juegos", "Launcher FNaF"), ("fangames", "Fan-Games", "Fan-Games"),
            ("books", "Libros", "Libros"))
CARD_W, CARD_H = 300, 570
PAD = 12
BANNER_W, BANNER_H = CARD_W - 2 * PAD, 420
CARD_BG, CARD_BORDER, SLOT_BG = "#1e1e24", "#3a3a46", "#2b2b33"
BTN_MAIN, BTN_MAIN_HOVER, BTN_SEC, BTN_SEC_HOVER = "#1f538d", "#2a6db5", "#3a3a46", "#4d4d5c"
BTN_H, BTN_GAP = 46, 3

X_AT = [0, 290, 500, 610]
SCALE_AT = [1.0, 0.70, 0.48, 0.34]
DIM_AT = [0.0, 0.30, 0.55, 1.0]
GHOSTS = 2

STACK_SPREAD = 1.12
STACK_PEEK = 30
STACK_TILT = -3.5
STACK_SIZE = 0.92
FLIP_SECONDS = 0.65
CAM_SECONDS = 0.9
SWAP_SECONDS = 0.55
DROP_SECONDS = 0.75
DROP_DELAY = 0.13

FX_ENABLED = True
FX_ZOOM = 0.04
FX_PERIOD = 16.0
FX_INTERVAL_MS = 60
FX_FLICKER_EVERY = (5.0, 11.0)
FX_FLICKER_LEN = 0.30

FONT_DIR = Path(ctk.__file__).parent / "assets" / "fonts" / "Roboto"


@lru_cache(maxsize=64)
def load_font(px: int, medium: bool = False):
    try:
        return ImageFont.truetype(str(FONT_DIR / ("Roboto-Medium.ttf" if medium else "Roboto-Regular.ttf")), px)
    except Exception:
        try:
            return ImageFont.load_default(px)
        except Exception:
            return ImageFont.load_default()


def interp(table: list[float], a: float) -> float:
    a = min(max(a, 0.0), len(table) - 1.0)
    i = min(int(a), len(table) - 2)
    return table[i] + (table[i + 1] - table[i]) * (a - i)


def draw_wrapped(d: ImageDraw.ImageDraw, text: str, cx: int, y: int, max_w: int, font, fill, line_gap: int) -> int:
    for paragraph in text.split("\n"):
        line, lines = "", []
        for word in paragraph.split():
            test = (line + " " + word).strip()
            if d.textlength(test, font=font) <= max_w or not line:
                line = test
            else:
                lines.append(line)
                line = word
        lines.append(line)
        for ln in lines:
            d.text((cx - d.textlength(ln, font=font) / 2, y), ln, font=font, fill=fill)
            y += font.size + line_gap
    return y


def ease_bounce(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    n, d = 7.5625, 2.75
    if t < 1 / d:
        return n * t * t
    if t < 2 / d:
        t -= 1.5 / d
        return n * t * t + 0.75
    if t < 2.5 / d:
        t -= 2.25 / d
        return n * t * t + 0.9375
    t -= 2.625 / d
    return n * t * t + 0.984375


def banner_block(img: Image.Image, ss: int) -> Image.Image:
    W, H = BANNER_W * ss, BANNER_H * ss
    s = max(W / img.width, H / img.height)
    cover = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    l, t = (cover.width - W) // 2, (cover.height - H) // 2
    cover = cover.crop((l, t, l + W, t + H))
    ratio = img.height / img.width
    if 0.95 <= ratio <= 1.08 or ratio >= 1.4:
        out = cover
    else:
        out = img.resize((6, 9), Image.BOX).resize((W, H), Image.BICUBIC).point(lambda v: int(v * 0.55))
        fg = img.resize((W, round(img.height * W / img.width)), Image.LANCZOS)
        fade = 16 * ss
        mask = Image.new("L", fg.size, 255)
        px = mask.load()
        for i in range(min(fade, fg.height // 2)):
            v = int(255 * (i + 1) / (fade + 1))
            for x in range(fg.width):
                px[x, i] = v
                px[x, fg.height - 1 - i] = v
        out.paste(fg, (0, (H - fg.height) // 2), mask)
    out = out.convert("RGBA")
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), radius=10 * ss, fill=255)
    out.putalpha(mask)
    return out


def card_light(dim: float) -> float:
    return 1 - 0.65 * dim


def card_alpha(dim: float) -> float:
    return 1.0 if dim <= DIM_AT[2] else max(0.0, (1 - dim) / (1 - DIM_AT[2]))


def corner_rect() -> tuple[float, float, float, float]:
    return (CARD_W - PAD - 98, PAD + 7, CARD_W - PAD - 7, PAD + 31)


TAPE_TILT, TAPE_Y = 14, 0.72


@lru_cache(maxsize=8)
def soon_tape(text: str) -> Image.Image:
    ss = 2
    W, H = BANNER_W * ss, BANNER_H * ss
    L, T, edge = round(W * 1.25), 66 * ss, 10 * ss
    tape = Image.new("RGBA", (L, T), "#f6c21c")
    d = ImageDraw.Draw(tape)
    for y0 in (0, T - edge):
        for x in range(-edge, L, 2 * edge):
            d.polygon([(x, y0 + edge), (x + edge, y0), (x + 2 * edge, y0), (x + edge, y0 + edge)], fill="#15130c")
    for y0 in (edge, T - edge - ss):
        d.rectangle((0, y0, L, y0 + ss - 1), fill="#15130c")
    size = 27 * ss
    while size > 12 * ss and d.textlength(text, font=load_font(size, True)) > W * 0.86:
        size -= ss
    d.text((L / 2, edge + 8 * ss), "TRAINER", font=load_font(9 * ss, True), fill="#5a4300", anchor="mm")
    d.text((L / 2, edge + 29 * ss), text, font=load_font(size, True), fill="#15130c", anchor="mm")
    shade = Image.linear_gradient("L").resize((L, T)).point(lambda v: 26 + abs(v - 110) // 3)
    tape = Image.composite(Image.new("RGBA", tape.size, (40, 25, 0, 255)), tape, shade)
    tape = tape.rotate(TAPE_TILT, Image.BICUBIC, expand=True)
    at = ((W - tape.width) // 2, round(H * TAPE_Y) - tape.height // 2)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 190), (at[0], at[1] + 5 * ss), tape.getchannel("A"))
    out.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(5 * ss)))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.paste(tape, at)
    out.alpha_composite(layer)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), radius=10 * ss, fill=255)
    out.putalpha(ImageChops.multiply(out.getchannel("A"), mask))
    return out


def make_base(name: str, banner: Image.Image | None, status: str, label: str, hover: int = -1,
              ghost: bool = False, extra: tuple = ("Detectar\nde nuevo", "Localizar\njuego"), badge: str = "", corner: str = "", soon: bool = False) -> Image.Image:
    ss = 2
    W, H, pad = CARD_W * ss, CARD_H * ss, PAD * ss
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, W - 1, H - 1), radius=26 * ss, fill="#17171c" if ghost else CARD_BG,
                        outline="#2b2b33" if ghost else CARD_BORDER, width=2 * ss)
    if ghost:
        draw_wrapped(d, tr("Próximamente"), W // 2, H // 2 - 8 * ss, W, load_font(14 * ss), "#55555f", 0)
        return img

    if banner is not None:
        b = banner_block(banner, ss)
        img.alpha_composite(b, (pad, pad))
    else:
        d.rounded_rectangle((pad, pad, pad + BANNER_W * ss, pad + BANNER_H * ss), radius=10 * ss, fill=SLOT_BG)
        draw_wrapped(d, name, W // 2, pad + BANNER_H * ss // 2 - 14 * ss, (CARD_W - 60) * ss,
                     load_font(18 * ss, True), "#dce4ee", 2 * ss)
    if corner:
        x0, y0, x1, y1 = (v * ss for v in corner_rect())
        d.rounded_rectangle((x0, y0, x1, y1), radius=12 * ss, fill="#14141a", outline="#b9a6ff", width=ss)
        d.text(((x0 + x1) / 2, (y0 + y1) / 2), corner, font=load_font(11 * ss, True), fill="#ffffff", anchor="mm")
    if soon:
        img.alpha_composite(soon_tape(tr("Próximamente").upper()), (pad, pad))
    y = pad + BANNER_H * ss + 12 * ss
    y = draw_wrapped(d, name, W // 2, y, (CARD_W - 30) * ss, load_font(19 * ss, True), "#dce4ee", 1 * ss)
    draw_wrapped(d, status, W // 2, y + 2 * ss, (CARD_W - 30) * ss, load_font(12 * ss), "#9a9aa6", 2 * ss)

    if badge:
        x0, y0, x1, y1 = (v * ss for v in badge_rect())
        d.rounded_rectangle((x0, y0, x1, y1), radius=11 * ss, fill="#6d4aff")
        d.text(((x0 + x1) / 2, (y0 + y1) / 2), badge, font=load_font(11 * ss, True), fill="#ffffff", anchor="mm")
    labels = [label, *extra]
    f = load_font(11 * ss)
    for i in range(3):
        x0, y0, x1, y1 = (v * ss for v in button_rect(i))
        fill = (BTN_MAIN_HOVER if hover == i else BTN_MAIN) if i == 0 else (BTN_SEC_HOVER if hover == i else BTN_SEC)
        d.rounded_rectangle((x0, y0, x1, y1), radius=6 * ss, fill=fill)
        n_lines = labels[i].count("\n") + 1
        ty = y0 + ((y1 - y0) - n_lines * (f.size + 2 * ss)) // 2
        draw_wrapped(d, labels[i], (x0 + x1) // 2, ty, x1 - x0 - 6 * ss, f, "#dce4ee", 2 * ss)
    return img


def badge_rect() -> tuple[float, float, float, float]:
    y1 = CARD_H - (PAD + 4) - BTN_H - 6
    return (CARD_W / 2 - 75, y1 - 22, CARD_W / 2 + 75, y1)


def button_rect(i: int) -> tuple[float, float, float, float]:
    col_w = (CARD_W - 2 * PAD) / 3
    y1 = CARD_H - (PAD + 4)
    return (PAD + i * col_w + BTN_GAP, y1 - BTN_H, PAD + (i + 1) * col_w - BTN_GAP, y1)


def draw_speaker(d: ImageDraw.ImageDraw, x: float, y: float, s: float, on: bool, color) -> None:
    d.polygon([(x - s * .9, y - s * .35), (x - s * .45, y - s * .35), (x, y - s * .8),
               (x, y + s * .8), (x - s * .45, y + s * .35), (x - s * .9, y + s * .35)], fill=color)
    w = max(2, int(s * .16))
    if on:
        d.arc((x - s * .3, y - s * .5, x + s * .5, y + s * .5), -55, 55, fill=color, width=w)
        d.arc((x - s * .5, y - s * .9, x + s * .9, y + s * .9), -55, 55, fill=color, width=w)
    else:
        d.line((x + s * .25, y - s * .45, x + s * .95, y + s * .45), fill=color, width=w)
        d.line((x + s * .25, y + s * .45, x + s * .95, y - s * .45), fill=color, width=w)


def open_target(target: str) -> bool:
    try:
        if target.startswith("steam://") and hasattr(os, "startfile"):
            os.startfile(target)
        else:
            webbrowser.open(target)
        return True
    except Exception:
        return False


class GameCard:

    def __init__(self, game: Game, config: UserConfig, results: "queue.Queue"):
        self.game, self.config, self.results = game, config, results
        self.manual_exe: Path | None = None
        self.banner_pil: Image.Image | None = None
        self.other_banner: Image.Image | None = None
        self.classic = False
        self.status = tr("Detectando…")
        self.main_label = "…"
        self.installed = False
        self.notify = lambda: None
        self.is_book = game.section == "books"
        self.detected: DetectResult | None = None
        self.alt: "GameCard | None" = None
        self.badge = ""
        self.extra = ("Ver en\nla wiki", "Elegir mi\ncopia") if self.is_book else ("Detectar\nde nuevo", "Localizar\njuego")
        self.load_banner()
        self.redetect()

    @property
    def soon(self) -> bool:
        return not self.is_book and self.game.app_id not in TRAINER_IDS

    @property
    def corner(self) -> str:
        if self.other_banner is None or self.banner_pil is None:
            return ""
        return tr("Portada nueva" if self.classic else "Portada vieja")

    def toggle_cover(self) -> None:
        self.banner_pil, self.other_banner = self.other_banner, self.banner_pil
        self.classic = not self.classic

    def snapshot_args(self) -> tuple:
        return (self.game.name, self.banner_pil, self.status, self.main_label)

    def load_banner(self) -> None:
        if self.is_book and not (self.game.banner_file or self.game.cover):
            return

        def work():
            self.results.put(("banner", self, get_banner(self.game)))
            if self.game.classic:
                self.results.put(("classic", self, get_banner(replace(self.game, cover=self.game.classic))))
        threading.Thread(target=work, daemon=True).start()

    def apply_classic(self, path: Path | None) -> None:
        if path is not None:
            try:
                self.other_banner = Image.open(path).convert("RGB")
            except Exception:
                self.other_banner = None

    def apply_banner(self, path: Path | None) -> None:
        if path is None:
            return
        try:
            self.banner_pil = Image.open(path).convert("RGB")
        except Exception:
            self.banner_pil = None

    def redetect(self) -> None:
        if self.is_book:
            copy = self.config.get_valid(self.game.app_id)
            self.manual_exe, self.installed = copy, copy is not None
            self.status = tr("Tu copia: {}").format(copy.name) if copy else tr(self.game.info)
            self.main_label = tr("Leer" if copy else "Buscar\nel libro")
            self.notify()
            return
        self.status, self.main_label = tr("Detectando…"), "…"
        self.notify()

        def work():
            self.results.put(("detect", self, detect_game(self.game.app_id)))
        threading.Thread(target=work, daemon=True).start()

    def retext(self) -> None:
        if self.is_book or self.detected is None:
            self.redetect()
        else:
            self.apply_detect(self.detected)

    def apply_detect(self, res: DetectResult) -> None:
        self.detected = res
        stale = self.config.has_stale(self.game.app_id)
        self.manual_exe = self.config.get_valid(self.game.app_id)
        self.installed = res.installed or self.manual_exe is not None

        if res.installed:
            text = tr("Demo instalada" if res.demo else "Instalado")
        elif self.manual_exe:
            name = self.manual_exe.name
            if len(name) > 22:
                name = name[:16] + "….exe"
            text = tr("Ruta manual: {}").format(name)
        elif self.game.store:
            text = tr(self.game.info or "Juego fuera de Steam. Descárgalo y pulsa Localizar juego.")
        else:
            text = tr(res.message)
        if stale and not self.manual_exe:
            text += tr(" (la ruta guardada ya no existe y se olvidó)")
        self.status = text

        shop = "Game Jolt" if "gamejolt" in self.game.store else "Steam"
        if self.installed:
            self.main_label = tr("Jugar")
        elif self.game.free:
            self.main_label = tr("Obtener gratis\nen {}").format(shop)
        else:
            self.main_label = tr("Ver en {}").format(shop)

    def on_main(self) -> None:
        if self.main_label == "…":
            return
        if self.is_book:
            self._read_or_search()
            return
        if self.installed:
            if self.manual_exe and (self.game.store or not detect_game(self.game.app_id).installed):
                ok = self._run_exe(self.manual_exe)
            else:
                demo = self.detected.demo if self.detected else 0
                ok = open_target(f"steam://rungameid/{demo}" if demo else self.game.run_url)
        else:
            ok = open_target(self.game.store_url)
        if not ok:
            self.status = tr("No se pudo abrir. ¿Está Steam/el navegador disponible?")
            self.notify()

    def _read_or_search(self) -> None:
        copy = self.config.get_valid(self.game.app_id)
        try:
            if copy and copy.suffix.lower() in (".pdf", ".epub"):
                os.startfile(copy)
                return
        except OSError:
            self.status = tr("No se pudo abrir el archivo.")
            self.notify()
            return
        open_target(self.game.store_url)

    def wiki(self) -> None:
        open_target("https://freddy-fazbears-pizza.fandom.com/wiki/Special:Search?query="
                    + urllib.parse.quote(self.game.name))

    def _run_exe(self, exe: Path) -> bool:
        try:
            uri = epic.launch_uri(exe)
            if uri:
                os.startfile(uri)
                return True
            subprocess.Popen([str(exe)], cwd=str(exe.parent))
            return True
        except OSError:
            return False

    def locate(self) -> None:
        if self.is_book:
            chosen = filedialog.askopenfilename(title=tr("Selecciona tu copia de {}").format(self.game.name),
                                                filetypes=[(tr("Libro (PDF o EPUB)"), "*.pdf *.epub")])
        else:
            chosen = filedialog.askopenfilename(
                title=tr("Selecciona el .exe de {}").format(self.game.name),
                filetypes=[(tr("Ejecutable"), "*.exe"), (tr("Todos"), "*.*")],
            )
        if not chosen:
            return
        exe = Path(chosen)
        if not exe.is_file():
            self.status = tr("El archivo elegido no existe.")
            self.notify()
            return
        self.config.set(self.game.app_id, exe)
        self.redetect()


class Stage(tk.Label):

    def __init__(self, master, cards: list[GameCard], config: UserConfig, music: MusicPlayer, k: float):
        super().__init__(master, bd=0, highlightthickness=0, bg="#242424")
        self.config, self.music, self.k = config, music, k
        self.themes = Themes(data_dir() / "music")
        self.all_cards = cards
        self.sections = {key: [c for c in cards if c.game.section == key] for key, _tab, _title in SECTIONS}
        self.section = "games"
        self.last_target = {key: 0 for key in self.sections}
        self.cards = self.sections["games"]
        self.n = len(self.cards)
        self.pos, self.target = 0.0, 0
        self.animating, self.last = False, 0.0
        self.hover: tuple | None = None
        self.hits: list[tuple] = []
        self.size = (0, 0)
        self._photo = None
        self._editor = None
        self.ps_trainer = None
        self.world_trainer = None
        self.itp_trainer = None
        self.candy_trainer = None
        self.candy2_trainer = None
        self.candy3_trainer = None
        self.flumpty_trainer = None
        self.flumpty3_trainer = None
        self.flumpty2_trainer = None
        self.fnaf1_trainer = None
        self.fnaf2_trainer = None
        self.fnaf4_trainer = None
        self.irt_trainer = None
        self.tjoc_trainer = None
        self.candyr_trainer = None
        self.tga_trainer = None
        self.preview = None
        self._resize_job = None
        self._card_cache: dict[tuple, Image.Image] = {}
        self._bg_cache: dict[tuple, Image.Image] = {}
        self._bgfull_cache: dict[tuple, Image.Image] = {}
        self._fx: dict | None = None
        self._frame: Image.Image | None = None
        self._flip: dict | None = None
        self._loose_cache: dict[tuple, tuple] = {}
        self._swap: dict | None = None
        self._cam: dict | None = None
        self._intro: float | None = None
        self._intro_cards: dict[tuple, tuple] = {}
        self.paused = False
        self._bb_cache: dict[int, tuple[int, Image.Image]] = {}
        self._mask_cache: dict[tuple, Image.Image] = {}
        self._fx_t0 = time.perf_counter()
        self._caches = {key: ({}, {}, {}, {}) for key in self.sections}
        self._use_caches("games")
        self._next_flicker = self._fx_t0 + random.uniform(*FX_FLICKER_EVERY)
        self._flicker_end = 0.0
        for c in cards:
            c.notify = self.render
            if c.alt:
                c.alt.notify = self.render

        self.bind("<Configure>", self._on_configure)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", lambda _e: self._set_hover(None))
        self.bind("<Button-1>", self._on_click)
        top = self.winfo_toplevel()
        def _en_principal(e) -> bool:
            try:
                return e.widget.winfo_toplevel() is top and e.widget.winfo_class() not in ("Entry", "Text")
            except (AttributeError, tk.TclError):
                return False

        top.bind_all("<MouseWheel>", lambda e: _en_principal(e) and self.go(self.target - 1 if e.delta > 0 else self.target + 1))
        top.bind_all("<Left>", lambda e: _en_principal(e) and self.go(self.target - 1))
        top.bind_all("<Right>", lambda e: _en_principal(e) and self.go(self.target + 1))
        self.after(50, self._on_settle)
        self.after(1000, self._music_tick)
        self.after(FX_INTERVAL_MS, self._fx_loop)
        self.after(2500, self._warm_others)

    def _use_caches(self, key: str) -> None:
        self._card_cache, self._bg_cache, self._bgfull_cache, self._bb_cache = self._caches[key]

    def retranslate_steps(self) -> list:
        faces = [face for card in self.all_cards for face in (card, card.alt) if face]
        for face in faces:
            notify, face.notify = face.notify, lambda: None
            face.retext()
            face.notify = notify
        for caches in (*self._caches.values(), (self._card_cache,)):
            caches[0].clear()
        self._loose_cache.clear()
        return [lambda k=self.section, i=idx: self._warm_one(k, i) for idx in range(self.n)]

    def pause(self) -> None:
        self.paused = self.animating = True
        self.hover, self._fx = None, None
        self.music.stop()

    def start_intro(self) -> None:
        self.paused, self.animating = False, True
        self.hover, self._fx = None, None
        self._intro_cards: dict[tuple, tuple] = {}
        self._intro = time.perf_counter()
        self._intro_tick()

    def _intro_tick(self) -> None:
        if self.paused:
            self._intro = None
            return
        if time.perf_counter() - self._intro >= DROP_SECONDS + 3 * DROP_DELAY:
            self._intro, self.animating = None, False
            self._intro_cards.clear()
            self._on_settle()
            self.after(1500, self._warm_others)
            return
        self.compose()
        self.after(10, self._intro_tick)

    def _drop(self, idx: int, H: int) -> int:
        if self._intro is None:
            return 0
        t = (time.perf_counter() - self._intro - DROP_DELAY * abs(idx - self.target)) / DROP_SECONDS
        return -round((1 - ease_bounce(t)) * H)

    def _keep_caches(self, key: str) -> None:
        self._caches[key] = (self._card_cache, self._bg_cache, self._bgfull_cache, self._bb_cache)

    def switch_section(self, key: str) -> None:
        if key == self.section or not self.sections.get(key) or self.animating:
            return
        if self._frame is None:
            self._apply_section(key)
            self._on_settle()
            return
        self._cam = {"key": key, "t0": time.perf_counter(), "old": self._frame, "new": None}
        self.animating, self.hover, self._fx = True, None, None
        self._cam_tick()

    def _apply_section(self, key: str) -> None:
        self._keep_caches(self.section)
        self.last_target[self.section] = self.target
        self.section = key
        self._use_caches(key)
        self.cards = self.sections[key]
        self.n = len(self.cards)
        self.target = self.last_target[key]
        self.pos, self.hover, self._fx = float(self.target), None, None

    def _cam_tick(self) -> None:
        cam = self._cam
        t = (time.perf_counter() - cam["t0"]) / CAM_SECONDS
        if cam["new"] is None and t >= 0.35:
            self._apply_section(cam["key"])
            cam["new"] = self.compose(show=False)
            cam["t0"] = time.perf_counter() - 0.35 * CAM_SECONDS
            t = 0.35
        if t >= 1:
            self._cam, self.animating = None, False
            self._on_settle()
            return
        self._show(self._cam_frame(cam, t))
        self.after(15, self._cam_tick)

    def _cam_frame(self, cam: dict, t: float) -> Image.Image:
        W, H = self.winfo_width(), self.winfo_height()
        k = self.k
        base = cam["old"] if cam["new"] is None else cam["new"]
        if base.size != (W, H):
            base = base.resize((W, H))
        strength = min(1.0, t / 0.18, (1 - t) / 0.25)
        noise = Image.effect_noise((max(8, W // 4), max(8, H // 4)), 60).point(lambda v: int(v * 0.28))
        static = noise.resize((W, H), Image.NEAREST).convert("RGB")
        out = Image.blend(base, static, max(0.0, strength) * 0.96)
        d = ImageDraw.Draw(out)
        for _ in range(4):
            yy = random.randrange(H)
            strip = out.crop((0, yy, W, min(H, yy + random.randint(4, 22))))
            out.paste(strip, (round(random.randint(-40, 40) * strength), yy))
        if strength > 0.6:
            key = cam["key"]
            num = next(i for i, s in enumerate(SECTIONS, 1) if s[0] == key)
            tab = next(s[1] for s in SECTIONS if s[0] == key)
            cx, cy = W / 2, H / 2
            d.text((cx, cy - 62 * k), f"CAM {num:02d}", font=load_font(round(22 * k), True), fill="#b9a6ff", anchor="mm")
            d.text((cx, cy - 12 * k), tr(tab).upper(), font=load_font(round(54 * k), True), fill="#f2f4f8", anchor="mm")
            bw, load = 260 * k, min(1.0, max(0.0, (t - 0.12) / 0.62))
            d.rectangle((cx - bw / 2, cy + 40 * k, cx + bw / 2, cy + 50 * k), outline="#f2f4f8", width=max(1, round(k)))
            d.rectangle((cx - bw / 2 + 3 * k, cy + 43 * k, cx - bw / 2 + 3 * k + (bw - 6 * k) * load, cy + 47 * k),
                        fill="#6d4aff")
            d.ellipse((30 * k, 30 * k, 44 * k, 44 * k), fill="#e0403c")
            d.text((52 * k, 37 * k), "REC", font=load_font(round(16 * k), True), fill="#f2f4f8", anchor="lm")
        return out

    def _start_flip(self, idx: int) -> None:
        self._flip = {"idx": idx, "t0": time.perf_counter(), "p": 0.0}
        self.animating, self.hover, self._fx = True, None, None
        self._flip_tick()

    def _flip_tick(self) -> None:
        flip = self._flip
        t = (time.perf_counter() - flip["t0"]) / FLIP_SECONDS
        if t >= 1:
            idx = flip["idx"]
            self.cards[idx] = self.cards[idx].alt
            self._flip, self.animating = None, False
            self.render()
            return
        flip["p"] = t * t * (3 - 2 * t)
        self.compose()
        self.after(10, self._flip_tick)

    def _paste_loose(self, canvas: Image.Image, img: Image.Image, cx: float, cy: float, w: float, h: float,
                     angle: float, shade: float, dim: float) -> None:
        size = (max(2, round(w)), max(2, round(h)))
        key = (id(img), size, round(angle, 1), round(shade, 2), round(dim, 2), self.animating)
        hit = self._loose_cache.get(key)
        if hit is None or hit[0] is not img:
            if len(self._loose_cache) >= 24:
                self._loose_cache.pop(next(iter(self._loose_cache)))
            hit = self._loose_cache[key] = (img, self._loose(img, size, angle, shade, dim))
        im = hit[1]
        canvas.paste(im, (round(cx - im.width / 2), round(cy - im.height / 2)), im)

    def _loose(self, img: Image.Image, size: tuple, angle: float, shade: float, dim: float) -> Image.Image:
        im = img.resize(size, Image.BILINEAR)
        r, g, b, a = im.split()
        light = shade * card_light(dim)
        lut = [int(v * light) for v in range(256)]
        im = Image.merge("RGBA", (r.point(lut), g.point(lut), b.point(lut),
                                  a.point([int(v * card_alpha(dim)) for v in range(256)])))
        if abs(angle) > 0.05:
            im = im.rotate(angle, Image.BILINEAR if self.animating else Image.BICUBIC, expand=True)
        return im

    def _draw_flip(self, canvas: Image.Image, idx: int, cx: float, cy: float, w: int, h: int, unit: float,
                   dim: float) -> None:
        p = self._flip["p"]
        arc = math.sin(math.pi * p)
        under_dx = w * (1 - STACK_SIZE) / 2 + STACK_PEEK * unit
        mix = lambda a, b: a + (b - a) * p
        rising = (self._back_image(idx), cx + mix(under_dx, 0) + arc * w * 0.92, cy - arc * h * 0.06,
                  mix(STACK_SIZE, 1) + arc * 0.04, mix(STACK_TILT, 0) - arc * 9, mix(0.7, 1))
        sinking = (self._card_image(idx, -1), cx + mix(0, under_dx) - arc * w * 0.16, cy,
                   mix(1, STACK_SIZE), mix(0, STACK_TILT) + arc * 3, mix(1, 0.7))
        for img, x, y, size, angle, shade in ((rising, sinking) if p < 0.5 else (sinking, rising)):
            self._paste_loose(canvas, img, x, y, w * size, h * size, angle, shade, dim)

    def _start_swap(self, idx: int) -> None:
        card = self.cards[idx]
        before, old_banner = self._card_image(idx, -1), card.banner_pil
        card.toggle_cover()
        self._swap = {"idx": idx, "t0": time.perf_counter(), "p": 0.0, "before": before,
                      "after": self._card_image(idx, -1), "old_banner": old_banner}
        self.animating, self.hover, self._fx = True, None, None
        self._swap_tick()

    def _swap_tick(self) -> None:
        swap = self._swap
        t = (time.perf_counter() - swap["t0"]) / SWAP_SECONDS
        if t >= 1:
            self._swap, self.animating = None, False
            self.render()
            return
        swap["p"] = t * t * (3 - 2 * t)
        self.compose()
        self.after(10, self._swap_tick)

    def _swap_image(self) -> Image.Image:
        swap = self._swap
        before, after = swap["before"], swap["after"]
        w, h = after.size
        cut = round(w * swap["p"])
        out = before.copy()
        if cut > 0:
            out.paste(after.crop((0, 0, cut, h)), (0, 0))
        k = w / CARD_W
        top, bottom = round(PAD * k), round((PAD + BANNER_H) * k)
        d = ImageDraw.Draw(out)
        for off, color in ((-4, "#4b32b0"), (-2, "#8f74ff"), (0, "#ffffff"), (2, "#8f74ff")):
            x = cut + round(off * k)
            if PAD * k < x < w - PAD * k:
                d.rectangle((x, top, x + max(1, round(2 * k)), bottom), fill=color)
        return out

    def _spread(self) -> float:
        return STACK_SPREAD if any(c.alt for c in self.cards) else 1.0

    def _covered(self) -> bool:
        panel = getattr(self.winfo_toplevel(), "language_panel", None)
        return panel is not None and bool(panel.winfo_exists())

    def _warm_one(self, key: str, idx: int) -> None:
        here, cards, n = self.section, self.cards, self.n
        if key != here:
            self._keep_caches(here)
            self._use_caches(key)
            self.cards, self.n = self.sections[key], len(self.sections[key])
        try:
            self._card_image(idx, -1)
            W, H = self.winfo_width(), self.winfo_height()
            if W >= 50 and H >= 50:
                self._bg_small(idx, max(8, W // 5), max(8, H // 5))
        finally:
            if key != here:
                self._keep_caches(key)
                self._use_caches(here)
                self.cards, self.n = cards, n

    def _warm_others(self, pending: list | None = None) -> None:
        if pending is None:
            pending = [(key, i) for key, cards in self.sections.items() if key != self.section
                       for i in range(len(cards))]
        if not pending:
            return
        if not self.animating and not self._covered():
            key, idx = pending.pop(0)
            if key != self.section:
                self._warm_one(key, idx)
        self.after(60, self._warm_others, pending)

    def _track(self) -> Path | None:
        if not self.n:
            return None
        game = self.cards[self.target].game
        return game.music_path() or self.themes.get(game.app_id, self.config.get_valid)

    def _in_front(self) -> bool:
        try:
            user32 = ctypes.windll.user32
            window = user32.GetAncestor(self.winfo_id(), 2)
            return user32.GetForegroundWindow() == window and not user32.IsIconic(window)
        except (AttributeError, tk.TclError):
            return True

    def _on_settle(self) -> None:
        if self.config.music_on:
            self.music.play(self._track())
            self.music.hold(not self._in_front())
        else:
            self.music.stop()
        self.render()

    def toggle_music(self) -> None:
        self.config.music_on = not self.config.music_on
        self.config.save()
        self._on_settle()

    def _music_tick(self) -> None:
        if self.themes.fresh and not self.animating and not self.paused:
            self.themes.fresh = False
            self._on_settle()
        if self.config.music_on:
            self.music.hold(not self._in_front())
            self.music.keep_looping()
        silencio.recuperar()
        self.after(400, self._music_tick)

    def go(self, idx: int) -> None:
        idx = max(0, min(self.n - 1, idx))
        if idx == self.target or self._flip or self._cam or self._swap or self.paused or self._intro:
            return
        self.target = idx
        self.hover = None
        if not self.animating:
            self.animating = True
            self.last = time.perf_counter()
            self.after(1, self._tick)

    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(now - self.last, 0.05)
        self.last = now
        diff = self.target - self.pos
        if abs(diff) < 0.004:
            self.pos = float(self.target)
            self.animating = False
            self._on_settle()
            return
        step = diff * (1 - math.exp(-dt * 11))
        step = math.copysign(max(abs(step), min(dt * 1.2, abs(diff))), diff)
        self.pos += step
        self.compose()
        self.after(1, self._tick)

    def _on_configure(self, _e) -> None:
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(40, self.render)

    def _hit(self, x: int, y: int):
        for x0, y0, x1, y1, kind, arg in self.hits:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return (kind, arg)
        return None

    def _on_motion(self, e) -> None:
        self._set_hover(self._hit(e.x, e.y))

    def _set_hover(self, h) -> None:
        if h != self.hover:
            self.hover = h
            self.configure(cursor="hand2" if h else "")
            if not self.animating:
                self.render()

    def _on_click(self, e) -> None:
        h = self._hit(e.x, e.y)
        if not h or self.animating:
            return
        kind, arg = h
        if kind == "music":
            self.toggle_music()
        elif kind == "flip":
            self._start_flip(arg)
        elif kind == "cover":
            self._start_swap(arg)
        elif kind == "section":
            self.switch_section(arg)
        elif kind == "language":
            self.winfo_toplevel().choose_language(cancel=True)
        elif kind == "editor":
            if self._editor is None or not self._editor.winfo_exists():
                self._editor = UcnEditor(self.winfo_toplevel())
            else:
                self._editor.focus_force()
        elif kind == "pstrainer":
            self.open_ps_trainer()
        elif kind == "worldtrainer":
            self.open_world_trainer()
        elif kind == "itptrainer":
            self.open_itp_trainer()
        elif kind == "candytrainer":
            self.open_candy_trainer()
        elif kind == "tgatrainer":
            self.open_tga_trainer()
        elif kind == "candy2trainer":
            self.open_candy2_trainer()
        elif kind == "candy3trainer":
            self.open_candy3_trainer()
        elif kind == "flumpty3trainer":
            self.open_flumpty3_trainer()
        elif kind == "flumpty2trainer":
            self.open_flumpty2_trainer()
        elif kind == "fnaf1trainer":
            self.open_fnaf1_trainer()
        elif kind == "fnaf2trainer":
            self.open_fnaf2_trainer()
        elif kind == "fnaf4trainer":
            self.open_fnaf4_trainer()
        elif kind == "irttrainer":
            self.open_irt_trainer()
        elif kind == "tjoctrainer":
            self.open_tjoc_trainer()
        elif kind == "flumptytrainer":
            self.open_flumpty_trainer()
        elif kind == "candyrtrainer":
            self.open_candyr_trainer()
        elif kind == "preview":
            self.toggle_preview(arg)
        elif kind == "go":
            self.go(arg)
        elif kind == "btn":
            card = self.cards[self.target]
            (card.on_main, card.wiki if card.is_book else card.redetect, card.locate)[arg]()
            if arg and not card.is_book and self.config.music_on and not self._track():
                self.themes.forget(card.game.app_id)
                self.music.play(self._track())

    def toggle_preview(self, kind: str) -> None:
        if self.preview is not None:
            self.preview.close()
            return
        import preview
        app_id = self.cards[round(self.pos)].game.app_id
        self.preview = preview.open_preview(self.winfo_toplevel(), kind, app_id, on_close=self._preview_closed)

    def _preview_closed(self) -> None:
        self.preview = None

    def open_ps_trainer(self) -> None:
        if self.ps_trainer is not None:
            self.ps_trainer.close()
            return
        from ps_overlay import PsOverlay
        self.ps_trainer = PsOverlay(self.winfo_toplevel(), on_close=self._ps_trainer_closed)
        self.render()

    def open_itp_trainer(self) -> None:
        if self.itp_trainer is not None:
            self.itp_trainer.close()
            return
        from itp_overlay import prepare
        from itp_panel import ItpPanel
        if not prepare(self.winfo_toplevel()):
            return
        self.itp_trainer = ItpPanel(self.winfo_toplevel(), on_close=self._itp_trainer_closed)
        self.render()

    def _itp_trainer_closed(self) -> None:
        self.itp_trainer = None
        self.render()

    def open_tga_trainer(self) -> None:
        if self.tga_trainer is not None:
            self.tga_trainer.close()
            return
        from tga_overlay import TgaOverlay, prepare
        if not prepare(self.winfo_toplevel()):
            return
        self.tga_trainer = TgaOverlay(self.winfo_toplevel(), on_close=self._tga_trainer_closed)
        self.render()

    def _tga_trainer_closed(self) -> None:
        self.tga_trainer = None
        self.render()

    def open_candy2_trainer(self) -> None:
        if self.candy2_trainer is not None:
            self.candy2_trainer.close()
            return
        from candy2_overlay import Candy2Overlay
        self.candy2_trainer = Candy2Overlay(self.winfo_toplevel(), on_close=self._candy2_trainer_closed)
        self.render()

    def _candy2_trainer_closed(self) -> None:
        self.candy2_trainer = None
        self.render()

    def open_candy3_trainer(self) -> None:
        if self.candy3_trainer is not None:
            self.candy3_trainer.close()
            return
        from candy3_overlay import Candy3Overlay
        self.candy3_trainer = Candy3Overlay(self.winfo_toplevel(), on_close=self._candy3_trainer_closed)
        self.render()

    def _candy3_trainer_closed(self) -> None:
        self.candy3_trainer = None
        self.render()

    def open_candyr_trainer(self) -> None:
        if self.candyr_trainer is not None:
            self.candyr_trainer.close()
            return
        from candyr_overlay import CandyROverlay
        self.candyr_trainer = CandyROverlay(self.winfo_toplevel(), on_close=self._candyr_trainer_closed)
        self.render()

    def _candyr_trainer_closed(self) -> None:
        self.candyr_trainer = None
        self.render()

    def open_flumpty2_trainer(self) -> None:
        if self.flumpty2_trainer is not None:
            self.flumpty2_trainer.close()
            return
        from flumpty2_overlay import Flumpty2Overlay
        self.flumpty2_trainer = Flumpty2Overlay(self.winfo_toplevel(), on_close=self._flumpty2_trainer_closed)
        self.render()

    def _flumpty2_trainer_closed(self) -> None:
        self.flumpty2_trainer = None
        self.render()

    def open_fnaf1_trainer(self) -> None:
        if self.fnaf1_trainer is not None:
            self.fnaf1_trainer.close()
            return
        from fnaf1_overlay import Fnaf1Overlay
        self.fnaf1_trainer = Fnaf1Overlay(self.winfo_toplevel(), on_close=self._fnaf1_trainer_closed)
        self.render()

    def _fnaf1_trainer_closed(self) -> None:
        self.fnaf1_trainer = None
        self.render()

    def open_fnaf2_trainer(self) -> None:
        if self.fnaf2_trainer is not None:
            self.fnaf2_trainer.close()
            return
        from fnaf2_overlay import Fnaf2Overlay
        self.fnaf2_trainer = Fnaf2Overlay(self.winfo_toplevel(), on_close=self._fnaf2_trainer_closed)
        self.render()

    def _fnaf2_trainer_closed(self) -> None:
        self.fnaf2_trainer = None
        self.render()

    def open_fnaf4_trainer(self) -> None:
        if self.fnaf4_trainer is not None:
            self.fnaf4_trainer.close()
            return
        from fnaf4_overlay import Fnaf4Overlay
        self.fnaf4_trainer = Fnaf4Overlay(self.winfo_toplevel(), on_close=self._fnaf4_trainer_closed)
        self.render()

    def _fnaf4_trainer_closed(self) -> None:
        self.fnaf4_trainer = None
        self.render()

    def open_irt_trainer(self) -> None:
        if self.irt_trainer is not None:
            self.irt_trainer.close()
            return
        from irt_overlay import IrtOverlay
        self.irt_trainer = IrtOverlay(self.winfo_toplevel(), on_close=self._irt_trainer_closed)
        self.render()

    def _irt_trainer_closed(self) -> None:
        self.irt_trainer = None
        self.render()

    def open_tjoc_trainer(self) -> None:
        if self.tjoc_trainer is not None:
            self.tjoc_trainer.close()
            return
        from tjoc_overlay import TjocOverlay
        self.tjoc_trainer = TjocOverlay(self.winfo_toplevel(), on_close=self._tjoc_trainer_closed)
        self.render()

    def _tjoc_trainer_closed(self) -> None:
        self.tjoc_trainer = None
        self.render()

    def open_flumpty3_trainer(self) -> None:
        if self.flumpty3_trainer is not None:
            self.flumpty3_trainer.close()
            return
        from flumpty3_overlay import Flumpty3Overlay
        self.flumpty3_trainer = Flumpty3Overlay(self.winfo_toplevel(), on_close=self._flumpty3_trainer_closed)
        self.render()

    def _flumpty3_trainer_closed(self) -> None:
        self.flumpty3_trainer = None
        self.render()

    def open_flumpty_trainer(self) -> None:
        if self.flumpty_trainer is not None:
            self.flumpty_trainer.close()
            return
        from flumpty_overlay import FlumptyOverlay
        self.flumpty_trainer = FlumptyOverlay(self.winfo_toplevel(), on_close=self._flumpty_trainer_closed)
        self.render()

    def _flumpty_trainer_closed(self) -> None:
        self.flumpty_trainer = None
        self.render()

    def open_candy_trainer(self) -> None:
        if self.candy_trainer is not None:
            self.candy_trainer.close()
            return
        from candy_overlay import CandyOverlay
        self.candy_trainer = CandyOverlay(self.winfo_toplevel(), on_close=self._candy_trainer_closed)
        self.render()

    def _candy_trainer_closed(self) -> None:
        self.candy_trainer = None
        self.render()

    def open_world_trainer(self) -> None:
        if self.world_trainer is not None:
            self.world_trainer.close()
            return
        from world_panel import WorldPanel
        self.world_trainer = WorldPanel(self.winfo_toplevel(), on_close=self._world_trainer_closed)
        self.render()

    def _world_trainer_closed(self) -> None:
        self.world_trainer = None
        self.render()

    def _ps_trainer_closed(self) -> None:
        self.ps_trainer = None
        self.render()

    def render(self) -> None:
        if not self.animating:
            self._prewarm()
            self.compose()

    def _prewarm(self) -> None:
        W, H = self.winfo_width(), self.winfo_height()
        for idx in range(self.n + GHOSTS):
            self._card_image(idx, self.hover[1] if (idx == self.target and self.hover and self.hover[0] == "btn") else -1)
        if W >= 50 and H >= 50:
            for idx in range(self.n):
                self._bg_small(idx, max(8, W // 5), max(8, H // 5))

    def _card_image(self, idx: int, hover: int) -> Image.Image:
        w, h = round(CARD_W * self.k), round(CARD_H * self.k)
        if idx >= self.n:
            sig = ("ghost", w)
            args = ("", None, "", "")
            kw = {"ghost": True}
        else:
            a = self.cards[idx].snapshot_args()
            card = self.cards[idx]
            sig = (a[0], id(a[1]), a[2], a[3], hover, w, card.corner, card.soon, tr("Próximamente"))
            args, kw = a, {"hover": hover, "extra": tuple(map(tr, card.extra)), "badge": tr(card.badge),
                           "corner": card.corner, "soon": card.soon}
        hit = self._card_cache.get((idx,))
        if hit is not None and hit[0] == sig:
            return hit[1]
        img = make_base(*args, **kw).resize((w, h), Image.LANCZOS)
        self._card_cache[(idx,)] = (sig, img)
        return img

    def _back_image(self, idx: int) -> Image.Image:
        back = self.cards[idx].alt
        w, h = round(CARD_W * self.k), round(CARD_H * self.k)
        a = back.snapshot_args()
        sig = (a[0], id(a[1]), a[2], a[3], w, back.corner)
        hit = self._card_cache.get(("back", idx))
        if hit is not None and hit[0] == sig:
            return hit[1]
        img = make_base(*a, extra=tuple(map(tr, back.extra)), badge=tr(back.badge),
                        corner=back.corner).resize((w, h), Image.LANCZOS)
        self._card_cache[("back", idx)] = (sig, img)
        return img

    def _bg_small(self, idx: int, sw: int, sh: int, card_banner: tuple | None = None) -> Image.Image:
        banner = card_banner[0] if card_banner else self.cards[idx].banner_pil
        key = (idx, sw, sh, id(banner))
        img = self._bg_cache.get(key)
        if img is None:
            if banner is None:
                img = Image.new("RGB", (sw, sh), (30, 30, 36))
            else:
                s = max(sw / banner.width, sh / banner.height)
                c = banner.resize((max(sw, round(banner.width * s)), max(sh, round(banner.height * s))), Image.LANCZOS)
                l, t = (c.width - sw) // 2, (c.height - sh) // 2
                img = c.crop((l, t, l + sw, t + sh)).filter(ImageFilter.GaussianBlur(6.0))
                img = img.point(lambda v: min(255, int(v * 0.55)))
            self._bg_cache = {k2: v for k2, v in self._bg_cache.items() if k2[1:3] == (sw, sh)}
            self._bg_cache[key] = img
        return img

    def _bg_full(self, idx: int, W: int, H: int, card_banner: tuple | None = None) -> Image.Image:
        banner = card_banner[0] if card_banner else self.cards[idx].banner_pil
        key = (idx, W, H, id(banner))
        img = self._bgfull_cache.get(key)
        if img is None:
            sw, sh = max(8, W // 5), max(8, H // 5)
            img = self._bg_small(idx, sw, sh, card_banner).resize((W, H), Image.BICUBIC)
            if len(self._bgfull_cache) >= 4:
                self._bgfull_cache.pop(next(iter(self._bgfull_cache)))
            self._bgfull_cache[key] = img
        return img

    def _background(self, W: int, H: int) -> Image.Image:
        if self._flip:
            i = self._flip["idx"]
            other = self._bg_full(i, W, H, (self.cards[i].alt.banner_pil,))
            return Image.blend(self._bg_full(i, W, H), other, self._flip["p"])
        if self._swap:
            i = self._swap["idx"]
            old = self._bg_full(i, W, H, (self._swap["old_banner"],))
            return Image.blend(old, self._bg_full(i, W, H), self._swap["p"])
        p = min(max(self.pos, 0.0), self.n - 1.0)
        i0 = int(math.floor(p))
        i1 = min(self.n - 1, i0 + 1)
        base = self._bg_full(i0, W, H)
        if i1 != i0 and p - i0 > 0.001:
            return Image.blend(base, self._bg_full(i1, W, H), p - i0)
        return base.copy()

    def compose(self, show: bool = True) -> Image.Image | None:
        W, H = self.winfo_width(), self.winfo_height()
        if W < 50 or H < 50 or not self.n:
            return
        self.size = (W, H)
        k, idle = self.k, not self.animating
        canvas = self._background(W, H)
        d = ImageDraw.Draw(canvas)

        d.text((W / 2, 40 * k), tr(next(t for key, _tab, t in SECTIONS if key == self.section)), font=load_font(round(28 * k), True), fill="#e6edf5", anchor="mm")
        d.text((W / 2, 68 * k), tr("Proyecto no oficial hecho por fans. Sin relación con Scott Cawthon ni Steel Wool."),
               font=load_font(round(12 * k)), fill="#aeb4c0", anchor="mm")

        top_h, bottom_h = round(86 * k), round(34 * k)
        cy, cx = top_h + (H - top_h - bottom_h) // 2, W // 2
        fit = min(1.0, (H - top_h - bottom_h) / (CARD_H * k))
        kk = k * fit
        self.hits = []
        self._fx = None

        track = self._track()
        on = self.config.music_on
        card = self.cards[self.target]
        missing = on and not track and not card.is_book and card.game.app_id not in THEMES
        txt = tr("Música: sí" if on and track else "Música: aún no" if missing else "Música: sin archivo" if on else "Música: no")
        f = load_font(round(13 * k))
        bw, bh = round((46 + d.textlength(txt, font=f) / k) * k), round(36 * k)
        x1, y0 = W - round(22 * k), round(18 * k)
        x0, y1 = x1 - bw, y0 + bh
        hovering = self.hover == ("music", None)
        d.rounded_rectangle((x0, y0, x1, y1), radius=round(10 * k), fill="#2f3a4a" if hovering else "#1d2430",
                            outline="#46546a", width=max(1, round(k)))
        col = "#e6edf5" if on and track else "#8a93a2"
        draw_speaker(d, x0 + 20 * k, (y0 + y1) / 2, 8 * k, on, col)
        d.text((x0 + 36 * k, (y0 + y1) / 2), txt, font=f, fill=col, anchor="lm")
        self.hits.append((x0, y0, x1, y1, "music", None))
        if missing:
            d.text((x1, y1 + 27 * k), tr("Aún no tenemos el audio de este juego"), font=load_font(round(11 * k)), fill="#aeb4c0", anchor="rm")

        sx0 = round(18 * k)
        for key, tab, _title in SECTIONS:
            if not self.sections[key]:
                continue
            tab = tr(tab)
            sx1 = sx0 + round((26 + d.textlength(tab, font=f) / k) * k)
            active = key == self.section
            fill = "#6d4aff" if active else ("#2f3a4a" if self.hover == ("section", key) else "#1d2430")
            d.rounded_rectangle((sx0, y0, sx1, y1), radius=round(10 * k), fill=fill,
                                outline="#6d4aff", width=max(1, round(2 * k)))
            d.text(((sx0 + sx1) / 2, (y0 + y1) / 2), tab, font=f, fill="#e6edf5", anchor="mm")
            self.hits.append((sx0, y0, sx1, y1, "section", key))
            sx0 = sx1 + round(8 * k)

        cur = round(self.pos)
        if 0 <= cur < self.n and self.cards[cur].game.app_id == UCN_APP_ID:
            etxt = tr("Editar partida")
            ew = round((30 + d.textlength(etxt, font=f) / k) * k)
            ex1 = x0 - round(10 * k)
            ex0 = ex1 - ew
            ehover = self.hover == ("editor", None)
            d.rounded_rectangle((ex0, y0, ex1, y1), radius=round(10 * k), fill="#2f3a4a" if ehover else "#1d2430",
                                outline="#46546a", width=max(1, round(k)))
            d.text(((ex0 + ex1) / 2, (y0 + y1) / 2), etxt, font=f, fill="#e6edf5", anchor="mm")
            self.hits.append((ex0, y0, ex1, y1, "editor", None))
        elif 0 <= cur < self.n and self.cards[cur].game.app_id in (PS_APP_ID, WORLD_APP_ID, ITP_APP_ID, CANDY_APP_ID,
                                                                 TGA_APP_ID, CANDY2_APP_ID,
                                                                 CANDY3_APP_ID, FLUMPTY_APP_ID, CANDYR_APP_ID,
                                                                 FLUMPTY3_APP_ID, FLUMPTY2_APP_ID, FNAF1_APP_ID, FNAF2_APP_ID, FNAF4_APP_ID,
                                                                 IRT_APP_ID, TJOC_APP_ID):
            tkind, opened = {PS_APP_ID: ("pstrainer", self.ps_trainer),
                             WORLD_APP_ID: ("worldtrainer", self.world_trainer),
                             ITP_APP_ID: ("itptrainer", self.itp_trainer),
                             CANDY_APP_ID: ("candytrainer", self.candy_trainer),
                             TGA_APP_ID: ("tgatrainer", self.tga_trainer),
                             CANDY2_APP_ID: ("candy2trainer", self.candy2_trainer),
                             CANDY3_APP_ID: ("candy3trainer", self.candy3_trainer),
                             FLUMPTY_APP_ID: ("flumptytrainer", self.flumpty_trainer),
                             FLUMPTY3_APP_ID: ("flumpty3trainer", self.flumpty3_trainer),
                             FLUMPTY2_APP_ID: ("flumpty2trainer", self.flumpty2_trainer),
                             FNAF1_APP_ID: ("fnaf1trainer", self.fnaf1_trainer),
                             FNAF2_APP_ID: ("fnaf2trainer", self.fnaf2_trainer),
                             FNAF4_APP_ID: ("fnaf4trainer", self.fnaf4_trainer),
                             IRT_APP_ID: ("irttrainer", self.irt_trainer),
                             TJOC_APP_ID: ("tjoctrainer", self.tjoc_trainer),
                             CANDYR_APP_ID: ("candyrtrainer", self.candyr_trainer)}[self.cards[cur].game.app_id]
            etxt = tr("Cerrar trainer" if opened else "Trainer")
            ew = round((30 + d.textlength(etxt, font=f) / k) * k)
            ex1 = x0 - round(10 * k)
            ex0 = ex1 - ew
            ehover = self.hover == (tkind, None)
            d.rounded_rectangle((ex0, y0, ex1, y1), radius=round(10 * k), fill="#2f3a4a" if ehover else "#1d2430",
                                outline="#46546a", width=max(1, round(k)))
            d.text(((ex0 + ex1) / 2, (y0 + y1) / 2), etxt, font=f, fill="#e6edf5", anchor="mm")
            self.hits.append((ex0, y0, ex1, y1, tkind, None))

        previews = {UCN_APP_ID: "ucn", PS_APP_ID: "ps", WORLD_APP_ID: "world", ITP_APP_ID: "itp",
                    CANDY_APP_ID: "candy", TGA_APP_ID: "tga", CANDY2_APP_ID: "candy2", CANDY3_APP_ID: "candy3",
                    FLUMPTY_APP_ID: "flumpty", CANDYR_APP_ID: "candyr"}
        if is_dev() and 0 <= cur < self.n and self.cards[cur].game.app_id in previews:
            ptxt = tr("Cerrar vista previa" if self.preview else "Previsualizar Trainer")
            pw = round((30 + d.textlength(ptxt, font=f) / k) * k)
            px1 = ex0 - round(10 * k)
            px0 = px1 - pw
            phover = self.hover == ("preview", previews[self.cards[cur].game.app_id])
            d.rounded_rectangle((px0, y0, px1, y1), radius=round(10 * k), fill="#2f3a4a" if phover else "#1d2430",
                                outline="#46546a", width=max(1, round(k)))
            d.text(((px0 + px1) / 2, (y0 + y1) / 2), ptxt, font=f, fill="#e6edf5", anchor="mm")
            self.hits.append((px0, y0, px1, y1, "preview", previews[self.cards[cur].game.app_id]))

        if self.n > 1:
            d.text((W / 2, H - 16 * k), tr("Rueda del ratón o flechas izquierda / derecha para cambiar de juego"),
                   font=load_font(round(11 * k)), fill="#7d8594", anchor="mm")

        ltxt, lf = f"{tr('Idioma')}: {i18n.name()}", load_font(round(11 * k))
        lx1, ly1 = W - round(14 * k), H - round(5 * k)
        lx0, ly0 = lx1 - round(d.textlength(ltxt, font=lf) + 20 * k), ly1 - round(23 * k)
        d.rounded_rectangle((lx0, ly0, lx1, ly1), radius=round(8 * k), outline="#46546a", width=max(1, round(k)),
                            fill="#2f3a4a" if self.hover == ("language", None) else "#1d2430")
        d.text(((lx0 + lx1) / 2, (ly0 + ly1) / 2), ltxt, font=lf, fill="#e6edf5", anchor="mm")
        self.hits.append((lx0, ly0, lx1, ly1, "language", None))

        shown = []
        for idx in range(max(0, math.floor(self.pos) - 3), min(self.n + GHOSTS, math.ceil(self.pos) + 4)):
            dd = idx - self.pos
            if abs(dd) < 2.97:
                shown.append((idx, dd))
        for idx, dd in sorted(shown, key=lambda t: -abs(t[1])):
            a = abs(dd)
            s, dim = interp(SCALE_AT, a), interp(DIM_AT, a)
            w, h = round(CARD_W * kk * s), round(CARD_H * kk * s)
            hov = self.hover[1] if (idle and idx == self.target and self.hover and self.hover[0] == "btn") else -1
            swapping = self._swap is not None and idx == self._swap["idx"]
            ready = self._intro_cards.get((idx, w, h)) if self._intro else None
            if ready is None:
                im = self._swap_image() if swapping else self._card_image(idx, hov)
                if (w, h) != im.size:
                    im = im.resize((w, h), Image.BILINEAR if self.animating else Image.LANCZOS)
                r, g, b, al = im.split()
                if dim > 0.001:
                    lut_c = [int(v * card_light(dim)) for v in range(256)]
                    lut_a = [int(v * card_alpha(dim)) for v in range(256)]
                    r, g, b, al = r.point(lut_c), g.point(lut_c), b.point(lut_c), al.point(lut_a)
                ready = (Image.merge("RGB", (r, g, b)), al)
                if self._intro:
                    self._intro_cards[(idx, w, h)] = ready
            rgb, al = ready
            x = cx + round(math.copysign(interp(X_AT, a) * kk * self._spread(), dd)) - w // 2
            card_cy = cy + self._drop(idx, H)
            y = card_cy - h // 2
            if self._flip and idx == self._flip["idx"]:
                self._draw_flip(canvas, idx, x + w / 2, cy, w, h, kk * s, dim)
                continue
            animate_this = (FX_ENABLED and idle and a < 0.01 and idx < self.n
                            and self.cards[idx].banner_pil is not None)
            static = canvas.copy() if animate_this else None
            if idx < self.n and self.cards[idx].alt:
                peek = STACK_PEEK * kk * s
                under_cx = x + w / 2 + w * (1 - STACK_SIZE) / 2 + peek
                self._paste_loose(canvas, self._back_image(idx), under_cx, card_cy, w * STACK_SIZE, h * STACK_SIZE,
                                  STACK_TILT, 0.7, dim)
                if idle and a < 0.01:
                    self.hits.append((x + w, y + h * 0.05, x + w + peek + 8 * kk, y + h * 0.95, "flip", idx))
            canvas.paste(rgb, (x, y), al)
            if animate_this:
                self._fx_setup(idx, static, x, y, rgb, al, kk)

            if idle and a < 0.01:
                if idx < self.n and self.cards[idx].corner:
                    cx0, cy0, cx1, cy1 = corner_rect()
                    self.hits.append((x + cx0 * kk, y + cy0 * kk, x + cx1 * kk, y + cy1 * kk, "cover", idx))
                if idx < self.n and self.cards[idx].alt:
                    fx0, fy0, fx1, fy1 = badge_rect()
                    self.hits.append((x + fx0 * kk, y + fy0 * kk, x + fx1 * kk, y + fy1 * kk, "flip", idx))
                for i in range(3):
                    bx0, by0, bx1, by1 = button_rect(i)
                    self.hits.append((x + bx0 * kk, y + by0 * kk, x + bx1 * kk, y + by1 * kk, "btn", i))
            elif idle and idx < self.n:
                self.hits.append((x, y, x + w, y + h, "go", idx))

        self._frame = canvas
        if show:
            self._show(canvas)
        return canvas

    def _show(self, canvas: Image.Image) -> None:
        ph = self._photo
        if ph is not None and (ph.width(), ph.height()) == canvas.size:
            ph.paste(canvas)
        else:
            self._photo = ImageTk.PhotoImage(canvas)
            self.configure(image=self._photo)

    def _fx_setup(self, idx: int, static: Image.Image, x: int, y: int, rgb: Image.Image, alpha: Image.Image,
                  kk: float) -> None:
        banner = self.cards[idx].banner_pil
        cached = self._bb_cache.get(idx)
        if cached is None or cached[0] != id(banner):
            cached = (id(banner), banner_block(banner, 2).convert("RGB"))
            self._bb_cache[idx] = cached
        bw, bh = round(BANNER_W * kk), round(BANNER_H * kk)
        mask = self._mask_cache.get((bw, bh))
        if mask is None:
            mask = Image.new("L", (bw, bh), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, bw - 1, bh - 1), radius=round(10 * kk), fill=255)
            self._mask_cache = {(bw, bh): mask}
        region = static.crop((x, y, x + rgb.width, y + rgb.height)).convert("RGB")
        self._fx = {"region": region, "x": x, "y": y, "rgb": rgb, "alpha": alpha, "bb": cached[1],
                    "px": round(PAD * kk), "py": round(PAD * kk), "bw": bw, "bh": bh, "mask": mask,
                    "tkphoto": None, "over": []}
        if self.cards[idx].soon:
            tape = soon_tape(tr("Próximamente").upper()).resize((bw, bh), Image.LANCZOS)
            self._fx["over"].append((tape.convert("RGB"), (self._fx["px"], self._fx["py"]), tape.getchannel("A")))
        if self.cards[idx].corner:
            box = tuple(round(v * kk) for v in corner_rect())
            pill = rgb.crop(box)
            pmask = Image.new("L", pill.size, 0)
            ImageDraw.Draw(pmask).rounded_rectangle((0, 0, pill.width - 1, pill.height - 1), radius=round(12 * kk), fill=255)
            self._fx["over"].append((pill, box[:2], pmask))

    @staticmethod
    def _glitch(frame: Image.Image) -> Image.Image:
        w, h = frame.size
        out = Image.blend(frame, Image.effect_noise((w, h), 70).convert("RGB"), 0.18)
        out = ImageEnhance.Brightness(out).enhance(random.uniform(0.75, 1.35))
        d = ImageDraw.Draw(out)
        for _ in range(random.randint(1, 3)):
            yy = random.randrange(h)
            d.rectangle((0, yy, w, yy + random.randint(1, 3)), fill=(190, 190, 190))
        yy = random.randrange(max(1, h - 30))
        strip = out.crop((0, yy, w, yy + random.randint(6, 24)))
        out.paste(strip, (random.randint(-14, 14), yy))
        return out

    def _fx_frame(self) -> None:
        fx = self._fx
        if not fx:
            return
        t = time.perf_counter() - self._fx_t0
        bb = fx["bb"]
        Wb, Hb = bb.size
        z = 1.0 + FX_ZOOM * (0.5 - 0.5 * math.cos(2 * math.pi * t / FX_PERIOD))
        cw, ch = Wb / z, Hb / z
        l = (Wb - cw) / 2 * (1 + 0.35 * math.sin(2 * math.pi * t / (FX_PERIOD * 1.7)))
        tp = (Hb - ch) / 2 * (1 + 0.35 * math.cos(2 * math.pi * t / (FX_PERIOD * 1.3)))
        frame = bb.crop((int(l), int(tp), int(l + cw), int(tp + ch))).resize((fx["bw"], fx["bh"]), Image.BILINEAR)
        if t >= self._next_flicker:
            self._flicker_end = t + FX_FLICKER_LEN
            self._next_flicker = t + random.uniform(*FX_FLICKER_EVERY)
        if t < self._flicker_end:
            frame = self._glitch(frame)
        card = fx["rgb"].copy()
        card.paste(frame, (fx["px"], fx["py"]), fx["mask"])
        for layer in fx["over"]:
            card.paste(*layer)
        part = fx["region"].copy()
        part.paste(card, (0, 0), fx["alpha"])
        tkp = fx["tkphoto"]
        if tkp is None:
            tkp = fx["tkphoto"] = ImageTk.PhotoImage(part)
        else:
            tkp.paste(part)
        self.tk.call(str(self._photo), "copy", str(tkp), "-to", fx["x"], fx["y"])

    def _fx_loop(self) -> None:
        try:
            top = self.winfo_toplevel()
            if (FX_ENABLED and self._fx and not self.animating and top.state() != "iconic" and self.winfo_viewable()
                    and not self._covered()):
                self._fx_frame()
        except Exception:
            pass
        self.after(FX_INTERVAL_MS, self._fx_loop)


class App(ctk.CTk):
    def _windows_set_titlebar_icon(self) -> None:
        pass

    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
        self.geometry("1300x740")
        self.minsize(900, 520)
        icon = resource_dir() / ("icon_dev.ico" if is_dev() and (resource_dir() / "icon_dev.ico").is_file() else "icon.ico")
        if icon.is_file():
            self._set_icon(icon)
            self.after(250, lambda: self._set_icon(icon))

        self.results: "queue.Queue" = queue.Queue()
        self.config = UserConfig()
        i18n.set_language(self.config.language)
        self.title(tr("Launcher FNaF (no oficial, hecho por fans)") + (" - VERSION DEV" if is_dev() else ""))
        self.music = MusicPlayer()
        games = load_games()
        try:
            k = float(self._get_window_scaling())
        except Exception:
            k = 1.0

        self.stage: Stage | None = None
        if not games:
            ctk.CTkLabel(self, text=tr("No se pudo leer games.json (falta o es inválido)."),
                         text_color="#e07070").pack(pady=40)
        else:
            cards = [GameCard(g, self.config, self.results) for g in games]
            for card in cards:
                if card.game.graphic:
                    back = GameCard(card.game.graphic, self.config, self.results)
                    card.alt, back.alt = back, card
                    card.badge, back.badge = "Ver novela gráfica", "Ver la novela"
            self.stage = Stage(self, cards, self.config, self.music, k)
            self.stage.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(100, self.poll)
        self.language_panel: LanguagePanel | None = None
        if not self.config.language:
            self.choose_language()

    def choose_language(self, cancel: bool = False) -> None:
        if self.language_panel is None or not self.language_panel.winfo_exists():
            self.language_panel = LanguagePanel(self, self.set_language, cancel,
                                                base=lambda: self.stage._frame if self.stage else None,
                                                sound=self.config.music_on)

    def set_language(self, code: str) -> None:
        first = not self.config.language
        changed = code != i18n.language()
        i18n.set_language(code)
        self.config.language = code
        self.config.save()
        if not changed:
            if first and self.stage:
                self.stage.start_intro()
            return
        self.title(tr("Launcher FNaF (no oficial, hecho por fans)") + (" - VERSION DEV" if is_dev() else ""))
        if self.stage:
            self.stage.pause()
            LoadingScreen(self, tr("Cargando idioma…"), self.stage.retranslate_steps(), self.stage.start_intro,
                          sound=self.config.music_on)

    def _close(self) -> None:
        if self.stage and self.stage.ps_trainer:
            self.stage.ps_trainer.close()
        if self.stage and self.stage.world_trainer:
            self.stage.world_trainer.close()
        if self.stage and self.stage.itp_trainer:
            self.stage.itp_trainer.close()
        if self.stage and self.stage.tga_trainer:
            self.stage.tga_trainer.close()
        if self.stage and self.stage.candy2_trainer:
            self.stage.candy2_trainer.close()
        if self.stage and self.stage.preview:
            self.stage.preview.close()
        if self.stage and self.stage.candy3_trainer:
            self.stage.candy3_trainer.close()
        if self.stage and self.stage.flumpty_trainer:
            self.stage.flumpty_trainer.close()
        if self.stage and self.stage.flumpty3_trainer:
            self.stage.flumpty3_trainer.close()
        if self.stage and self.stage.flumpty2_trainer:
            self.stage.flumpty2_trainer.close()
        if self.stage and self.stage.fnaf1_trainer:
            self.stage.fnaf1_trainer.close()
        if self.stage and self.stage.fnaf2_trainer:
            self.stage.fnaf2_trainer.close()
        if self.stage and self.stage.fnaf4_trainer:
            self.stage.fnaf4_trainer.close()
        if self.stage and self.stage.irt_trainer:
            self.stage.irt_trainer.close()
        if self.stage and self.stage.tjoc_trainer:
            self.stage.tjoc_trainer.close()
        if self.stage and self.stage.candyr_trainer:
            self.stage.candyr_trainer.close()
        if self.stage and self.stage.candy_trainer:
            self.stage.candy_trainer.close()
        self.music.stop()
        self.destroy()

    def _set_icon(self, icon: Path) -> None:
        try:
            self.iconbitmap(str(icon))
        except Exception:
            pass

    def poll(self) -> None:
        changed = False
        try:
            while True:
                kind, card, payload = self.results.get_nowait()
                if kind == "banner":
                    card.apply_banner(payload)
                elif kind == "classic":
                    card.apply_classic(payload)
                else:
                    card.apply_detect(payload)
                changed = True
        except queue.Empty:
            pass
        if changed and self.stage:
            self.stage.render()
        self.after(100, self.poll)


if __name__ == "__main__":
    window = App()
    hangwatch.start(window)
    window.mainloop()
