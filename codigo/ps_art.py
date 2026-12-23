from __future__ import annotations

import mmap
import os
import struct
import zlib
from pathlib import Path

from PIL import Image, ImageChops

import buscar_en_exe as b

IMAGE_BANK = 0x6666
HANDLES = {"map": 1671, 2: 2646, 3: 2597, 4: 2690, 5: 2629}

_POSES = {2: ("Molten Freddy", (1421, 1428, 1429)), 3: ("Afton", (1423, 1430, 1431)),
          4: ("Scrap Baby", (1425, 1432, 1433)), 5: ("Lefty", (1426, 1434, 1435))}
GALLERY = {
    "animas": tuple(((name, label), handle) for number, (name, poses) in _POSES.items()
                    for label, handle in (*((f"Postura {i}", h) for i, h in enumerate(poses, 1)),
                                          ("Susto", HANDLES[number]))),
    "planos": ((("S.C.U.P.",), 2013), (("R.A.S.C.",), 2012), (("L.E.F.T.E.",), 2014), (("Plano de audio",), 1563)),
    "papeles": (*(((f"Demanda {i}",), h) for i, h in enumerate((1060, 1063, 1064, 1065, 1066, 1067, 1068, 1069,
                                                                  1070, 1071), 1)),
                *(((f"Anuncio {i}",), h) for i, h in enumerate((2139, 2140, 2142, 2143, 2144), 1))),
    "sinusar": ((("Página 4 (sin usar)",), 2015), (("Bono de $30,000 (sin usar)",), 2534),
                (("Estrella sin usar",), 135)),
}
DARK = {h for _, poses in _POSES.values() for h in poses}


def entries(d):
    pos = b.game_data(d)
    while pos + 8 <= len(d):
        cid, _flags, size = struct.unpack_from("<HHI", d, pos)
        if cid == IMAGE_BANK:
            count, pos = struct.unpack_from("<I", d, pos + 8)[0], pos + 12
            for _ in range(count):
                handle, _full, packed = struct.unpack_from("<3I", d, pos)
                yield handle, pos + 12, packed
                pos += 12 + packed
            return
        pos += 8 + size
        if cid == 0x7F7F:
            return


def decode(raw: bytes) -> Image.Image:
    size, width, height, mode, flags = struct.unpack_from("<IHHBB", raw, 8)
    if mode not in (4, 7):
        raise ValueError(f"formato no conocido: modo {mode}")
    data = raw[32:32 + size]
    if mode == 7:
        row, layout = width * 2, "BGR;16"
    else:
        row, layout = ((width + 1) & ~1) * 3, "BGR"
    image = Image.frombuffer("RGB", (width, height), data[:row * height], "raw", layout, row, 1).convert("RGBA")
    if flags & 16:
        image.putalpha(Image.frombuffer("L", (width, height), data[row * height:], "raw", "L", (width + 3) & ~3, 1))
    else:
        key = tuple(raw[28:31])
        rgb = image.convert("RGB")
        r, g, bl = ImageChops.difference(rgb, Image.new("RGB", rgb.size, key)).split()
        image.putalpha(ImageChops.lighter(ImageChops.lighter(r, g), bl).point(lambda v: 255 if v else 0))
    return image


def cache_dir() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "FnafLauncher" / "ps_art"


def load(exe: Path | None, folder: Path | None = None, handles: dict | None = None) -> dict:
    folder = folder or cache_dir()
    out, missing = {}, {}
    for name, handle in (HANDLES if handles is None else handles).items():
        try:
            out[name] = Image.open(folder / f"{handle}.png").convert("RGBA")
        except (OSError, ValueError):
            missing[handle] = name
    if not missing or not exe or not exe.is_file():
        return out
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with open(exe, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d:
            for handle, pos, packed in entries(d):
                if handle in missing:
                    image = decode(zlib.decompress(d[pos:pos + packed]))
                    image.save(folder / f"{handle}.png")
                    out[missing.pop(handle)] = image
                    if not missing:
                        break
    except (OSError, ValueError, zlib.error, struct.error):
        pass
    return out


def picture(exe: Path | None, handle: int, folder: Path | None = None) -> Image.Image | None:
    image = load(exe, folder, {"p": handle}).get("p")
    if image is not None and handle in DARK:
        r, g, b_, alpha = image.split()
        image = Image.merge("RGBA", (*(c.point(lambda v: min(255, v * 3)) for c in (r, g, b_)), alpha))
    return image
