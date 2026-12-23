from __future__ import annotations

import ctypes
import math
import struct
import tkinter as tk
from ctypes import wintypes as wt

import trainer_overlay as ov
from i18n import tr

KEY = "#010203"
COLORS = {"Freddy": "#ffa040", "Bonnie": "#7090ff", "Foxy": "#ff4a3c", "Chica": "#ffe040", "Magdalena": "#ff80d0", "Fusible": "#70ff98"}
FAR = 5000.0
FONT = "Consolas"


def camera(raw: bytes | None):
    if not raw or len(raw) < 52:
        return None
    x, y, z, pitch, yaw, roll, fov = struct.unpack_from("<6df", raw)
    return ((x, y, z), (pitch, yaw, roll), fov) if 5 < fov < 170 and all(map(math.isfinite, (x, y, z, pitch, yaw, roll))) else None


def look(point, cam) -> tuple[float, float, float]:
    (cx, cy, cz), turn, _fov = cam
    dx, dy, dz = point[0] - cx, point[1] - cy, point[2] - cz
    (sp, cp), (sy, co), (sr, cr) = ((math.sin(math.radians(a)), math.cos(math.radians(a))) for a in turn)
    return (dx * cp * co + dy * cp * sy + dz * sp,
            dx * (sr * sp * co - cr * sy) + dy * (sr * sp * sy + cr * co) - dz * sr * cp,
            dx * -(cr * sp * co + sr * sy) + dy * (co * sr - cr * sp * sy) + dz * cr * cp)


def project(point, cam, w: int, h: int) -> tuple[float, float] | None:
    ahead, right, up = look(point, cam)
    if ahead < 5:
        return None
    k = w / 2 / math.tan(math.radians(cam[2]) / 2) / ahead
    return w / 2 + right * k, h / 2 - up * k


def frame(box, cam, w: int, h: int):
    ox, oy, oz, ex, ey, ez = box
    dots = [project((ox + i * ex, oy + j * ey, oz + k * ez), cam, w, h) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    if None in dots:
        return None
    xs, ys = [d[0] for d in dots], [d[1] for d in dots]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    return (x0, y0, x1, y1) if x1 > 0 and y1 > 0 and x0 < w and y0 < h else None


def edge(point, cam, w: int, h: int) -> tuple[float, float, int]:
    ahead, right, up = look(point, cam)
    side = 1 if right >= 0 else -1
    lift = max(-0.35, min(0.35, up / (abs(ahead) + abs(right) + 1)))
    return (w - 46 if side > 0 else 46), h * (0.5 - lift), side


def client(hwnd: int) -> tuple[int, int, int, int]:
    rect, corner = wt.RECT(), wt.POINT(0, 0)
    ctypes.windll.user32.GetClientRect(ctypes.c_void_p(hwnd), ctypes.byref(rect))
    ctypes.windll.user32.ClientToScreen(ctypes.c_void_p(hwnd), ctypes.byref(corner))
    return corner.x, corner.y, rect.right, rect.bottom


class Esp:
    def __init__(self, root):
        win = self.win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)
        win.configure(bg=KEY)
        win.attributes("-topmost", True)
        win.attributes("-transparentcolor", KEY)
        self.view = tk.Canvas(win, bg=KEY, bd=0, highlightthickness=0)
        self.view.pack(fill="both", expand=True)
        win.update_idletasks()
        own = ov.U.GetAncestor(win.winfo_id(), 2)
        style = ov.U.GetWindowLongPtrW(own, ov.GWL_EXSTYLE)
        ov.U.SetWindowLongPtrW(own, ov.GWL_EXSTYLE, style | ov.WS_EX_NOACTIVATE | ov.WS_EX_TOOLWINDOW | 0x20)
        self.shown, self.rect = False, None

    def hide(self) -> None:
        if self.shown:
            self.shown = False
            self.win.withdraw()

    def show(self, hwnd: int) -> tuple[int, int]:
        rect = client(hwnd)
        if rect != self.rect:
            self.rect = rect
            self.win.geometry(f"{rect[2]}x{rect[3]}+{rect[0]}+{rect[1]}")
        if not self.shown:
            self.shown = True
            self.win.deiconify()
            self.win.attributes("-topmost", True)
        return rect[2], rect[3]

    def draw(self, hwnd: int, cam, items) -> None:
        w, h = self.show(hwnd)
        v = self.view
        v.delete("all")
        if not cam:
            return
        size = max(11, h // 62)
        for name, spot, box in items:
            color, far = COLORS.get(name, "#ffffff"), math.dist(box[:3], cam[0])
            label = f"{tr(name)}  {far / 100:.0f} m"
            rect = frame(box, cam, w, h)
            if rect and (name == "Fusible" or 0 < rect[0] + rect[2] < 2 * w):
                x0, y0, x1, y1 = (round(n) for n in rect)
                self._corners(x0, y0, x1, y1, color)
                self._text((x0 + x1) // 2, max(size + 4, y0 - size), label, color, size, "center")
                if spot:
                    self._text((x0 + x1) // 2, min(h - size, y1 + size), tr(spot), color, size, "center")
            elif name != "Fusible":
                x, y, side = edge(box[:3], cam, w, h)
                v.create_polygon(x + side * 26, y, x, y - 14, x, y + 14, fill=color, outline="#000000", width=2)
                self._text(x - side * 12, y, label, color, size, "e" if side > 0 else "w")

    def _corners(self, x0, y0, x1, y1, color) -> None:
        a = max(6, min(x1 - x0, y1 - y0) // 4)
        for wide, tone in ((5, "#000000"), (2, color)):
            for x, y, i, j in ((x0, y0, a, a), (x1, y0, -a, a), (x0, y1, a, -a), (x1, y1, -a, -a)):
                self.view.create_line(x + i, y, x, y, x, y + j, fill=tone, width=wide)

    def _text(self, x, y, text, color, size, anchor) -> None:
        for i, j in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            self.view.create_text(x + i, y + j, text=text, fill="#000000", font=(FONT, -size - 4, "bold"), anchor=anchor)
        self.view.create_text(x, y, text=text, fill=color, font=(FONT, -size - 4, "bold"), anchor=anchor)

    def close(self) -> None:
        self.win.destroy()
