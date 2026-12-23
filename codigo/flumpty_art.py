from __future__ import annotations

import io
import struct
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image

GAME_DIR: Path | None = None
RELATIVE = Path("Fangames fnafs") / "One Night at Flumpty's" / "data.win"
PNG, IEND = b"\x89PNG\r\n\x1a\n", b"IEND"


def find_data_win() -> Path | None:
    roots = [GAME_DIR] if GAME_DIR else []
    here = Path(__file__).resolve().parent
    exe = Path(sys.executable).resolve().parent
    candidates = [Path(r) / "data.win" for r in roots] + [here / RELATIVE, exe / RELATIVE, here.parent / RELATIVE]
    return next((p for p in candidates if p.is_file()), None)


def _chunks(data: bytes) -> dict:
    found, pos = {}, 8
    while pos + 8 <= len(data):
        name, size = data[pos:pos + 4].decode("latin1"), struct.unpack_from("<I", data, pos + 4)[0]
        found[name] = pos + 8
        pos += 8 + size
    return found


def _sprite(data: bytes, chunks: dict, wanted: str) -> Image.Image | None:
    base = chunks["SPRT"]
    count = struct.unpack_from("<I", data, base)[0]
    for i in range(count):
        at = struct.unpack_from("<I", data, base + 4 + 4 * i)[0]
        name_at = struct.unpack_from("<I", data, at)[0]
        if data[name_at:data.index(b"\0", name_at)].decode("latin1") != wanted:
            continue
        tpag = struct.unpack_from("<I", data, at + 84)[0]
        x, y, w, h, *_rest, page = struct.unpack_from("<11H", data, tpag)
        start = -1
        for _ in range(page + 1):
            start = data.find(PNG, start + 1)
        end = data.find(IEND, start) + 8
        return Image.open(io.BytesIO(data[start:end])).convert("RGB").crop((x, y, x + w, y + h))
    return None


@lru_cache(maxsize=4)
def sprite(name: str) -> Image.Image | None:
    path = find_data_win()
    if path is None:
        return None
    try:
        data = path.read_bytes()
        return _sprite(data, _chunks(data), name)
    except (OSError, ValueError, struct.error):
        return None
