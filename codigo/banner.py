from __future__ import annotations

import urllib.request
import zlib
from pathlib import Path
from typing import Optional

from config import Game, data_dir


def cache_path(game: Game, kind: str = "header") -> Path:
    return data_dir() / "cache" / f"{game.app_id}_{kind}.jpg"


def _cached(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def get_banner(game: Game, timeout: float = 8.0) -> Optional[Path]:
    custom = game.banner_path()
    if custom is not None:
        return custom
    if game.cover:
        path = cache_path(game, f"cover_{zlib.crc32(game.cover.encode()):08x}")
        return path if _cached(path) or _download(game.cover, path, timeout) else None
    sources = (
        ("portrait", game.banner_url.replace("header.jpg", "library_600x900.jpg")),
        ("header", game.banner_url),
    )
    for kind, _ in sources:
        if _cached(cache_path(game, kind)):
            return cache_path(game, kind)
    for kind, url in sources:
        path = cache_path(game, kind)
        if _download(url, path, timeout):
            return path
    return None


def _download(url: str, path: Path, timeout: float) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "FnafFanLauncher/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if not data:
            return False
        tmp = path.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.replace(path)
        return True
    except Exception:
        return False
