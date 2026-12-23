from __future__ import annotations

import os
from pathlib import Path

import ps_art

BACKGROUND = 2907
FACES = (2220, 2222, 2366, 2369, 2380, 2385, 2863, 2864, 2219, 2885, 2886, 2908, 2909, 2910, 2911, 2912,
         2913, 2914, 2915, 2916, 2918, 3007, 3008, 3010, 3011, 3012, 3013, 3014, 3015, 3016, 3017, 3018,
         3019, 3020, 1, 3022, 3023, 3024, 3025, 3026, 5615, 5617, 5629, 5628, 5618, 5625, 5631, 5632)
HANDLES = {"back": BACKGROUND, **{number: handle for number, handle in enumerate(FACES, 1)}}


def cache_dir() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "FnafLauncher" / "world_art"


def load(exe: Path | None, folder: Path | None = None) -> dict:
    return ps_art.load(exe, folder or cache_dir(), HANDLES)
