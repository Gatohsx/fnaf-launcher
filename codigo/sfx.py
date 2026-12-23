from __future__ import annotations

import array
import math
import random
import wave
from pathlib import Path

from config import data_dir

try:
    import winsound
except ImportError:
    winsound = None

RATE = 22050


def _write(path: Path, samples: list) -> None:
    data = array.array("h", (int(max(-1.0, min(1.0, s)) * 32767) for s in samples))
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(data.tobytes())


def night_samples() -> list:
    rng = random.Random(1987)
    out, hiss = [], 0.0
    for i in range(RATE * 2):
        t = i / RATE
        hum = 0.11 * math.sin(2 * math.pi * 55 * t) + 0.06 * math.sin(2 * math.pi * 82 * t)
        hum *= 0.8 + 0.2 * math.sin(2 * math.pi * 1.5 * t)
        hiss = 0.6 * hiss + 0.4 * rng.uniform(-1, 1)
        beat = t % 0.5
        pitch = 1900 if int(t * 2) % 2 == 0 else 1400
        tick = 0.22 * math.sin(2 * math.pi * pitch * beat) * math.exp(-beat * 160)
        out.append(hum + 0.05 * hiss + tick)
    return out


def chime_samples() -> list:
    notes = (415.30, 369.99, 329.63, 246.94)
    gap, ring = 0.34, 1.4
    out = [0.0] * int(RATE * (gap * (len(notes) - 1) + ring))
    for n, freq in enumerate(notes):
        start = int(RATE * gap * n)
        for i in range(min(int(RATE * ring), len(out) - start)):
            t = i / RATE
            bell = (math.sin(2 * math.pi * freq * t) + 0.5 * math.sin(2 * math.pi * freq * 2 * t)
                    + 0.25 * math.sin(2 * math.pi * freq * 3.01 * t))
            out[start + i] += 0.17 * bell * math.exp(-t * 3.2) * min(1.0, t * 200)
    return out


def flip_samples() -> list:
    rng = random.Random(87)
    out, hiss, length = [], 0.0, 0.32
    for i in range(int(RATE * length)):
        t = i / RATE
        hiss = 0.45 * hiss + 0.55 * rng.uniform(-1, 1)
        whoosh = 0.28 * hiss * math.sin(math.pi * t / length)
        clack = 0.4 * math.sin(2 * math.pi * 130 * t) * math.exp(-t * 45)
        motor = 0.09 * math.sin(2 * math.pi * (220 + 900 * t) * t) * (1 - t / length)
        out.append(whoosh + clack + motor)
    return out


def sound_file(name: str, folder: Path | None = None) -> Path:
    folder = folder or data_dir() / "sonidos"
    path = folder / f"{name}.wav"
    if not path.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        _write(path, {"night": night_samples, "chime": chime_samples, "flip": flip_samples}[name]())
    return path


def play(name: str, loop: bool = False) -> None:
    if winsound is None:
        return
    try:
        flags = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
        winsound.PlaySound(str(sound_file(name)), flags | (winsound.SND_LOOP if loop else 0))
    except (OSError, RuntimeError):
        pass
