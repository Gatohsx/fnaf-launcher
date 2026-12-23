from __future__ import annotations

import faulthandler
import time
from pathlib import Path

from config import data_dir

SECONDS = 8
EVERY_MS = 2000


def start(window, path: Path | None = None, seconds: float = SECONDS, every_ms: int = EVERY_MS) -> None:
    try:
        path = path or data_dir() / "cuelgue.log"
        if path.exists() and path.stat().st_size > 200_000:
            path.unlink()
        log = open(path, "a", encoding="utf-8")
        log.write(f"--- launcher abierto {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        log.flush()
    except OSError:
        return

    def alive() -> None:
        faulthandler.dump_traceback_later(seconds, file=log)
        window.after(every_ms, alive)

    alive()
