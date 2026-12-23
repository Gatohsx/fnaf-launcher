from __future__ import annotations

import time
from pathlib import Path

from config import data_dir, resource_dir


def dll() -> Path:
    return resource_dir() / "itp" / "ExploradorITP.dll"


def send(action: str, folder: Path | None = None) -> None:
    ((folder or data_dir()) / "itpx_orden.txt").write_text(f"{time.time_ns()}|{action}\n", encoding="utf-8")
