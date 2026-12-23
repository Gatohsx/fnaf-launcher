from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import ailevels
import irt
import irt_art
import irt_screen
import tga
import memscan as m
from candy2_overlay import FOLDER, Candy2Overlay, exe_path, load_keys

ZOOM, KEYS_FILE = FOLDER / "irt_tamano.txt", FOLDER / "irt_teclas.json"
ACTIONS = (("hour", "Pasar 1 hora"), ("win", "6 AM"), ("power", "Energía infinita"), ("stop", "Parar el reloj"),
           ("freeze", "Congelar a todos"), ("safe", "Invencible"), ("blind", "Invisible en la pizzería"), ("rare", "Forzar rarezas"), ("hub", "Ir a la pizzería"),
           ("title", "Ir al título"))
SWITCHES = {"power": "power", "stop": "stop_clock", "freeze": "freeze", "safe": "safe", "blind": "blind", "rare": "rare"}
SAID = {"stop": "Reloj parado. A las 5 AM se queda en las 4, para que la noche no se acabe sola.",
        "safe": "Invencible: llegan a tu puerta, pero nadie te ataca.",
        "blind": "Invisible: en la pizzería nadie te ve. Si alguno te seguía, te pierde.",
        "rare": "Rarezas forzadas. Noche 3: CAM 1A. Noches 4 y 5: cocina. Noche 6: CAM 8, cocina y susto de Don."}
MESSAGE_SECONDS = 9
LABELS = {**{f"show_night.night_{n + 1}": label for n, label in irt.NIGHTS},
          **{f"show_night.challenge_0{n - 6}": label for n, label in irt.CHALLENGES[:5]}, "show_night.six_hour_mode": "6 horas reales",
          "...": "Noche en silencio"}
ERRORS = (ailevels.AiError, OSError, TypeError)


def demo_video() -> Path | None:
    here = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    path = here / "FNAF GAMES FILES" / "IRT FILES" / "demo.mp4"
    return path if tga.dev() and path.is_file() else None


