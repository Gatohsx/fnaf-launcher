from __future__ import annotations

import importlib

import trainer_overlay as ov
from i18n import tr
from config import UserConfig

CLASSES = {"ucn": ("trainer_overlay", "GameOverlay"), "ps": ("ps_overlay", "PsOverlay"),
           "world": ("world_panel", "WorldPanel"), "itp": ("itp_panel", "ItpPanel"),
           "candy": ("candy_overlay", "CandyOverlay"), "tga": ("tga_overlay", "TgaOverlay"),
           "candy2": ("candy2_overlay", "Candy2Overlay"), "candy3": ("candy3_overlay", "Candy3Overlay"),
           "flumpty": ("flumpty_overlay", "FlumptyOverlay"), "candyr": ("candyr_overlay", "CandyROverlay")}

BROWSE = {"close", "min", "zoom", "tab", "section", "page", "back", "tool_back", "scroll", "picture", "cat",
          "group", "sounds", "sound", "stop_sound", "volume", "chain"}


def browses(kind: str, action: tuple) -> bool:
    name, *args = action
    if kind == "tga" and name == "action":
        return args[0] in ("fases", "cinematicas", "modelos", "sala", "zona", "logros")
    if kind == "itp" and name == "entry":
        return isinstance(args[1], list) or args[1].startswith("@")
    return name in BROWSE


def open_preview(root, kind: str, app_id: int, on_close=None):
    module = importlib.import_module(CLASSES[kind][0])
    base = getattr(module, CLASSES[kind][1])
    exe = UserConfig().get_valid(app_id)
    if kind in ("candy2", "candy3", "candyr"):
        module.load_art(exe)

    class Preview(base):
        def _tick(self) -> None:
            pass

        def _guard_lolbit(self) -> None:
            pass

        def _right(self, e) -> None:
            pass

        def act(self, action: tuple) -> None:
            if browses(kind, action):
                super().act(action)
            else:
                self.message = tr("Vista previa: aquí no hace nada.")
                self._redraw()

        def close(self) -> None:
            if kind != "tga":
                super().close()
                return
            if not self._closed:
                self._closed = True
                self.win.destroy()
                if self.on_close:
                    self.on_close()

    panel = Preview(root, on_close=on_close)
    if kind in ("candy2", "candy3"):
        panel.exe = exe
    panel.hwnd = ov.U.GetAncestor(root.winfo_id(), 2)
    panel._set_panel(True)
    panel.win.deiconify()
    panel.win.attributes("-topmost", True)
    panel._place()
    return panel
