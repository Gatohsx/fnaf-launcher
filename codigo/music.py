from __future__ import annotations

import ctypes
import threading
from ctypes import wintypes
from pathlib import Path
from typing import Optional

try:
    _winmm = ctypes.windll.winmm
except Exception:
    _winmm = None

_ALIAS = "fnafmusic"


def _mci(cmd: str) -> tuple[int, str]:
    if _winmm is None:
        return 1, ""
    buf = ctypes.create_unicode_buffer(256)
    try:
        err = _winmm.mciSendStringW(cmd, buf, 255, 0)
    except Exception:
        return 1, ""
    return err, buf.value


def _pump() -> None:
    try:
        user32 = ctypes.windll.user32
    except AttributeError:
        return
    msg = wintypes.MSG()
    while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))


class MusicPlayer:
    def __init__(self, volume: int = 55):
        self.volume = max(0, min(100, volume))
        self.current: Optional[Path] = None
        self.playing = False
        self.held = False
        self._want: Optional[Path] = None
        self._hold = False
        self._tried: Optional[Path] = None
        self._check = False
        self._wake = threading.Event()
        self._idle = threading.Event()
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

    def play(self, path: Optional[Path]) -> None:
        if path is None:
            self.stop()
            return
        if path == self._tried and not self.playing:
            self._tried = None
        self._want = path
        self._kick()

    def stop(self) -> None:
        self._want, self._hold = None, False
        self._kick()

    def hold(self, on: bool) -> None:
        if self._want is None or on == self._hold:
            return
        self._hold = on
        self._kick()

    def keep_looping(self) -> None:
        if self._want is not None:
            self._check = True
            self._kick()

    def wait(self, timeout: float = 5.0) -> bool:
        return self._thread is None or self._idle.wait(timeout)

    def _kick(self) -> None:
        with self._lock:
            self._idle.clear()
            self._wake.set()
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="musica", daemon=True)
                self._thread.start()

    def _run(self) -> None:
        while True:
            woken = self._wake.wait(0.05)
            _pump()
            if not woken:
                continue
            self._wake.clear()
            try:
                self._apply()
            except Exception:
                pass
            with self._lock:
                if not self._wake.is_set():
                    self._idle.set()

    def _apply(self) -> None:
        want = self._want
        if want != self._tried:
            self._close()
            self._tried = want
            if want is not None:
                self._open(want)
        hold = self._hold
        if self.playing and hold != self.held:
            err, _ = _mci(f"{'pause' if hold else 'resume'} {_ALIAS}")
            if not err:
                self.held = hold
            elif hold:
                self._close()
        check, self._check = self._check, False
        if check and self.playing and not self.held and not self.is_playing():
            err, _ = _mci(f"play {_ALIAS} from 0")
            if err:
                self._close()

    def _open(self, path: Path) -> None:
        err, _ = _mci(f'open "{path}" type mpegvideo alias {_ALIAS}')
        if err:
            err, _ = _mci(f'open "{path}" alias {_ALIAS}')
        if err:
            return
        _mci(f"setaudio {_ALIAS} volume to {self.volume * 10}")
        err, _ = _mci(f"play {_ALIAS} repeat")
        if err:
            err, _ = _mci(f"play {_ALIAS}")
        if err:
            _mci(f"close {_ALIAS}")
            return
        self.current, self.playing = path, True

    def _close(self) -> None:
        if self.playing or self.current:
            _mci(f"stop {_ALIAS}")
            _mci(f"close {_ALIAS}")
        self.current, self.playing, self.held = None, False, False

    def is_playing(self) -> bool:
        err, mode = _mci(f"status {_ALIAS} mode")
        return err == 0 and mode == "playing"
