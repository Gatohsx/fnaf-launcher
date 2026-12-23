from __future__ import annotations

import math
import random
import time
import tkinter as tk
from functools import lru_cache
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk

import i18n
import monitor
import sfx

class LanguagePanel(tk.Label):

    UP_SECONDS = 0.42
    DOWN_SECONDS = 0.32
    BURST_SECONDS = 0.35

    def __init__(self, master, on_pick, cancel: bool = False, base=None, sound: bool = False):
        super().__init__(master, bd=0, highlightthickness=0, bg="#000000")
        self.on_pick, self.cancel, self.sound = on_pick, cancel, sound
        self.base = base or (lambda: None)
        self.codes = [code for code, _name, _note in i18n.LANGUAGES]
        self.index = self.codes.index(i18n.language())
        self.state, self.t0, self.chosen = "up", 0.0, None
        self.rows: list[tuple] = []
        self.size, self.statics, self._photo, self._job = (0, 0), [], None, None
        self._frozen = None
        self.changed_at = 0.0
        first = self.base()
        if first is not None:
            self._show(first)
        self.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.lift()
        self.bind("<Motion>", self._on_motion)
        self.bind("<Button-1>", self._on_click)

        top = self.winfo_toplevel()
        keys = {"<Up>": lambda _e: self.select(self.index - 1), "<Down>": lambda _e: self.select(self.index + 1),
                "<Return>": lambda _e: self.pick(self.index)}
        if cancel:
            keys["<Escape>"] = lambda _e: self.leave()
        self._keys = [(key, top.bind(key, command, add="+")) for key, command in keys.items()]
        top.focus_set()
        if sound:
            sfx.play("flip")
        self._job = self.after(10, self._tick)

    def _row_at(self, x: int, y: int):
        return next((i for i, (x0, y0, x1, y1) in enumerate(self.rows) if x0 <= x <= x1 and y0 <= y <= y1), None)

    def _on_motion(self, e) -> None:
        i = self._row_at(e.x, e.y)
        self.configure(cursor="hand2" if i is not None else "")
        if i is not None:
            self.select(i)

    def _on_click(self, e) -> None:
        i = self._row_at(e.x, e.y)
        if i is not None:
            self.pick(i)

    def select(self, i: int) -> None:
        if self.state in ("down", "burst"):
            return
        i %= len(self.codes)
        if i != self.index:
            self.index, self.changed_at = i, time.perf_counter()

    def pick(self, i: int) -> None:
        if self.state in ("down", "burst"):
            return
        self.select(i)
        self.chosen = self.codes[self.index]
        jump = self.chosen != i18n.language() or not self.cancel
        self._go("burst" if jump else "down")

    def leave(self) -> None:
        if self.state not in ("down", "burst"):
            self._go("down")

    def _go(self, state: str) -> None:
        self.state, self.t0, self._frozen = state, time.perf_counter(), None
        if self.sound:
            sfx.play("flip")

    def close(self) -> None:
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        top = self.winfo_toplevel()
        for key, funcid in self._keys:
            top.unbind(key, funcid)
        self._keys = []
        self.destroy()

    def _tick(self) -> None:
        self._job = None
        W, H = self.winfo_width(), self.winfo_height()
        if W < 200 or H < 200:
            self._job = self.after(30, self._tick)
            return
        if (W, H) != self.size:
            self.size = (W, H)
            self.statics = static_frames((W, H))
            self._photo, self._frozen = None, None
        now = time.perf_counter()
        if self.state == "idle":
            self._show(self._screen(now))
        else:
            if self._frozen is None:
                behind = self.base()
                behind = Image.new("RGB", (W, H)) if behind is None else behind.convert("RGB")
                if behind.size != (W, H):
                    behind = behind.resize((W, H))
                self._frozen = (self._screen(now), behind)
                self.t0 = now = time.perf_counter()
            screen, behind = self._frozen
            t = now - self.t0
            if self.state == "up":
                self._show(monitor.flip(behind, screen, t / self.UP_SECONDS))
                if t >= self.UP_SECONDS:
                    self.state, self._frozen = "idle", None
            elif self.state == "down":
                self._show(monitor.flip(behind, screen, 1 - t / self.DOWN_SECONDS))
            else:
                self._show(monitor.static_burst(screen, self.statics[0], t / self.BURST_SECONDS))
        t = time.perf_counter() - self.t0
        done = (self.state == "down" and t >= self.DOWN_SECONDS) or (self.state == "burst" and t >= self.BURST_SECONDS)
        if done:
            chosen, on_pick = self.chosen, self.on_pick
            self.close()
            if chosen:
                on_pick(chosen)
            return
        spent = (time.perf_counter() - now) * 1000
        self._job = self.after(max(1, int((40 if self.state == "idle" else 16) - spent)), self._tick)

    def _screen(self, now: float) -> Image.Image:
        W, H = self.size
        k = min(H / 740, W / 900)
        img = random.choice(self.statics).copy()
        d = ImageDraw.Draw(img)
        band = int((now * 190 * k) % (H + 120)) - 60
        if 0 <= band < H - 40:
            strip = img.crop((0, band, W, band + 40)).point(lambda v: min(255, int(v * 1.7) + 6))
            img.paste(strip, (random.randint(-5, 5), band))

        m = 18 * k
        d.rectangle((m, m, W - m, H - m), outline="#d8d8e0", width=max(1, round(2 * k)))
        if int(now * 2) % 2 == 0:
            d.ellipse((42 * k, 42 * k, 58 * k, 58 * k), fill="#e0403c")
        d.text((68 * k, 50 * k), "REC", font=_font(18 * k), fill="#f2f4f8", anchor="lm")
        d.text((W - 42 * k, 50 * k), "CAM 00", font=_font(18 * k), fill="#b9a6ff", anchor="rm")
        d.text((42 * k, H - 48 * k), time.strftime("%H:%M:%S"), font=_font(15 * k), fill="#f2f4f8", anchor="lm")
        self._map(d, W - 230 * k, H - 170 * k, k, now)

        cx, top = W / 2, H / 2 - 190 * k
        d.text((cx, top), "ELIGE TU IDIOMA", font=_font(38 * k), fill="#f2f4f8", anchor="mm")
        d.text((cx, top + 40 * k), "CHOOSE YOUR LANGUAGE", font=_font(16 * k, False), fill="#b9a6ff", anchor="mm")

        self.rows = []
        y = top + 82 * k
        glitch = now - self.changed_at < 0.12
        for i, (code, name, note) in enumerate(i18n.LANGUAGES):
            on = i == self.index
            half = (225 if on else 200) * k
            shift = random.randint(-7, 7) * k if on and glitch else 0
            box = (cx - half + shift, y, cx + half + shift, y + 54 * k)
            self.rows.append((cx - 225 * k, y, cx + 225 * k, y + 54 * k))
            d.rectangle(box, fill="#5b3be0" if on else "#15151b", outline="#ffffff" if on else "#5b5b6a",
                        width=max(1, round((3 if on else 1) * k)))
            d.text((box[0] + 14 * k, y + 27 * k), code.upper(), font=_font(12 * k), anchor="lm",
                   fill="#ffffff" if on else "#8a8a99")
            label = f"{name}  ({note})" if note else name
            d.text((cx + shift, y + 27 * k), label, font=_font((19 if on else 17) * k, on), anchor="mm",
                   fill="#ffffff" if on else "#c9ccd6")
            if on:
                push = (math.sin(now * 7) + 1) * 4 * k
                d.text((box[0] - 22 * k - push, y + 27 * k), ">", font=_font(30 * k), fill="#ffffff", anchor="mm")
                d.text((box[2] + 22 * k + push, y + 27 * k), "<", font=_font(30 * k), fill="#ffffff", anchor="mm")
            y += 66 * k
        d.text((cx, y + 16 * k), "UP / DOWN  +  ENTER", font=_font(13 * k, False), fill="#9a9aa6", anchor="mm")
        return img

    def _map(self, d, x: float, y: float, k: float, now: float) -> None:
        rooms = ((0, 0), (110, 0), (0, 62), (110, 62))
        w = max(1, round(k))
        d.line((x + 40 * k, y + 15 * k, x + 150 * k, y + 15 * k), fill="#6a6a78", width=w)
        d.line((x + 40 * k, y + 77 * k, x + 150 * k, y + 77 * k), fill="#6a6a78", width=w)
        d.line((x + 95 * k, y + 15 * k, x + 95 * k, y + 77 * k), fill="#6a6a78", width=w)
        for i, (rx, ry) in enumerate(rooms):
            lit = i == self.index and int(now * 3) % 2 == 0
            box = (x + rx * k, y + ry * k, x + (rx + 70) * k, y + (ry + 30) * k)
            d.rectangle(box, fill="#5f8f2f" if lit else "#3d3d48", outline="#e0e0e8", width=w)
            d.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), f"CAM {i + 1}", font=_font(11 * k),
                   fill="#ffffff", anchor="mm")

    def _show(self, frame: Image.Image) -> None:
        if self._photo is None or (self._photo.width(), self._photo.height()) != frame.size:
            self._photo = ImageTk.PhotoImage(frame.convert("RGB"), master=self)
            self.configure(image=self._photo)
        else:
            self._photo.paste(frame.convert("RGB"))


