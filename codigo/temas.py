from __future__ import annotations

import io
import queue
import struct
import threading
import wave
import zlib
from pathlib import Path

import sonidos
import steam_detect

PS, UCN = 738060, 871720
THEMES = {
    319510: (319510, "darkness music"),
    332800: (332800, "musicbox2"),
    388090: (388090, "title"),
    427920: (427920, "Title screen theme - One for the road draft1"),
    506610: (UCN, "CrumblingDreams"),
    PS: (PS, "TitleScreen"),
    UCN: (UCN, "Eisoptrophobia"),
    900070253: (900070253, "Menu"),
    900110234: (900110234, "Menu"),
    900130420: (900130420, "Menu Theme"),
    900426659: (900426659, "Menu"),
    900124881: (900124881, "msc_menu.ogg"),
    900124882: (900124882, "mus_menu.ogg"),
    900529078: (900529078, "data/mus1.ogg"),
    354140: (UCN, "Last Breath"),
    732690: (PS, "Forgotton Sunday Show"),
    747660: (PS, "Smashing Windshields v2"),
    2287520: (PS, "Four Bits to the Left"),
    2215390: (UCN, "Sonata for the Fallen"),
}
LEVEL = "n1"
ERRORS = (OSError, RuntimeError, ValueError, IndexError, struct.error, zlib.error)


def read(name: str, exe: Path | None, folder: Path | None) -> bytes | None:
    folder = exe.parent if exe else folder
    if folder is None:
        return None
    if name.endswith(".ogg"):
        path = folder / name
        return path.read_bytes() if path.is_file() else None
    for path in [exe] if exe else sorted(folder.glob("*.exe")):
        try:
            library = sonidos.Library(path)
        except ERRORS:
            continue
        if name in library.names:
            return library.audio(library.names.index(name))
    return None


def level(audio: bytes) -> bytes:
    import numpy as np
    import soundfile

    sound, rate = soundfile.read(io.BytesIO(audio), dtype="float32", always_2d=True)
    waves = np.fft.rfft(sound, axis=0)
    treble = np.clip(np.fft.rfftfreq(len(sound), 1 / rate) / 100 - 1, 0, 1)[:, None]
    high = np.fft.irfft(waves * treble, len(sound), axis=0)
    low = sound - high
    half = max(1, rate // 2)
    parts = np.sqrt([np.mean(high[i:i + half] ** 2) for i in range(0, len(high), half)])
    loud = float(np.percentile(parts, 90))
    if loud < 1e-6:
        return sonidos.playable(audio)
    bass = float(np.sqrt(np.mean(low ** 2)))
    out = (high + low * min(1.0, 1.4 * loud / max(bass, 1e-9))) * (0.13 / loud)
    over = np.abs(out) > 0.6
    out[over] = np.sign(out[over]) * (0.6 + 0.38 * np.tanh((np.abs(out[over]) - 0.6) / 0.38))
    box = io.BytesIO()
    with wave.open(box, "wb") as target:
        target.setnchannels(out.shape[1])
        target.setsampwidth(2)
        target.setframerate(rate)
        target.writeframes((out * 32767).astype("<i2").tobytes())
    return box.getvalue()


class Themes:

    def __init__(self, folder: Path, detect=steam_detect.detect_game):
        self.folder, self.detect, self.fresh = folder, detect, False
        self._asked: set = set()
        self._jobs: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None

    def get(self, app_id: int, exe_of) -> Path | None:
        if app_id not in THEMES:
            return None
        path = self.folder / f"{app_id}-{LEVEL}.wav"
        if path.is_file():
            return path
        exe = exe_of(THEMES[app_id][0])
        if (app_id, exe) not in self._asked:
            self._asked.add((app_id, exe))
            self._jobs.put((app_id, exe))
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="temas", daemon=True)
                self._thread.start()
        return None

    def forget(self, app_id: int) -> None:
        self._asked = {a for a in self._asked if THEMES[a[0]][0] != app_id}

    def _run(self) -> None:
        while True:
            app_id, exe = self._jobs.get()
            try:
                if self._save(app_id, exe):
                    self.fresh = True
            except ERRORS:
                pass
            self._jobs.task_done()

    def _save(self, app_id: int, exe: Path | None) -> bool:
        source, name = THEMES[app_id]
        audio = read(name, exe, None if exe else self.detect(source).game_dir)
        if not audio:
            return False
        try:
            audio = level(audio)
        except (ImportError, *ERRORS):
            audio = sonidos.playable(audio)
        self.folder.mkdir(parents=True, exist_ok=True)
        half = self.folder / f"{app_id}.tmp"
        half.write_bytes(audio)
        half.replace(self.folder / f"{app_id}-{LEVEL}.wav")
        return True
