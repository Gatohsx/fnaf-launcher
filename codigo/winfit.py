from __future__ import annotations

import ctypes
import ctypes.wintypes as wt

PICTURE_CLASS = "Mf2EditClassTh"
GWL_STYLE, WS_CAPTION = -16, 0x00C00000
SWP_NOZORDER_NOACTIVATE = 0x0004 | 0x0010

U = ctypes.WinDLL("user32", use_last_error=True)
U.FindWindowExW.argtypes, U.FindWindowExW.restype = [wt.HWND, wt.HWND, wt.LPCWSTR, wt.LPCWSTR], wt.HWND
U.GetWindowRect.argtypes = U.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
U.GetWindowLongW.argtypes, U.GetWindowLongW.restype = [wt.HWND, ctypes.c_int], ctypes.c_long
U.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
U.IsIconic.argtypes = [wt.HWND]


def target(work: tuple[int, int, int, int], frame: tuple[int, int], picture: tuple[int, int]):
    left, top, right, bottom = work
    max_w, max_h = right - left - frame[0], bottom - top - frame[1]
    scale = min(max_w / picture[0], max_h / picture[1])
    width, height = round(picture[0] * scale), round(picture[1] * scale)
    return left + (max_w - width) // 2, top, width, height


def _rect(function, hwnd) -> wt.RECT:
    r = wt.RECT()
    function(hwnd, ctypes.byref(r))
    return r


class BigWindow:

    def __init__(self, picture: tuple[int, int]):
        self.picture = picture
        self.saved = None

    def apply(self, hwnd: int) -> None:
        if U.IsIconic(hwnd):
            return
        child = U.FindWindowExW(hwnd, None, PICTURE_CLASS, None)
        if not child or U.GetWindowLongW(hwnd, GWL_STYLE) & WS_CAPTION != WS_CAPTION:
            raise OSError("Primero pulsa Alt + Enter en el juego (modo ventana).")
        outer, client = _rect(U.GetWindowRect, hwnd), _rect(U.GetClientRect, hwnd)
        frame = (outer.right - outer.left - client.right, outer.bottom - outer.top - client.bottom)
        work = wt.RECT()
        U.SystemParametersInfoW(0x30, 0, ctypes.byref(work), 0)
        x, y, width, height = target((work.left, work.top, work.right, work.bottom), frame, self.picture)
        inside = _rect(U.GetClientRect, child)
        if (client.right, client.bottom) == (width, height) == (inside.right, inside.bottom):
            return
        if self.saved is None:
            corner = _rect(U.GetWindowRect, child)
            origin = wt.POINT(0, 0)
            U.ClientToScreen(wt.HWND(hwnd), ctypes.byref(origin))
            self.saved = (hwnd, (outer.left, outer.top, outer.right - outer.left, outer.bottom - outer.top),
                          (corner.left - origin.x, corner.top - origin.y, inside.right, inside.bottom))
        U.SetWindowPos(hwnd, None, x, y, width + frame[0], height + frame[1], SWP_NOZORDER_NOACTIVATE)
        U.SetWindowPos(child, None, 0, 0, width, height, SWP_NOZORDER_NOACTIVATE)

    def restore(self) -> None:
        if self.saved is None:
            return
        hwnd, outer, inside = self.saved
        self.saved = None
        child = U.FindWindowExW(hwnd, None, PICTURE_CLASS, None)
        if child:
            U.SetWindowPos(hwnd, None, *outer, SWP_NOZORDER_NOACTIVATE)
            U.SetWindowPos(child, None, *inside, SWP_NOZORDER_NOACTIVATE)