@lru_cache(maxsize=2)
def static_frames(size: tuple) -> list:
    return [LoadingScreen._static(*size) for _ in range(4)]


@lru_cache(maxsize=64)
def _font(px: float, bold: bool = True):
    folder = Path(ctk.__file__).parent / "assets" / "fonts" / "Roboto"
    try:
        return ImageFont.truetype(str(folder / ("Roboto-Medium.ttf" if bold else "Roboto-Regular.ttf")), round(px))
    except OSError:
        return ImageFont.load_default()


def hour_label(progress: float) -> str:
    hour = min(6, int(progress * 6))
    return f"{hour or 12} AM"


class LoadingScreen(tk.Label):

    NIGHT_SECONDS = 2.4
    END_SECONDS = 1.2

    def __init__(self, master, text: str, steps: list, on_done, sound: bool = True):
        super().__init__(master, bd=0, highlightthickness=0, bg="#000000")
        self.text, self.on_done, self.sound = text, on_done, sound
        self.steps, self.total = list(steps), max(1, len(steps))
        master.update_idletasks()
        W, H = max(900, master.winfo_width()), max(520, master.winfo_height())
        self.size, self.k = (W, H), H / 740
        self.statics = static_frames((W, H))
        self.eyes = self._eyes(self.k)
        self.t0 = time.perf_counter()
        self.ended = 0.0
        self.blink_at = self.t0 + 0.9
        self._photo = None
        self.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.lift()
        self._show(self._frame(0.0, 0.0))
        if sound:
            sfx.play("night", loop=True)
        self.t0 = time.perf_counter()
        self.after(30, self._tick)

    @staticmethod
    def _static(W: int, H: int) -> Image.Image:
        noise = Image.effect_noise((W // 3, H // 3), 55).point(lambda v: int(v * 0.17))
        frame = noise.resize((W, H), Image.NEAREST).convert("RGB")
        d = ImageDraw.Draw(frame)
        for y in range(0, H, 4):
            d.line((0, y, W, y), fill=(0, 0, 0))
        return frame

    @staticmethod
    def _eyes(k: float) -> Image.Image:
        w, h = round(300 * k), round(120 * k)
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(glow)
        for cx in (w * 0.28, w * 0.72):
            d.ellipse((cx - 30 * k, h / 2 - 24 * k, cx + 30 * k, h / 2 + 24 * k), fill=(150, 120, 255, 170))
        glow = glow.filter(ImageFilter.GaussianBlur(14 * k))
        d = ImageDraw.Draw(glow)
        for cx in (w * 0.28, w * 0.72):
            d.ellipse((cx - 11 * k, h / 2 - 11 * k, cx + 11 * k, h / 2 + 11 * k), fill=(245, 242, 255, 255))
            d.ellipse((cx - 3 * k, h / 2 - 3 * k, cx + 3 * k, h / 2 + 3 * k), fill=(20, 10, 40, 255))
        return glow

    def _frame(self, progress: float, t: float) -> Image.Image:
        (W, H), k = self.size, self.k
        img = random.choice(self.statics).copy()
        d = ImageDraw.Draw(img)
        cx = W / 2
        won = progress >= 1

        band = int((t * 260 * k) % (H + 80)) - 40
        if 0 <= band < H - 24:
            strip = img.crop((0, band, W, band + 24)).point(lambda v: min(255, v * 2 + 12))
            img.paste(strip, (random.randint(-14, 14), band))

        now = time.perf_counter()
        if now > self.blink_at + 0.14:
            self.blink_at = now + random.uniform(0.6, 1.3)
        if not won and not (self.blink_at <= now <= self.blink_at + 0.14):
            ey = round(H * 0.22 + math.sin(t * 2.2) * 5 * k)
            img.paste(self.eyes, (round(cx - self.eyes.width / 2), ey - self.eyes.height // 2), self.eyes)

        jitter = random.choice((-9, 7, 12)) * k if not won and random.random() < 0.08 else 0
        clock, cy = hour_label(progress), H * 0.46
        big = _font(104 * k)
        if jitter:
            d.text((cx + jitter + 5 * k, cy), clock, font=big, fill="#e0403c", anchor="mm")
            d.text((cx + jitter - 5 * k, cy), clock, font=big, fill="#39c6d6", anchor="mm")
        d.text((cx + jitter, cy), clock, font=big, fill="#8dffa8" if won else "#f2f4f8", anchor="mm")
        d.text((cx, H * 0.59), self.text, font=_font(22 * k), fill="#cfc4ff", anchor="mm")
        d.text((cx, H * 0.635), i18n.name().upper(), font=_font(15 * k, False), fill="#9a9aa6", anchor="mm")

        bw, gap, y = 66 * k, 8 * k, H * 0.70
        x = cx - (6 * bw + 5 * gap) / 2
        for i in range(6):
            part = min(1.0, max(0.0, progress * 6 - i))
            d.rectangle((x, y, x + bw, y + 14 * k), outline="#5b5b6a", width=max(1, round(k)))
            if part > 0:
                d.rectangle((x + 3 * k, y + 3 * k, x + 3 * k + (bw - 6 * k) * part, y + 11 * k),
                            fill="#8dffa8" if won else "#6d4aff")
            x += bw + gap

        if int(t * 2) % 2 == 0:
            d.ellipse((30 * k, 30 * k, 44 * k, 44 * k), fill="#e0403c")
        d.text((54 * k, 37 * k), "REC", font=_font(17 * k), fill="#f2f4f8", anchor="lm")
        d.text((W - 30 * k, 37 * k), "CAM 00", font=_font(17 * k), fill="#b9a6ff", anchor="rm")
        d.text((30 * k, H - 32 * k), f"Power: {max(1, 100 - int(progress * 87))}%", font=_font(15 * k),
               fill="#f2f4f8", anchor="lm")
        return img

    def _show(self, frame: Image.Image) -> None:
        if self._photo is None:
            self._photo = ImageTk.PhotoImage(frame, master=self)
            self.configure(image=self._photo)
        else:
            self._photo.paste(frame)

    def _tick(self) -> None:
        start = time.perf_counter()
        while self.steps and time.perf_counter() < start + 0.008:
            try:
                self.steps.pop(0)()
            except Exception:
                pass
        now = time.perf_counter()
        t = now - self.t0
        progress = min(1 - len(self.steps) / self.total, t / self.NIGHT_SECONDS)
        self._show(self._frame(progress, t))
        if progress >= 1:
            if not self.ended:
                self.ended = now
                if self.sound:
                    sfx.play("chime")
            if now - self.ended >= self.END_SECONDS:
                self.on_done()
                self.destroy()
                return
        self.after(max(1, int(20 - (time.perf_counter() - start) * 1000)), self._tick)
