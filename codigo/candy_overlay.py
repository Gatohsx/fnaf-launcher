from __future__ import annotations

import os
import random
from pathlib import Path

import ailevels
import candy
import candy_screen
import memscan as m
import sonidos
import winfit
from config import UserConfig
from drawn_overlay import DrawnOverlay
from modbase import modules

ZOOM = Path(os.environ.get("APPDATA", ".")) / "FnafLauncher" / "candy_tamano.txt"
ERRORS = (ailevels.AiError, OSError)


class CandyOverlay(DrawnOverlay):
    def __init__(self, root, on_close=None):
        super().__init__(root, candy_screen, ZOOM, on_close)
        self.game: candy.Game | None = None
        self.cheats = candy.Cheats()
        self.big = winfit.BigWindow((1024, 720))
        self.big_on = False
        self.pid = None
        self.section = "custom"
        self.radar = None
        self.levels: list[int] | None = None
        self.where = None
        self.watch_only = True
        self._watching = None
        self._reopen = False
        self.exe = UserConfig().get_valid(candy.APP_ID)
        self.sound = None
        self.sound_names: list[str] | None = None
        self.sound_top, self.sound_sel = 0, 0
        self.sound_chain, self.volume = False, 80
        self._tick_n = 0
        candy_screen.load_art(self.exe)
        self._start()
        self.root.after(300, self._tick)

    def _state(self) -> dict:
        status = {"night": "Noche en marcha", "custom": "Custom Night", "other": "Entra a una noche o a Custom Night.",
                  None: "Abre Five Nights at Candy's."}[self.where]
        return {"section": self.section, "hover": self.hover, "status": status, "message": self.message,
                "notice": self.notice, "levels": None if self.levels is None else list(self.levels),
                "energy": self.cheats.energy, "freeze": self.cheats.freeze, "secrets": self.cheats.secrets,
                "big": self.big_on, "watch": self.watch_only, "sounds": self.sound_names,
                "sound_top": self.sound_top, "sound_sel": self.sound_sel, "sound_chain": self.sound_chain,
                "volume": self.volume, "radar": self.radar}

    def _opened(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        if not self.game:
            self.where = self.levels = None
            return
        try:
            screen = self.game.screen()
            self.where = {candy.NIGHT_SCREEN: "night", candy.CUSTOM_SCREEN: "custom"}.get(screen, "other")
            self.levels = None if self.where == "other" else [self.cheats.level(self.game, oi)
                                                              for _name, oi in candy.CHARACTERS]
            self.radar = self.game.radar() if self.where == "night" and self.section == "night" else None
        except ERRORS:
            self.where, self.levels = "other", None

    def _do(self, action, done: str = "") -> bool:
        if not self.game:
            self.say("Abre Five Nights at Candy's.")
            return False
        try:
            action()
        except ERRORS as e:
            self.say(e)
            return False
        self.say(done)
        return True

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "tab":
            self.section, self.hover = args[0], None
            if self.section == "sounds":
                self.load_sounds()
            self.refresh()
        elif kind == "card":
            self.change_level(args[0], 1)
        elif kind == "level":
            self.change_level(*args)
        elif kind == "all":
            self.set_levels([args[0]] * len(candy.CHARACTERS), f"Todos a {args[0]}.")
        elif kind == "random":
            self.set_levels([random.randint(0, candy.MAX_ACTIVITY) for _ in candy.CHARACTERS], "Niveles al azar")
        elif kind == "toggle":
            self.toggle(args[0])
        elif kind == "hour":
            self._do(lambda: self.cheats.next_hour(self.game), "Una hora menos para las 6.")
        elif kind == "skip":
            self._do(lambda: self.cheats.skip_night(self.game), "¡Son las 6 AM!")
        elif kind == "blackout":
            self._do(lambda: self.cheats.blackout(self.game), "Se fue la luz...")
        elif kind == "restart":
            self._do(lambda: self.cheats.restart_night(self.game), "Reiniciando la noche")
        elif kind == "scare":
            self.scare(args[0])
        elif kind == "watch":
            self.watch_only = not self.watch_only
            self._watching = None
        elif kind == "story":
            self.story(*args)
        elif kind == "go":
            screen, name = args
            if self._do(lambda: self.game.goto(screen), f"Abriendo: {name}"):
                self._set_panel(False)
        elif kind == "big":
            self.toggle_big()
        elif kind == "unlock":
            self.unlock()
        elif kind == "sound":
            self.play_sound(args[0])
        elif kind == "stop_sound":
            if self.sound:
                self.sound.stop()
                self.say("")
        elif kind == "scroll":
            self.scroll_sounds(args[0])
        elif kind == "chain":
            self.sound_chain = not self.sound_chain
        elif kind == "volume":
            self.volume = max(0, min(100, self.volume + args[0]))
            if self.sound:
                self.sound.set_volume(self.volume)

    def story(self, screen: int, night: int | None, seven: int) -> None:
        if self.game and screen == candy.ENDING and night == 7:
            try:
                there = self.game.screen() == candy.CUSTOM_SCREEN
                if not there:
                    self.game.goto(candy.CUSTOM_SCREEN)
                    self.root.after(2500, self._finish_story, screen, night, seven)
                    self._set_panel(False)
                    return
            except ERRORS as e:
                self.say(e)
                return
        self._finish_story(screen, night, seven)

    def _finish_story(self, screen: int, night: int | None, seven: int) -> None:
        if not self._closed and self._do(lambda: candy.go_story(self.game, screen, night, seven)):
            self._set_panel(False)

    def right_click(self, action: tuple) -> None:
        if action[0] == "card":
            self.change_level(action[1], -1)

    def wheel(self, action: tuple | None, step: int) -> None:
        if action and action[0] in ("card", "level"):
            self.change_level(action[1], 5 * step)
        elif self.open and self.section == "sounds":
            self.scroll_sounds(-3 * step)

    def change_level(self, i: int, step: int) -> None:
        oi = candy.CHARACTERS[i][1]
        self._do(lambda: self.cheats.set_level(self.game, oi, self.cheats.level(self.game, oi) + step))
        self.refresh()

    def set_levels(self, levels: list[int], done: str) -> None:
        def action():
            for (_name, oi), level in zip(candy.CHARACTERS, levels):
                self.cheats.set_level(self.game, oi, level)
        if self.cheats.freeze:
            done += " Se notará al descongelar."
        self._do(action, done)
        self.refresh()

    def toggle(self, name: str) -> None:
        setattr(self.cheats, name, not getattr(self.cheats, name))
        self.say("Se aplica durante la noche.")

    def toggle_big(self) -> None:
        if self.big_on:
            self.big_on = False
            self.big.restore()
            self.say("Tamaño normal.")
        elif not self.hwnd:
            self.say("Abre Five Nights at Candy's.")
        else:
            try:
                self.big.apply(self.hwnd)
            except OSError as e:
                self.say(e)
            else:
                self.big_on = True
                self.say("Pantalla grande puesta.")
                self._fit()
        self._place()

    def unlock(self) -> None:
        try:
            candy.unlock_all()
        except OSError as e:
            self.say(e)
        else:
            self.say("Desbloqueado. Sal al menú principal (o reabre el juego) para verlo.")

    def scare(self, who: int) -> None:
        if not self._do(lambda: self.cheats.jumpscare(self.game, who), "BUU."):
            return
        if self.watch_only:
            self._watching = 0
            self._reopen = self.open
        self._set_panel(False)

    def _watch_scare(self) -> None:
        if self._watching is None:
            return
        self._watching += 1
        try:
            if self.game.screen() == candy.GAME_OVER_SCREEN:
                self.game.goto(candy.TITLE_SCREEN)
                self._watching = None
                if self._reopen:
                    self._set_panel(True)
            elif self._watching > 150:
                self._watching = None
        except ERRORS:
            pass

    def load_sounds(self) -> None:
        if self.sound:
            return
        if not self.exe:
            self.say("Primero pulsa Localizar juego en la tarjeta de Candy's.")
            return
        try:
            library = sonidos.Library(self.exe)
        except (RuntimeError, OSError) as e:
            self.say(e)
            return
        self.sound = sonidos.Audio(library)
        self.sound.set_volume(self.volume)
        self.sound_names = [library.label(i) for i in range(len(library.names))]
        self._watch_sound()

    def play_sound(self, index: int) -> None:
        if not self.sound:
            return
        self.sound_sel = index
        if not self.sound_top <= index < self.sound_top + candy_screen.SOUND_ROWS:
            self.sound_top = max(0, index - candy_screen.SOUND_ROWS // 2)
        try:
            self.sound.play(index)
            self.say(f"Sonando: {self.sound.library.names[index]}")
        except RuntimeError as e:
            self.say(e)

    def scroll_sounds(self, rows: int) -> None:
        top = max(0, len(self.sound_names or []) - candy_screen.SOUND_ROWS)
        self.sound_top = max(0, min(top, self.sound_top + rows))

    def _watch_sound(self) -> None:
        if self._closed:
            return
        index = self.sound.finished()
        if index is not None and self.sound_chain and index + 1 < len(self.sound.library.names):
            self.play_sound(index + 1)
        self.root.after(250, self._watch_sound)

    def _attach(self) -> None:
        pid = m.find_pid(candy.PROCESS)
        mods = modules(pid) if pid else None
        if not mods:
            return
        try:
            proc = m.Proc(pid)
        except OSError as e:
            self.say(e)
            return
        self.pid, self.game = pid, candy.Game(proc, mods[0][1])

    def _detach(self) -> None:
        if self.game:
            self.game.proc.close()
        self.cheats.held.clear()
        self.big.saved = None
        self.game = self.pid = self.hwnd = None
        self.where = self.levels = self._watching = None

    def _tick(self) -> None:
        if self._closed:
            return
        self._tick_n += 1
        try:
            if self.game and not self.game.alive():
                self._detach()
            if not self.game and self._tick_n % 10 == 1:
                self._attach()
            self._follow(self.pid)
            if self.game:
                try:
                    self.cheats.step(self.game)
                except ERRORS:
                    pass
                self._watch_scare()
                if self.big_on and self.hwnd:
                    try:
                        self.big.apply(self.hwnd)
                    except OSError:
                        pass
            if self.open and self._tick_n % 3 == 0:
                self.refresh()
            self._redraw()
        except Exception as e:
            self.message = f"Error: {e}"
        self.root.after(200, self._tick)

    def close(self) -> None:
        if self._closed:
            return
        if self.sound:
            self.sound.stop()
        if self.big_on:
            self.big.restore()
        if self.game:
            self.cheats.energy = self.cheats.freeze = self.cheats.secrets = False
            try:
                self.cheats.step(self.game)
            except ERRORS:
                pass
        self._detach()
        super().close()