class IrtOverlay(Candy2Overlay):
    logic, screen_module, zoom_file, actions, name = irt, irt_screen, ZOOM, ACTIONS, "In Real Time"

    def __init__(self, root, on_close=None):
        self.levels = [0] * len(irt.CHARS)
        self._said = 0.0
        self._art_pid = None
        super().__init__(root, on_close)

    def say(self, text) -> None:
        self._said = time.monotonic()
        super().say(text)

    def _load_keys(self) -> dict:
        return load_keys(KEYS_FILE, ACTIONS)

    def _keys_path(self):
        return KEYS_FILE

    def read_keys(self, listening: bool) -> None:
        super().read_keys(listening)
        if "F9" in self.keys.values():
            self.keys = {a: k for a, k in self.keys.items() if k != "F9"}
            self._save_keys()
            self.say("F9 es del juego: abre su menú de pruebas. Elige otra tecla.")

    def _attach(self) -> None:
        if self.game and self.game.alive():
            return
        self.pid = self.game = self.hwnd = None
        self.cheats = irt.Cheats()
        pid = m.find_pid(irt.PROCESS)
        if not pid:
            return
        try:
            game = irt.Game(m.Proc(pid))
        except ERRORS as e:
            if "parche 6" in str(e):
                self.pid = pid
                self.say(e)
            return
        self.pid, self.game, self.exe = pid, game, exe_path(pid)
        if self._art_pid != pid:
            self._art_pid = pid
            irt_screen.set_art(*irt_art.load(self.exe))
            self._drawn = None

    def _status(self):
        game = self.game
        try:
            night = game.night() if game else None
            if not night:
                return None
            full = game.i(night + 0xAC) or 1000
            data = game.q(game.save() + 0xE0)
            return {"hour": max(0, min(6, irt.hour(game))), "power": max(0, min(100, round(100 * game.i(night + 0xA8) / full))),
                    "levels": irt.levels(game), "places": irt.places(game),
                    "name": LABELS.get(game.text(game.q((data or 0) + 0x20)) or "", "Noche en marcha")}
        except ERRORS:
            return None

    def _progress(self):
        try:
            return irt.progress(self.game) if self.game and self.section == "save" else None
        except ERRORS:
            return None

    def _where(self) -> str:
        scene = self.game.scene() if self.game else ""
        return "Estás en la pizzería. Abre una noche." if scene == irt.HUB else "Abre una noche para ver a los animatrónicos."

    def _state(self) -> dict:
        if self.cheats.news:
            self.message, self.cheats.news, self._said = self.cheats.news, "", time.monotonic()
        if self.message and time.monotonic() - self._said > MESSAGE_SECONDS:
            self.message = ""
        c = self.cheats
        status = self._status()
        return {"hover": self.hover, "message": self.message, "section": self.section, "waiting": self.waiting, "keys": dict(self.keys),
                "actions": ACTIONS, "power": c.power, "stop_clock": c.stop_clock, "freeze": c.freeze, "safe": c.safe, "blind": c.blind, "rare": c.rare, "demo": demo_video() is not None,
                "skipping": c.target is not None, "speed": c.speed, "speeds": irt.SPEEDS, "status": status,
                "where": "" if status else self._where(), "levels": list(self.levels), "hold": c.hold is not None,
                "nights": irt.NIGHTS, "challenges": irt.CHALLENGES, "scenes": irt.SCENES, "progress": self._progress(),
                "debug": self.section == "save" and irt.debug_enabled()}

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "section":
            self.section, self.message, self.waiting = args[0], "", None
            if self.section == "ai" and self._status():
                self.levels = list(self.cheats.hold or self._status()["levels"])
        elif kind == "night":
            self._travel(self.cheats.go_night, args[0], said="Abriendo la noche: pasa un momento por la pizzería.")
        elif kind == "scene":
            self._travel(self.cheats.go, args[0])
        elif kind == "demo":
            if demo_video():
                os.startfile(demo_video())
                self.say("La demo se abre en tu reproductor de vídeo.")
        elif kind == "speed":
            self.cheats.speed = args[0]
        elif kind == "level":
            self.levels[args[0]] = max(0, min(irt.MAX_AI, self.levels[args[0]] + args[1]))
        elif kind == "preset":
            self.levels = [args[0]] * len(self.levels)
        elif kind == "apply":
            self._apply()
        elif kind == "cash":
            self._change(irt.add_cash, args[0], said="Dinero añadido. Se guarda al salir de la pizzería o con «Guardar partida ahora».")
        elif kind == "story":
            self._change(lambda game: irt.set_story_night(game, irt.progress(game)["night"] + args[0]),
                         said="Noche cambiada. Vuelve a entrar en la pizzería para verla.")
        elif kind == "savenow":
            self._change(irt.Game.save_now, said="Partida guardada. Hay copia de la anterior.")
        elif kind == "unlock":
            self._unlock(args[0])
        elif kind == "debug":
            self._debug()
        elif kind == "bind":
            super().act(action)
        elif kind == "do":
            self.run(args[0])

    def _backup(self) -> None:
        irt.save_backup(FOLDER)

    def _travel(self, call, *args, said: str = "") -> None:
        self._change(lambda game: call(game, *args), said=said)

    def _change(self, call, *args, said: str = "") -> bool:
        if not self.game:
            self.say("Abre In Real Time.")
            return False
        try:
            self._backup()
        except OSError:
            self.say("No pude guardar una copia de la partida, así que no la toco.")
            return False
        try:
            call(self.game, *args)
        except ERRORS as e:
            self.say(e if not isinstance(e, TypeError) else "El juego está cambiando de pantalla.")
            return False
        self.say(said)
        return True

    def _unlock(self, what: str) -> None:
        def work(game):
            for key in (*irt.UNLOCKS, "six") if what == "all" else (what,):
                irt.unlock(game, key)
            game.save_now()
            if game.scene() == irt.HUB:
                game.load(irt.HUB)
        self._change(work, said="Desbloqueado y guardado. Hay copia de la partida de antes.")

    def _debug(self) -> None:
        on = not irt.debug_enabled()
        try:
            irt.set_debug(on)
        except OSError as e:
            self.say(e)
            return
        if on:
            self.say("Menú de pruebas activado: cierra y abre el juego y pulsa F9.")
        else:
            self.say("Menú de pruebas apagado. Cuenta al reabrir el juego.")

    def _apply(self) -> None:
        if self.cheats.hold is not None and self.cheats.hold == self.levels:
            self.cheats.hold = None
            self.say("IA suelta: el juego vuelve a llevarla.")
            return
        self._game_call(irt.set_levels, self.levels)
        if not self.message:
            self.cheats.hold = list(self.levels)
            self.say("IA puesta y mantenida. Otro clic la suelta.")

    def _game_call(self, call, *args) -> None:
        if not self.game:
            self.say("Abre In Real Time.")
            return
        try:
            call(self.game, *args)
            self.message = ""
        except ERRORS as e:
            self.say(e if not isinstance(e, TypeError) else "El juego está cambiando de pantalla.")

    def wheel(self, action: tuple | None, step: int) -> None:
        if action and action[0] == "level":
            self.act(("level", action[1], 2 * step))

    def run(self, key: str) -> None:
        if key in SWITCHES:
            field = SWITCHES[key]
            on = not getattr(self.cheats, field)
            setattr(self.cheats, field, on)
            self.say(SAID.get(key, "") if on else "")
        elif key == "hour":
            self._game_call(self.cheats.next_hour)
        elif key == "win":
            self._game_call(irt.win)
        elif key == "hub":
            self._travel(self.cheats.go, irt.HUB)
        elif key == "title":
            self._travel(self.cheats.go, irt.TITLE)

    def close(self) -> None:
        if self.game and not self._closed:
            self.cheats.release(self.game)
        super().close()
