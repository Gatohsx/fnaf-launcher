from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageFont

A8, A3, RES, RAW = "sharedassets8.assets.resS", "sharedassets3.assets.resS", "resources.assets.resS", "resources.assets"
SIZES = {A8: 114750480, A3: 15312368, RES: 16587904, RAW: 2421704}
RGB, RGBA, DXT1, DXT5 = 3, 4, 10, 12
PIECES = {
    "wall": (A8, 55240208, 1920, 1080, DXT1, 1067), "blue": (A8, 931840, 314, 43, RGBA, 0), "red": (A8, 5377472, 314, 42, RGBA, 0),
    "green": (A8, 104144896, 314, 42, RGBA, 0), "close": (A8, 5549632, 34, 34, RGBA, 0), "mouse": (A8, 29523760, 25, 27, RGBA, 0),
    "unlocks": (A8, 112888928, 107, 107, RGBA, 0), "catalog": (A8, 108405920, 107, 107, RGBA, 0),
    "avatar": (A8, 54594064, 107, 107, RGBA, 0), "film": (A8, 108750736, 142, 142, RGBA, 0),
    "floor": (A8, 28614800, 558, 502, RGB, 0), "walls": (A8, 92074544, 558, 502, RGBA, 0), "decor": (A8, 111763968, 558, 502, RGBA, 0),
    "tables": (A8, 63783840, 558, 502, RGBA, 0), "stuff": (A8, 104197648, 558, 502, RGBA, 0),
    "chars": (RES, 11366448, 425, 450, RGBA, 0), "sparky": (RES, 8568224, 425, 71, RGBA, 0),
    "helpy0": (A8, 41553088, 453, 512, RGBA, 100), "helpy1": (A8, 26242960, 453, 512, RGBA, 100), "helpy2": (A8, 17850432, 453, 512, RGBA, 100),
    "n0": (A3, 4383328, 256, 256, DXT1, 96), "n1": (A3, 13024752, 256, 256, DXT1, 96), "n2": (A3, 8275680, 256, 256, DXT1, 96),
    "n3": (A3, 2511456, 256, 256, DXT1, 96), "n4": (A3, 49184, 256, 256, DXT1, 96), "n5": (A3, 2478688, 256, 256, DXT1, 96),
    "n6": (A3, 11073248, 256, 256, DXT1, 96), "n7": (A3, 14358000, 256, 256, DXT1, 96), "n8": (A3, 6453856, 256, 256, DXT1, 96),
    "n9": (A3, 1870432, 256, 256, DXT1, 96), "n10": (A3, 11116016, 256, 256, DXT1, 96),
    "n12": (A3, 81952, 720, 621, RGBA, 96), "n13": (A3, 5665376, 256, 256, DXT1, 96),
    "s0": (A8, 99130416, 800, 450, RGB, 178), "s1": (A8, 94890656, 800, 450, RGB, 178), "s2": (A8, 93213200, 850, 600, RGB, 178),
    "s3": (A8, 81370800, 850, 600, RGB, 178), "s4": (A8, 105322208, 850, 600, RGB, 178), "s5": (A8, 54947072, 800, 600, DXT1, 178),
    "s6": (A8, 54648064, 1024, 576, DXT1, 178), "s7": (A8, 110965968, 1600, 900, DXT1, 178),
}
FONTS = {"lcd": (1206504, 34900), "pixel": (1675340, 69748)}


def data_folder(exe: Path | None) -> Path | None:
    folder = exe.with_name(exe.stem + "_Data") if exe else None
    return folder if folder and folder.is_dir() else None


def _length(w: int, h: int, kind: int) -> int:
    blocks = ((w + 3) // 4) * ((h + 3) // 4)
    return {RGB: w * h * 3, RGBA: w * h * 4, DXT1: blocks * 8, DXT5: blocks * 16}[kind]


def decode(data: bytes, w: int, h: int, kind: int) -> Image.Image:
    if kind in (DXT1, DXT5):
        full = ((w + 3) // 4 * 4, (h + 3) // 4 * 4)
        image = Image.frombytes("RGBA", full, data, "bcn", (1 if kind == DXT1 else 3,)).crop((0, 0, w, h))
    else:
        image = Image.frombytes("RGB" if kind == RGB else "RGBA", (w, h), data)
    return image.transpose(Image.FLIP_TOP_BOTTOM).convert("RGBA")


def load(exe: Path | None) -> tuple[dict, dict]:
    folder = data_folder(exe)
    images, fonts = {}, {}
    if not folder:
        return images, fonts
    for name in SIZES:
        path = folder / name
        try:
            if path.stat().st_size != SIZES[name]:
                continue
            with path.open("rb") as f:
                for key, (where, at, w, h, kind, width) in PIECES.items():
                    if where == name:
                        f.seek(at)
                        data = f.read(_length(w, h, kind))
                        if len(data) == _length(w, h, kind):
                            image = decode(data, w, h, kind)
                            images[key] = image.resize((width, round(h * width / w)), Image.LANCZOS) if width else image
                if name == RAW:
                    for key, (at, size) in FONTS.items():
                        f.seek(at)
                        data = f.read(size)
                        try:
                            ImageFont.truetype(io.BytesIO(data), 16)
                            fonts[key] = data
                        except OSError:
                            pass
        except (OSError, ValueError):
            continue
    return images, fonts
